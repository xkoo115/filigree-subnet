"""Wire protocol schemas (Pydantic v2) for Filigree Dual-Mechanism Subnet (mechid 0 Blue / mechid 1 Red)."""

from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, Field


class SignedEnvelope(BaseModel):
    """Hotkey-authenticated HTTP transport envelope (sr25519 signature over canonical payload)."""

    hotkey_ss58: str
    timestamp_ms: int
    nonce: str
    signature_hex: str


class BlueEmbedRequest(BaseModel):
    epoch: int
    drand_round: int
    sample_id: str
    payload_hex: str = Field(..., description="64-bit MSB-first hex payload derived from Drand")
    image_png_b64: str


class BlueEmbedResponse(BaseModel):
    miner_uid: int
    miner_hotkey: str
    watermarker_name: str
    decoder_bundle_hash: str
    watermarked_png_b64: str
    commit_hash: str
    commit_nonce_hex: str
    embed_ms: float


class RedAttackRequest(BaseModel):
    epoch: int
    drand_round: int
    sample_id: str
    target_blue_uid: int
    watermarked_png_b64: str
    min_psnr: float = 30.0
    min_ssim: float = 0.90


class RedAttackResponse(BaseModel):
    miner_uid: int
    miner_hotkey: str
    attack_name: str
    attacked_png_b64: str
    commit_hash: str
    commit_nonce_hex: str
    attack_ms: float
    params: dict = Field(default_factory=dict)


class MinerHealthResponse(BaseModel):
    role: str  # "blue" | "red"
    mechid: int
    model_name: str
    hotkey_ss58: str
    decoder_bundle_hash: Optional[str] = None
    supports_localization: bool = False
    version: str = "0.1.0"
