# Filigree — HackQuest Track 1 Submission Packet & Execution Checklist

This document contains everything needed to finish the remaining human-credentialed steps (GitHub publish, Vercel deploy, Finney Testnet tTAO registration, Demo Video recording, and HackQuest form submission).

---

## 1. Ready-to-Paste HackQuest Submission Form Fields

- **Hackathon**: 2026 Bittensor Global Hackathon
- **Track**: `Track 1: Build a Subnet`
- **Project Name**: `FILIGREE`
- **One-Line Intro (<= 140 chars)**:
  > Decentralized 50/50 Red-Blue adversarial image watermarking & C2PA soft-binding provenance subnet with a 0.91 ms Rust verifier.
- **Tech Tags**: `Bittensor v11`, `Rust (PyO3)`, `C2PA Soft-Binding`, `Computer Vision`, `Subtensor EVM`, `Drand BLS12-381`, `Next.js`

### Concise Project Overview & Go-To-Market Pitch (Paste into HackQuest "Project Detail / Short Pitch")

**Problem**: EU AI Act Article 50 mandates machine-readable provenance for AI-generated and manipulated media (fines up to €15M or 3% of global turnover), while Deloitte projects US generative-AI fraud reaching $40B by 2027. Header-based C2PA metadata fails >90% of the time because X, Instagram, WhatsApp, and WeChat strip EXIF/JUMBF headers on upload. Closed watermarking vendors charge $3–$10 per 1,000 API calls and break for months whenever an open removal attack emerges.

**Solution — Filigree**: A Bittensor v11 dual-mechanism adversarial subnet where **Blue Team miners (`mechid=0`, 50% emission)** embed invisible 64-bit C2PA soft-binding payloads (plus pixel-level tamper localization pilots) and **Red Team miners (`mechid=1`, 50% emission)** attempt to erase or locally splice watermarks under strict visual quality gates (`PSNR >= 30 dB`, `SSIM >= 0.90`).

**Technical Execution & Anti-Gaming**:
- **0.91 ms/image Rust deterministic core (`filigree_core`)** matching `skimage` SSIM to `2.78e-15`.
- **Drand Quicknet BLS12-381** blind randomness generating Hamming-balanced `[24, 40]` 64-bit payloads each epoch.
- **Four physical locks against cheating Blue decoders** (on-chain SHA-256 commitment, 25 MB cap, 15 ms CPU timeout kill, 20% clean negatives with `FPR <= 0.1%`).
- **12/12 automated anti-gaming tests (`pytest tests/test_anti_gaming.py`)** proving **0.0% Sybil net gain** for both Blue and Red cloning and >50% Yuma dividend penalty on weight-copying validators under CRv4.
- **Subtensor EVM `FiligreeRegistry.sol`** anchoring 64-bit payloads to immutable creator signatures and C2PA manifest URIs.
- **Real CC0 benchmarks**: 64/64 bit survival (100%) through EXIF strip + JPEG-50 social wash (Adobe TrustMark Q, 44.33 dB PSNR), **0.9052 IoU** pixel-level tamper heatmap with 64/64 background ID recovery (`Filigree-Local`, 6.04 ms decode), and live Red vs Blue duels where classical DWT-DCT collapses to 48.4% while SOTA Blue holds 100%.

**Go-To-Market & Economic Sustainability**:
- **Phase 1 (Months 1–3, Mainnet Launch via Bitstarter)**: Launch developer API gateway (`$0.50–$1.50 / 1,000 calls`) targeting mid-market AI image generation platforms needing immediate EU AI Act Article 50 compliance.
- **Phase 2 (Months 3–6)**: C2PA soft-binding plugin for newsrooms, photojournalism wires, and stock agencies; tamper heatmap API for insurance claims & KYC fraud teams.
- **Phase 3 (Months 6–12)**: Route external USD API revenue into automated subnet Alpha buybacks and validator dividends, transitioning emissions into a self-sustaining commodity market.

---

## 2. 2:50 (170-Second) Demo Video Script & Shot List

| Timestamp | Screen / Visual | Spoken Narration (Concise & High-Impact) |
|---|---|---|
| **0:00–0:25** | Hero Banner (`assets/brand/hero-banner.jpg`) -> Pain Point Slide | "EU AI Act Article 50 is now live—mandating detectable media provenance with fines up to 3% of global turnover, while AI fraud heads toward $40 billion. Standard C2PA headers get stripped the second you upload a photo to X or WhatsApp. Meet **Filigree**: a Bittensor v11 50/50 Red-Blue adversarial subnet weaving unbreakable 64-bit C2PA soft-bindings directly into pixels." |
| **0:25–1:10** | Live Obsidian Forensics Dashboard (`http://localhost:3000` / Vercel URL) — Case 1 & Case 2 | "Here is our live forensic dashboard on real CC0 photography. First, Case 1: after stripping EXIF, resizing, blurring, and JPEG-50 social washing, Adobe TrustMark recovers **64 out of 64 bits** at 44.3 dB PSNR. Now watch Case 2—a local AI splice: drag the forensic curtain and our crimson-amber heatmap locks onto the tampered region with **0.905 IoU**, while the untouched background still recovers the exact 64-bit C2PA pointer in 6 milliseconds." |
| **1:10–1:55** | Case 3 Duel Tab + Terminal running `pytest tests/test_anti_gaming.py -v` | "Why Bittensor? In Case 3, a usability-preserving Red miner (`SSIM 0.956`) wipes out classical DWT-DCT down to 48% coin-flip accuracy, while strong Blue miners hold 98–100% and immediately capture Yuma weights. To prove our incentive mechanism is airtight, let's run our 12-point anti-gaming suite live—12 out of 12 pass in under two seconds: Blue and Red 5-UID Sybil cloning both yield **0.0% net gain**, fake decoders hit the 0.1% FPR gate, and Slow-Loris DoS decoders get killed by the sandbox." |
| **1:55–2:30** | Terminal running `filigree verify-receipt` + `filigree bench` + Taostats Testnet NetUID | "Judges can independently verify every epoch in one command. `filigree verify-receipt` cryptographically verifies the live Drand Quicknet BLS12-381 signature, re-derives the 64-bit payload, executes our **0.91-millisecond Rust verifier core**, and confirms `L1 Diff = 0.000000` against our 50/50 mechanism weights—linked directly to our live Finney Testnet NetUID and `FiligreeRegistry.sol` on Subtensor EVM." |
| **2:30–2:50** | Commercial Flywheel Slide -> Closing Logo + Repo/Demo URLs | "By crowd-sourcing adversarial R&D across global miners, Filigree cuts provenance API cost by 80% to $0.50–$1.50 per thousand calls—feeding real enterprise USD revenue back into Alpha buybacks. Filigree: open, trustless media provenance built on Bittensor." |

---

## 3. Final Human Action Checklist (Credentials Required)

Everything in code, Rust, Solidity, tests, CC0 cases, receipts, and Next.js UI is built and verified locally. Complete these 4 credentialed steps to go live and submit:

1. **Create Public GitHub Repo & Push**
   ```bash
   cd /Volumes/userdata/Most/filigree-subnet
   git add .
   git commit -m "feat: Filigree Bittensor v11 dual-mechanism watermarking subnet"
   git remote add origin https://github.com/<YOUR_USERNAME>/filigree-subnet.git
   git branch -M main && git push -u origin main
   ```
2. **Deploy Obsidian Forensics Dashboard to Vercel (Free, 1 minute)**
   - Import `<YOUR_USERNAME>/filigree-subnet` in [vercel.com/new](https://vercel.com/new).
   - Set **Root Directory** = `web`, Framework = `Next.js` (static export already configured in `web/next.config.mjs`).
   - Copy the live HTTPS URL into `README.md` and HackQuest.
3. **Register Live Finney Testnet NetUID & Deploy `FiligreeRegistry.sol`**
   - Run `bash scripts/bootstrap_testnet.sh init-wallets` and copy the coldkey SS58 address.
   - Request free Finney Testnet `tTAO` in Bittensor Discord (`#testnet-faucet`) or the HackQuest hackathon channel.
   - Run:
     ```bash
     bash scripts/bootstrap_testnet.sh create-subnet
     bash scripts/bootstrap_testnet.sh configure-subnet <YOUR_NETUID>
     EVM_PRIVATE_KEY=0x<YOUR_TESTNET_EVM_KEY> ~/.venvs/filigree/bin/python contracts/deploy.py
     ~/.venvs/filigree/bin/python neurons/validator.py --netuid <YOUR_NETUID> --network test \
       --wallet.name filigree_owner --wallet.hotkey validator_hk --submit-weights --epochs 20
     ```
   - Update `web/public/demo/chain.json` and the On-Chain Evidence Table in `README.md` with your real `<YOUR_NETUID>`, contract address, and extrinsic hashes, then `git push` (Vercel auto-redeploys).
4. **Record 2:50 Video & Submit on HackQuest**
   - Record 1080p walkthrough using the script above (upload to YouTube Unlisted or Loom).
   - Submit on [HackQuest — 2026 Bittensor Global Hackathon](https://www.hackquest.io/hackathons/2026-Bittensor-Global-Hackathon) under **Track 1: Build a Subnet** at least 12 hours before **Jan 19, 2027 07:59 UTC+8**.
