"""Unit tests for the Rust deterministic core (filigree_core), NumPy parity, and receipt replay."""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pytest
from skimage.metrics import structural_similarity as sk_ssim

from filigree import metrics
from filigree.attacks import RedFreqPerturbMiner
from filigree.epoch import BlueParticipant, RedParticipant, run_local_epoch
from filigree.imageio import load_rgb
from filigree.payload import synthetic_beacon
from filigree.receipts import verify_receipt
from filigree.watermarkers import DwtDctWatermarker, LocalizedFiligreeWatermarker

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_rust_backend_active_and_fast() -> None:
    assert metrics.backend() == "rust"
    rng = np.random.default_rng(7)
    a = rng.integers(0, 256, size=(256, 256, 3), dtype=np.uint8)
    b = np.clip(a.astype(np.int16) + rng.integers(-4, 5, size=a.shape), 0, 255).astype(np.uint8)
    bt = rng.integers(0, 2, size=64, dtype=np.uint8)
    bp = bt.copy()
    bp[:4] ^= 1
    m1 = rng.integers(0, 2, size=(256, 256), dtype=np.uint8)
    m2 = m1.copy()
    m2[:10, :10] ^= 1

    # Warmup
    for _ in range(5):
        metrics.eval_pair(a, b, bt, bp, m1, m2)

    n = 100
    t0 = time.perf_counter()
    for _ in range(n):
        metrics.eval_pair(a, b, bt, bp, m1, m2)
    avg_ms = (time.perf_counter() - t0) * 1000.0 / n
    assert avg_ms < 2.0, f"Expected < 2.0 ms per 256x256 tile in Rust, got {avg_ms:.3f} ms"


def test_rust_numpy_skimage_exact_parity() -> None:
    rng = np.random.default_rng(42)
    a = rng.integers(0, 256, size=(128, 128, 3), dtype=np.uint8)
    b = np.clip(a.astype(np.int16) + rng.integers(-6, 7, size=a.shape), 0, 255).astype(np.uint8)

    assert abs(metrics.psnr(a, b) - metrics.psnr(a, b, force_numpy=True)) < 1e-9
    s_rust = metrics.ssim(a, b)
    s_np = metrics.ssim(a, b, force_numpy=True)
    la = 0.299 * a[:, :, 0] + 0.587 * a[:, :, 1] + 0.114 * a[:, :, 2]
    lb = 0.299 * b[:, :, 0] + 0.587 * b[:, :, 1] + 0.114 * b[:, :, 2]
    s_sk = sk_ssim(la, lb, gaussian_weights=True, sigma=1.5, use_sample_covariance=False, data_range=255.0)

    assert abs(s_rust - s_np) < 1e-9
    assert abs(s_rust - s_sk) < 1e-6

    bt = rng.integers(0, 2, size=64, dtype=np.uint8)
    bp = rng.integers(0, 2, size=64, dtype=np.uint8)
    assert metrics.hamming(bt, bp) == metrics.hamming(bt, bp, force_numpy=True)
    assert abs(metrics.bit_accuracy(bt, bp) - metrics.bit_accuracy(bt, bp, force_numpy=True)) < 1e-12

    v1 = rng.normal(size=1024).astype(np.float32)
    v2 = rng.normal(size=1024).astype(np.float32)
    assert abs(metrics.cosine_similarity(v1, v2) - metrics.cosine_similarity(v1, v2, force_numpy=True)) < 1e-6

    assert metrics.sha256_hex(b"filigree") == metrics.sha256_hex(b"filigree", force_numpy=True)


def test_epoch_receipt_deterministic_replay(tmp_path: Path) -> None:
    imgs = [
        load_rgb(REPO_ROOT / "demo" / "images" / "case1_press_podium.jpg", size=(256, 256)),
        load_rgb(REPO_ROOT / "demo" / "images" / "case2_financial_skyline.jpg", size=(256, 256)),
    ]
    rec = run_local_epoch(
        epoch=1,
        beacon=synthetic_beacon(9999),
        images=imgs,
        blue_participants=[
            BlueParticipant(uid=1, hotkey="hk_blue_0", watermarker=DwtDctWatermarker()),
            BlueParticipant(uid=2, hotkey="hk_blue_1", watermarker=LocalizedFiligreeWatermarker()),
        ],
        red_participants=[
            RedParticipant(uid=3, hotkey="hk_red_0", attacker=RedFreqPerturbMiner()),
        ],
    )
    out = rec.save(tmp_path / "epoch_001.json")
    rep = verify_receipt(out, check_chain=False)
    assert rep.ok
    assert rep.payload_match
    assert rep.blue_l1_diff == 0.0
    assert rep.red_l1_diff == 0.0
