"""Deterministic verification metrics backed by the Rust `filigree_core` extension.

Falls back to an identical pure-NumPy implementation if the compiled Rust
extension is unavailable. Both backends are verified by tests to agree to <1e-6.
"""

from __future__ import annotations

import hashlib
import math
from functools import lru_cache
from typing import Optional

import numpy as np
from scipy.ndimage import convolve1d

try:
    import filigree_core as _rust  # type: ignore
except ImportError:  # pragma: no cover
    _rust = None


def backend() -> str:
    """Return active deterministic metrics backend: 'rust' or 'numpy'."""
    return "rust" if _rust is not None else "numpy"


def _as_rgb_u8(img: np.ndarray) -> np.ndarray:
    arr = np.ascontiguousarray(img, dtype=np.uint8)
    if arr.ndim != 3 or arr.shape[2] != 3:
        raise ValueError(f"Expected HxWx3 RGB uint8 array, got shape {arr.shape}")
    return arr


def _as_bits_u8(bits: np.ndarray) -> np.ndarray:
    arr = np.ascontiguousarray(bits, dtype=np.uint8).reshape(-1)
    return (arr != 0).astype(np.uint8)


def _psnr_numpy(a: np.ndarray, b: np.ndarray) -> float:
    diff = a.astype(np.float64) - b.astype(np.float64)
    mse = float(np.mean(diff * diff))
    if mse == 0.0:
        return 100.0
    return min(100.0, 10.0 * math.log10((255.0 * 255.0) / mse))


@lru_cache(maxsize=1)
def _gaussian_kernel_11() -> np.ndarray:
    x = np.arange(-5, 6, dtype=np.float64)
    k = np.exp(-(x * x) / (2.0 * 1.5 * 1.5))
    return k / np.sum(k)


def _gaussian_blur_valid_np(img: np.ndarray) -> np.ndarray:
    k = _gaussian_kernel_11()
    tmp = convolve1d(img, k, axis=1, mode="constant")[:, 5:-5]
    out = convolve1d(tmp, k, axis=0, mode="constant")[5:-5, :]
    return out


def _ssim_numpy(a: np.ndarray, b: np.ndarray) -> float:
    xa = 0.299 * a[:, :, 0].astype(np.float64) + 0.587 * a[:, :, 1].astype(np.float64) + 0.114 * a[:, :, 2].astype(np.float64)
    xb = 0.299 * b[:, :, 0].astype(np.float64) + 0.587 * b[:, :, 1].astype(np.float64) + 0.114 * b[:, :, 2].astype(np.float64)
    mu_a = _gaussian_blur_valid_np(xa)
    mu_b = _gaussian_blur_valid_np(xb)
    mu_a2 = _gaussian_blur_valid_np(xa * xa)
    mu_b2 = _gaussian_blur_valid_np(xb * xb)
    mu_ab = _gaussian_blur_valid_np(xa * xb)

    ma2 = mu_a * mu_a
    mb2 = mu_b * mu_b
    mab = mu_a * mu_b
    sig_a2 = np.maximum(mu_a2 - ma2, 0.0)
    sig_b2 = np.maximum(mu_b2 - mb2, 0.0)
    sig_ab = mu_ab - mab

    c1 = (0.01 * 255.0) ** 2
    c2 = (0.03 * 255.0) ** 2
    ssim_map = ((2.0 * mab + c1) * (2.0 * sig_ab + c2)) / ((ma2 + mb2 + c1) * (sig_a2 + sig_b2 + c2))
    return float(np.mean(ssim_map))


def psnr(a: np.ndarray, b: np.ndarray, *, force_numpy: bool = False) -> float:
    a_u8, b_u8 = _as_rgb_u8(a), _as_rgb_u8(b)
    if _rust is not None and not force_numpy:
        return float(_rust.psnr_u8(a_u8, b_u8))
    return _psnr_numpy(a_u8, b_u8)


def ssim(a: np.ndarray, b: np.ndarray, *, force_numpy: bool = False) -> float:
    a_u8, b_u8 = _as_rgb_u8(a), _as_rgb_u8(b)
    if _rust is not None and not force_numpy:
        return float(_rust.ssim_u8(a_u8, b_u8))
    return _ssim_numpy(a_u8, b_u8)


def hamming(a_bits: np.ndarray, b_bits: np.ndarray, *, force_numpy: bool = False) -> int:
    a_u8, b_u8 = _as_bits_u8(a_bits), _as_bits_u8(b_bits)
    if _rust is not None and not force_numpy:
        return int(_rust.hamming_u8(a_u8, b_u8))
    return int(np.sum(a_u8 != b_u8))


def bit_accuracy(true_bits: np.ndarray, pred_bits: np.ndarray, *, force_numpy: bool = False) -> float:
    a_u8, b_u8 = _as_bits_u8(true_bits), _as_bits_u8(pred_bits)
    if _rust is not None and not force_numpy:
        return float(_rust.bit_accuracy_u8(a_u8, b_u8))
    if a_u8.size == 0:
        raise ValueError("Empty bit array")
    return float(np.mean(a_u8 == b_u8))


def ber(true_bits: np.ndarray, pred_bits: np.ndarray, *, force_numpy: bool = False) -> float:
    return 1.0 - bit_accuracy(true_bits, pred_bits, force_numpy=force_numpy)


def iou(mask_pred_bool: np.ndarray, mask_true_bool: np.ndarray, *, force_numpy: bool = False) -> float:
    p = np.ascontiguousarray(mask_pred_bool != 0, dtype=np.uint8)
    t = np.ascontiguousarray(mask_true_bool != 0, dtype=np.uint8)
    if _rust is not None and not force_numpy:
        return float(_rust.iou_mask_u8(p, t))
    inter = int(np.sum((p != 0) & (t != 0)))
    union = int(np.sum((p != 0) | (t != 0)))
    return 1.0 if union == 0 else float(inter) / float(union)


def sha256_hex(data: bytes, *, force_numpy: bool = False) -> str:
    if _rust is not None and not force_numpy:
        return str(_rust.sha256_hex(data))
    return hashlib.sha256(data).hexdigest()


def cosine_similarity(a: np.ndarray, b: np.ndarray, *, force_numpy: bool = False) -> float:
    va = np.ascontiguousarray(a, dtype=np.float32).reshape(-1)
    vb = np.ascontiguousarray(b, dtype=np.float32).reshape(-1)
    if _rust is not None and not force_numpy:
        return float(_rust.cosine_similarity_f32(va, vb))
    na = float(np.linalg.norm(va.astype(np.float64)))
    nb = float(np.linalg.norm(vb.astype(np.float64)))
    if na == 0.0 and nb == 0.0:
        return 1.0
    if na == 0.0 or nb == 0.0:
        return 0.0
    return float(np.clip(np.dot(va.astype(np.float64), vb.astype(np.float64)) / (na * nb), -1.0, 1.0))


def eval_pair(
    orig: np.ndarray,
    cand: np.ndarray,
    bits_true: np.ndarray,
    bits_pred: np.ndarray,
    mask_pred: Optional[np.ndarray] = None,
    mask_true: Optional[np.ndarray] = None,
) -> dict:
    """Single-call deterministic evaluation of an image/payload pair."""
    o = _as_rgb_u8(orig)
    c = _as_rgb_u8(cand)
    bt = _as_bits_u8(bits_true)
    bp = _as_bits_u8(bits_pred)
    mp = np.ascontiguousarray(mask_pred != 0, dtype=np.uint8) if mask_pred is not None else None
    mt = np.ascontiguousarray(mask_true != 0, dtype=np.uint8) if mask_true is not None else None
    if _rust is not None:
        return dict(_rust.eval_pair(o, c, bt, bp, mp, mt))
    h = hamming(bt, bp, force_numpy=True)
    ba = 1.0 - h / len(bt) if len(bt) else 0.0
    return {
        "psnr": psnr(o, c, force_numpy=True),
        "ssim": ssim(o, c, force_numpy=True),
        "hamming": h,
        "bit_accuracy": ba,
        "ber": 1.0 - ba,
        "iou": iou(mp, mt, force_numpy=True) if (mp is not None and mt is not None) else None,
    }


@lru_cache(maxsize=1)
def _get_lpips_model():
    """Load lightweight SqueezeNet LPIPS model once; return None if unavailable."""
    try:
        import lpips as _lpips  # type: ignore
        import torch

        # lpips 0.1.4 bundles a legacy pre-1.6 checkpoint inside site-packages/lpips/weights/
        # which needs weights_only=False under PyTorch >= 2.6. Scope this strictly to lpips init.
        orig_load = torch.load

        def _scoped_load(f, *args, **kwargs):
            kwargs.setdefault("weights_only", False)
            return orig_load(f, *args, **kwargs)

        torch.load = _scoped_load  # type: ignore[assignment]
        try:
            model = _lpips.LPIPS(net="squeeze", verbose=False)
        finally:
            torch.load = orig_load  # type: ignore[assignment]
        model.eval()
        return model, torch
    except Exception:
        return None


def lpips(a: np.ndarray, b: np.ndarray) -> Optional[float]:
    """Compute perceptual LPIPS (SqueezeNet) distance on [0, 1]-like scale.

    Returns None if torch/lpips weights are unavailable in the environment.
    """
    loaded = _get_lpips_model()
    if loaded is None:
        return None
    model, torch = loaded
    a_u8, b_u8 = _as_rgb_u8(a), _as_rgb_u8(b)
    with torch.no_grad():
        ta = torch.from_numpy(a_u8.copy()).permute(2, 0, 1).unsqueeze(0).float() / 127.5 - 1.0
        tb = torch.from_numpy(b_u8.copy()).permute(2, 0, 1).unsqueeze(0).float() / 127.5 - 1.0
        val = model(ta, tb)
    return float(val.item())
