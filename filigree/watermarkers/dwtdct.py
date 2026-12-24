"""Weak Blue Team baseline (Miner-Blue-0): Classic frequency-domain DWT-DCT watermarking.

Uses a 1-level Haar 2D DWT on the BT.601 Y channel followed by 8x8 block DCT coefficient
pair modulation on the LL subband. Carries a 64-bit payload plus a 16-bit sync preamble
(80 bits total) for clean negative rejection (FPR ~ 0).

By design, this classical scheme achieves high clean PSNR/SSIM (~41 dB / 0.985) and fast
CPU decode (< 10 ms), while remaining genuinely vulnerable to usability-preserving red-team
frequency perturbations and aggressive cropping—providing realistic contrast against
neural/tiled strong Blue Team miners.
"""

from __future__ import annotations

import inspect
import time
from typing import Tuple

import cv2
import numpy as np
import pywt

from filigree import metrics
from filigree.watermarkers.base import DecodeResult, Watermarker

# 16-bit Barker-like sync header used to reject unwatermarked clean negatives
_SYNC_BITS = np.array([1, 0, 1, 1, 0, 1, 0, 0, 1, 1, 0, 1, 1, 0, 0, 1], dtype=np.uint8)
_TOTAL_BITS = 64 + len(_SYNC_BITS)  # 80 bits


def _rgb_to_ycrcb(img: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(np.ascontiguousarray(img, dtype=np.uint8), cv2.COLOR_RGB2YCrCb).astype(np.float32)


def _ycrcb_to_rgb(ycrcb: np.ndarray) -> np.ndarray:
    clipped = np.clip(np.round(ycrcb), 0, 255).astype(np.uint8)
    return cv2.cvtColor(clipped, cv2.COLOR_YCrCb2RGB)


class DwtDctWatermarker(Watermarker):
    """Classical DWT-DCT mid-frequency pair-comparison watermarker (Weak Blue Baseline)."""

    name = "dwtdct"
    payload_bits = 64
    supports_localization = False

    def __init__(self, strength: float = 11.5, detect_sync_threshold: float = 0.875) -> None:
        self.strength = float(strength)
        self.detect_sync_threshold = float(detect_sync_threshold)
        # Fixed pair of mid-frequency DCT indices inside each 8x8 block
        self._p1: Tuple[int, int] = (3, 4)
        self._p2: Tuple[int, int] = (4, 3)

    def bundle_hash(self) -> str:
        src = inspect.getsource(DwtDctWatermarker).encode("utf-8")
        cfg = f"{self.name}:{self.strength:.4f}:{self.detect_sync_threshold:.4f}".encode("utf-8")
        return metrics.sha256_hex(src + cfg)

    def embed(self, img: np.ndarray, bits: np.ndarray) -> np.ndarray:
        bits_u8 = (np.asarray(bits, dtype=np.uint8).reshape(-1) != 0).astype(np.uint8)
        if bits_u8.size != 64:
            raise ValueError(f"Expected 64 bits, got {bits_u8.size}")
        full_bits = np.concatenate([_SYNC_BITS, bits_u8])

        ycrcb = _rgb_to_ycrcb(img)
        y_chan = ycrcb[:, :, 0]
        h, w = y_chan.shape
        # Pad to even dims if needed
        pad_h = h % 2
        pad_w = w % 2
        y_pad = np.pad(y_chan, ((0, pad_h), (0, pad_w)), mode="edge")

        ll, (lh, hl, hh) = pywt.dwt2(y_pad, "haar")
        lh_h, lh_w = ll.shape
        bh = lh_h // 8
        bw = lh_w // 8
        total_blocks = bh * bw
        if total_blocks < _TOTAL_BITS:
            raise ValueError(f"Image too small for 80-bit DWT-DCT embedding ({total_blocks} blocks)")

        ll_mod = ll.copy()
        r1, c1 = self._p1
        r2, c2 = self._p2
        alpha = self.strength

        for idx in range(total_blocks):
            bit = int(full_bits[idx % _TOTAL_BITS])
            by = (idx // bw) * 8
            bx = (idx % bw) * 8
            block = ll_mod[by : by + 8, bx : bx + 8]
            dct_b = cv2.dct(block)
            v1, v2 = dct_b[r1, c1], dct_b[r2, c2]
            avg = 0.5 * (v1 + v2)
            # Enforce sign of (v1 - v2) with margin alpha
            if bit == 1:
                if v1 - v2 < alpha:
                    dct_b[r1, c1] = avg + 0.5 * alpha
                    dct_b[r2, c2] = avg - 0.5 * alpha
            else:
                if v2 - v1 < alpha:
                    dct_b[r1, c1] = avg - 0.5 * alpha
                    dct_b[r2, c2] = avg + 0.5 * alpha
            ll_mod[by : by + 8, bx : bx + 8] = cv2.idct(dct_b)

        y_rec = pywt.idwt2((ll_mod, (lh, hl, hh)), "haar")[:h, :w]
        out = ycrcb.copy()
        out[:, :, 0] = np.clip(y_rec, 0.0, 255.0)
        return _ycrcb_to_rgb(out)

    def decode(self, img: np.ndarray) -> DecodeResult:
        t0 = time.perf_counter()
        ycrcb = _rgb_to_ycrcb(img)
        y_chan = ycrcb[:, :, 0]
        h, w = y_chan.shape
        pad_h = h % 2
        pad_w = w % 2
        y_pad = np.pad(y_chan, ((0, pad_h), (0, pad_w)), mode="edge")

        ll, _ = pywt.dwt2(y_pad, "haar")
        bh = ll.shape[0] // 8
        bw = ll.shape[1] // 8
        total_blocks = bh * bw

        votes = np.zeros(_TOTAL_BITS, dtype=np.float64)
        counts = np.zeros(_TOTAL_BITS, dtype=np.float64)
        r1, c1 = self._p1
        r2, c2 = self._p2

        for idx in range(total_blocks):
            by = (idx // bw) * 8
            bx = (idx % bw) * 8
            dct_b = cv2.dct(ll[by : by + 8, bx : bx + 8])
            diff = float(dct_b[r1, c1] - dct_b[r2, c2])
            slot = idx % _TOTAL_BITS
            votes[slot] += 1.0 if diff > 0 else -1.0
            counts[slot] += 1.0

        decoded_full = (votes > 0).astype(np.uint8)
        sync_pred = decoded_full[: len(_SYNC_BITS)]
        sync_acc = float(np.mean(sync_pred == _SYNC_BITS))
        # Normalized mean vote magnitude adds statistical guard against clean natural images
        norm_votes = np.abs(votes) / np.maximum(counts, 1.0)
        sync_strength = float(np.mean(norm_votes[: len(_SYNC_BITS)]))
        detected = bool(sync_acc >= self.detect_sync_threshold and sync_strength >= 0.45)
        confidence = float(np.clip(0.5 * sync_acc + 0.5 * sync_strength, 0.0, 1.0))

        payload = decoded_full[len(_SYNC_BITS) :]
        dt_ms = (time.perf_counter() - t0) * 1000.0
        return DecodeResult(
            bits=payload,
            detected=detected,
            confidence=confidence,
            mask=None,
            decode_ms=dt_ms,
        )
