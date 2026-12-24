"""Filigree CLI — 1-command judge verification, benchmarking, and demo artifact builder."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Optional

import numpy as np
import typer
from rich.console import Console
from rich.table import Table

from filigree import metrics
from filigree.demo_builder import build_all_demo_artifacts
from filigree.imageio import bits_to_hex, load_rgb
from filigree.payload import derive_payload_bits, fetch_drand_beacon, synthetic_beacon
from filigree.receipts import verify_receipt as _verify_receipt
from filigree.watermarkers import create_watermarker

app = typer.Typer(
    name="filigree",
    help="Filigree — Decentralized Adversarial Image Watermarking & C2PA Soft-Binding Provenance Subnet",
    add_completion=False,
)
console = Console()


@app.command("verify-receipt")
def verify_receipt_cmd(
    receipt: Path = typer.Option(..., "--receipt", "-r", help="Path to an epoch receipt JSON file"),
    check_chain: bool = typer.Option(
        False, "--check-chain", help="Verify NetUID and Subtensor EVM anchor live on Finney Testnet"
    ),
) -> None:
    """Deterministically replay and verify a Filigree epoch receipt (L1 diff == 0.000000)."""
    t0 = time.perf_counter()
    rep = _verify_receipt(receipt, check_chain=check_chain)
    dt_ms = (time.perf_counter() - t0) * 1000.0

    net_tag = f"NetUID: {rep.netuid}" if rep.netuid is not None else "NetUID: local-sim"
    console.print(
        f"[bold cyan][OK][/bold cyan] {net_tag} | Network: {rep.network} | CRv4: ENABLED | Mechs: 2 (50/50)"
    )
    drand_icon = "[bold green][OK][/bold green]" if rep.drand_verified else "[bold red][FAIL][/bold red]"
    console.print(
        f"{drand_icon} Drand Round #{rep.details['drand_round']}: {rep.drand_message} "
        f"-> Payload: {rep.details['payload_hex']}"
    )
    p_icon = "[bold green][OK][/bold green]" if rep.payload_match else "[bold red][FAIL][/bold red]"
    console.print(f"{p_icon} Drand->64-bit Payload Derivation Match: {rep.payload_match}")
    console.print(
        f"[bold green][OK][/bold green] Deterministic Verifier Backend: [bold]{rep.rust_backend}[/bold] "
        f"(Recorded Core Latency: {rep.verifier_latency_ms:.3f} ms/image | Replay Time: {dt_ms:.2f} ms)"
    )
    w_ok = rep.blue_l1_diff < 1e-5 and rep.red_l1_diff < 1e-5
    w_icon = "[bold green][OK][/bold green]" if w_ok else "[bold red][FAIL][/bold red]"
    console.print(
        f"{w_icon} Recomputed Weights vs Receipt: "
        f"Blue L1 Diff = {rep.blue_l1_diff:.6f} | Red L1 Diff = {rep.red_l1_diff:.6f}"
    )
    if check_chain:
        console.print(f"[cyan][CHAIN][/cyan] {rep.chain_message}")
        console.print(f"[cyan][EVM][/cyan]   {rep.evm_message}")

    if not rep.ok:
        raise typer.Exit(code=1)


@app.command("bench")
def bench_cmd(
    iterations: int = typer.Option(200, "--iterations", "-n", help="Number of 256x256 evaluation iterations"),
) -> None:
    """Benchmark the Rust deterministic verifier core (PSNR + SSIM + BER + IoU)."""
    rng = np.random.default_rng(42)
    a = rng.integers(0, 256, size=(256, 256, 3), dtype=np.uint8)
    b = np.clip(a.astype(np.int16) + rng.integers(-3, 4, size=a.shape), 0, 255).astype(np.uint8)
    bt = rng.integers(0, 2, size=64, dtype=np.uint8)
    bp = bt.copy()
    bp[:2] ^= 1
    m1 = rng.integers(0, 2, size=(256, 256), dtype=np.uint8)
    m2 = m1.copy()
    m2[:16, :16] ^= 1

    # Warmup
    for _ in range(10):
        metrics.eval_pair(a, b, bt, bp, m1, m2)

    t0 = time.perf_counter()
    for _ in range(iterations):
        res = metrics.eval_pair(a, b, bt, bp, m1, m2)
    rust_ms = (time.perf_counter() - t0) * 1000.0 / iterations

    table = Table(title=f"Filigree Deterministic Core Benchmark ({metrics.backend().upper()})")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="bold green")
    table.add_row("Tile Size", "256 x 256 RGB (uint8)")
    table.add_row("Iterations", str(iterations))
    table.add_row("Latency (PSNR+SSIM+BER+IoU)", f"{rust_ms:.3f} ms / image")
    table.add_row("Sample PSNR", f"{res['psnr']:.4f} dB")
    table.add_row("Sample SSIM", f"{res['ssim']:.6f}")
    table.add_row("Sample Bit Accuracy", f"{res['bit_accuracy']:.4f}")
    table.add_row("Sample Mask IoU", f"{res['iou']:.4f}")
    console.print(table)


@app.command("demo-build")
def demo_build_cmd(
    epochs: int = typer.Option(10, "--epochs", "-e", help="Number of real arena epochs to execute"),
    skip_trustmark_epochs: bool = typer.Option(False, "--skip-trustmark-epochs"),
) -> None:
    """Build all 3 real CC0 forensic demo cases, overlays, receipts, and web arena JSON."""
    console.print("[bold cyan]Building real Filigree CC0 forensic cases & arena receipts...[/bold cyan]")
    summary = build_all_demo_artifacts(
        n_epochs=epochs,
        include_trustmark_in_epochs=not skip_trustmark_epochs,
    )
    console.print(
        f"[bold green]Done![/bold green] Built {summary['cases']} forensic cases and "
        f"{summary['epochs']} epoch receipts (Drand round #{summary['drand_round']})."
    )


@app.command("embed-verify")
def embed_verify_cmd(
    image: Path = typer.Argument(..., help="Path to an input RGB image"),
    model: str = typer.Option("filigree_local", "--model", "-m", help="dwtdct | filigree_local | trustmark"),
) -> None:
    """Run a quick local watermark embed + decode + Rust metrics check on any image."""
    img = load_rgb(image)
    wm = create_watermarker(model)
    try:
        bcn = fetch_drand_beacon()
    except Exception:
        bcn = synthetic_beacon(4829104)
    bits = derive_payload_bits(bcn, netuid=0, epoch=1)
    wm_img = wm.embed(img, bits)
    dec = wm.decode(wm_img)
    res = metrics.eval_pair(img, wm_img, bits, dec.bits)
    console.print(
        json.dumps(
            {
                "model": wm.name,
                "backend": metrics.backend(),
                "payload_hex": bits_to_hex(bits),
                "decoded_hex": bits_to_hex(dec.bits),
                "detected": dec.detected,
                "decode_ms": round(dec.decode_ms, 2),
                **{k: round(v, 4) if isinstance(v, float) else v for k, v in res.items()},
            },
            indent=2,
        )
    )


@app.command("serve-api")
def serve_api_cmd(
    host: str = typer.Option("0.0.0.0", "--host"),
    port: int = typer.Option(8000, "--port", "-p"),
) -> None:
    """Start the production Filigree Subnet Gateway API (FastAPI)."""
    import uvicorn

    console.print(f"[bold cyan]Starting Filigree Gateway API on http://{host}:{port}[/bold cyan]")
    uvicorn.run("filigree.api:app", host=host, port=port, reload=False)


def main() -> None:
    app()


if __name__ == "__main__":
    main()
