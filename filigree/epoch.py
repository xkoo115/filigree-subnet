"""Deterministic Validator Epoch Orchestrator.

Runs one complete Blue (mechid=0) + Red (mechid=1) adversarial epoch on a set of
images and miners using Drand randomness, the Rust deterministic metrics core,
anti-gaming Sybil & novelty checks, and emits a verifiable EpochReceipt.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence

import numpy as np

from filigree import metrics
from filigree.antigaming import (
    apply_blue_sybil_clustering,
    compute_red_novelty,
    residual_vector,
)
from filigree.attacks import RedMiner, apply_local_tamper, waves_distortions
from filigree.imageio import bits_to_hex
from filigree.payload import (
    DrandBeacon,
    derive_payload_bits,
    derive_seed,
    is_valid_payload,
)
from filigree.receipts import EpochReceipt
from filigree.scoring import (
    BLUE_MAX_DECODE_MS,
    BlueMetrics,
    RedMetrics,
    normalize_bit_accuracy,
    normalize_weights,
    score_blue_miner,
    score_red_miner,
)
from filigree.watermarkers.base import Watermarker


@dataclass
class BlueParticipant:
    uid: int
    hotkey: str
    watermarker: Watermarker


@dataclass
class RedParticipant:
    uid: int
    hotkey: str
    attacker: RedMiner


def run_local_epoch(
    *,
    epoch: int,
    beacon: DrandBeacon,
    images: Sequence[np.ndarray],
    blue_participants: Sequence[BlueParticipant],
    red_participants: Sequence[RedParticipant],
    netuid: Optional[int] = None,
    network: str = "local-sim",
    prior_red_weights: Optional[Dict[int, float]] = None,
    prior_blue_scores: Optional[Dict[int, float]] = None,
    compute_lpips: bool = False,
    max_decode_ms: float = 100.0,
) -> EpochReceipt:
    """Execute a complete deterministic Red/Blue adversarial evaluation epoch."""
    netuid_int = int(netuid) if netuid is not None else 0
    payload_bits = derive_payload_bits(beacon, netuid=netuid_int, epoch=epoch)
    payload_hex = bits_to_hex(payload_bits)
    seed = derive_seed(beacon, netuid=netuid_int, epoch=epoch, tag="epoch")

    # Pick primary challenge image and donor/negative images deterministically from Drand seed
    n_imgs = len(images)
    primary_idx = seed % n_imgs
    primary_img = images[primary_idx]
    negative_imgs = [images[(primary_idx + 1 + k) % n_imgs] for k in range(max(1, n_imgs - 1))]
    donor_img = negative_imgs[0]

    prior_red = prior_red_weights or {rp.uid: 1.0 for rp in red_participants}
    prior_blue = prior_blue_scores or {bp.uid: 1.0 for bp in blue_participants}

    # ------------------------------------------------------------------
    # Phase 1: Blue Team Embedding, Quality Gates, Clean Negatives & WAVES
    # ------------------------------------------------------------------
    wm_images: Dict[int, np.ndarray] = {}
    blue_residuals: Dict[int, np.ndarray] = {}
    blue_clean_acc: Dict[int, float] = {}
    blue_metrics_map: Dict[int, BlueMetrics] = {}
    rust_latencies_ms: List[float] = []

    for bp in blue_participants:
        wm_img = bp.watermarker.embed(primary_img, payload_bits)
        wm_images[bp.uid] = wm_img
        blue_residuals[bp.uid] = residual_vector(primary_img, wm_img)

        clean_dec = bp.watermarker.decode(wm_img)

        # Deterministic Rust evaluation timing
        t_eval0 = time.perf_counter()
        pair = metrics.eval_pair(primary_img, wm_img, payload_bits, clean_dec.bits)
        rust_latencies_ms.append((time.perf_counter() - t_eval0) * 1000.0)

        lpips_val = metrics.lpips(primary_img, wm_img) if compute_lpips else None

        # Negative samples (FPR check)
        fp_count = sum(1 for neg in negative_imgs if bp.watermarker.decode(neg).detected)
        fpr = float(fp_count) / float(len(negative_imgs))

        # WAVES standard distortion matrix
        w_accs: Dict[str, float] = {}
        for d_name, d_img in waves_distortions(wm_img, seed=seed + bp.uid).items():
            d_dec = bp.watermarker.decode(d_img)
            w_accs[d_name] = round(metrics.bit_accuracy(payload_bits, d_dec.bits), 6)

        # Localized tamper IoU check (if supported)
        tamper_iou = 0.0
        if bp.watermarker.supports_localization:
            tamp = apply_local_tamper(wm_img, donor_img=donor_img, seed=seed + bp.uid)
            t_dec = bp.watermarker.decode(tamp.attacked)
            t_mask = t_dec.tamper_mask(0.5)
            if t_mask is not None and tamp.tamper_mask is not None:
                tamper_iou = round(metrics.iou(t_mask, tamp.tamper_mask), 6)

        blue_clean_acc[bp.uid] = float(pair["bit_accuracy"])
        blue_metrics_map[bp.uid] = BlueMetrics(
            psnr=round(float(pair["psnr"]), 4),
            ssim=round(float(pair["ssim"]), 6),
            lpips=round(lpips_val, 6) if lpips_val is not None else None,
            fpr=round(fpr, 6),
            decode_ms=round(float(clean_dec.decode_ms), 3),
            clean_bit_acc=round(float(pair["bit_accuracy"]), 6),
            waves_bit_accs=w_accs,
            adv_bit_accs={},
            tamper_iou=tamper_iou,
            payload_valid=is_valid_payload(payload_bits),
        )

    # ------------------------------------------------------------------
    # Phase 2: Red Team Adversarial Attacks against all Blue Watermarked Images
    # ------------------------------------------------------------------
    red_residuals_concat: List[tuple[int, np.ndarray]] = []
    red_attack_psnrs: Dict[int, List[float]] = {rp.uid: [] for rp in red_participants}
    red_attack_ssims: Dict[int, List[float]] = {rp.uid: [] for rp in red_participants}
    red_attack_lpips: Dict[int, List[float]] = {rp.uid: [] for rp in red_participants}
    red_efficacy: Dict[int, Dict[int, float]] = {rp.uid: {} for rp in red_participants}
    red_params: Dict[int, dict] = {}

    for rp in red_participants:
        res_parts: List[np.ndarray] = []
        for bp in blue_participants:
            wm_img = wm_images[bp.uid]
            atk = rp.attacker.attack(wm_img, seed=seed + rp.uid * 31 + bp.uid)
            red_params[rp.uid] = atk.params
            res_parts.append(residual_vector(wm_img, atk.attacked))

            p_val = metrics.psnr(wm_img, atk.attacked)
            s_val = metrics.ssim(wm_img, atk.attacked)
            red_attack_psnrs[rp.uid].append(p_val)
            red_attack_ssims[rp.uid].append(s_val)
            if compute_lpips:
                lv = metrics.lpips(wm_img, atk.attacked)
                if lv is not None:
                    red_attack_lpips[rp.uid].append(lv)

            # Decode attacked image with Blue's stateless decoder
            after_dec = bp.watermarker.decode(atk.attacked)
            after_acc = metrics.bit_accuracy(payload_bits, after_dec.bits)
            blue_metrics_map[bp.uid].adv_bit_accs[rp.uid] = round(after_acc, 6)

            eff = max(
                0.0,
                normalize_bit_accuracy(blue_clean_acc[bp.uid]) - normalize_bit_accuracy(after_acc),
            )
            red_efficacy[rp.uid][bp.uid] = round(eff, 6)

        concat_vec = np.concatenate(res_parts) if res_parts else np.zeros(1, dtype=np.float32)
        red_residuals_concat.append((rp.uid, concat_vec))

    # ------------------------------------------------------------------
    # Phase 3: Anti-Gaming Sybil & Novelty Penalties + Final Scoring
    # ------------------------------------------------------------------
    blue_breakdowns = {
        bp.uid: score_blue_miner(
            bp.uid,
            blue_metrics_map[bp.uid],
            red_weights=prior_red,
            max_decode_ms=max_decode_ms,
        )
        for bp in blue_participants
    }
    apply_blue_sybil_clustering(blue_breakdowns, blue_residuals)

    novelties = compute_red_novelty(red_residuals_concat)
    red_metrics_map: Dict[int, RedMetrics] = {}
    red_breakdowns = {}
    for rp in red_participants:
        rm = RedMetrics(
            psnr=round(float(np.min(red_attack_psnrs[rp.uid])) if red_attack_psnrs[rp.uid] else 0.0, 4),
            ssim=round(float(np.min(red_attack_ssims[rp.uid])) if red_attack_ssims[rp.uid] else 0.0, 6),
            lpips=round(float(np.max(red_attack_lpips[rp.uid])), 6) if red_attack_lpips[rp.uid] else None,
            efficacy_by_blue=red_efficacy[rp.uid],
            novelty=novelties.get(rp.uid, 1.0),
            commit_valid=True,
        )
        red_metrics_map[rp.uid] = rm
        red_breakdowns[rp.uid] = score_red_miner(rp.uid, rm, blue_scores=prior_blue)

    b_uids, b_floats, b_u16 = normalize_weights({u: bd.final_score for u, bd in blue_breakdowns.items()})
    r_uids, r_floats, r_u16 = normalize_weights({u: bd.final_score for u, bd in red_breakdowns.items()})

    blue_records = [
        {
            "uid": bp.uid,
            "hotkey": bp.hotkey,
            "mechid": 0,
            "model": bp.watermarker.name,
            "decoder_bundle_hash": bp.watermarker.bundle_hash(),
            "supports_localization": bp.watermarker.supports_localization,
            "metrics": blue_metrics_map[bp.uid].to_dict(),
            "breakdown": blue_breakdowns[bp.uid].to_dict(),
        }
        for bp in blue_participants
    ]
    red_records = [
        {
            "uid": rp.uid,
            "hotkey": rp.hotkey,
            "mechid": 1,
            "model": rp.attacker.name,
            "params": red_params.get(rp.uid, {}),
            "metrics": red_metrics_map[rp.uid].to_dict(),
            "breakdown": red_breakdowns[rp.uid].to_dict(),
        }
        for rp in red_participants
    ]

    return EpochReceipt(
        schema_version="1.0",
        epoch=epoch,
        network=network,
        netuid=netuid,
        block=None,
        crv4_enabled=True,
        mechanism_split=[0.5, 0.5],
        drand=beacon.to_dict(),
        payload_hex=payload_hex,
        metrics_backend=metrics.backend(),
        verifier_latency_ms=round(float(np.median(rust_latencies_ms)) if rust_latencies_ms else 0.0, 3),
        blue_max_decode_ms=float(max_decode_ms),
        blue_miners=blue_records,
        red_miners=red_records,
        prior_red_weights={str(k): float(v) for k, v in prior_red.items()},
        prior_blue_scores={str(k): float(v) for k, v in prior_blue.items()},
        weights={
            "blue": {"mechid": 0, "uids": b_uids, "float": b_floats, "u16": b_u16},
            "red": {"mechid": 1, "uids": r_uids, "float": r_floats, "u16": r_u16},
        },
        on_chain={},
    )
