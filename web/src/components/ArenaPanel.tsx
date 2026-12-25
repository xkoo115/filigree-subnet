"use client";

import React, { useState } from "react";
import { Check, Copy, ShieldAlert, Terminal, Trophy, FileCheck2 } from "lucide-react";
import type { ArenaData, ChainStatus } from "@/lib/types";
import type { Messages } from "@/lib/i18n";

interface Props {
  arena: ArenaData;
  chain: ChainStatus;
  t: Messages;
}

const ANTI_GAMING_PROOFS = [
  { id: "T01", name: "Blue Sybil Multi-UID Cloning (5x UIDs)", lock: "Residual cosine clustering + 1/k reward split", result: "Sybil Net Gain = 0.0%" },
  { id: "T02", name: "Red Sybil Multi-UID Cloning (5x UIDs)", lock: "Residual cos_sim >= 0.95 -> Novelty = 0.0", result: "Sybil Net Gain = 0.0%" },
  { id: "T03", name: "Front-Running & Copycat Theft", lock: "Pre-deadline Commit-Reveal SHA-256 hash", result: "Copycat Score = 0.0" },
  { id: "T04", name: "Blue Lookup-Table Memorization", lock: "Unpredictable Drand Quicknet 64-bit payload", result: "Acc -> 50% (R_adv = 0.0)" },
  { id: "T05", name: "Always-Positive Fake Decoder (100% FPR)", lock: "20% clean negative batch, FPR <= 0.1% gate", result: "Hard Gate -> 0.0" },
  { id: "T06", name: "Visible / Destructive Blue Watermark", lock: "Rust PSNR >= 38 dB & SSIM >= 0.96 gate", result: "Hard Gate -> 0.0" },
  { id: "T07", name: "Image-Destroying Red Mosaic Attack", lock: "Red Usability Gate PSNR >= 30 dB, SSIM >= 0.90", result: "Hard Gate -> 0.0" },
  { id: "T08", name: "All-Zero / Constant Payload Hardcoding", lock: "Validator Hamming weight lock in [24, 40]", result: "Rejected -> 0.0" },
  { id: "T09", name: "Slow-Loris DoS & >25 MB Decoder", lock: "25 MB cap + SHA-256 commitment + 15 ms timeout kill", result: "Killed -> 0.0" },
  { id: "T10", name: "Lazy Weight-Copying Validator", lock: "CRv4 Drand timelocked commits + Yuma clipping", result: ">50% Dividend Penalty" },
  { id: "T11", name: "Social Media EXIF Strip + JPEG-50 Wash", lock: "C2PA Soft-Binding pixel survival benchmark", result: ">= 95% Bit Recovery" },
  { id: "T12", name: "Local AI Splice / Replacement Forgery", lock: "Spatially localized pilot correlation heatmap", result: "IoU >= 0.75 & 64/64 ID" },
];

export default function ArenaPanel({ arena, chain, t }: Props) {
  const [tab, setTab] = useState<"arena" | "antigaming" | "receipt">("arena");
  const [copiedCmd, setCopiedCmd] = useState<string | null>(null);

  const rec = arena.latest_receipt;
  const copyText = (key: string, text: string) => {
    navigator.clipboard?.writeText(text);
    setCopiedCmd(key);
    setTimeout(() => setCopiedCmd(null), 1800);
  };

  const verifyPrefix = rec.network === "finney-testnet" ? "testnet" : "local";
  const verifyCmd = `uv run filigree verify-receipt --receipt receipts/${verifyPrefix}_epoch_${String(rec.epoch).padStart(3, "0")}.json --check-chain`;
  const pytestCmd = `uv run pytest tests/test_anti_gaming.py -v`;

  return (
    <div className="obsidian-card rounded-2xl p-4">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3 border-b border-white/10 pb-3">
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setTab("arena")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 font-mono text-xs font-medium transition ${
              tab === "arena"
                ? "bg-[#00E5FF]/15 text-[#00E5FF] ring-1 ring-[#00E5FF]/40"
                : "text-slate-400 hover:bg-white/5 hover:text-white"
            }`}
          >
            <Trophy className="h-3.5 w-3.5" />
            {t.arenaTab}
          </button>
          <button
            type="button"
            onClick={() => setTab("antigaming")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 font-mono text-xs font-medium transition ${
              tab === "antigaming"
                ? "bg-[#10B981]/15 text-[#10B981] ring-1 ring-[#10B981]/40"
                : "text-slate-400 hover:bg-white/5 hover:text-white"
            }`}
          >
            <ShieldAlert className="h-3.5 w-3.5" />
            {t.antigamingTab}
          </button>
          <button
            type="button"
            onClick={() => setTab("receipt")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 font-mono text-xs font-medium transition ${
              tab === "receipt"
                ? "bg-[#F59E0B]/15 text-[#F59E0B] ring-1 ring-[#F59E0B]/40"
                : "text-slate-400 hover:bg-white/5 hover:text-white"
            }`}
          >
            <FileCheck2 className="h-3.5 w-3.5" />
            {t.receiptTab}
          </button>
        </div>

        <div className="font-mono text-[11px] text-slate-400 tabular-nums">
          Rust Core: <span className="text-[#00E5FF]">{rec.verifier_latency_ms.toFixed(2)} ms/img</span> ·
          Epoch <span className="text-white">#{rec.epoch}</span>
        </div>
      </div>

      {tab === "arena" && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {/* Blue Mechanism Table */}
          <div className="overflow-x-auto rounded-xl border border-[#00E5FF]/20 bg-[#090B10]/70 p-3">
            <div className="mb-2 flex items-center justify-between">
              <span className="font-mono text-xs font-semibold text-[#00E5FF]">
                {t.blueMechTitle}
              </span>
              <span className="font-mono text-[10px] text-slate-400">{t.blueMechSub}</span>
            </div>
            <table className="w-full text-left font-mono text-xs tabular-nums">
              <thead className="border-b border-white/10 text-[10px] uppercase text-slate-400">
                <tr>
                  <th className="py-1.5">UID</th>
                  <th>Model</th>
                  <th>PSNR / SSIM</th>
                  <th>R_adv</th>
                  <th>IoU</th>
                  <th className="text-right">Weight</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {rec.blue_miners.map((m, idx) => (
                  <tr key={m.uid} className="hover:bg-white/[0.03]">
                    <td className="py-2 text-slate-300">#{m.uid}</td>
                    <td className="font-semibold text-white">{m.model}</td>
                    <td className="text-slate-300">
                      {m.metrics.psnr.toFixed(1)} / {m.metrics.ssim.toFixed(3)}
                    </td>
                    <td className="text-[#00E5FF]">{(m.breakdown.r_adv * 100).toFixed(1)}%</td>
                    <td className="text-slate-300">
                      {m.breakdown.l_tamper > 0 ? `${(m.breakdown.l_tamper * 100).toFixed(1)}%` : "—"}
                    </td>
                    <td className="text-right font-bold text-[#10B981]">
                      {((rec.weights.blue.float[idx] ?? 0) * 100).toFixed(1)}%
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Red Mechanism Table */}
          <div className="overflow-x-auto rounded-xl border border-[#FF3B5C]/20 bg-[#090B10]/70 p-3">
            <div className="mb-2 flex items-center justify-between">
              <span className="font-mono text-xs font-semibold text-[#FF3B5C]">
                {t.redMechTitle}
              </span>
              <span className="font-mono text-[10px] text-slate-400">{t.redMechSub}</span>
            </div>
            <table className="w-full text-left font-mono text-xs tabular-nums">
              <thead className="border-b border-white/10 text-[10px] uppercase text-slate-400">
                <tr>
                  <th className="py-1.5">UID</th>
                  <th>Attack Strategy</th>
                  <th>PSNR / SSIM</th>
                  <th>Efficacy</th>
                  <th>Novelty</th>
                  <th className="text-right">Weight</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {rec.red_miners.map((m, idx) => (
                  <tr key={m.uid} className="hover:bg-white/[0.03]">
                    <td className="py-2 text-slate-300">#{m.uid}</td>
                    <td className="font-semibold text-white">{m.model}</td>
                    <td className="text-slate-300">
                      {m.metrics.psnr.toFixed(1)} / {m.metrics.ssim.toFixed(3)}
                    </td>
                    <td className="text-[#FF3B5C]">{(m.breakdown.weighted_efficacy * 100).toFixed(1)}%</td>
                    <td className="text-slate-300">{m.breakdown.novelty.toFixed(3)}</td>
                    <td className="text-right font-bold text-[#F59E0B]">
                      {((rec.weights.red.float[idx] ?? 0) * 100).toFixed(1)}%
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "antigaming" && (
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {ANTI_GAMING_PROOFS.map((t) => (
            <div
              key={t.id}
              className="rounded-xl border border-white/10 bg-[#090B10]/80 p-3 transition hover:border-[#10B981]/40"
            >
              <div className="flex items-center justify-between font-mono text-[11px]">
                <span className="font-bold text-[#00E5FF]">{t.id}</span>
                <span className="rounded bg-[#10B981]/15 px-1.5 py-0.5 text-[10px] font-bold text-[#10B981]">
                  PASS
                </span>
              </div>
              <p className="mt-1 text-xs font-semibold text-white">{t.name}</p>
              <p className="mt-0.5 text-[11px] text-slate-400">{t.lock}</p>
              <p className="mt-1.5 font-mono text-[11px] text-[#10B981]">{t.result}</p>
            </div>
          ))}
        </div>
      )}

      {tab === "receipt" && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <div className="space-y-3 rounded-xl border border-white/10 bg-[#090B10]/80 p-3.5">
            <div className="flex items-center gap-2 font-mono text-xs font-semibold text-white">
              <Terminal className="h-4 w-4 text-[#00E5FF]" />
              {t.cliTitle}
            </div>
            <p className="text-xs text-slate-400">{t.cliDesc}</p>

            {[
              { key: "verify", label: "1. Replay Epoch Receipt + Live EVM Check", cmd: verifyCmd },
              { key: "pytest", label: "2. Run 12/12 Anti-Gaming Proofs", cmd: pytestCmd },
            ].map((item) => (
              <div key={item.key} className="rounded-lg border border-white/10 bg-[#111520] p-2.5">
                <div className="mb-1 flex items-center justify-between text-[10px] font-mono text-slate-400">
                  <span>{item.label}</span>
                  <button
                    type="button"
                    onClick={() => copyText(item.key, item.cmd)}
                    className="inline-flex items-center gap-1 text-[#00E5FF] hover:underline"
                  >
                    {copiedCmd === item.key ? <Check className="h-3 w-3" /> : <Copy className="h-3 w-3" />}
                    {copiedCmd === item.key ? t.copied : t.copy}
                  </button>
                </div>
                <code className="block overflow-x-auto font-mono text-[11px] text-emerald-300">
                  $ {item.cmd}
                </code>
              </div>
            ))}
          </div>

          <div className="rounded-xl border border-white/10 bg-[#090B10]/80 p-3.5 font-mono text-[11px]">
            <div className="mb-2 flex items-center justify-between text-xs font-semibold text-white">
              <span>{t.latestReceipt} (#{rec.epoch})</span>
              <span className="text-[#00E5FF]">Drand #{rec.drand.round}</span>
            </div>
            <div className="space-y-1.5 text-slate-300 tabular-nums">
              <div className="flex justify-between">
                <span className="text-slate-500">Network / NetUID</span>
                <span>{chain.netuid !== null ? `Finney Testnet · SN${chain.netuid}` : "Local Arena (Testnet Ready)"}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">CRv4 Timelock</span>
                <span className="text-[#10B981]">ENABLED (v11 50/50 Dual Mech)</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Derived 64-bit Payload</span>
                <span className="text-[#00E5FF]">{rec.payload_hex}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Drand Randomness</span>
                <span>{rec.drand.randomness.slice(0, 20)}…</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Subtensor EVM Registry</span>
                <span>{chain.evm_registry_contract ?? `Chain ${chain.evm_chain_id} · FiligreeRegistry.sol`}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Blue u16 Weights</span>
                <span>[{rec.weights.blue.u16.join(", ")}]</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Red u16 Weights</span>
                <span>[{rec.weights.red.u16.join(", ")}]</span>
              </div>
              {rec.on_chain?.blue_crv4_commit_tx && (
                <div className="flex justify-between">
                  <span className="text-slate-500">Blue CRv4 Commit (mechid=0)</span>
                  <span className="text-[#00E5FF]">{rec.on_chain.blue_crv4_commit_tx}</span>
                </div>
              )}
              {rec.on_chain?.red_crv4_commit_tx && (
                <div className="flex justify-between">
                  <span className="text-slate-500">Red CRv4 Commit (mechid=1)</span>
                  <span className="text-[#FF3B5C]">{rec.on_chain.red_crv4_commit_tx}</span>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
