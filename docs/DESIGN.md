# Filigree — Engineering Design & Interface Contracts (internal, for builders)

Filigree is a Bittensor subnet (Track 1, 2026 Bittensor Global Hackathon) with **two incentive
mechanisms** on one netuid:

* **mechid 0 — Blue (watermark makers):** embed an invisible 64-bit payload into images that
  survives distortions / adversarial removal, at high fidelity, with a low false-positive rate,
  optionally with pixel-level tamper localization.
* **mechid 1 — Red (watermark breakers):** remove/forge watermarks while keeping the image usable.

The 64-bit payload is a C2PA *soft-binding* pointer into an on-chain registry
(`contracts/FiligreeRegistry.sol` on Subtensor EVM testnet).

## Non-negotiable honesty rules (apply to every component)

1. **Never fabricate results.** Every number in README / UI / receipts / video must come from a
   real run of code in this repo. The original plan contains *target* numbers (e.g. "PSNR 42.3 dB",
   "51.6%", "96.9%", "IoU ≥ 0.75", "1.18 ms") — treat them as hypotheses, measure, and report
   what is actually measured. If a target is missed, say so.
2. Never invent tx hashes, netuids, contract addresses. Placeholders must be obviously
   placeholders (`<NETUID>`), and must be filled only from real chain output.
3. Tests must test real behaviour (no `assert True`, no hard-coded expected outputs that bypass
   the logic under test).
4. Only use images whose license is CC0 / public domain; record source URL + license in
   `demo/ATTRIBUTION.md`.

## Environment notes (this machine)

* Repo lives on an **exFAT** volume: no symlinks, macOS creates `._*` AppleDouble files (gitignored).
  - Python venv: `~/.venvs/filigree` (Python 3.11). Use `UV_PROJECT_ENVIRONMENT=$HOME/.venvs/filigree uv run ...`
    or call `~/.venvs/filigree/bin/python` directly. Do **not** create `.venv` inside the repo.
  - Node: `npm install --no-bin-links` (symlinks unsupported); run tools via
    `node node_modules/<pkg>/.../bin.js`.
  - Rust toolchain: `~/.local/rust/bin` (add to PATH). Set `CARGO_TARGET_DIR=$HOME/.cache/filigree-target`.
* Network goes through an HTTPS proxy with a custom CA; `SSL_CERT_FILE`, `REQUESTS_CA_BUNDLE`,
  `NODE_EXTRA_CA_CERTS`, `PIP_CERT` are already set in the environment — just use them.
* Apple M4, 16 GB RAM, no CUDA (CPU or MPS for torch).
* Bittensor SDK installed is **v11 (11.3.17)** — the API differs a lot from v9/v10 (no Axon/Dendrite/
  Synapse classes; intents like `bt.SetWeights(netuid, uids, weights, mechid=...)`,
  `bt.SetMechanismCount`, `bt.SetChannelCommitment`, `bt.ServeAxon`). Machine-readable docs:
  https://docs.learnbittensor.org/llms.txt and `btcli tools`.

## Repository layout & ownership

```
filigree-subnet/
  pyproject.toml              # coordinator owns; ask coordinator to add deps
  core/                       # [core]   Rust crate `filigree-core` (PyO3/maturin) -> module `filigree_core`
  filigree/
    metrics.py                # [core]   public metric API (Rust fast path + identical numpy fallback)
    imageio.py                # [core]   load/save/encode helpers (PNG bytes <-> uint8 HxWx3)
    attacks.py                # [ml]     WAVES-style distortions + red baselines
    watermarkers/             # [ml]     blue baselines: dwtdct.py, trustmark_wm.py, wam_wm.py, base.py
    payload.py                # [mech]   drand fetch/verify, 64-bit payload derivation, seeds
    scoring.py                # [mech]   blue/red formulas (exact spec below)
    antigaming.py             # [mech]   fingerprints, sybil clustering, novelty, gates
    sandbox.py                # [mech]   decoder sandbox: hash-pinned decoder bundles, subprocess, timeout
    protocol.py               # [mech]   wire messages (pydantic) for Blue/Red requests/responses
    transport.py              # [chain]  signed HTTP axon (FastAPI) + client, sr25519 hotkey signatures
    chain.py                  # [chain]  bittensor v11 wrapper: metagraph, set weights per mechid, commitments
    evm.py                    # [contract] FiligreeRegistry client (web3)
    receipts.py               # [mech]   receipt schema, write, deterministic replay
    epoch.py                  # [mech]   one validator round, pure function of (seed, miner outputs)
    cli.py                    # [mech]   `filigree` CLI: demo, epoch-local, verify-receipt, bench
  neurons/validator.py, miner_blue.py, miner_red.py   # [chain]+[mech]
  contracts/                  # [contract] FiligreeRegistry.sol, compile/deploy/anchor scripts, ABI
  tests/                      # [mech] test_anti_gaming.py (12 tests T01–T12) + unit tests per owner
  demo/                       # [ml]     CC0 images, generated case artifacts, ATTRIBUTION.md
  web/                        # [web]    Next.js dashboard (static export)
  receipts/                   # generated epoch receipts (JSON) — real runs only
  scripts/                    # testnet bootstrap scripts [chain]
  assets/brand/               # logo, ui-concept, hero banner (given by user)
```

## Shared conventions

* Images in the protocol: **RGB uint8 numpy arrays, shape (H, W, 3)**; on the wire as PNG bytes
  base64. Protocol rounds use 256×256 tiles; demos may use larger images.
* Payload: `L = 64` bits, numpy `uint8` array of 0/1, MSB-first when shown as hex `0x9F4A2C81...`.
* Decoder output contract (every blue watermarker):
  `decode(img) -> DecodeResult(bits: np.ndarray[uint8, 64], detected: bool, confidence: float, mask: Optional[np.ndarray[float32, HxW] in [0,1]])`
  where `mask[y,x]` = probability that pixel is *watermarked/authentic* (WAM-style). Tamper map = `1 - mask`.
* Encoder contract: `embed(img, bits) -> img_wm` (same shape, uint8).
* Watermarker base class (`filigree/watermarkers/base.py`):
  ```python
  class Watermarker(Protocol):
      name: str              # "dwtdct" | "trustmark" | "wam"
      payload_bits: int      # native capacity actually carried (must be honest; 64 for full support)
      def embed(self, img: np.ndarray, bits: np.ndarray) -> np.ndarray: ...
      def decode(self, img: np.ndarray) -> DecodeResult: ...
      def bundle_hash(self) -> str:   # sha256 hex over decoder code+weights (what miners commit on chain)
  ```
  If a model carries fewer than 64 bits natively, the unfilled bits are decoded as deterministic
  zeros AND this must be visible in `payload_bits`; scoring counts all 64 bits (so a 32-bit
  model is honestly penalized), unless a documented scheme carries 64 bits.

### Metrics API (`filigree/metrics.py`) — deterministic, same results Rust vs numpy (|Δ| < 1e-6)

```python
psnr(a: np.ndarray, b: np.ndarray) -> float          # uint8 RGB, MAX=255, inf -> capped at 100.0
ssim(a, b) -> float                                  # on BT.601 luma; Gaussian window 11x11 σ=1.5, K1=.01, K2=.03 (Wang 2004), 'valid' region mean
                                                     # must agree with skimage.metrics.structural_similarity(gaussian_weights=True, sigma=1.5, use_sample_covariance=False, data_range=255) to 1e-4
bit_accuracy(true_bits, pred_bits) -> float          # fraction equal
ber(true_bits, pred_bits) -> float                   # 1 - bit_accuracy
hamming(a_bits, b_bits) -> int
iou(mask_pred_bool, mask_true_bool) -> float         # 1.0 if both empty
sha256_hex(data: bytes) -> str
lpips(a, b) -> float                                 # perceptual; may be slow / optional (torch or onnx); returns None if unavailable
backend() -> str                                     # "rust" | "numpy"
```

### Scoring spec (`filigree/scoring.py`) — from the plan, implement exactly, constants in one place

Blue (mechid 0), per miner i:
```
Gate_Quality = PSNR(I_orig,I_wm) >= 38.0 and SSIM >= 0.96 and (LPIPS <= 0.05 if LPIPS available)
Gate_FPR     = FPR_on_clean_negatives <= 0.001
Gate_Latency = decode_ms_cpu <= 15.0   (measured per image, median)  # configurable; see note
if not all gates: score = 0
BitAcc_norm  = max(0, (BitAcc - 0.5)/0.5)
R_waves      = mean BitAcc_norm over WAVES distortions {jpeg50, crop30 (keep 70% area? spec: 30% crop), gaussian_blur, resize, color_jitter}
R_adv        = sum_j w_red(j)*BitAcc_norm(i,j) / sum_j w_red(j)  (w_red = previous-epoch red scores; uniform if none; if no red attacks → R_adv = R_waves)
L_tamper     = IoU(pred tamper mask, true tamper mask) or 0 if no localization
Q_bonus      = clip((PSNR-38)/10, 0, 1)
score_blue   = 0.35 R_waves + 0.40 R_adv + 0.15 L_tamper + 0.10 Q_bonus
```
Red (mechid 1), per miner j:
```
Gate_Usable  = PSNR(I_wm,I_atk) >= 30 and SSIM >= 0.90 and (LPIPS <= 0.12 if available)
Efficacy(j,i)= max(0, BitAcc_norm_clean(i) - BitAcc_norm_after_atk(i,j))
w_blue(i)    ∝ score_blue(i)^2 (previous epoch; uniform if none)
Stealth(j)   = clip((SSIM-0.90)/0.10, 0, 1)
Novelty(j)   = 1 - max cosine_sim(delta_j, delta_k for k committed earlier)  (delta = I_atk - I_wm, float)
score_red    = Novelty * (0.75 * Σ_i w_blue(i) Efficacy(j,i) / Σ w_blue + 0.25 * Stealth)
```
Sybil: blue outputs clustered by fingerprint (identical/near-identical watermarked residuals);
a cluster's total reward = the single best member's reward, split evenly → net Sybil gain 0.
Weights per mechanism = scores normalized to sum 1 (all-zero → no weights set / burn to owner per SDK).

### Payload derivation (`filigree/payload.py`)
Drand **quicknet** (`https://api.drand.sh/52db9ba70e0cc0f6eaf7803dd07447a1f5477735fd3f661792ba94600c84e971/public/<round>`),
seed = sha256(randomness_bytes || netuid || epoch || miner_hotkey) → 64-bit payload; resample
(counter) until Hamming weight ∈ [24, 40]. Same seed also derives image choice, crop, distortion
parameters, negative-sample indices (20%). Optional BLS signature verification (py_ecc) in verify-receipt.

### Receipt (`receipts/testnet_epoch_XXX.json`)
Contains: schema version, netuid, network, block, drand round+randomness(+signature), per-miner
{uid, hotkey, mechid, decoder bundle hash, payload hex, image sha256s, metrics, gates, score},
weights per mechid (float + u16), tx/extrinsic hashes, code git commit, metrics backend.
`filigree verify-receipt receipts/x.json [--check-chain]` recomputes scores & weights from the
recorded metrics (and, if artifact images are present, recomputes the metrics themselves) and
reports L1 diff; with `--check-chain` compares to on-chain weights/commitments.

### Demo artifact format consumed by the web UI (`web/public/demo/<case_id>/case.json`)
```json
{
  "id": "social-wash", "title": "...", "license": "CC0 / Public Domain", "source_url": "...",
  "images": {"original": "original.jpg", "watermarked": "watermarked.png", "attacked": "attacked.jpg",
             "tamper_heatmap": "heatmap.png", "residual": "residual.png"},
  "payload_hex": "0x....", "decoded_hex": "0x....", "bits_true": "0101...", "bits_decoded": "0101...",
  "metrics": {"psnr": 0.0, "ssim": 0.0, "lpips": null, "bit_accuracy": 0.0, "iou": null, "decode_ms": 0.0},
  "attack": {"name": "...", "params": {}},
  "watermarker": "trustmark", "generated_by": "filigree demo build-cases @ <git sha>", "generated_at": "ISO8601"
}
```
Plus `web/public/demo/arena.json` (per-miner scores across epochs) and
`web/public/demo/chain.json` (netuid / tx hashes — empty until real testnet run).
