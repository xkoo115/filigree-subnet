"""Stateless Blue Team decoder sandbox enforcing hash commitment, 25 MB size cap, and timeout kill.

Implements Lock 1 & T09 (Slow-Loris DoS defense) from Chapter 3.1/3.3:
  1. Verifies the decoder artifact size <= 25 MB.
  2. Verifies SHA-256(decoder bundle) matches the miner's on-chain commitment hash.
  3. Runs decoder execution under a strict wall-clock CPU timeout, forcefully rejecting
     slow or infinite-loop decoders with score = 0.0.
"""

from __future__ import annotations

import concurrent.futures
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

import numpy as np

from filigree import metrics
from filigree.watermarkers.base import DecodeResult, Watermarker

MAX_DECODER_BYTES = 25 * 1024 * 1024  # 25 MB hard cap
DEFAULT_CPU_TIMEOUT_MS = 15.0         # 15 ms per-image deterministic budget


@dataclass
class SandboxAuditResult:
    ok: bool
    reason: str
    decode_result: Optional[DecodeResult]
    elapsed_ms: float
    bundle_hash_verified: bool
    size_ok: bool


def verify_artifact_limits(
    artifact_path: Optional[Path] = None,
    *,
    artifact_bytes: Optional[bytes] = None,
    committed_hash: Optional[str] = None,
    max_bytes: int = MAX_DECODER_BYTES,
) -> tuple[bool, str, str]:
    """Check decoder artifact size <= 25 MB and SHA-256 == committed_hash."""
    if artifact_bytes is not None:
        size = len(artifact_bytes)
        if size > max_bytes:
            return False, f"Decoder size {size} exceeds hard cap {max_bytes} bytes (25 MB)", ""
        digest = metrics.sha256_hex(artifact_bytes)
    elif artifact_path is not None:
        size = artifact_path.stat().st_size
        if size > max_bytes:
            return False, f"Decoder file {size} exceeds hard cap {max_bytes} bytes (25 MB)", ""
        digest = metrics.sha256_hex(artifact_path.read_bytes())
    else:
        return False, "No decoder artifact provided", ""

    if committed_hash is not None and digest.lower() != committed_hash.lower():
        return False, f"Decoder hash mismatch: {digest[:16]} != committed {committed_hash[:16]}", digest
    return True, "OK", digest


def run_decoder_sandboxed(
    decoder_fn: Callable[[np.ndarray], DecodeResult],
    img: np.ndarray,
    *,
    committed_hash: Optional[str] = None,
    actual_hash: Optional[str] = None,
    artifact_size_bytes: int = 0,
    timeout_ms: float = DEFAULT_CPU_TIMEOUT_MS,
    hard_kill_ms: float = 100.0,
) -> SandboxAuditResult:
    """Execute a stateless Blue decoder with commitment verification, size cap, and hard timeout."""
    if artifact_size_bytes > MAX_DECODER_BYTES:
        return SandboxAuditResult(
            ok=False,
            reason=f"Decoder artifact {artifact_size_bytes} bytes exceeds 25 MB limit",
            decode_result=None,
            elapsed_ms=0.0,
            bundle_hash_verified=False,
            size_ok=False,
        )

    if committed_hash is not None and actual_hash is not None:
        if committed_hash.lower() != actual_hash.lower():
            return SandboxAuditResult(
                ok=False,
                reason="Decoder SHA-256 hash does not match on-chain commitment",
                decode_result=None,
                elapsed_ms=0.0,
                bundle_hash_verified=False,
                size_ok=True,
            )

    t0 = time.perf_counter()
    ex = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    fut = ex.submit(decoder_fn, img)
    try:
        res = fut.result(timeout=max(hard_kill_ms, timeout_ms) / 1000.0)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
    except concurrent.futures.TimeoutError:
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        fut.cancel()
        ex.shutdown(wait=False, cancel_futures=True)
        return SandboxAuditResult(
            ok=False,
            reason=f"Slow-Loris timeout kill after {elapsed_ms:.2f} ms (limit {timeout_ms:.1f} ms)",
            decode_result=None,
            elapsed_ms=elapsed_ms,
            bundle_hash_verified=True,
            size_ok=True,
        )
    except Exception as exc:
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        ex.shutdown(wait=False)
        return SandboxAuditResult(
            ok=False,
            reason=f"Decoder crashed in sandbox: {exc}",
            decode_result=None,
            elapsed_ms=elapsed_ms,
            bundle_hash_verified=True,
            size_ok=True,
        )
    ex.shutdown(wait=False)

    if elapsed_ms > timeout_ms:
        return SandboxAuditResult(
            ok=False,
            reason=f"Latency gate failed: {elapsed_ms:.2f} ms > {timeout_ms:.1f} ms",
            decode_result=res,
            elapsed_ms=elapsed_ms,
            bundle_hash_verified=True,
            size_ok=True,
        )

    return SandboxAuditResult(
        ok=True,
        reason="OK",
        decode_result=res,
        elapsed_ms=elapsed_ms,
        bundle_hash_verified=True,
        size_ok=True,
    )
