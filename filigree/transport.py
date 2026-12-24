"""Hotkey-signed HTTP Axon transport for Bittensor v11 miners and validators.

Bittensor v11 decoupled off-chain RPC from the chain SDK (`ServeAxon` publishes ip:port,
while subnets run clean FastAPI/HTTPX services authenticated with sr25519 hotkey signatures).
"""

from __future__ import annotations

import hashlib
import time
import uuid
from typing import Optional

import httpx
from fastapi import FastAPI, Header, HTTPException, Request

from filigree.antigaming import make_commit_hash
from filigree.attacks import RedMiner
from filigree.imageio import decode_image_b64, encode_png_b64, encode_png_bytes, hex_to_bits
from filigree.protocol import (
    BlueEmbedRequest,
    BlueEmbedResponse,
    MinerHealthResponse,
    RedAttackRequest,
    RedAttackResponse,
)
from filigree.watermarkers.base import Watermarker


def canonical_signing_bytes(hotkey_ss58: str, timestamp_ms: int, nonce: str, body: bytes) -> bytes:
    body_hash = hashlib.sha256(body).hexdigest()
    return f"FILIGREE_HTTP_V1:{hotkey_ss58}:{timestamp_ms}:{nonce}:{body_hash}".encode("utf-8")


def sign_request_headers(wallet, body: bytes) -> dict:
    """Sign an HTTP request body with a Bittensor v11 hotkey (sr25519)."""
    ts = int(time.time() * 1000)
    nonce = uuid.uuid4().hex
    ss58 = wallet.hotkey.ss58_address
    msg = canonical_signing_bytes(ss58, ts, nonce, body)
    sig = wallet.hotkey.sign(msg)
    sig_hex = sig.hex() if isinstance(sig, (bytes, bytearray)) else str(sig)
    return {
        "X-Filigree-Hotkey": ss58,
        "X-Filigree-Timestamp": str(ts),
        "X-Filigree-Nonce": nonce,
        "X-Filigree-Signature": sig_hex,
    }


def verify_request_headers(
    body: bytes,
    hotkey_ss58: Optional[str],
    timestamp_ms: Optional[str],
    nonce: Optional[str],
    signature_hex: Optional[str],
    *,
    max_skew_ms: int = 60_000,
) -> bool:
    """Verify sr25519 hotkey signature and anti-replay timestamp window on incoming Axon requests."""
    if not (hotkey_ss58 and timestamp_ms and nonce and signature_hex):
        return False
    try:
        ts = int(timestamp_ms)
        if abs(int(time.time() * 1000) - ts) > max_skew_ms:
            return False
        from substrateinterface import Keypair

        kp = Keypair(ss58_address=hotkey_ss58)
        msg = canonical_signing_bytes(hotkey_ss58, ts, nonce, body)
        sig = bytes.fromhex(signature_hex.removeprefix("0x"))
        return bool(kp.verify(msg, sig))
    except Exception:
        return False


def build_blue_miner_app(
    watermarker: Watermarker,
    *,
    miner_uid: int,
    hotkey_ss58: str,
    require_auth: bool = False,
) -> FastAPI:
    """Create a FastAPI Axon server for a Blue Team miner (mechid=0)."""
    app = FastAPI(title=f"Filigree Blue Miner ({watermarker.name})", version="0.1.0")

    @app.get("/health", response_model=MinerHealthResponse)
    def health() -> MinerHealthResponse:
        return MinerHealthResponse(
            role="blue",
            mechid=0,
            model_name=watermarker.name,
            hotkey_ss58=hotkey_ss58,
            decoder_bundle_hash=watermarker.bundle_hash(),
            supports_localization=watermarker.supports_localization,
        )

    @app.post("/v1/blue/embed", response_model=BlueEmbedResponse)
    async def embed(
        req: BlueEmbedRequest,
        request: Request,
        x_filigree_hotkey: Optional[str] = Header(default=None),
        x_filigree_timestamp: Optional[str] = Header(default=None),
        x_filigree_nonce: Optional[str] = Header(default=None),
        x_filigree_signature: Optional[str] = Header(default=None),
    ) -> BlueEmbedResponse:
        if require_auth:
            raw = await request.body()
            if not verify_request_headers(
                raw, x_filigree_hotkey, x_filigree_timestamp, x_filigree_nonce, x_filigree_signature
            ):
                raise HTTPException(status_code=401, detail="Invalid or expired Bittensor hotkey signature")
        t0 = time.perf_counter()
        img = decode_image_b64(req.image_png_b64)
        bits = hex_to_bits(req.payload_hex, length=64)
        wm = watermarker.embed(img, bits)
        png_bytes = encode_png_bytes(wm)
        nonce = uuid.uuid4().bytes
        c_hash = make_commit_hash(req.epoch, miner_uid, nonce, png_bytes)
        dt_ms = (time.perf_counter() - t0) * 1000.0
        return BlueEmbedResponse(
            miner_uid=miner_uid,
            miner_hotkey=hotkey_ss58,
            watermarker_name=watermarker.name,
            decoder_bundle_hash=watermarker.bundle_hash(),
            watermarked_png_b64=encode_png_b64(wm),
            commit_hash=c_hash,
            commit_nonce_hex=nonce.hex(),
            embed_ms=round(dt_ms, 3),
        )

    return app


def build_red_miner_app(
    attacker: RedMiner,
    *,
    miner_uid: int,
    hotkey_ss58: str,
) -> FastAPI:
    """Create a FastAPI Axon server for a Red Team miner (mechid=1)."""
    app = FastAPI(title=f"Filigree Red Miner ({attacker.name})", version="0.1.0")

    @app.get("/health", response_model=MinerHealthResponse)
    def health() -> MinerHealthResponse:
        return MinerHealthResponse(
            role="red",
            mechid=1,
            model_name=attacker.name,
            hotkey_ss58=hotkey_ss58,
        )

    @app.post("/v1/red/attack", response_model=RedAttackResponse)
    def attack(req: RedAttackRequest) -> RedAttackResponse:
        t0 = time.perf_counter()
        img_wm = decode_image_b64(req.watermarked_png_b64)
        seed = (req.drand_round ^ (req.target_blue_uid * 997) ^ miner_uid) & 0xFFFFFFFF
        res = attacker.attack(img_wm, seed=seed)
        png_bytes = encode_png_bytes(res.attacked)
        nonce = uuid.uuid4().bytes
        c_hash = make_commit_hash(req.epoch, miner_uid, nonce, png_bytes)
        dt_ms = (time.perf_counter() - t0) * 1000.0
        return RedAttackResponse(
            miner_uid=miner_uid,
            miner_hotkey=hotkey_ss58,
            attack_name=res.attack_name,
            attacked_png_b64=encode_png_b64(res.attacked),
            commit_hash=c_hash,
            commit_nonce_hex=nonce.hex(),
            attack_ms=round(dt_ms, 3),
            params=res.params,
        )

    return app


def query_blue_miner(url: str, req: BlueEmbedRequest, *, wallet=None, timeout: float = 15.0) -> BlueEmbedResponse:
    body = req.model_dump_json().encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if wallet is not None:
        headers.update(sign_request_headers(wallet, body))
    r = httpx.post(f"{url.rstrip('/')}/v1/blue/embed", content=body, headers=headers, timeout=timeout)
    r.raise_for_status()
    return BlueEmbedResponse.model_validate_json(r.text)


def query_red_miner(url: str, req: RedAttackRequest, *, wallet=None, timeout: float = 15.0) -> RedAttackResponse:
    body = req.model_dump_json().encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if wallet is not None:
        headers.update(sign_request_headers(wallet, body))
    r = httpx.post(f"{url.rstrip('/')}/v1/red/attack", content=body, headers=headers, timeout=timeout)
    r.raise_for_status()
    return RedAttackResponse.model_validate_json(r.text)
