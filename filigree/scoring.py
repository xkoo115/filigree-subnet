"""Deterministic Blue Team (mechid=0) and Red Team (mechid=1) scoring equations.

Implements the exact mathematical scoring specification from Chapter 3.2 of the Filigree design:
  - Hard quality / usability / FPR / latency gates (any violation -> 0.0)
  - Normalized bit accuracy: BitAcc_norm = max(0, (BitAcc - 0.5) / 0.5)
  - Blue score: 0.35 * R_waves + 0.40 * R_adv + 0.15 * L_tamper + 0.10 * Q_bonus
  - Red score:  Novelty * (0.75 * WeightedMean(Efficacy) + 0.25 * Stealth)
  - u16 quantization matching Bittensor Subtensor weight normalization
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional, Sequence

import numpy as np

# ---------------------------------------------------------------------------
# Canonical Protocol Thresholds (single source of truth)
# ---------------------------------------------------------------------------

BLUE_MIN_PSNR = 38.0
BLUE_MIN_SSIM = 0.96
BLUE_MAX_LPIPS = 0.05
BLUE_MAX_FPR = 0.001
BLUE_MAX_DECODE_MS = 15.0  # ONNX/CPU deterministic sandbox budget

RED_MIN_PSNR = 30.0
RED_MIN_SSIM = 0.90
RED_MAX_LPIPS = 0.12

# Blue scoring weights
W_BLUE_WAVES = 0.35
W_BLUE_ADV = 0.40
W_BLUE_TAMPER = 0.15
W_BLUE_QBONUS = 0.10

# Red scoring weights
W_RED_EFFICACY = 0.75
W_RED_STEALTH = 0.25

U16_MAX = 65535


def normalize_bit_accuracy(bit_acc: float) -> float:
    """Map random guessing (0.5) -> 0.0 and perfect extraction (1.0) -> 1.0."""
    return float(max(0.0, (float(bit_acc) - 0.5) / 0.5))


@dataclass
class BlueMetrics:
    psnr: float
    ssim: float
    lpips: Optional[float]
    fpr: float
    decode_ms: float
    clean_bit_acc: float
    waves_bit_accs: Dict[str, float]
    adv_bit_accs: Dict[int, float] = field(default_factory=dict)  # red_uid -> bit_acc
    tamper_iou: float = 0.0
    payload_valid: bool = True

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class BlueScoreBreakdown:
    uid: int
    gate_quality: bool
    gate_fpr: bool
    gate_latency: bool
    gate_payload: bool
    passed_all_gates: bool
    r_waves: float
    r_adv: float
    l_tamper: float
    q_bonus: float
    raw_score: float
    sybil_factor: float = 1.0
    final_score: float = 0.0

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class RedMetrics:
    psnr: float
    ssim: float
    lpips: Optional[float]
    efficacy_by_blue: Dict[int, float]  # blue_uid -> BitAcc_norm_clean - BitAcc_norm_after_atk
    novelty: float = 1.0
    commit_valid: bool = True

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class RedScoreBreakdown:
    uid: int
    gate_usable: bool
    gate_commit: bool
    passed_all_gates: bool
    weighted_efficacy: float
    stealth: float
    novelty: float
    final_score: float

    def to_dict(self) -> dict:
        return asdict(self)


def score_blue_miner(
    uid: int,
    m: BlueMetrics,
    red_weights: Optional[Dict[int, float]] = None,
    *,
    max_decode_ms: float = BLUE_MAX_DECODE_MS,
) -> BlueScoreBreakdown:
    """Evaluate a single Blue Team miner according to the exact protocol equation."""
    lpips_ok = True if m.lpips is None else (m.lpips <= BLUE_MAX_LPIPS)
    gate_quality = bool(m.psnr >= BLUE_MIN_PSNR and m.ssim >= BLUE_MIN_SSIM and lpips_ok)
    gate_fpr = bool(m.fpr <= BLUE_MAX_FPR)
    gate_latency = bool(m.decode_ms <= max_decode_ms)
    gate_payload = bool(m.payload_valid)
    passed = gate_quality and gate_fpr and gate_latency and gate_payload

    waves_norm = [normalize_bit_accuracy(v) for v in m.waves_bit_accs.values()]
    r_waves = float(np.mean(waves_norm)) if waves_norm else 0.0

    if m.adv_bit_accs:
        num = 0.0
        den = 0.0
        for red_uid, acc in m.adv_bit_accs.items():
            w = float(red_weights.get(red_uid, 1.0)) if red_weights else 1.0
            w = max(w, 1e-6)
            num += w * normalize_bit_accuracy(acc)
            den += w
        r_adv = num / den if den > 0 else r_waves
    else:
        r_adv = r_waves

    l_tamper = float(np.clip(m.tamper_iou, 0.0, 1.0))
    q_bonus = float(np.clip((m.psnr - BLUE_MIN_PSNR) / 10.0, 0.0, 1.0))

    raw = (
        W_BLUE_WAVES * r_waves
        + W_BLUE_ADV * r_adv
        + W_BLUE_TAMPER * l_tamper
        + W_BLUE_QBONUS * q_bonus
    ) if passed else 0.0

    return BlueScoreBreakdown(
        uid=uid,
        gate_quality=gate_quality,
        gate_fpr=gate_fpr,
        gate_latency=gate_latency,
        gate_payload=gate_payload,
        passed_all_gates=passed,
        r_waves=round(r_waves, 6),
        r_adv=round(r_adv, 6),
        l_tamper=round(l_tamper, 6),
        q_bonus=round(q_bonus, 6),
        raw_score=round(raw, 6),
        sybil_factor=1.0,
        final_score=round(raw, 6),
    )


def score_red_miner(
    uid: int,
    m: RedMetrics,
    blue_scores: Optional[Dict[int, float]] = None,
) -> RedScoreBreakdown:
    """Evaluate a single Red Team miner under usability and novelty constraints."""
    lpips_ok = True if m.lpips is None else (m.lpips <= RED_MAX_LPIPS)
    gate_usable = bool(m.psnr >= RED_MIN_PSNR and m.ssim >= RED_MIN_SSIM and lpips_ok)
    gate_commit = bool(m.commit_valid)
    passed = gate_usable and gate_commit

    if m.efficacy_by_blue:
        num = 0.0
        den = 0.0
        for b_uid, eff in m.efficacy_by_blue.items():
            # w_blue(i) ∝ Score_blue(i)^2 (uniform fallback if prior blue scores are 0/absent)
            bs = float(blue_scores.get(b_uid, 1.0)) if blue_scores else 1.0
            w = max(bs * bs, 1e-4)
            num += w * max(0.0, float(eff))
            den += w
        w_eff = num / den if den > 0 else 0.0
    else:
        w_eff = 0.0

    stealth = float(np.clip((m.ssim - RED_MIN_SSIM) / 0.10, 0.0, 1.0))
    novelty = float(np.clip(m.novelty, 0.0, 1.0))
    final = novelty * (W_RED_EFFICACY * w_eff + W_RED_STEALTH * stealth) if passed else 0.0

    return RedScoreBreakdown(
        uid=uid,
        gate_usable=gate_usable,
        gate_commit=gate_commit,
        passed_all_gates=passed,
        weighted_efficacy=round(w_eff, 6),
        stealth=round(stealth, 6),
        novelty=round(novelty, 6),
        final_score=round(final, 6),
    )


def normalize_weights(scores: Dict[int, float]) -> tuple[List[int], List[float], List[int]]:
    """Normalize UID -> score map into (uids, float_weights, u16_weights) for Bittensor SetWeights."""
    uids = sorted(scores.keys())
    vals = np.array([max(0.0, float(scores[u])) for u in uids], dtype=np.float64)
    total = float(np.sum(vals))
    if total <= 0.0 or len(uids) == 0:
        return uids, [0.0 for _ in uids], [0 for _ in uids]
    probs = vals / total
    u16 = [int(round(p * U16_MAX)) for p in probs]
    return uids, [round(float(p), 8) for p in probs], u16
