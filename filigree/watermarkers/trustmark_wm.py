"""Strong Blue Team baseline A (Miner-Blue-1): Adobe TrustMark (CAI / C2PA compatible).

Uses Adobe's open-source TrustMark Q model with BCH_4 error correction (68-bit native payload
capacity >= 64 bits), embedding our full 64-bit C2PA soft-binding payload natively with
zero truncation plus built-in watermark-presence verification (low FPR on clean negatives).
"""

from __future__ import annotations

import hashlib
import time
from pathlib import Path
from typing import Optional

import numpy as np
from PIL import Image

from filigree.imageio import bits_to_str, str_to_bits
from filigree.watermarkers.base import DecodeResult, Watermarker


class TrustMarkWatermarker(Watermarker):
    """Adobe TrustMark Q neural watermarker (full 64-bit payload via BCH_4)."""

    name = "trustmark_q"
    payload_bits = 64
    supports_localization = False

    def __init__(self, model_type: str = "Q", use_mps: bool = False) -> None:
        from trustmark import TrustMark  # lazy import so lightweight callers don't require torch

        self.model_type = model_type
        self._tm = TrustMark(
            verbose=False,
            model_type=model_type,
            encoding_type=TrustMark.Encoding.BCH_4,
            use_ECC=True,
        )
        # Keep deterministic CPU execution by default for cross-validator consensus
        if use_mps:
            import torch

            if torch.backends.mps.is_available():
                self._tm.device = torch.device("mps")
        self._cached_hash: Optional[str] = None

    def bundle_hash(self) -> str:
        if self._cached_hash is None:
            import trustmark as tm_pkg

            ckpt = Path(tm_pkg.__file__).resolve().parent / "models" / f"decoder_{self.model_type}.ckpt"
            h = hashlib.sha256()
            h.update(f"trustmark:{self.model_type}:BCH_4".encode("utf-8"))
            if ckpt.exists():
                with ckpt.open("rb") as f:
                    for chunk in iter(lambda: f.read(1 << 20), b""):
                        h.update(chunk)
            self._cached_hash = h.hexdigest()
        return self._cached_hash

    def embed(self, img: np.ndarray, bits: np.ndarray) -> np.ndarray:
        bit_str = bits_to_str(bits)
        if len(bit_str) != 64:
            raise ValueError(f"Expected 64 bits, got {len(bit_str)}")
        # BCH_4 accepts up to 68 bits; append 4 fixed parity guard bits ("1010")
        payload_68 = bit_str + "1010"
        pil_in = Image.fromarray(np.ascontiguousarray(img, dtype=np.uint8), mode="RGB")
        pil_out = self._tm.encode(pil_in, payload_68, MODE="binary")
        return np.ascontiguousarray(np.asarray(pil_out.convert("RGB"), dtype=np.uint8))

    def decode(self, img: np.ndarray) -> DecodeResult:
        t0 = time.perf_counter()
        pil_in = Image.fromarray(np.ascontiguousarray(img, dtype=np.uint8), mode="RGB")
        dec_str, wm_present, _ = self._tm.decode(pil_in, MODE="binary")
        dt_ms = (time.perf_counter() - t0) * 1000.0
        if wm_present and isinstance(dec_str, str) and len(dec_str) >= 64:
            bits = str_to_bits(dec_str[:64])
            conf = 0.99
            detected = True
        else:
            bits = np.zeros(64, dtype=np.uint8)
            conf = 0.01
            detected = False
        return DecodeResult(
            bits=bits,
            detected=detected,
            confidence=conf,
            mask=None,
            decode_ms=dt_ms,
        )
