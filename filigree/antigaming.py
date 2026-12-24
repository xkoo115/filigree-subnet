"""Anti-gaming, Sybil defense, Commit-Reveal anchoring, and Yuma CRv4 weight-copy verification."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Dict, List, Sequence, Tuple

import numpy as np

from filigree import metrics
from filigree.scoring import BlueScoreBreakdown

SYBIL_COSINE_THRESHOLD = 0.95


def residual_vector(base_img: np.ndarray, mod_img: np.ndarray) -> np.ndarray:
    """Compute flattened float32 residual vector (mod_img - base_img)."""
    return (mod_img.astype(np.float32) - base_img.astype(np.float32)).reshape(-1)


def apply_blue_sybil_clustering(
    breakdowns: Dict[int, BlueScoreBreakdown],
    residuals: Dict[int, np.ndarray],
    *,
    sim_threshold: float = SYBIL_COSINE_THRESHOLD,
) -> Dict[int, BlueScoreBreakdown]:
    """Cluster Blue miners whose watermark residuals have cosine similarity > threshold.

    For any cluster of size k > 1 (e.g. a Sybil operator registering 5 UIDs with identical
    or near-identical encoder weights), the cluster's *total* reward is capped at the single
    highest-scoring member's raw score and split equally among cluster members (factor = 1/k),
    guaranteeing Sybil net gain == 0.0% regardless of how many UIDs are registered.
    """
    uids = sorted(breakdowns.keys())
    parent = {u: u for u in uids}

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for i in range(len(uids)):
        ui = uids[i]
        if ui not in residuals or breakdowns[ui].raw_score <= 0.0:
            continue
        for j in range(i + 1, len(uids)):
            uj = uids[j]
            if uj not in residuals or breakdowns[uj].raw_score <= 0.0:
                continue
            sim = metrics.cosine_similarity(residuals[ui], residuals[uj])
            if sim >= sim_threshold:
                union(ui, uj)

    clusters: Dict[int, List[int]] = {}
    for u in uids:
        clusters.setdefault(find(u), []).append(u)

    for members in clusters.values():
        k = len(members)
        if k > 1:
            best_raw = max(breakdowns[u].raw_score for u in members)
            per_member = best_raw / float(k)
            for u in members:
                bd = breakdowns[u]
                bd.sybil_factor = round(1.0 / float(k), 6)
                bd.final_score = round(per_member, 6)
        else:
            u = members[0]
            bd = breakdowns[u]
            bd.sybil_factor = 1.0
            bd.final_score = bd.raw_score

    return breakdowns


def compute_red_novelty(
    ordered_red_residuals: Sequence[Tuple[int, np.ndarray]],
    *,
    cutoff_threshold: float = SYBIL_COSINE_THRESHOLD,
) -> Dict[int, float]:
    """Compute Red Team novelty factors in chronological commit order.

    Formula: Novelty(j) = 1.0 - max_{k < j} max(0, cos_sim(delta_j, delta_k)),
    with a hard circuit-breaker: if max_sim >= cutoff_threshold (0.95), Novelty(j) = 0.0.
    This guarantees both Red Sybil clones (T02) and copycats (T03) receive 0.0 reward.
    """
    novelties: Dict[int, float] = {}
    earlier: List[np.ndarray] = []

    for uid, vec in ordered_red_residuals:
        if not earlier:
            novelties[uid] = 1.0
        else:
            max_sim = max(max(0.0, metrics.cosine_similarity(vec, prev)) for prev in earlier)
            if max_sim >= cutoff_threshold:
                novelties[uid] = 0.0
            else:
                novelties[uid] = round(float(max(0.0, 1.0 - max_sim)), 6)
        earlier.append(vec)

    return novelties


# ---------------------------------------------------------------------------
# Commit-Reveal Submission Anchoring (Anti-Frontrunning / Anti-Copycat T03)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SubmissionCommit:
    uid: int
    epoch: int
    commit_hash: str  # sha256(epoch || uid || nonce || payload_bytes)
    timestamp_ms: int


def make_commit_hash(epoch: int, uid: int, nonce: bytes, content_bytes: bytes) -> str:
    h = hashlib.sha256()
    h.update(b"FILIGREE_COMMIT_V1")
    h.update(f"{epoch}:{uid}:".encode("utf-8"))
    h.update(nonce)
    h.update(content_bytes)
    return h.hexdigest()


def verify_commit_reveal(
    commit: SubmissionCommit,
    nonce: bytes,
    revealed_bytes: bytes,
    commit_deadline_ms: int,
) -> tuple[bool, str]:
    """Verify a miner committed to its exact image bytes before the commit window closed."""
    if commit.timestamp_ms > commit_deadline_ms:
        return False, f"Commit arrived after deadline ({commit.timestamp_ms} > {commit_deadline_ms})"
    expected = make_commit_hash(commit.epoch, commit.uid, nonce, revealed_bytes)
    if expected != commit.commit_hash:
        return False, "Revealed bytes do not match pre-committed hash"
    return True, "Commit-Reveal verified"


# ---------------------------------------------------------------------------
# CRv4 Weight-Copying & Yuma Consensus Deviation Penalty Model (T10)
# ---------------------------------------------------------------------------


def simulate_crv4_yuma_dividends(
    honest_weights: np.ndarray,
    validator_stakes: np.ndarray,
    *,
    copier_index: int,
    stale_weights: np.ndarray,
    kappa: float = 0.5,
) -> Dict[str, float]:
    """Model Yuma Consensus validator dividends under CRv4 timelocked weight commits.

    Under Bittensor CRv4, validator weights for epoch t are timelock-encrypted with Drand
    and cannot be decrypted until epoch t + reveal_period. Therefore, a lazy weight-copying
    validator cannot observe current-epoch weights and is forced to submit stale epoch-(t-k)
    weights. Yuma Consensus clips weights above the stake-weighted consensus median and
    computes validator bonds/dividends from alignment with consensus, slashing the copier's
    dividend relative to honest validators who run the deterministic sandbox.
    """
    n_val = len(validator_stakes)
    n_miners = len(honest_weights)
    W = np.zeros((n_val, n_miners), dtype=np.float64)
    for v in range(n_val):
        W[v] = stale_weights if v == copier_index else honest_weights
        s = W[v].sum()
        if s > 0:
            W[v] /= s

    stakes = validator_stakes.astype(np.float64)
    stakes = stakes / stakes.sum()

    # Stake-weighted kappa-quantile consensus per miner (exact Yuma clipping rule)
    consensus = np.zeros(n_miners, dtype=np.float64)
    for m in range(n_miners):
        order = np.argsort(W[:, m])
        cum = 0.0
        for idx in order:
            cum += stakes[idx]
            if cum >= kappa:
                consensus[m] = W[idx, m]
                break

    clipped = np.minimum(W, consensus[None, :])
    # Validator alignment (Yuma bond contribution) & normalized dividend share per unit stake
    alignment = np.sum(clipped * consensus[None, :], axis=1)
    raw_div = stakes * alignment
    div_share = raw_div / max(raw_div.sum(), 1e-12)
    efficiency = div_share / np.maximum(stakes, 1e-12)

    honest_idxs = [i for i in range(n_val) if i != copier_index]
    return {
        "honest_efficiency": round(float(np.mean(efficiency[honest_idxs])), 6),
        "copier_efficiency": round(float(efficiency[copier_index]), 6),
        "copier_penalty_pct": round(
            100.0 * (1.0 - float(efficiency[copier_index]) / max(float(np.mean(efficiency[honest_idxs])), 1e-12)),
            2,
        ),
    }
