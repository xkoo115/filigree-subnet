"""Tests for the production Filigree FastAPI Subnet Gateway (filigree/api.py)."""

from __future__ import annotations

import base64
from pathlib import Path

from fastapi.testclient import TestClient

from filigree.api import app

REPO_ROOT = Path(__file__).resolve().parent.parent
client = TestClient(app)


def test_api_health_and_epochs() -> None:
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["metrics_backend"] == "rust"
    assert body["evm_registry_contract"] == "0x81e8cC9e4DFC872545E1a57562F3ae345cC200b6"

    r2 = client.get("/api/v1/epochs")
    assert r2.status_code == 200
    assert r2.json()["count"] >= 10


def test_api_embed_and_verify_roundtrip() -> None:
    img_bytes = (REPO_ROOT / "demo" / "images" / "case1_press_podium.jpg").read_bytes()
    r = client.post(
        "/api/v1/embed",
        files={"file": ("press.jpg", img_bytes, "image/jpeg")},
        data={"model": "filigree_local"},
    )
    assert r.status_code == 200
    emb = r.json()
    assert emb["metrics"]["psnr"] >= 38.0
    assert emb["metrics"]["ssim"] >= 0.96
    assert emb["metrics"]["clean_bit_accuracy"] == 1.0

    wm_png = base64.b64decode(emb["watermarked_png_b64"])
    r2 = client.post(
        "/api/v1/verify",
        files={"file": ("wm.png", wm_png, "image/png")},
        data={"model": "filigree_local", "check_evm": "false"},
    )
    assert r2.status_code == 200
    ver = r2.json()
    assert ver["detected"] is True
    assert ver["payload_hex"] == emb["payload_hex"]
    assert ver["heatmap_png_b64"] is not None
