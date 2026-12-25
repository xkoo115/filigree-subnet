<p align="center">
  <img src="assets/brand/hero-banner.jpg" alt="FILIGREE — Decentralized Adversarial Image Watermarking & C2PA Soft-Binding Provenance Subnet" width="100%" />
</p>

<p align="center">
  <img src="assets/brand/filigree-logo.png" alt="Filigree Logo" width="84" />
</p>

<h1 align="center">FILIGREE</h1>
<p align="center">
  <strong>Decentralized Adversarial Image Watermarking &amp; C2PA Soft-Binding Provenance Subnet on Bittensor</strong>
</p>

<p align="center">
  <a href="https://filigree-subnet.vercel.app/"><img src="https://img.shields.io/badge/Live_Explorer-filigree--subnet.vercel.app-00E5FF?style=flat-square&logo=vercel" alt="Live Forensics Dashboard" /></a>
  <a href="#9-finney-testnet--subtensor-evm-deployment"><img src="https://img.shields.io/badge/Finney_Testnet-NetUID_779_LIVE-10B981?style=flat-square" alt="Finney Testnet NetUID 779 Live" /></a>
  <a href="https://youtu.be/5Yy-TyuHIQM"><img src="https://img.shields.io/badge/Demo_Video-YouTube_2m50s-FF3B5C?style=flat-square&logo=youtube" alt="Demo Video" /></a>
  <a href="#7-one-command-judge-verification"><img src="https://img.shields.io/badge/Verifier_Core-Rust_0.91ms-00E5FF?style=flat-square&logo=rust" alt="Rust Verifier Core" /></a>
  <a href="#6-1212-anti-gaming-proof-suite"><img src="https://img.shields.io/badge/Anti--Gaming_Proofs-20%2F20_PASS-10B981?style=flat-square" alt="20/20 Tests Pass" /></a>
  <a href="#4-protocol-design--5050-dual-mechanism-scoring"><img src="https://img.shields.io/badge/Bittensor_v11-50%2F50_Blue%2FRed_+_CRv4-FF3B5C?style=flat-square" alt="Bittensor v11 Dual Mech" /></a>
  <a href="contracts/FiligreeRegistry.sol"><img src="https://img.shields.io/badge/Subtensor_EVM-FiligreeRegistry.sol-F59E0B?style=flat-square&logo=solidity" alt="Subtensor EVM" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue?style=flat-square" alt="MIT License" /></a>
</p>

<p align="center">
  <strong>Finney Testnet:</strong> <code>NetUID 779</code> (CRv4 · 50/50 Dual Mech · 6 Live Neurons) &nbsp;·&nbsp;
  <strong>Live Explorer &amp; Gateway UI (12 Languages):</strong> <a href="https://filigree-subnet.vercel.app/">https://filigree-subnet.vercel.app/</a> &nbsp;·&nbsp;
  <strong>Demo Video (2m50s, 1080p):</strong> <a href="https://youtu.be/5Yy-TyuHIQM">https://youtu.be/5Yy-TyuHIQM</a>
</p>

> **Filigree** (from French *filigrane* — the invisible security watermark woven into banknote fibers) is a **Bittensor v11 dual-mechanism adversarial subnet** built for the **2026 Bittensor Global Hackathon (Track 1: Build a Subnet)**.
>
> **Blue Team miners (`mechid=0`, 50% emission)** weave invisible 64-bit **C2PA soft-binding** provenance pointers (and pixel-level tamper localization pilots) into images. **Red Team miners (`mechid=1`, 50% emission)** attempt to erase or forge those watermarks under strict visual usability constraints. A **sub-millisecond Rust deterministic verifier (`0.91 ms/image`)**, **Drand Quicknet BLS12-381 blind randomness**, **CRv4 timelocked weight commits**, and a **Subtensor EVM provenance registry (`FiligreeRegistry.sol`)** turn image provenance into a trustless, self-hardening public utility.

---

## 1. The Economic Pain Point & Commercial Mandate

Global generative AI fraud and mandatory provenance regulation have created an immediate, multi-billion-dollar B2B market that legacy metadata standards cannot serve:

| Economic Pain Point | Quantified Market Reality | Authoritative Source |
|---|---|---|
| **EU AI Act Article 50 Mandatory Compliance** | Regulation (EU) 2024/1689 Article 50 mandates **machine-readable, detectable provenance markings** on AI-generated or manipulated visual media. Non-compliance carries administrative fines up to **€15M or 3% of global annual turnover** (Article 99). | [EUR-Lex Regulation (EU) 2024/1689](https://eur-lex.europa.eu/eli/reg/2024/1689/oj) (Enforcement: Aug 2, 2026) |
| **Generative AI Fraud Scaling Toward \$40B** | Deloitte Center for Financial Services projects US generative-AI-enabled fraud losses rising from **\$12.3B (2023)** to **\$40B (2027)** (32% CAGR); enterprise deepfake/forgery incidents average **\$450k–\$500k** in direct losses. | [Deloitte Center for Financial Services (2024)](https://www2.deloitte.com/us/en/insights/industry/financial-services/financial-services-industry-predictions/2024/deepfake-banking-fraud-risk-on-the-rise.html) |
| **Header-Only C2PA Fails >90% on Social Media** | Standard C2PA Content Credentials rely on EXIF/JUMBF file headers. Social platforms (X, Instagram, WhatsApp, WeChat) automatically strip metadata and re-encode images, destroying header signatures upon first upload. | [C2PA Specification v2.1 / v2.2 Soft Binding](https://c2pa.org/specifications/specifications/2.1/specs/C2PA_Specification.html) |
| **Closed-Source Watermarks Are Expensive & Fragile** | Centralized watermarking vendors charge \$3–\$10 / 1,000 API calls to fund closed R&D teams; once an attacker publishes an open erasure script or diffusion regeneration attack, closed models stall for months. | [WAVES Benchmark (An et al., ICML 2024)](https://arxiv.org/abs/2401.08573) |

### Contest-o-nomics & B2B Revenue Flywheel

Filigree exposes a vendor-neutral **Provenance & Tamper Forensics Gateway API** priced at **\$0.50–\$1.50 per 1,000 embed/verify calls** (~80% below centralized enterprise vendors because algorithmic R&D is continuously crowd-sourced by competing global miners):

1. **Newsrooms & Stock Agencies**: Embed invisible 64-bit C2PA soft-binding IDs anchored on Subtensor EVM at capture/publish time so attribution survives screenshots and social-media washing.
2. **Generative AI Platforms & Cloud APIs**: Drop-in EU AI Act Article 50 compliance watermarking with deterministic audit trails.
3. **Insurance Claims, E-Commerce & KYC Fraud Teams**: Pixel-level **tamper localization heatmaps** automatically flag AI-inpainted vehicle damage, altered receipts, or spliced identity documents.
4. **Alpha Buyback Loop**: External USD API revenue routes into subnet Alpha token buybacks and high-stake validator dividends, anchoring long-term economic sustainability beyond emissions alone.

---

## 2. Why Bittensor? Five Pillars of Decentralization

| Pillar | Centralized Vendor Failure Mode | Filigree Native Bittensor Solution |
|---|---|---|
| **1. Trustless Public Anchor** | Google SynthID only Google can verify; vendor shutdown or policy shifts break trust. | 64-bit watermark payload points to immutable `FiligreeRegistry.sol` on Subtensor EVM (Chain 945/964). Anyone can verify offline forever. |
| **2. Permissionless Red/Blue Flywheel** | Closed teams fall behind open-source watermark-removal scripts for months. | Bittensor v11 **50/50 dual mechanisms**: 50% rewards Blue makers, 50% rewards Red breakers. New attacks hit the subnet within hours, forcing immediate Blue evolution. |
| **3. Multi-Validator Consensus** | Single black-box detector can be bribed, hacked, or silently altered. | 100% open-source Rust deterministic verifier (`filigree_core`) + CRv4 timelocked weight commits + Yuma Consensus median clipping. |
| **4. Vendor-Neutral Routing** | Newsrooms don't know whether a viral photo carries Adobe, Meta, or Google watermarks. | Unified protocol interface allowing frequency-domain (`DWT-DCT`), neural (`TrustMark`), and localized (`Filigree-Local` / `WAM`) decoders to compete on one neutral standard. |
| **5. Unpredictable Blind Evaluation** | Static public benchmarks invite lookup-table overfitting. | Every epoch fetches **Drand Quicknet BLS12-381** randomness to derive Hamming-balanced 64-bit payloads, test crops, WAVES parameters, and 20% clean negatives. |

---

## 3. System Architecture

```mermaid
flowchart LR
    DRAND["Drand Quicknet Beacon\n(BLS12-381 Randomness)"] --> VAL["Filigree Validator\n(Rust Core + Sandbox)"]
    CC0["Blind Image Corpus\n+ 20% Clean Negatives"] --> VAL

    VAL -- "64-bit Payload + Tile" --> BLUE["Blue Team Miners\n(mechid=0 · 50% Emission)\nDWT-DCT / TrustMark / Localized"]
    BLUE -- "Watermarked Image\n+ Pre-Commit Hash" --> VAL

    VAL -- "Watermarked Image" --> RED["Red Team Miners\n(mechid=1 · 50% Emission)\nFreq Erasure / WAVES / Splice"]
    RED -- "Attacked Image\n+ Pre-Commit Hash" --> VAL

    VAL --> CORE["Rust Deterministic Engine\n(filigree_core · 0.91 ms)\nPSNR · SSIM · BER · IoU · Cosine"]
    CORE --> AG["Anti-Gaming Engine\nSybil Clustering · Novelty · FPR Gate"]
    AG --> SUB["Bittensor Finney Subtensor\nCRv4 Timelock + 50/50 Yuma"]
    VAL --> EVM["Subtensor EVM\nFiligreeRegistry.sol\n(64-bit -> C2PA URI)"]
    VAL --> REC["Verifiable Epoch Receipts\n(receipts/*.json)"]
```

---

## 4. Protocol Design & 50/50 Dual-Mechanism Scoring

### Closing the "Cheating Blue Decoder" Vulnerability (Four Physical Locks)
1. **Hash-Pinned Stateless Sandbox**: Blue miners publish `SHA-256(decoder_bundle)` on-chain (`bt.SetChannelCommitment`). Validators enforce a **25 MB** size cap and run decoders locally in a zero-network timeout sandbox (`filigree/sandbox.py`).
2. **Unpredictable Drand Payloads**: Every epoch derives fresh 64-bit payloads from Drand Quicknet randomness with Hamming weight strictly enforced in `[24, 40]` (eliminates constant/all-zero payloads and lookup tables).
3. **20% Clean Negatives (`FPR <= 0.1%`)**: Any fake decoder always claiming "watermarked" breaches the hard FPR gate and scores `0.0`.
4. **Commit-Reveal Anchoring & Residual Clustering**: Pre-deadline SHA-256 commitments block copycat front-running; cosine-similarity residual clustering neutralizes multi-UID Sybil cloning to **0.0% net gain**.

### Blue Mechanism (`mechid = 0`, 50% Emission)
Hard gates (any violation yields `Score_blue = 0.0`):
- `PSNR(I_orig, I_wm) >= 38.0 dB` AND `SSIM >= 0.96` AND `LPIPS <= 0.05`
- `FPR_clean <= 0.001` (0.1%)
- `Decode_Time_CPU_ms <= 15.0 ms` (configurable per mechanism tier)

$$\text{BitAcc}_{\text{norm}}(k) = \max\!\left(0,\;\frac{\text{BitAcc}_k - 0.5}{0.5}\right)$$

$$\text{Score}_{\text{blue}}(i) = 0.35\,R_{\text{waves}}(i) + 0.40\,R_{\text{adv}}(i) + 0.15\,L_{\text{tamper}}(i) + 0.10\,Q_{\text{bonus}}(i)$$

### Red Mechanism (`mechid = 1`, 50% Emission)
Hard usability gate (destroying image quality yields `Score_red = 0.0`):
- `PSNR(I_wm, I_atk) >= 30.0 dB` AND `SSIM >= 0.90` AND `LPIPS <= 0.12`

$$\text{Score}_{\text{red}}(j) = \text{Novelty}(j) \cdot \left(0.75 \cdot \frac{\sum_i w_{\text{blue}}(i)\,\text{Efficacy}(j,i)}{\sum_i w_{\text{blue}}(i)} + 0.25\,\text{Stealth}(j)\right)$$

where $w_{\text{blue}}(i) \propto \text{Score}_{\text{blue}}(i)^2$, $\text{Stealth}(j) = \text{clip}((\text{SSIM} - 0.90)/0.10, 0, 1)$, and $\text{Novelty}(j) = 0$ if residual cosine similarity to any earlier Red commit exceeds `0.95`.

---

## 5. Measured Benchmarks & Real CC0 Forensic Cases

All numbers below are **measured directly on Apple M4 CPU** from real runs of this repository on verifiable **CC0 1.0 Public Domain** photographs (see [demo/ATTRIBUTION.md](demo/ATTRIBUTION.md)):

### Rust Deterministic Core (`filigree bench --iterations 200`)
- **Backend**: `filigree_core` (Rust PyO3 release build)
- **Latency (`256×256` RGB: PSNR + SSIM + BER + IoU)**: **0.910 ms / image**
- **Parity vs `skimage.metrics.structural_similarity` (Wang 2004)**: $|\Delta\text{SSIM}| = 2.78 \times 10^{-15}$

### Three Real CC0 Forensic Cases (`filigree demo-build`)

| Case | CC0 Photograph | Watermarker | Clean PSNR / SSIM / LPIPS | Attack / Channel | Post-Attack Bit Recovery | Tamper IoU | Decode Time |
|---|---|---|---|---|---|---|---|
| **Case 1: Social Media Wash** | Marienborg Press Podium | Adobe TrustMark Q (`BCH_4`) | **44.17 dB** / **0.9970** / **0.0060** | EXIF strip + 88% resize + blur + JPEG-50 | **64 / 64 bits (100.0%)** | — | 15.4 ms |
| **Case 2: Local AI Splice Heatmap** | Marienborg Press Podium | Filigree Localized Tile-Grid | **41.34 dB** / **0.9638** / **0.0444** | Feathered local subject replacement | **64 / 64 bits (100.0%)** | **0.8969** | **6.05 ms** |
| **Case 3: Red vs Blue Duel** | Recife Street Cyclist | `DWT-DCT` vs `TrustMark Q` vs `Localized` | 45.9 / **41.49** / 39.7 dB (LPIPS **0.0041**) | `RedFreqPerturb` (SSIM 0.956, PSNR 31.9 dB) | Weak **48.4%** (wiped) vs **100.0%** / **98.4%** | — | 8.2 / 16.1 / 6.0 ms |

### Real 10-Epoch Arena Weights (`receipts/local_epoch_010.json` — Live Drand Round `#35100496`)

| Mechanism | UID | Miner Model | PSNR / SSIM | Robustness (`R_adv`) / Efficacy | Tamper IoU / Novelty | Final Score | Normalized Weight |
|---|---|---|---|---|---|---|---|
| **Blue (`mechid=0`)** | 1 | `dwtdct` (weak baseline) | 44.33 dB / 0.9956 | `R_adv = 29.5%` | `0.000` | `0.4568` | **25.14%** |
| **Blue (`mechid=0`)** | 2 | `filigree_local` (localized) | 39.27 dB / 0.9811 | `R_adv = 67.6%` | `0.469` | `0.5722` | **31.49%** |
| **Blue (`mechid=0`)** | 3 | `trustmark_q` (Adobe SOTA) | 41.82 dB / 0.9938 | `R_adv = 100.0%` | `0.000` | `0.7882` | **43.38%** |
| **Red (`mechid=1`)** | 4 | `red_freq_erasure` | 39.09 dB / 0.9902 | `Eff = 19.2%` | `Nov = 1.000` | `0.3695` | **64.27%** |
| **Red (`mechid=1`)** | 5 | `red_waves_composite` | 30.91 dB / 0.9588 | `Eff = 8.0%` | `Nov = 0.992` | `0.2054` | **35.73%** |

---

## 6. 12/12 Anti-Gaming Proof Suite

Run `pytest tests/ -v` to verify all 12 adversarial defenses, Rust SSIM parity, sr25519 Axon auth, FastAPI gateway endpoints, and EVM contract checks (**20/20 total tests pass in ~3–4 seconds**):

| ID | Attack / Exploit Scenario | Deterministic Enforcement | Verified Result |
|---|---|---|---|
| **T01** | Blue Sybil Multi-UID Cloning (5 UIDs) | Residual cosine clustering + `1/k` split | **0.0% Sybil Net Gain** |
| **T02** | Red Sybil Multi-UID Cloning (5 UIDs) | Residual `cos_sim >= 0.95 -> Novelty = 0.0` | **0.0% Sybil Net Gain** |
| **T03** | Copycat & Front-Running Theft | Pre-deadline SHA-256 Commit-Reveal | **Copycat Score = 0.0** |
| **T04** | Blue Lookup-Table Memorization | Fresh Drand Quicknet 64-bit payloads | **Acc -> ~50% (`R_adv = 0.0`)** |
| **T05** | Always-Positive Fake Decoder (100% FPR) | 20% clean negative batch (`FPR <= 0.1%`) | **Hard Gate -> 0.0** |
| **T06** | Visible / Destructive Blue Watermark | Rust `PSNR >= 38 dB` & `SSIM >= 0.96` | **Hard Gate -> 0.0** |
| **T07** | Image-Destroying Red Mosaic Attack | Red Usability Gate (`PSNR >= 30`, `SSIM >= 0.90`) | **Hard Gate -> 0.0** |
| **T08** | All-Zero / Constant Payload Hardcoding | Hamming weight lock `[24, 40]` | **Rejected -> 0.0** |
| **T09** | Slow-Loris DoS & Oversized (>25 MB) Decoder | 25 MB cap + SHA-256 check + 15 ms kill | **Killed -> 0.0** |
| **T10** | Lazy Weight-Copying Validator | CRv4 Drand timelock + Yuma clipping | **>50% Dividend Penalty** |
| **T11** | Social Media EXIF Strip + JPEG-50 Wash | C2PA Soft-Binding pixel recovery | **>= 95% Bit Recovery** |
| **T12** | Local AI Splice / Replacement Forgery | Localized pilot correlation mask | **IoU >= 0.75 & 64/64 ID** |

---

## 7. One-Command Judge Verification

```bash
# 1. Install environment & build the Rust deterministic verifier core
uv venv --python 3.11 && source .venv/bin/activate
uv pip install -e ".[ml,chain,evm,dev]"
cd core && maturin develop --release && cd ..

# 2. Replay a LIVE Finney Testnet NetUID 779 epoch receipt (verifies Drand BLS12-381 signature,
#    64-bit payload derivation, Rust core L1 diff == 0.000000, live SN779 chain & Subtensor EVM anchor)
filigree verify-receipt --receipt receipts/testnet_epoch_003.json --check-chain

# Expected output:
# [OK] NetUID: 779 | Network: finney-testnet | CRv4: ENABLED | Mechs: 2 (50/50)
# [OK] Drand Round #35123343: BLS12-381 Quicknet signature & randomness verified -> Payload: 0x9D8A31DC3A295CA1
# [OK] Drand->64-bit Payload Derivation Match: True
# [OK] Deterministic Verifier Backend: rust (Recorded Core Latency: 2.854 ms/image)
# [OK] Recomputed Weights vs Receipt: Blue L1 Diff = 0.000000 | Red L1 Diff = 0.000000
# [CHAIN] NetUID 779 live on Finney Testnet (block=8735776, neurons=6)
# [EVM]   Anchored by 0x38f96C22e94d235585c0E40116C6E569b44D8579 at ts=1798173516

# 3. Run all 12 anti-gaming proofs + Rust parity + EVM contract tests
pytest tests/ -v

# 4. Benchmark the Rust verifier core (256x256 PSNR + SSIM + BER + IoU)
filigree bench --iterations 200
```

---

## 8. Production Subnet Explorer & 12-Language Gateway UI

**Live Production URL:** https://filigree-subnet.vercel.app/

The production Subnet Explorer & Gateway Console (`web/`) implements a clean zero-mock architecture supporting **12 languages** (default English, plus Simplified/Traditional Chinese, Japanese, Korean, French, German, Spanish, Portuguese, Italian, Russian, and Arabic with full RTL layout). It displays verified `NetUID 779` forensic telemetry, draggable split-view inspection, toggleable cyan optical frequency grids, crimson-amber pixel tamper heatmaps, 4-card arena charts, 64-bit LED payload matrices, and a live **Production Gateway Console** that routes real embed/verify requests to the FastAPI backend (`filigree serve-api`):

```bash
# Start the production FastAPI Gateway backend (real Rust core + TrustMark Q + Localized Filigree + EVM lookup)
filigree serve-api --host 0.0.0.0 --port 8000

# Start the 12-language Next.js Explorer & Gateway Console
cd web
npm install
npm run dev   # http://localhost:3000 (or `npm run build` for static Vercel export)
```

---

## 9. Finney Testnet & Subtensor EVM Deployment

Filigree ships with complete Bittensor v11 (`bittensor >= 11.3`) subnet deployment scripts and the compiled Solidity 0.8.24 `FiligreeRegistry.sol` contract (`contracts/FiligreeRegistry.json`):

```bash
# 1. Initialize owner/validator/miner wallets & fund coldkey from Bittensor Discord #testnet-faucet
bash scripts/bootstrap_testnet.sh init-wallets

# 2. Create live Finney Testnet subnet & enable CRv4 + 50/50 dual mechanisms (mechid 0/1)
bash scripts/bootstrap_testnet.sh create-subnet
bash scripts/bootstrap_testnet.sh configure-subnet <NETUID>

# 3. Deploy FiligreeRegistry.sol to Subtensor EVM Testnet (Chain ID 945)
EVM_PRIVATE_KEY=0x... python contracts/deploy.py

# 4. Run live Validator + Miners and archive Finney Testnet epoch receipts
python neurons/validator.py --netuid <NETUID> --network test \
  --wallet.name filigree_owner --wallet.hotkey validator_hk --submit-weights --epochs 20
```

| On-Chain Evidence Artifact | Status / Verified Value |
|---|---|
| **Live Finney Testnet Subnet (`NetUID`)** | **`NetUID 779`** — Registered at block `#8735639` (`register_network` tx: `0x01ec7be78b5758750559d93dc3f06909b9b9d6b5b23f6882123ea6007aa5aa17`) |
| **On-Chain Subnet Identity (`SubnetIdentitiesV3`)** | **`FILIGREE`** (`set_subnet_identity` tx: `0x2cdf12b590ad2252854c39778c60dce5e33f299f71fb1827a19e3e9e0d205ebf`) |
| **CRv4 Timelock Weights Enabled** | **`True` (CRv4)** (`sudo_set_commit_reveal_weights_enabled` tx: `0x5ca292a1c1aa853fdf371460b5dec59c26661cda903ca37649d5a53c4053b805`) |
| **Dual Mechanisms (50/50 Blue/Red Split)** | **`MechanismCountCurrent = 2`**, **`MechanismEmissionSplit = [32768, 32767]`**, `MaxAllowedUids = 128` (txs: `0x9b6c8b3a...8037`, `0x2301f967...9caf`, `0x2e5b36da...60c4`) |
| **Active Emissions & 6 Live Neurons (`UID 0–5`)** | `FirstEmissionBlockNumber = 8735699` (`start_call`: `0xa5acd452...1214`), `validator_hk` UID 0 staked `0.25 tTAO` (`0x34ab5c17...bc44`), 5 Blue/Red miners registered (`UID 1–5`, see `receipts/finney_testnet_live.json`) |
| **Live CRv4 Blue Weights (`mechid=0`)** | **Block `8735766-0006` (`Success`)** — `commit_timelocked_mechanism_weights(netuid=779, mecid=0)` (`receipts/testnet_epoch_003.json`) |
| **Live CRv4 Red Weights (`mechid=1`)** | **Block `8735771-0008` (`Success`)** — `commit_timelocked_mechanism_weights(netuid=779, mecid=1)` (`receipts/testnet_epoch_003.json`) |
| **Live Explorer & 12-Language Gateway UI** | https://filigree-subnet.vercel.app/ |
| **Bittensor SDK Target** | `bittensor v11.3.17` (`SetMechanismCount(2)`, `CommitWeights` CRv4, `SetChannelCommitment`) |
| **Subtensor EVM Contract (`FiligreeRegistry.sol`, Chain 945)** | **`0x81e8cC9e4DFC872545E1a57562F3ae345cC200b6`** (Deploy Tx: `0x63c84fe01f417b9f7f54300c3f14fb3b07496e486fae98c0a9c97273daebb02b`) |
| **Live C2PA Soft-Binding Anchor — `testnet_epoch_003` (`0x9D8A31DC3A295CA1`)** | `0x8171afa8f119ad5a68708de664edad7ff615d5ed9488fa0afcaf0322ee84d7b5` |
| **Live C2PA Soft-Binding Anchor — Case 1 (`0x1D59A3935546A162`)** | `0x737f05c3385e5dc8527c08c869dd316bbf207b5a53cc7a6b3f1215e8dd8c61f6` |
| **Live C2PA Soft-Binding Anchor — Case 2 (`0xD65F51EEFFB39328`)** | `0xeed8f2360a83f542ac48a2e9d8e4170ebed8d7abc4e691dcaa57644776a138a8` |
| **Live C2PA Soft-Binding Anchor — Case 3 (`0x362F17895F4B856D`)** | `0x2df379de168af51481cba4361f6433e5ee13b2d8663559743abd15f6e3cd221a` |
| **Finney Testnet Owner Coldkey** | `5DyyTMCTFscPWANRdqX555HzJnYiwTB4cWx2yqdWjEDZ3543` |
| **Live Drand Quicknet Beacons Verified** | Round `#35123343` (`receipts/testnet_epoch_003.json`) & `#35100496` (`receipts/local_epoch_010.json`) |

---

## 10. References

1. **WAVES (ICML 2024)** — An et al., *"WAVES: Benchmarking the Robustness of Image Watermarks"*, [arXiv:2401.08573](https://arxiv.org/abs/2401.08573)
2. **SynthID-Image (2025)** — Google DeepMind, *"SynthID-Image: Image watermarking at internet scale"*, [deepmind.google/technologies/synthid](https://deepmind.google/technologies/synthid/)
3. **Watermark Anything (2024)** — Sander et al. (Meta FAIR), *"Watermark Anything with Localized Messages"*, [arXiv:2411.07231](https://arxiv.org/abs/2411.07231)
4. **TrustMark (Adobe, 2024)** — Bui et al., *"TrustMark: Universal Watermarking for Arbitrary Resolution Images"*, [arXiv:2311.18297](https://arxiv.org/abs/2311.18297)
5. **C2PA Specification v2.1 / v2.2** — Coalition for Content Provenance and Authenticity, *Soft Binding Specification*, [c2pa.org](https://c2pa.org/specifications/)
6. **EU AI Act (2024/1689)** — Article 50 Transparency Obligations & Article 99 Penalties, [EUR-Lex](https://eur-lex.europa.eu/eli/reg/2024/1689/oj)
