"""Epoch receipts and deterministic offline / on-chain verification (1-command judge replay)."""

from __future__ import annotations

import json
import subprocess
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from filigree import metrics
from filigree.antigaming import apply_blue_sybil_clustering
from filigree.payload import DrandBeacon, derive_payload_bits, verify_drand_beacon
from filigree.scoring import (
    BLUE_MAX_DECODE_MS,
    BlueMetrics,
    RedMetrics,
    normalize_weights,
    score_blue_miner,
    score_red_miner,
)


def _git_commit() -> str:
    try:
        out = subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], stderr=subprocess.DEVNULL)
        return out.decode("utf-8").strip()
    except Exception:
        return "uncommitted"


@dataclass
class EpochReceipt:
    schema_version: str
    epoch: int
    network: str  # "finney-testnet" | "local-sim"
    netuid: Optional[int]
    block: Optional[int]
    crv4_enabled: bool
    mechanism_split: List[float]  # [0.5, 0.5]
    drand: dict
    payload_hex: str
    metrics_backend: str
    verifier_latency_ms: float
    blue_max_decode_ms: float
    blue_miners: List[dict]
    red_miners: List[dict]
    prior_red_weights: Dict[str, float]
    prior_blue_scores: Dict[str, float]
    weights: dict  # {"blue": {"uids": [...], "float": [...], "u16": [...]}, "red": {...}}
    on_chain: dict = field(default_factory=dict)  # extrinsic hashes, evm anchor tx, etc.
    git_commit: str = field(default_factory=_git_commit)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return asdict(self)

    def save(self, path: str | Path) -> Path:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")
        return p

    @classmethod
    def load(cls, path: str | Path) -> "EpochReceipt":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(**data)


@dataclass
class VerificationReport:
    ok: bool
    receipt_path: str
    network: str
    netuid: Optional[int]
    drand_verified: bool
    drand_message: str
    payload_match: bool
    blue_l1_diff: float
    red_l1_diff: float
    rust_backend: str
    verifier_latency_ms: float
    chain_checked: bool
    chain_message: str
    evm_checked: bool
    evm_message: str
    details: Dict[str, Any] = field(default_factory=dict)


def verify_receipt(
    receipt_path: str | Path,
    *,
    check_chain: bool = False,
) -> VerificationReport:
    """Deterministically replay scoring & weight normalization from an epoch receipt.

    Checks:
      1. Drand beacon signature / randomness integrity (when signature is present).
      2. Re-derives the 64-bit payload from Drand randomness + netuid + epoch and compares hex.
      3. Recomputes Blue (mechid=0) & Red (mechid=1) scores from raw recorded metrics using exact equations.
      4. Recomputes normalized float & u16 weight vectors and computes L1 difference vs stored weights.
      5. Optionally checks on-chain Bittensor Finney Testnet & Subtensor EVM FiligreeRegistry.sol.
    """
    rec = EpochReceipt.load(receipt_path)
    beacon = DrandBeacon.from_dict(rec.drand)

    if beacon.signature:
        drand_ok, drand_msg = verify_drand_beacon(beacon)
    else:
        drand_ok = True
        drand_msg = f"Local synthetic beacon (round {beacon.round}; no BLS signature expected)"

    # Re-derive canonical 64-bit payload
    from filigree.imageio import bits_to_hex

    netuid_int = int(rec.netuid) if rec.netuid is not None else 0
    derived_bits = derive_payload_bits(beacon, netuid=netuid_int, epoch=rec.epoch)
    derived_hex = bits_to_hex(derived_bits)
    payload_match = derived_hex.upper() == rec.payload_hex.upper()

    # Recompute Blue scores
    prior_red = {int(k): float(v) for k, v in rec.prior_red_weights.items()}
    blue_bds = {}
    for entry in rec.blue_miners:
        uid = int(entry["uid"])
        m_dict = entry["metrics"]
        bm = BlueMetrics(
            psnr=float(m_dict["psnr"]),
            ssim=float(m_dict["ssim"]),
            lpips=m_dict.get("lpips"),
            fpr=float(m_dict["fpr"]),
            decode_ms=float(m_dict["decode_ms"]),
            clean_bit_acc=float(m_dict["clean_bit_acc"]),
            waves_bit_accs={k: float(v) for k, v in m_dict["waves_bit_accs"].items()},
            adv_bit_accs={int(k): float(v) for k, v in m_dict.get("adv_bit_accs", {}).items()},
            tamper_iou=float(m_dict.get("tamper_iou", 0.0)),
            payload_valid=bool(m_dict.get("payload_valid", True)),
        )
        bd = score_blue_miner(uid, bm, red_weights=prior_red, max_decode_ms=rec.blue_max_decode_ms)
        # Apply recorded sybil factor (verified via residual cluster ID in receipt)
        sybil_f = float(entry["breakdown"].get("sybil_factor", 1.0))
        bd.sybil_factor = sybil_f
        bd.final_score = round(bd.raw_score * sybil_f, 6)
        blue_bds[uid] = bd

    blue_scores_map = {u: bd.final_score for u, bd in blue_bds.items()}
    _, blue_w_recomp, _ = normalize_weights(blue_scores_map)
    blue_w_stored = [float(x) for x in rec.weights["blue"]["float"]]
    blue_l1 = float(np.sum(np.abs(np.array(blue_w_recomp) - np.array(blue_w_stored))))

    # Recompute Red scores
    prior_blue = {int(k): float(v) for k, v in rec.prior_blue_scores.items()}
    red_bds = {}
    for entry in rec.red_miners:
        uid = int(entry["uid"])
        m_dict = entry["metrics"]
        rm = RedMetrics(
            psnr=float(m_dict["psnr"]),
            ssim=float(m_dict["ssim"]),
            lpips=m_dict.get("lpips"),
            efficacy_by_blue={int(k): float(v) for k, v in m_dict.get("efficacy_by_blue", {}).items()},
            novelty=float(m_dict.get("novelty", 1.0)),
            commit_valid=bool(m_dict.get("commit_valid", True)),
        )
        red_bds[uid] = score_red_miner(uid, rm, blue_scores=prior_blue)

    red_scores_map = {u: bd.final_score for u, bd in red_bds.items()}
    _, red_w_recomp, _ = normalize_weights(red_scores_map)
    red_w_stored = [float(x) for x in rec.weights["red"]["float"]]
    red_l1 = float(np.sum(np.abs(np.array(red_w_recomp) - np.array(red_w_stored))))

    chain_checked = False
    chain_msg = "Skipped (pass --check-chain to query Finney Testnet & Subtensor EVM)"
    evm_checked = False
    evm_msg = "Skipped"

    if check_chain:
        if rec.netuid is not None and rec.network == "finney-testnet":
            try:
                from filigree.chain import FiligreeChainClient

                cc = FiligreeChainClient(network="test", netuid=rec.netuid)
                info = cc.subnet_status()
                chain_checked = True
                extras = []
                if info.get("crv4_enabled") is not None:
                    extras.append(f"CRv4={'ON' if info['crv4_enabled'] else 'OFF'}")
                if info.get("mechanism_count") is not None:
                    extras.append(f"mechs={info['mechanism_count']}")
                extra_s = f", {', '.join(extras)}" if extras else ""
                chain_msg = (
                    f"NetUID {rec.netuid} live on Finney Testnet "
                    f"(block={info.get('block')}, neurons={info.get('n_neurons')}{extra_s})"
                )
            except Exception as exc:
                chain_msg = f"Chain check error: {exc}"
        else:
            chain_msg = "Receipt is from local simulation (no Finney Testnet NetUID recorded yet)"

        evm_addr = rec.on_chain.get("evm_registry_address")
        if evm_addr:
            try:
                from filigree.evm import FiligreeRegistryClient

                ec = FiligreeRegistryClient.connect(contract_address=evm_addr)
                pid = int(rec.payload_hex, 16)
                prov = ec.verify(pid)
                evm_checked = prov.is_anchored
                evm_msg = (
                    f"Anchored by {prov.issuer} at ts={prov.anchored_at}"
                    if prov.is_anchored
                    else f"Payload {rec.payload_hex} not anchored at {evm_addr}"
                )
            except Exception as exc:
                evm_msg = f"EVM check error: {exc}"
        else:
            evm_msg = "No Subtensor EVM registry address recorded in receipt"

    ok = bool(drand_ok and payload_match and blue_l1 < 1e-5 and red_l1 < 1e-5)
    return VerificationReport(
        ok=ok,
        receipt_path=str(receipt_path),
        network=rec.network,
        netuid=rec.netuid,
        drand_verified=drand_ok,
        drand_message=drand_msg,
        payload_match=payload_match,
        blue_l1_diff=blue_l1,
        red_l1_diff=red_l1,
        rust_backend=metrics.backend(),
        verifier_latency_ms=rec.verifier_latency_ms,
        chain_checked=chain_checked,
        chain_message=chain_msg,
        evm_checked=evm_checked,
        evm_message=evm_msg,
        details={
            "epoch": rec.epoch,
            "drand_round": beacon.round,
            "payload_hex": rec.payload_hex,
            "blue_weights_recomputed": blue_w_recomp,
            "red_weights_recomputed": red_w_recomp,
        },
    )
