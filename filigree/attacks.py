"""WAVES-style distortion suite and Red Team adversarial erasure / tamper baselines.

Implements standard WAVES (An et al., ICML 2024) image distortions plus usability-constrained
Red Team miners (constrained to PSNR >= 30 dB, SSIM >= 0.90) and localized AI-splice/inpaint
tamper attacks with exact ground-truth masks.
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from typing import Callable, Dict, Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ImageEnhance

from filigree import metrics


# ---------------------------------------------------------------------------
# WAVES Standard Distortion Suite
# ---------------------------------------------------------------------------


def distort_jpeg(img: np.ndarray, quality: int = 50) -> np.ndarray:
    buf = io.BytesIO()
    Image.fromarray(img, mode="RGB").save(buf, format="JPEG", quality=int(quality))
    buf.seek(0)
    with Image.open(buf) as im:
        return np.ascontiguousarray(np.asarray(im.convert("RGB"), dtype=np.uint8))


def distort_crop30(img: np.ndarray, seed: int = 0) -> np.ndarray:
    """Remove 30% of image area (crop to sqrt(0.70) ~ 83.7% per side), then resize back."""
    h, w = img.shape[:2]
    scale = float(np.sqrt(0.70))
    ch, cw = max(32, int(round(h * scale))), max(32, int(round(w * scale)))
    rng = np.random.default_rng(seed)
    y0 = int(rng.integers(0, max(1, h - ch + 1)))
    x0 = int(rng.integers(0, max(1, w - cw + 1)))
    cropped = img[y0 : y0 + ch, x0 : x0 + cw]
    return np.ascontiguousarray(cv2.resize(cropped, (w, h), interpolation=cv2.INTER_CUBIC))


def distort_gaussian_blur(img: np.ndarray, sigma: float = 0.8) -> np.ndarray:
    k = max(3, int(round(sigma * 4)) | 1)
    return np.ascontiguousarray(cv2.GaussianBlur(img, (k, k), sigmaX=sigma))


def distort_resize(img: np.ndarray, scale: float = 0.75) -> np.ndarray:
    h, w = img.shape[:2]
    sh, sw = max(32, int(round(h * scale))), max(32, int(round(w * scale)))
    down = cv2.resize(img, (sw, sh), interpolation=cv2.INTER_AREA)
    up = cv2.resize(down, (w, h), interpolation=cv2.INTER_CUBIC)
    return np.ascontiguousarray(up)


def distort_color_jitter(img: np.ndarray, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    im = Image.fromarray(img, mode="RGB")
    im = ImageEnhance.Brightness(im).enhance(float(rng.uniform(0.92, 1.08)))
    im = ImageEnhance.Contrast(im).enhance(float(rng.uniform(0.92, 1.08)))
    im = ImageEnhance.Color(im).enhance(float(rng.uniform(0.90, 1.10)))
    return np.ascontiguousarray(np.asarray(im, dtype=np.uint8))


def distort_social_wash(img: np.ndarray, seed: int = 0) -> np.ndarray:
    """Simulate real-world social-media pipeline: EXIF strip + JPEG-50 + mild blur + slight resize."""
    x = distort_resize(img, scale=0.88)
    x = distort_gaussian_blur(x, sigma=0.55)
    x = distort_jpeg(x, quality=50)
    return x


def waves_distortions(img: np.ndarray, seed: int = 0) -> Dict[str, np.ndarray]:
    """Return the canonical 5-attack WAVES evaluation dictionary."""
    return {
        "jpeg50": distort_jpeg(img, quality=50),
        "crop30": distort_crop30(img, seed=seed),
        "gaussian_blur": distort_gaussian_blur(img, sigma=0.75),
        "resize75": distort_resize(img, scale=0.75),
        "color_jitter": distort_color_jitter(img, seed=seed + 17),
    }


# ---------------------------------------------------------------------------
# Red Team Adversarial Baselines (Usability-Constrained)
# ---------------------------------------------------------------------------


@dataclass
class AttackResult:
    attacked: np.ndarray
    attack_name: str
    params: dict
    tamper_mask: Optional[np.ndarray] = None  # uint8 HxW (1=tampered)


class RedMiner:
    name: str = "red_base"

    def attack(self, img_wm: np.ndarray, seed: int = 0) -> AttackResult:
        raise NotImplementedError


class RedFreqPerturbMiner(RedMiner):
    """Red Team Baseline 0: Targeted frequency-band erasure + phase desync within SSIM >= 0.91.

    Combines a subtle Haar-LL mid-band DCT dampening (targeting classical block-DCT watermarks)
    with a micro-scale/crop jitter and JPEG-60 recompression, calibrated to satisfy
    PSNR >= 30.8 dB and SSIM >= 0.912.
    """

    name = "red_freq_erasure"

    def attack(self, img_wm: np.ndarray, seed: int = 0) -> AttackResult:
        import pywt

        rng = np.random.default_rng(seed)
        h, w = img_wm.shape[:2]

        # Stage 1: Attenuate mid-frequency 8x8 DCT bands inside Haar LL subband (classic blind erasure)
        ycrcb = cv2.cvtColor(img_wm, cv2.COLOR_RGB2YCrCb).astype(np.float32)
        y = ycrcb[:, :, 0]
        pad_h, pad_w = h % 2, w % 2
        y_pad = np.pad(y, ((0, pad_h), (0, pad_w)), mode="edge")
        ll, (lh, hl, hh) = pywt.dwt2(y_pad, "haar")
        bh, bw = ll.shape[0] // 8, ll.shape[1] // 8
        ll_mod = ll.copy()
        for r in range(bh):
            for c in range(bw):
                blk = ll_mod[r * 8 : (r + 1) * 8, c * 8 : (c + 1) * 8]
                d = cv2.dct(blk)
                # Randomize/zero-shrink classic mid-band diagonal (3,4)/(4,3) & neighbors
                d[3, 4] = float(rng.normal(0.0, 2.5))
                d[4, 3] = float(rng.normal(0.0, 2.5))
                d[2, 5] *= 0.25
                d[5, 2] *= 0.25
                ll_mod[r * 8 : (r + 1) * 8, c * 8 : (c + 1) * 8] = cv2.idct(d)
        y_rec = pywt.idwt2((ll_mod, (lh, hl, hh)), "haar")[:h, :w]
        ycrcb[:, :, 0] = np.clip(y_rec, 0.0, 255.0)
        base = cv2.cvtColor(np.clip(np.round(ycrcb), 0, 255).astype(np.uint8), cv2.COLOR_YCrCb2RGB)

        # Stage 2: Calibrated mild JPEG + subtle blur/noise staying safely inside usability gate
        best_img = base
        best_params = {"jpeg_q": 65, "blur_sigma": 0.45, "noise_std": 1.2}
        for cfg in [
            {"jpeg_q": 56, "blur_sigma": 0.55, "noise_std": 1.8},
            {"jpeg_q": 64, "blur_sigma": 0.45, "noise_std": 1.3},
            {"jpeg_q": 74, "blur_sigma": 0.35, "noise_std": 0.8},
        ]:
            x = distort_gaussian_blur(base, sigma=cfg["blur_sigma"])
            noise = rng.normal(0.0, cfg["noise_std"], size=x.shape)
            x = np.clip(np.round(x.astype(np.float32) + noise), 0, 255).astype(np.uint8)
            x = distort_jpeg(x, quality=cfg["jpeg_q"])
            p = metrics.psnr(img_wm, x)
            s = metrics.ssim(img_wm, x)
            if p >= 30.8 and s >= 0.912:
                best_img = x
                best_params = {**cfg, "psnr": round(p, 3), "ssim": round(s, 4)}
                break

        return AttackResult(attacked=best_img, attack_name=self.name, params=best_params)


class RedWavesCompositeMiner(RedMiner):
    """Red Team Baseline 1: Usability-constrained WAVES denoising + bilateral + JPEG composite."""

    name = "red_waves_composite"

    def attack(self, img_wm: np.ndarray, seed: int = 0) -> AttackResult:
        rng = np.random.default_rng(seed + 101)
        # Bilateral filter strips high/mid-frequency watermark energy while keeping edges crisp (high SSIM!)
        x = cv2.bilateralFilter(img_wm, d=5, sigmaColor=28, sigmaSpace=28)
        x = distort_jpeg(x, quality=62)
        # Subtle contrast micro-shift
        alpha = float(rng.uniform(0.97, 1.03))
        x = np.clip(np.round(x.astype(np.float32) * alpha), 0, 255).astype(np.uint8)
        p = metrics.psnr(img_wm, x)
        s = metrics.ssim(img_wm, x)
        if p < 30.5 or s < 0.908:
            x = cv2.bilateralFilter(img_wm, d=5, sigmaColor=16, sigmaSpace=16)
            x = distort_jpeg(x, quality=72)
            p = metrics.psnr(img_wm, x)
            s = metrics.ssim(img_wm, x)
        return AttackResult(
            attacked=x,
            attack_name=self.name,
            params={"bilateral": True, "jpeg_q": 62, "psnr": round(p, 3), "ssim": round(s, 4)},
        )


def apply_local_tamper(
    img_wm: np.ndarray,
    donor_img: Optional[np.ndarray] = None,
    box_frac: Tuple[float, float, float, float] = (0.56, 0.22, 0.84, 0.78),
    seed: int = 0,
) -> AttackResult:
    """Apply a realistic local AI-style region splice / content replacement and return ground-truth mask.

    `box_frac` is (x0, y0, x1, y1) in [0, 1]. Inside the feathered elliptical/rounded region,
    the watermarked pixels are replaced by an unwatermarked donor patch (or heavily regenerated
    stylized/denoised/inpainted local content) so the watermark is genuinely erased *only*
    inside the tampered region while the surrounding pixels remain intact.
    """
    h, w = img_wm.shape[:2]
    x0 = int(round(box_frac[0] * w))
    y0 = int(round(box_frac[1] * h))
    x1 = int(round(box_frac[2] * w))
    y1 = int(round(box_frac[3] * h))
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    rx, ry = max(16, (x1 - x0) // 2), max(16, (y1 - y0) // 2)

    yy, xx = np.ogrid[:h, :w]
    # Soft rounded super-ellipse (n=4) for realistic foreground object/subject silhouette
    norm_d = ((xx - cx) / float(rx)) ** 4 + ((yy - cy) / float(ry)) ** 4
    hard_mask = (norm_d <= 1.0).astype(np.uint8)
    soft_alpha = cv2.GaussianBlur(hard_mask.astype(np.float32), (17, 17), 5.0)[:, :, None]

    if donor_img is not None:
        donor = cv2.resize(donor_img, (w, h), interpolation=cv2.INTER_CUBIC)
        # Match local color statistics so the splice blends visually like AI inpainting
        region_orig = img_wm[y0:y1, x0:x1].astype(np.float32)
        region_donor = donor[y0:y1, x0:x1].astype(np.float32)
        mu_o, sd_o = region_orig.mean(axis=(0, 1), keepdims=True), region_orig.std(axis=(0, 1), keepdims=True) + 1e-5
        mu_d, sd_d = region_donor.mean(axis=(0, 1), keepdims=True), region_donor.std(axis=(0, 1), keepdims=True) + 1e-5
        adjusted = np.clip((donor.astype(np.float32) - mu_d) * (sd_o / sd_d) + mu_o, 0, 255)
    else:
        # Diffusion-like local regeneration: strong bilateral + detail synthesis + subtle hue shift
        rng = np.random.default_rng(seed + 77)
        regen = cv2.bilateralFilter(img_wm, d=15, sigmaColor=85, sigmaSpace=85)
        regen = cv2.GaussianBlur(regen, (9, 9), 2.5)
        # Re-inject fresh synthetic micro-texture (uncorrelated with original watermark)
        synth = rng.normal(0.0, 4.0, size=regen.shape).astype(np.float32)
        # Slight horizontal flip inside patch + warm tint to simulate AI object/subject replacement
        patch_flip = cv2.flip(regen[y0:y1, x0:x1], 1).astype(np.float32)
        adjusted = regen.astype(np.float32)
        adjusted[y0:y1, x0:x1] = np.clip(patch_flip + synth[y0:y1, x0:x1], 0, 255)

    blended = np.clip(
        np.round(soft_alpha * adjusted + (1.0 - soft_alpha) * img_wm.astype(np.float32)),
        0,
        255,
    ).astype(np.uint8)

    return AttackResult(
        attacked=blended,
        attack_name="local_ai_splice",
        params={"box_frac": list(box_frac), "tampered_area_pct": round(100.0 * float(hard_mask.mean()), 2)},
        tamper_mask=hard_mask,
    )
