"""Base interfaces for Filigree Blue Team watermarkers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional

import numpy as np


@dataclass
class DecodeResult:
    """Result returned by a stateless Blue Team watermark decoder."""

    bits: np.ndarray  # shape (64,), uint8 0/1
    detected: bool
    confidence: float  # [0.0, 1.0] detection confidence
    mask: Optional[np.ndarray] = None  # shape (H, W), float32 in [0, 1] (1=authentic watermarked, 0=tampered)
    decode_ms: float = 0.0

    def tamper_mask(self, threshold: float = 0.5) -> Optional[np.ndarray]:
        """Return boolean tamper mask (True where pixels appear tampered / unwatermarked)."""
        if self.mask is None:
            return None
        return (1.0 - self.mask) >= threshold


class Watermarker(ABC):
    """Abstract base class for Blue Team watermarking schemes."""

    name: str = "base"
    payload_bits: int = 64
    supports_localization: bool = False

    @abstractmethod
    def embed(self, img: np.ndarray, bits: np.ndarray) -> np.ndarray:
        """Embed a 64-bit payload into an RGB uint8 image (H, W, 3)."""

    @abstractmethod
    def decode(self, img: np.ndarray) -> DecodeResult:
        """Statelessly extract the 64-bit payload (and optional authenticity mask)."""

    @abstractmethod
    def bundle_hash(self) -> str:
        """Return deterministic SHA-256 hex digest of the decoder code/weights bundle."""
