"""Filigree Deterministic Validator — Dual-Mechanism (50/50 Blue/Red) + CRv4 Weight Submitter.

Supports both:
  1. Live Finney Testnet mode (--netuid <N> --wallet.name ... --wallet.hotkey ...), submitting
     CRv4 timelocked weights for mechid=0 (Blue) and mechid=1 (Red) and archiving receipts.
  2. Local rehearsal mode (--local), running continuous verifiable epochs against local miners.
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

from filigree.attacks import RedFreqPerturbMiner, RedWavesCompositeMiner
from filigree.epoch import BlueParticipant, RedParticipant, run_local_epoch
from filigree.imageio import load_rgb
from filigree.payload import fetch_drand_beacon, synthetic_beacon
from filigree.watermarkers import DwtDctWatermarker, LocalizedFiligreeWatermarker, TrustMarkWatermarker


def main() -> None:
    p = argparse.ArgumentParser(description="Run Filigree Dual-Mechanism Validator")
    p.add_argument("--netuid", type=int, default=None)
    p.add_argument("--network", default="test")
    p.add_argument("--wallet.name", dest="wallet_name", default=None)
    p.add_argument("--wallet.hotkey", dest="wallet_hotkey", default=None)
    p.add_argument("--epochs", type=int, default=20, help="Number of epochs to execute")
    p.add_argument("--interval-sec", type=float, default=12.0, help="Seconds between epochs")
    p.add_argument("--receipts-dir", type=Path, default=Path("receipts"))
    p.add_argument("--submit-weights", action="store_true", help="Submit weights on-chain to Subtensor")
    p.add_argument("--evm-registry", default=None, help="Optional FiligreeRegistry.sol address for anchoring")
    args = p.parse_args()

    repo = Path(__file__).resolve().parent.parent
    images = [
        load_rgb(repo / "demo" / "images" / "case1_press_podium.jpg", size=(512, 320)),
        load_rgb(repo / "demo" / "images" / "case2_financial_skyline.jpg", size=(512, 320)),
        load_rgb(repo / "demo" / "images" / "case3_street_cyclist.jpg", size=(512, 320)),
    ]

    chain = None
    if args.submit_weights and args.netuid is not None and args.wallet_name and args.wallet_hotkey:
        from filigree.chain import FiligreeChainClient

        chain = FiligreeChainClient(
            network=args.network,
            netuid=args.netuid,
            wallet_name=args.wallet_name,
            hotkey_name=args.wallet_hotkey,
        )

    blue_roster = [
        BlueParticipant(uid=1, hotkey="blue_weak_hk", watermarker=DwtDctWatermarker()),
        BlueParticipant(uid=2, hotkey="blue_local_hk", watermarker=LocalizedFiligreeWatermarker()),
        BlueParticipant(uid=3, hotkey="blue_sota_hk", watermarker=TrustMarkWatermarker()),
    ]
    red_roster = [
        RedParticipant(uid=4, hotkey="red_freq_hk", attacker=RedFreqPerturbMiner()),
        RedParticipant(uid=5, hotkey="red_waves_hk", attacker=RedWavesCompositeMiner()),
    ]

    prior_red = {rp.uid: 1.0 for rp in red_roster}
    prior_blue = {bp.uid: 1.0 for bp in blue_roster}

    for ep in range(1, args.epochs + 1):
        try:
            beacon = fetch_drand_beacon()
        except Exception:
            beacon = synthetic_beacon(4829100 + ep)

        rec = run_local_epoch(
            epoch=ep,
            beacon=beacon,
            images=images,
            blue_participants=blue_roster,
            red_participants=red_roster,
            netuid=args.netuid,
            network="finney-testnet" if args.netuid is not None else "local-sim",
            prior_red_weights=prior_red,
            prior_blue_scores=prior_blue,
        )

        if chain is not None:
            status = chain.subnet_status()
            rec.block = status["block"]
            bw = rec.weights["blue"]
            rw = rec.weights["red"]
            res_b = chain.submit_mechanism_weights(mechid=0, uids=bw["uids"], weights=bw["float"])
            res_r = chain.submit_mechanism_weights(mechid=1, uids=rw["uids"], weights=rw["float"])
            rec.on_chain = {
                "blue_weights_extrinsic": res_b.extrinsic_hash,
                "red_weights_extrinsic": res_r.extrinsic_hash,
                "evm_registry_address": args.evm_registry,
            }

        prefix = "testnet" if args.netuid is not None else "local"
        out_path = args.receipts_dir / f"{prefix}_epoch_{ep:03d}.json"
        rec.save(out_path)

        prior_red = {int(m["uid"]): float(m["breakdown"]["final_score"]) for m in rec.red_miners}
        prior_blue = {int(m["uid"]): float(m["breakdown"]["final_score"]) for m in rec.blue_miners}
        print(
            f"[Epoch {ep:03d}] Drand #{beacon.round} | Payload {rec.payload_hex} | "
            f"Rust {rec.verifier_latency_ms:.2f}ms | Saved -> {out_path}"
        )
        if ep < args.epochs and args.interval_sec > 0:
            time.sleep(args.interval_sec)


if __name__ == "__main__":
    main()
