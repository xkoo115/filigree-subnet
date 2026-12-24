"""Blue Team watermarker registry and factory."""

from filigree.watermarkers.base import DecodeResult, Watermarker
from filigree.watermarkers.dwtdct import DwtDctWatermarker
from filigree.watermarkers.localized_wm import LocalizedFiligreeWatermarker
from filigree.watermarkers.trustmark_wm import TrustMarkWatermarker

__all__ = [
    "DecodeResult",
    "Watermarker",
    "DwtDctWatermarker",
    "LocalizedFiligreeWatermarker",
    "TrustMarkWatermarker",
    "create_watermarker",
]


def create_watermarker(name: str) -> Watermarker:
    key = name.strip().lower()
    if key in ("dwtdct", "blue_weak", "weak"):
        return DwtDctWatermarker()
    if key in ("filigree_local", "local", "wam", "localized", "blue_local"):
        return LocalizedFiligreeWatermarker()
    if key in ("trustmark", "trustmark_q", "blue_sota", "sota"):
        return TrustMarkWatermarker()
    raise ValueError(f"Unknown watermarker: {name!r}")
