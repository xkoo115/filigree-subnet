"""Image I/O and wire-format conversion utilities (RGB uint8 HxWx3 <-> PNG/JPEG/base64)."""

from __future__ import annotations

import base64
import io
from pathlib import Path
from typing import Optional, Tuple

import numpy as np
from PIL import Image


def load_rgb(path: str | Path, size: Optional[Tuple[int, int]] = None) -> np.ndarray:
    """Load an image file as contiguous RGB uint8 ndarray (H, W, 3).

    If `size=(W, H)` is given, center-crops to aspect ratio then resizes with Lanczos.
    """
    with Image.open(path) as im:
        im = im.convert("RGB")
        if size is not None:
            tw, th = size
            w, h = im.size
            target_ratio = tw / th
            cur_ratio = w / h
            if cur_ratio > target_ratio:
                new_w = int(round(h * target_ratio))
                left = (w - new_w) // 2
                im = im.crop((left, 0, left + new_w, h))
            elif cur_ratio < target_ratio:
                new_h = int(round(w / target_ratio))
                top = (h - new_h) // 2
                im = im.crop((0, top, w, top + new_h))
            im = im.resize((tw, th), Image.Resampling.LANCZOS)
        return np.ascontiguousarray(np.asarray(im, dtype=np.uint8))


def save_image(img: np.ndarray, path: str | Path, *, quality: int = 92) -> Path:
    """Save an RGB or RGBA uint8 array to PNG or JPEG."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    im = Image.fromarray(np.ascontiguousarray(img, dtype=np.uint8))
    if p.suffix.lower() in (".jpg", ".jpeg"):
        im.convert("RGB").save(p, format="JPEG", quality=quality, subsampling=0)
    else:
        im.save(p, format="PNG")
    return p


def encode_png_bytes(img: np.ndarray) -> bytes:
    """Encode RGB uint8 ndarray to lossless PNG bytes (stripped of EXIF/metadata)."""
    buf = io.BytesIO()
    Image.fromarray(np.ascontiguousarray(img, dtype=np.uint8), mode="RGB").save(buf, format="PNG")
    return buf.getvalue()


def decode_image_bytes(data: bytes) -> np.ndarray:
    """Decode PNG/JPEG bytes into contiguous RGB uint8 ndarray."""
    with Image.open(io.BytesIO(data)) as im:
        return np.ascontiguousarray(np.asarray(im.convert("RGB"), dtype=np.uint8))


def encode_png_b64(img: np.ndarray) -> str:
    return base64.b64encode(encode_png_bytes(img)).decode("ascii")


def decode_image_b64(b64_str: str) -> np.ndarray:
    return decode_image_bytes(base64.b64decode(b64_str))


def bits_to_hex(bits: np.ndarray) -> str:
    """Convert MSB-first 64-bit array (0/1) to 0x-prefixed 16-hex-char string."""
    b = (np.asarray(bits, dtype=np.uint8).reshape(-1) != 0).astype(np.uint8)
    val = 0
    for bit in b:
        val = (val << 1) | int(bit)
    width = (len(b) + 3) // 4
    return f"0x{val:0{width}X}"


def hex_to_bits(hex_str: str, length: int = 64) -> np.ndarray:
    """Convert 0x-prefixed hex string (underscores allowed) to MSB-first uint8 bit array."""
    clean = hex_str.strip().replace("_", "")
    val = int(clean, 16)
    return np.array([(val >> (length - 1 - i)) & 1 for i in range(length)], dtype=np.uint8)


def bits_to_str(bits: np.ndarray) -> str:
    b = (np.asarray(bits, dtype=np.uint8).reshape(-1) != 0).astype(np.uint8)
    return "".join("1" if x else "0" for x in b)


def str_to_bits(bit_str: str) -> np.ndarray:
    return np.array([1 if c == "1" else 0 for c in bit_str.strip()], dtype=np.uint8)
