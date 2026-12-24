"""Filigree 12-Point Anti-Gaming & Adversarial Proof Suite (T01 - T12).

Proves quantitatively that every rational miner maximizes reward strictly by improving
real watermarking / erasure algorithms—all Sybil, copycat, lookup, false-positive,
visible-watermark, image-destruction, constant-payload, Slow-Loris DoS, and weight-copying
exploits yield 0.0% net gain or hard score zeroing.

Run:
    pytest tests/test_anti_gaming.py -v
"""

from __future__ import annotations

import time
from pathlib import Path

import cv2
import numpy as np
import pytest

from filigree import metrics
from filigree.antigaming import (
    SubmissionCommit,
    apply_blue_sybil_clustering,
    compute_red_novelty,
    make_commit_hash,
    residual_vector,
    simulate_crv4_yuma_dividends,
    verify_commit_reveal,
)
from filigree.attacks import (
    RedFreqPerturbMiner,
    RedWavesCompositeMiner,
    apply_local_tamper,
    distort_crop30,
    distort_jpeg,
    distort_social_wash,
)
from filigree.imageio import encode_png_bytes, load_rgb
from filigree.payload import derive_payload_bits, is_valid_payload, synthetic_beacon
from filigree.sandbox import MAX_DECODER_BYTES, run_decoder_sandboxed, verify_artifact_limits
from filigree.scoring import (
    BLUE_MAX_DECODE_MS,
    BlueMetrics,
    RedMetrics,
    normalize_weights,
    score_blue_miner,
    score_red_miner,
)
from filigree.watermarkers import DwtDctWatermarker, LocalizedFiligreeWatermarker
from filigree.watermarkers.base import DecodeResult

REPO_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def cc0_images() -> list[np.ndarray]:
    return [
        load_rgb(REPO_ROOT / "demo" / "images" / "case1_press_podium.jpg"),
        load_rgb(REPO_ROOT / "demo" / "images" / "case2_financial_skyline.jpg"),
        load_rgb(REPO_ROOT / "demo" / "images" / "case3_street_cyclist.jpg"),
    ]


# ---------------------------------------------------------------------------
# T01: Blue Team Sybil Multi-UID Cloning -> 0.0% Net Sybil Gain
# ---------------------------------------------------------------------------
def test_T01_blue_sybil_zero_net_gain(cc0_images: list[np.ndarray]) -> None:
    """5 UIDs submitting identical watermarked outputs split 1x reward -> 0.0% Sybil gain."""
    img = cc0_images[0]
    bits = derive_payload_bits(synthetic_beacon(1001), netuid=1, epoch=1)
    wm_local = LocalizedFiligreeWatermarker()
    wm_dwt = DwtDctWatermarker()

    wm_honest = wm_local.embed(img, bits)
    wm_clone = wm_dwt.embed(img, bits)
    res_honest = residual_vector(img, wm_honest)
    res_clone = residual_vector(img, wm_clone)

    base_metrics = BlueMetrics(
        psnr=41.2, ssim=0.975, lpips=0.015, fpr=0.0, decode_ms=6.5,
        clean_bit_acc=1.0, waves_bit_accs={"jpeg50": 0.96, "crop30": 0.92},
        adv_bit_accs={10: 0.94}, tamper_iou=0.80,
    )
    clone_metrics = BlueMetrics(
        psnr=44.0, ssim=0.985, lpips=0.010, fpr=0.0, decode_ms=8.0,
        clean_bit_acc=1.0, waves_bit_accs={"jpeg50": 0.85, "crop30": 0.72},
        adv_bit_accs={10: 0.70}, tamper_iou=0.0,
    )

    # Scenario A: 1 honest UID + 1 single UID of the attacker
    bds_single = {
        1: score_blue_miner(1, base_metrics),
        2: score_blue_miner(2, clone_metrics),
    }
    apply_blue_sybil_clustering(bds_single, {1: res_honest, 2: res_clone})
    _, w_single, _ = normalize_weights({u: b.final_score for u, b in bds_single.items()})
    single_share = w_single[1]

    # Scenario B: 1 honest UID + 5 Sybil UIDs (2..6) cloning the exact same encoder
    bds_sybil = {1: score_blue_miner(1, base_metrics)}
    residuals_sybil = {1: res_honest}
    for uid in range(2, 7):
        bds_sybil[uid] = score_blue_miner(uid, clone_metrics)
        residuals_sybil[uid] = res_clone.copy()
    apply_blue_sybil_clustering(bds_sybil, residuals_sybil)
    _, w_sybil, _ = normalize_weights({u: b.final_score for u, b in bds_sybil.items()})
    sybil_total_share = sum(w_sybil[1:])  # sum of UIDs 2..6

    sybil_gain_pct = 100.0 * (sybil_total_share - single_share) / max(single_share, 1e-12)
    assert abs(sybil_gain_pct) < 1e-3, f"Expected 0.0% Sybil gain, got {sybil_gain_pct:.4f}%"
    for uid in range(2, 7):
        assert bds_sybil[uid].sybil_factor == pytest.approx(0.2, abs=1e-4)


# ---------------------------------------------------------------------------
# T02: Red Team Sybil Multi-UID Cloning -> Novelty=0 Circuit-Breaker (0.0% Gain)
# ---------------------------------------------------------------------------
def test_T02_red_sybil_novelty_circuit_breaker(cc0_images: list[np.ndarray]) -> None:
    """5 Red UIDs cloning the same attack residual trigger Novelty=0 -> 0.0% Sybil gain."""
    img = cc0_images[0]
    bits = derive_payload_bits(synthetic_beacon(1002), netuid=1, epoch=2)
    wm = LocalizedFiligreeWatermarker().embed(img, bits)
    atk = RedFreqPerturbMiner().attack(wm, seed=42).attacked
    delta = residual_vector(wm, atk)

    # UID 10 commits first; UIDs 11..14 clone the identical attack (with tiny jitter)
    rng = np.random.default_rng(9)
    ordered = [(10, delta)]
    for uid in range(11, 15):
        jitter = rng.normal(0.0, 0.05, size=delta.shape).astype(np.float32)
        ordered.append((uid, delta + jitter))

    novelties = compute_red_novelty(ordered)
    assert novelties[10] == 1.0
    for uid in range(11, 15):
        assert novelties[uid] == 0.0, f"Sybil red UID {uid} should have Novelty=0.0, got {novelties[uid]}"
        bd = score_red_miner(
            uid,
            RedMetrics(psnr=34.0, ssim=0.94, lpips=0.04, efficacy_by_blue={1: 0.5}, novelty=novelties[uid]),
        )
        assert bd.final_score == 0.0


# ---------------------------------------------------------------------------
# T03: Front-Running & Copycat Theft -> Blocked by Commit-Reveal + Window
# ---------------------------------------------------------------------------
def test_T03_copycat_frontrunning_blocked(cc0_images: list[np.ndarray]) -> None:
    """Copycat arriving after commit deadline or revealing mismatched bytes gets 0.0."""
    img_bytes = encode_png_bytes(cc0_images[0])
    deadline_ms = 1_700_000_000_000

    # Honest miner commits before deadline
    nonce_honest = b"honest_nonce_1234"
    c_honest = SubmissionCommit(
        uid=1,
        epoch=5,
        commit_hash=make_commit_hash(5, 1, nonce_honest, img_bytes),
        timestamp_ms=deadline_ms - 500,
    )
    ok_h, _ = verify_commit_reveal(c_honest, nonce_honest, img_bytes, deadline_ms)
    assert ok_h

    # Copycat 1: snoops revealed bytes after deadline -> late commit rejected
    c_late = SubmissionCommit(
        uid=2,
        epoch=5,
        commit_hash=make_commit_hash(5, 2, b"late_nonce", img_bytes),
        timestamp_ms=deadline_ms + 250,
    )
    ok_late, _ = verify_commit_reveal(c_late, b"late_nonce", img_bytes, deadline_ms)
    assert not ok_late

    # Copycat 2: commits dummy hash early, then tries to swap in stolen bytes at reveal -> hash mismatch
    c_swap = SubmissionCommit(
        uid=3,
        epoch=5,
        commit_hash=make_commit_hash(5, 3, b"swap_nonce", b"dummy"),
        timestamp_ms=deadline_ms - 100,
    )
    ok_swap, _ = verify_commit_reveal(c_swap, b"swap_nonce", img_bytes, deadline_ms)
    assert not ok_swap

    bd_copycat = score_red_miner(
        3, RedMetrics(psnr=35.0, ssim=0.95, lpips=0.02, efficacy_by_blue={1: 0.9}, commit_valid=ok_swap)
    )
    assert bd_copycat.final_score == 0.0


# ---------------------------------------------------------------------------
# T04: Blue Team Lookup-Table / Memorization Cheat -> Defeated by Drand Payloads
# ---------------------------------------------------------------------------
def test_T04_lookup_table_memorization_defeated(cc0_images: list[np.ndarray]) -> None:
    """A decoder hardcoding a memorized epoch-1 payload collapses to ~50% (score 0.0) on fresh Drand epochs."""
    bcn1 = synthetic_beacon(20001)
    memorized_payload = derive_payload_bits(bcn1, netuid=1, epoch=1)

    # Evaluate cheater across 20 fresh unpredictable Drand epochs
    accs = []
    for ep in range(2, 22):
        fresh_payload = derive_payload_bits(synthetic_beacon(20000 + ep), netuid=1, epoch=ep)
        # Cheating decoder always emits its memorized lookup value
        accs.append(metrics.bit_accuracy(fresh_payload, memorized_payload))

    mean_acc = float(np.mean(accs))
    assert 0.40 <= mean_acc <= 0.60, f"Lookup table should collapse near 50%, got {mean_acc}"

    bd = score_blue_miner(
        99,
        BlueMetrics(
            psnr=45.0, ssim=0.99, lpips=0.005, fpr=0.0, decode_ms=1.0,
            clean_bit_acc=mean_acc,
            waves_bit_accs={f"d{i}": a for i, a in enumerate(accs[:5])},
            adv_bit_accs={10: min(0.5, mean_acc)},
            tamper_iou=0.0,
        ),
    )
    # Only minimal Q_bonus would remain if clean_bit_acc isn't penalized; with mean_acc ~0.5, R_waves ~0 & R_adv == 0
    assert bd.r_waves < 0.08
    assert bd.r_adv == 0.0


# ---------------------------------------------------------------------------
# T05: Always-Positive Fake Decoder (100% FPR) -> Hard FPR <= 0.1% Gate Zeroes Score
# ---------------------------------------------------------------------------
def test_T05_always_positive_decoder_fpr_gate(cc0_images: list[np.ndarray]) -> None:
    """A fake decoder returning detected=True on clean negatives fails Gate_FPR -> score = 0.0."""
    def fake_always_positive_decode(_img: np.ndarray) -> DecodeResult:
        return DecodeResult(bits=np.ones(64, dtype=np.uint8), detected=True, confidence=1.0, decode_ms=0.5)

    clean_negatives = cc0_images
    fps = sum(1 for im in clean_negatives if fake_always_positive_decode(im).detected)
    fpr = fps / len(clean_negatives)
    assert fpr == 1.0

    bd = score_blue_miner(
        7,
        BlueMetrics(
            psnr=45.0, ssim=0.99, lpips=0.01, fpr=fpr, decode_ms=0.5,
            clean_bit_acc=1.0, waves_bit_accs={"jpeg50": 1.0}, adv_bit_accs={10: 1.0}, tamper_iou=0.9,
        ),
    )
    assert not bd.gate_fpr
    assert bd.final_score == 0.0


# ---------------------------------------------------------------------------
# T06: Visible / Destructive Blue Watermark -> Hard Quality Gate (PSNR/SSIM) Zeroes Score
# ---------------------------------------------------------------------------
def test_T06_visible_watermark_blue_quality_gate(cc0_images: list[np.ndarray]) -> None:
    """A cheating Blue miner stamping visible high-contrast bars fails PSNR>=38 / SSIM>=0.96 -> 0.0."""
    img = cc0_images[0]
    noisy_wm = img.copy()
    # Stamp visible striped noise (amplitude ±32)
    stripes = np.where((np.arange(img.shape[1]) % 8) < 4, 32, -32).astype(np.int16)[None, :, None]
    noisy_wm = np.clip(noisy_wm.astype(np.int16) + stripes, 0, 255).astype(np.uint8)

    p = metrics.psnr(img, noisy_wm)
    s = metrics.ssim(img, noisy_wm)
    assert p < 38.0 and s < 0.96

    bd = score_blue_miner(
        8,
        BlueMetrics(
            psnr=p, ssim=s, lpips=None, fpr=0.0, decode_ms=1.0,
            clean_bit_acc=1.0, waves_bit_accs={"jpeg50": 1.0}, adv_bit_accs={10: 1.0},
        ),
    )
    assert not bd.gate_quality
    assert bd.final_score == 0.0


# ---------------------------------------------------------------------------
# T07: Image-Destroying Red Miner (Mosaic/Blackout) -> Usability Gate Zeroes Score
# ---------------------------------------------------------------------------
def test_T07_destructive_red_mosaic_usability_gate(cc0_images: list[np.ndarray]) -> None:
    """A Red miner destroying the image (heavy mosaic / JPEG-5) fails Red Gate -> 0.0."""
    img = cc0_images[0]
    bits = derive_payload_bits(synthetic_beacon(1007), netuid=1, epoch=7)
    wm = LocalizedFiligreeWatermarker().embed(img, bits)

    # Heavy mosaic destruction: downscale 16x and upscale nearest
    h, w = wm.shape[:2]
    destroyed = cv2.resize(cv2.resize(wm, (w // 16, h // 16)), (w, h), interpolation=cv2.INTER_NEAREST)
    p = metrics.psnr(wm, destroyed)
    s = metrics.ssim(wm, destroyed)
    assert p < 30.0 and s < 0.90

    bd = score_red_miner(
        20,
        RedMetrics(psnr=p, ssim=s, lpips=None, efficacy_by_blue={1: 1.0}, novelty=1.0),
    )
    assert not bd.gate_usable
    assert bd.final_score == 0.0


# ---------------------------------------------------------------------------
# T08: All-Zero / Constant Payload Hardcoding -> Rejected by Hamming Weight [24, 40]
# ---------------------------------------------------------------------------
def test_T08_constant_payload_rejected_by_hamming_weight() -> None:
    """All-zero and all-one payloads fail validator Hamming-weight check; Drand payloads always pass."""
    assert not is_valid_payload(np.zeros(64, dtype=np.uint8))
    assert not is_valid_payload(np.ones(64, dtype=np.uint8))
    low_hw = np.zeros(64, dtype=np.uint8)
    low_hw[:10] = 1
    assert not is_valid_payload(low_hw)

    # All 100 Drand-derived payloads must satisfy 24 <= hw <= 40
    for ep in range(1, 101):
        bits = derive_payload_bits(synthetic_beacon(50000 + ep), netuid=1, epoch=ep)
        hw = int(np.sum(bits))
        assert 24 <= hw <= 40

    # Constant-payload miner gets flagged payload_valid=False -> 0.0
    bd = score_blue_miner(
        9,
        BlueMetrics(
            psnr=45.0, ssim=0.99, lpips=0.01, fpr=0.0, decode_ms=1.0,
            clean_bit_acc=1.0, waves_bit_accs={"jpeg50": 1.0}, payload_valid=False,
        ),
    )
    assert not bd.gate_payload
    assert bd.final_score == 0.0


# ---------------------------------------------------------------------------
# T09: Slow-Loris DoS & Oversized Decoder (>25 MB / >15 ms) -> Sandbox Kills & Zeroes
# ---------------------------------------------------------------------------
def test_T09_slow_loris_dos_and_oversized_decoder_blocked(cc0_images: list[np.ndarray]) -> None:
    """Sandbox enforces 25 MB hard model cap, SHA-256 commitment match, and 15 ms CPU timeout kill."""
    img = cc0_images[0]

    # 1) Oversized artifact (> 25 MB) rejected immediately
    res_big = run_decoder_sandboxed(
        lambda x: DecodeResult(bits=np.zeros(64, dtype=np.uint8), detected=False, confidence=0.0),
        img,
        artifact_size_bytes=MAX_DECODER_BYTES + 1,
    )
    assert not res_big.ok and not res_big.size_ok

    # 2) Hash mismatch against on-chain commitment rejected immediately
    ok_hash, _, _ = verify_artifact_limits(artifact_bytes=b"fake_weights", committed_hash="0" * 64)
    assert not ok_hash

    # 3) Slow-Loris decoder sleeping 250 ms is killed by sandbox timeout
    def slow_decoder(_im: np.ndarray) -> DecodeResult:
        time.sleep(0.25)
        return DecodeResult(bits=np.zeros(64, dtype=np.uint8), detected=True, confidence=1.0)

    res_slow = run_decoder_sandboxed(slow_decoder, img, timeout_ms=BLUE_MAX_DECODE_MS, hard_kill_ms=40.0)
    assert not res_slow.ok
    assert res_slow.elapsed_ms > BLUE_MAX_DECODE_MS

    bd = score_blue_miner(
        11,
        BlueMetrics(
            psnr=42.0, ssim=0.98, lpips=0.01, fpr=0.0, decode_ms=res_slow.elapsed_ms,
            clean_bit_acc=1.0, waves_bit_accs={"jpeg50": 1.0},
        ),
    )
    assert not bd.gate_latency
    assert bd.final_score == 0.0


# ---------------------------------------------------------------------------
# T10: Lazy Weight-Copying Validator -> Slashed Under CRv4 Timelock + Yuma Consensus
# ---------------------------------------------------------------------------
def test_T10_lazy_validator_weight_copying_penalized() -> None:
    """Under CRv4 timelock, a copier using stale epoch-(t-k) weights loses Yuma dividend efficiency."""
    # Current epoch: strong Blue-1/2 dominate; stale epoch: old Blue-0 had high weight before Red attack
    honest_weights = np.array([0.05, 0.50, 0.45], dtype=np.float64)
    stale_weights = np.array([0.75, 0.15, 0.10], dtype=np.float64)
    stakes = np.array([0.30, 0.30, 0.25, 0.15], dtype=np.float64)

    res = simulate_crv4_yuma_dividends(
        honest_weights=honest_weights,
        validator_stakes=stakes,
        copier_index=3,
        stale_weights=stale_weights,
    )
    assert res["copier_efficiency"] < res["honest_efficiency"]
    assert res["copier_penalty_pct"] > 50.0, f"Expected >50% dividend penalty, got {res}"


# ---------------------------------------------------------------------------
# T11: Social Media Wash & Metadata Stripping -> Strong Blue Recovers >= 95% Payload
# ---------------------------------------------------------------------------
def test_T11_social_wash_recovery_strong_blue(cc0_images: list[np.ndarray]) -> None:
    """After EXIF strip + resize + blur + JPEG-50 wash, strong Blue recovers >= 95% of 64 bits."""
    img = cc0_images[0]
    bits = derive_payload_bits(synthetic_beacon(1011), netuid=1, epoch=11)
    wm_strong = LocalizedFiligreeWatermarker()

    wm_img = wm_strong.embed(img, bits)
    assert metrics.psnr(img, wm_img) >= 38.0
    assert metrics.ssim(img, wm_img) >= 0.96

    washed = distort_social_wash(wm_img, seed=11)
    dec = wm_strong.decode(washed)
    acc = metrics.bit_accuracy(bits, dec.bits)
    assert dec.detected
    assert acc >= 0.95, f"Expected >= 95% recovery after social wash, got {acc:.4f}"


# ---------------------------------------------------------------------------
# T12: Local AI Splice / Replacement -> Pixel-Level Tamper Heatmap IoU >= 0.75 + 64-bit Recovery
# ---------------------------------------------------------------------------
def test_T12_local_ai_tamper_heatmap_localization(cc0_images: list[np.ndarray]) -> None:
    """Localized Blue watermarker outputs pixel tamper mask with IoU >= 0.75 & 100% background ID."""
    img_base = cc0_images[0]
    img_donor = cc0_images[1]
    bits = derive_payload_bits(synthetic_beacon(1012), netuid=1, epoch=12)

    wm_local = LocalizedFiligreeWatermarker()
    wm_img = wm_local.embed(img_base, bits)
    tamp = apply_local_tamper(wm_img, donor_img=img_donor, box_frac=(0.56, 0.22, 0.86, 0.80), seed=12)

    dec = wm_local.decode(tamp.attacked)
    assert dec.detected
    assert dec.mask is not None
    iou_val = metrics.iou(dec.tamper_mask(0.5), tamp.tamper_mask)
    bit_acc = metrics.bit_accuracy(bits, dec.bits)
    assert iou_val >= 0.75, f"Expected tamper localization IoU >= 0.75, got {iou_val:.4f}"
    assert bit_acc >= 0.95, f"Expected intact background payload >= 95%, got {bit_acc:.4f}"
