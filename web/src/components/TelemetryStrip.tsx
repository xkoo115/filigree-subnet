"use client";

import React from "react";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  ScatterChart,
  Scatter,
  ReferenceLine,
  CartesianGrid,
  Cell,
} from "recharts";
import type { ArenaData, ForensicCase } from "@/lib/types";

interface Props {
  activeCase: ForensicCase;
  arena: ArenaData;
}

export default function TelemetryStrip({ activeCase, arena }: Props) {
  const trueBits = activeCase.bits_true.split("");
  const decBits = activeCase.bits_decoded.split("");
  const matchedCount = trueBits.filter((b, i) => b === decBits[i]).length;

  return (
    <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-4">
      {/* CARD 1: Frequency Residual Waveform */}
      <div className="obsidian-card flex flex-col rounded-2xl p-3.5">
        <div className="mb-2 flex items-center justify-between">
          <div>
            <p className="font-mono text-[10px] uppercase tracking-wider text-slate-400">
              01 · Frequency Residual Spectrum
            </p>
            <h3 className="text-xs font-semibold text-white">Radial FFT Energy (Blue vs Red)</h3>
          </div>
          <span className="rounded border border-[#00E5FF]/30 bg-[#00E5FF]/10 px-1.5 py-0.5 font-mono text-[10px] text-[#00E5FF] tabular-nums">
            {activeCase.metrics.psnr.toFixed(1)} dB
          </span>
        </div>
        <div className="h-36 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={activeCase.waveform} margin={{ top: 6, right: 6, left: -24, bottom: 0 }}>
              <CartesianGrid stroke="rgba(255,255,255,0.05)" strokeDasharray="3 3" />
              <XAxis dataKey="freq" tick={{ fill: "#64748B", fontSize: 10 }} tickLine={false} axisLine={false} />
              <YAxis domain={[0, 1]} tick={{ fill: "#64748B", fontSize: 10 }} tickLine={false} axisLine={false} />
              <Tooltip
                contentStyle={{
                  backgroundColor: "#0D1018",
                  border: "1px solid rgba(255,255,255,0.12)",
                  borderRadius: 8,
                  fontSize: 11,
                  fontFamily: "var(--font-jetbrains-mono)",
                }}
              />
              <Line
                type="monotone"
                dataKey="watermark"
                name="Blue Watermark"
                stroke="#00E5FF"
                strokeWidth={2}
                dot={false}
              />
              <Line
                type="monotone"
                dataKey="attack"
                name="Red Perturbation"
                stroke="#FF3B5C"
                strokeWidth={1.6}
                strokeDasharray="4 2"
                dot={false}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* CARD 2: Cross-Epoch Blue vs Red Evolution */}
      <div className="obsidian-card flex flex-col rounded-2xl p-3.5">
        <div className="mb-2 flex items-center justify-between">
          <div>
            <p className="font-mono text-[10px] uppercase tracking-wider text-slate-400">
              02 · 50/50 Adversarial Dynamics
            </p>
            <h3 className="text-xs font-semibold text-white">Cross-Epoch Blue vs Red Score</h3>
          </div>
          <span className="rounded border border-white/10 bg-white/5 px-1.5 py-0.5 font-mono text-[10px] text-slate-300 tabular-nums">
            {arena.epochs.length} EPOCHS
          </span>
        </div>
        <div className="h-36 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={arena.epochs} margin={{ top: 6, right: 6, left: -24, bottom: 0 }}>
              <CartesianGrid stroke="rgba(255,255,255,0.05)" strokeDasharray="3 3" />
              <XAxis dataKey="epoch" tick={{ fill: "#64748B", fontSize: 10 }} tickLine={false} axisLine={false} />
              <YAxis domain={[0, 1]} tick={{ fill: "#64748B", fontSize: 10 }} tickLine={false} axisLine={false} />
              <Tooltip
                contentStyle={{
                  backgroundColor: "#0D1018",
                  border: "1px solid rgba(255,255,255,0.12)",
                  borderRadius: 8,
                  fontSize: 11,
                  fontFamily: "var(--font-jetbrains-mono)",
                }}
              />
              <Line
                type="monotone"
                dataKey="best_blue"
                name="Top Blue (mechid 0)"
                stroke="#00E5FF"
                strokeWidth={2.2}
                dot={{ r: 2.5, fill: "#00E5FF" }}
              />
              <Line
                type="monotone"
                dataKey="best_red"
                name="Top Red (mechid 1)"
                stroke="#FF3B5C"
                strokeWidth={2}
                dot={{ r: 2.5, fill: "#FF3B5C" }}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* CARD 3: Quality-Robustness Pareto Frontier */}
      <div className="obsidian-card flex flex-col rounded-2xl p-3.5">
        <div className="mb-2 flex items-center justify-between">
          <div>
            <p className="font-mono text-[10px] uppercase tracking-wider text-slate-400">
              03 · Quality–Robustness Pareto
            </p>
            <h3 className="text-xs font-semibold text-white">PSNR Gate (38 dB) vs Survival</h3>
          </div>
          <span className="rounded border border-[#FF3B5C]/30 bg-[#FF3B5C]/10 px-1.5 py-0.5 font-mono text-[10px] text-[#FF3B5C]">
            GATE ≥ 38 dB
          </span>
        </div>
        <div className="h-36 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <ScatterChart margin={{ top: 8, right: 12, left: -20, bottom: 0 }}>
              <CartesianGrid stroke="rgba(255,255,255,0.05)" strokeDasharray="3 3" />
              <XAxis
                type="number"
                dataKey="psnr"
                name="PSNR"
                unit=" dB"
                domain={[35, 48]}
                tick={{ fill: "#64748B", fontSize: 10 }}
                tickLine={false}
                axisLine={false}
              />
              <YAxis
                type="number"
                dataKey="robustness"
                name="Robustness"
                domain={[0, 1.05]}
                tick={{ fill: "#64748B", fontSize: 10 }}
                tickLine={false}
                axisLine={false}
              />
              <Tooltip
                cursor={{ strokeDasharray: "3 3" }}
                contentStyle={{
                  backgroundColor: "#0D1018",
                  border: "1px solid rgba(255,255,255,0.12)",
                  borderRadius: 8,
                  fontSize: 11,
                  fontFamily: "var(--font-jetbrains-mono)",
                }}
              />
              <ReferenceLine x={38} stroke="#FF3B5C" strokeDasharray="4 3" strokeWidth={1.5} />
              <Scatter data={arena.pareto_points} name="Blue Miners">
                {arena.pareto_points.map((pt) => (
                  <Cell
                    key={pt.uid}
                    fill={pt.passed_gates ? (pt.robustness >= 0.8 ? "#00E5FF" : "#10B981") : "#FF3B5C"}
                  />
                ))}
              </Scatter>
            </ScatterChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* CARD 4: 64-Bit Payload Matrix LED Panel */}
      <div className="obsidian-card flex flex-col justify-between rounded-2xl p-3.5">
        <div className="mb-2 flex items-center justify-between">
          <div>
            <p className="font-mono text-[10px] uppercase tracking-wider text-slate-400">
              04 · 64-Bit C2PA Soft-Binding Matrix
            </p>
            <h3 className="text-xs font-semibold text-white">Bit-by-Bit Recovery Telemetry</h3>
          </div>
          <span
            className={`rounded px-1.5 py-0.5 font-mono text-[10px] font-bold tabular-nums ${
              matchedCount === 64
                ? "border border-[#10B981]/40 bg-[#10B981]/15 text-[#10B981]"
                : "border border-[#F59E0B]/40 bg-[#F59E0B]/15 text-[#F59E0B]"
            }`}
          >
            {matchedCount}/64 MATCH
          </span>
        </div>

        <div className="grid grid-cols-8 gap-1">
          {trueBits.slice(0, 64).map((tb, idx) => {
            const db = decBits[idx] ?? "0";
            const match = tb === db;
            const isOne = db === "1";
            return (
              <div
                key={idx}
                title={`Bit #${idx}: true=${tb}, decoded=${db} (${match ? "MATCH" : "FLIP"})`}
                className={`flex h-3.5 items-center justify-center rounded-[3px] font-mono text-[8px] font-bold transition ${
                  match
                    ? isOne
                      ? "border border-[#00E5FF]/60 bg-[#00E5FF]/30 text-[#00E5FF] shadow-[0_0_6px_rgba(0,229,255,0.35)]"
                      : "border border-[#10B981]/35 bg-[#10B981]/15 text-[#10B981]/90"
                    : "border border-[#FF3B5C]/70 bg-[#FF3B5C]/40 text-white shadow-[0_0_8px_rgba(255,59,92,0.55)]"
                }`}
              >
                {db}
              </div>
            );
          })}
        </div>

        <div className="mt-2 flex items-center justify-between border-t border-white/5 pt-1.5 font-mono text-[10px] text-slate-400 tabular-nums">
          <span>HEX {activeCase.decoded_hex}</span>
          <span>BER {(activeCase.metrics.ber * 100).toFixed(2)}%</span>
        </div>
      </div>
    </div>
  );
}
