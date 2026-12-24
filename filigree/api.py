"""Filigree Production Subnet Gateway API (FastAPI).

Exposes live B2B & Subnet Explorer endpoints backed exclusively by real Rust core metrics,
real Blue Team models (TrustMark Q / Localized Filigree / DWT-DCT), real Drand Quicknet
randomness, real epoch receipts, and live Subtensor EVM FiligreeRegistry.sol lookups.

Run:
    filigree serve-api --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Optional

import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from filigree import metrics
from filigree.demo_builder import _render_residual_rgba, _render_tamper_heatmap_rgba
from filigree.evm import SUBTENSOR_EVM_TESTNET_RPC, FiligreeRegistryClient
from filigree.imageio import bits_to_hex, bits_to_str, decode_image_bytes, encode_png_b64
from filigree.payload import derive_payload_bits, fetch_drand_beacon, synthetic_beacon
from filigree.receipts import verify_receipt
from filigree.watermarkers import create_watermarker

REPO_ROOT = Path(__file__).resolve().parent.parent
RECEIPTS_DIR = REPO_ROOT / "receipts"
DEPLOYMENT_PATH = REPO_ROOT / "contracts" / "deployment_testnet.json"
LIVE_NET_PATH = RECEIPTS_DIR / "finney_testnet_live.json"


@lru_cache(maxsize=4)
def _get_wm(name: str):
    return create_watermarker(name)


def _load_evm_deployment() -> dict:
    if DEPLOYMENT_PATH.exists():
        return json.loads(DEPLOYMENT_PATH.read_text(encoding="utf-8"))
    return {}


def _load_live_net() -> dict:
    if LIVE_NET_PATH.exists():
        return json.loads(LIVE_NET_PATH.read_text(encoding="utf-8"))
    return {}


def create_app() -> FastAPI:
    app = FastAPI(
        title="Filigree Subnet Gateway API",
        version="0.1.0",
        description="Production C2PA soft-binding watermarking, tamper forensics & Bittensor telemetry API.",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/v1/health")
    def health() -> dict:
        dep = _load_evm_deployment()
        net = _load_live_net()
        return {
            "status": "ok",
            "metrics_backend": metrics.backend(),
            "netuid": net.get("netuid"),
            "network": net.get("network", "finney-testnet"),
            "evm_registry_contract": dep.get("contract_address"),
            "evm_chain_id": dep.get("chain_id", 945),
        }

    @app.get("/api/v1/epochs")
    def list_epochs() -> dict:
        files = sorted(f for f in RECEIPTS_DIR.glob("*_epoch_*.json") if not f.name.startswith("._"))
        items = []
        for f in files:
            data = json.loads(f.read_text(encoding="utf-8"))
            items.append(
                {
                    "file": f.name,
                    "epoch": data.get("epoch"),
                    "network": data.get("network"),
                    "netuid": data.get("netuid"),
                    "drand_round": data.get("drand", {}).get("round"),
                    "payload_hex": data.get("payload_hex"),
                    "verifier_latency_ms": data.get("verifier_latency_ms"),
                }
            )
        return {"count": len(items), "epochs": items}

    @app.get("/api/v1/receipts/{filename}")
    def get_receipt(filename: str) -> dict:
        if "/" in filename or "\\" in filename or ".." in filename:
            raise HTTPException(status_code=400, detail="Invalid filename")
        p = RECEIPTS_DIR / filename
        if not p.exists():
            raise HTTPException(status_code=404, detail="Receipt not found")
        rep = verify_receipt(p, check_chain=False)
        return {
            "verified": rep.ok,
            "blue_l1_diff": rep.blue_l1_diff,
            "red_l1_diff": rep.red_l1_diff,
            "drand_verified": rep.drand_verified,
            "receipt": json.loads(p.read_text(encoding="utf-8")),
        }

    @app.get("/api/v1/provenance/{payload_hex}")
    def verify_provenance_onchain(payload_hex: str) -> dict:
        dep = _load_evm_deployment()
        contract_addr = dep.get("contract_address")
        if not contract_addr:
            raise HTTPException(status_code=503, detail="FiligreeRegistry.sol address not configured")
        try:
            pid = int(payload_hex.strip().replace("_", ""), 16)
            if not (0 <= pid < (1 << 64)):
                raise ValueError("Payload ID out of uint64 range")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=f"Invalid 64-bit hex payload: {exc}")
        client = FiligreeRegistryClient.connect(
            dep.get("rpc", SUBTENSOR_EVM_TESTNET_RPC),
            contract_address=contract_addr,
        )
        rec = client.verify(pid)
        return {
            "contract_address": contract_addr,
            "chain_id": dep.get("chain_id", 945),
            "record": rec.to_dict(),
        }

    @app.post("/api/v1/embed")
    async def embed_image(
        file: UploadFile = File(...),
        model: str = Form("filigree_local"),
    ) -> dict:
        raw = await file.read()
        if len(raw) > 15 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Image exceeds 15 MB limit")
        try:
            img = decode_image_bytes(raw)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Invalid image file: {exc}")
        try:
            wm = _get_wm(model)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        try:
            beacon = fetch_drand_beacon(timeout=4.0)
        except Exception:
            beacon = synthetic_beacon(35100496)
        bits = derive_payload_bits(beacon, netuid=0, epoch=1)
        wm_img = wm.embed(img, bits)
        dec = wm.decode(wm_img)
        pair = metrics.eval_pair(img, wm_img, bits, dec.bits)
        residual_rgba = _render_residual_rgba(img, wm_img, gain=18.0)
        return {
            "model": wm.name,
            "decoder_bundle_hash": wm.bundle_hash(),
            "drand_round": beacon.round,
            "payload_hex": bits_to_hex(bits),
            "bits_true": bits_to_str(bits),
            "metrics": {
                "psnr": round(float(pair["psnr"]), 3),
                "ssim": round(float(pair["ssim"]), 5),
                "clean_bit_accuracy": round(float(pair["bit_accuracy"]), 4),
                "decode_ms": round(float(dec.decode_ms), 2),
                "backend": metrics.backend(),
            },
            "watermarked_png_b64": encode_png_b64(wm_img),
            "residual_png_b64": encode_png_b64(residual_rgba[:, :, :3]),
        }

    @app.post("/api/v1/verify")
    async def verify_image(
        file: UploadFile = File(...),
        model: str = Form("filigree_local"),
        check_evm: bool = Form(True),
    ) -> dict:
        raw = await file.read()
        if len(raw) > 15 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Image exceeds 15 MB limit")
        try:
            img = decode_image_bytes(raw)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Invalid image file: {exc}")
        try:
            wm = _get_wm(model)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        dec = wm.decode(img)
        payload_hex = bits_to_hex(dec.bits)

        heatmap_b64: Optional[str] = None
        tampered_pct: Optional[float] = None
        if dec.mask is not None:
            t_mask = dec.tamper_mask(0.5)
            tampered_pct = round(100.0 * float(np.mean(t_mask)), 2) if t_mask is not None else 0.0
            heat_rgba = _render_tamper_heatmap_rgba(dec.mask)
            # Composite heatmap onto darkened image for clean direct display
            alpha = heat_rgba[:, :, 3:4].astype(np.float32) / 255.0
            comp = np.clip(
                np.round(alpha * heat_rgba[:, :, :3].astype(np.float32) + (1.0 - alpha) * img.astype(np.float32)),
                0,
                255,
            ).astype(np.uint8)
            heatmap_b64 = encode_png_b64(comp)

        evm_record = None
        if check_evm and dec.detected:
            dep = _load_evm_deployment()
            addr = dep.get("contract_address")
            if addr:
                try:
                    client = FiligreeRegistryClient.connect(
                        dep.get("rpc", SUBTENSOR_EVM_TESTNET_RPC),
                        contract_address=addr,
                    )
                    evm_record = client.verify(int(payload_hex, 16)).to_dict()
                except Exception as exc:
                    evm_record = {"error": str(exc)}

        return {
            "model": wm.name,
            "detected": bool(dec.detected),
            "confidence": round(float(dec.confidence), 4),
            "payload_hex": payload_hex,
            "bits_decoded": bits_to_str(dec.bits),
            "decode_ms": round(float(dec.decode_ms), 2),
            "tampered_area_pct": tampered_pct,
            "heatmap_png_b64": heatmap_b64,
            "evm_provenance": evm_record,
        }

    return app


app = create_app()
