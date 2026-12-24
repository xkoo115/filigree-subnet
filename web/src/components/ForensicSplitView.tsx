"use client";

import React, { useRef, useState } from "react";
import { Eye, Flame, Grid3X3, ShieldCheck, AlertTriangle, ExternalLink } from "lucide-react";
import type { ForensicCase } from "@/lib/types";
import type { Messages } from "@/lib/i18n";

interface Props {
  activeCase: ForensicCase;
  t: Messages;
}

export default function ForensicSplitView({ activeCase, t }: Props) {
  const [splitPct, setSplitPct] = useState<number>(50);
  const [showCyanGrid, setShowCyanGrid] = useState<boolean>(true);
  const [showHeatmap, setShowHeatmap] = useState<boolean>(true);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const draggingRef = useRef<boolean>(false);

  const updateSplitFromClientX = (clientX: number) => {
    const el = containerRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const pct = ((clientX - rect.left) / rect.width) * 100;
    setSplitPct(Math.max(4, Math.min(96, pct)));
  };

  const onPointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    draggingRef.current = true;
    (e.currentTarget as HTMLDivElement).setPointerCapture(e.pointerId);
    updateSplitFromClientX(e.clientX);
  };

  const onPointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!draggingRef.current) return;
    updateSplitFromClientX(e.clientX);
  };

  const onPointerUp = () => {
    draggingRef.current = false;
  };

  const hasHeatmap = Boolean(activeCase.images.tamper_heatmap);
  const m = activeCase.metrics;

  return (
    <div className="obsidian-card relative overflow-hidden rounded-2xl p-3 sm:p-4">
      {/* Subtle split top accent glow matching concept UI */}
      <div className="pointer-events-none absolute inset-x-0 top-0 h-[2px] bg-gradient-to-r from-[#00E5FF] via-[#00E5FF]/50 to-[#FF3B5C]" />

      {/* Header controls */}
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <div className="flex items-center gap-2">
            <span className="inline-flex items-center gap-1 rounded-md border border-[#00E5FF]/30 bg-[#00E5FF]/10 px-2 py-0.5 font-mono text-[11px] font-medium text-[#00E5FF]">
              {activeCase.watermarker.toUpperCase()}
            </span>
            <h2 className="text-sm font-semibold tracking-tight text-white sm:text-base">
              {activeCase.title}
            </h2>
          </div>
          <p className="mt-0.5 text-xs text-slate-400">
            {activeCase.subtitle} ·{" "}
            <a
              href={activeCase.source_url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 text-[#00E5FF]/80 hover:text-[#00E5FF] hover:underline"
            >
              {activeCase.license}
              <ExternalLink className="h-3 w-3" />
            </a>
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setShowCyanGrid((v) => !v)}
            className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 font-mono text-xs transition ${
              showCyanGrid
                ? "border-[#00E5FF]/50 bg-[#00E5FF]/15 text-[#00E5FF]"
                : "border-white/10 bg-white/5 text-slate-400 hover:text-white"
            }`}
          >
            <Grid3X3 className="h-3.5 w-3.5" />
            {t.cyanGrid}
          </button>

          {hasHeatmap && (
            <button
              type="button"
              onClick={() => setShowHeatmap((v) => !v)}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 font-mono text-xs transition ${
                showHeatmap
                  ? "border-[#FF3B5C]/50 bg-[#FF3B5C]/15 text-[#FF3B5C]"
                  : "border-white/10 bg-white/5 text-slate-400 hover:text-white"
              }`}
            >
              <Flame className="h-3.5 w-3.5" />
              {t.tamperHeatmap}
            </button>
          )}
        </div>
      </div>

      {/* Main Draggable Split-View Forensic Canvas */}
      <div
        ref={containerRef}
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={onPointerUp}
        onPointerCancel={onPointerUp}
        className="relative aspect-[16/10] w-full cursor-ew-resize select-none overflow-hidden rounded-xl border border-white/10 bg-[#07090D]"
      >
        {/* RIGHT LAYER: Attacked / Tampered Image + Crimson-Amber Heatmap */}
        <img
          src={activeCase.images.attacked}
          alt="Red Team Attacked / Tampered"
          draggable={false}
          className="absolute inset-0 h-full w-full object-cover"
        />
        {hasHeatmap && showHeatmap && activeCase.images.tamper_heatmap && (
          <img
            src={activeCase.images.tamper_heatmap}
            alt="Pixel Tamper Heatmap"
            draggable={false}
            className="pointer-events-none absolute inset-0 h-full w-full object-cover mix-blend-screen opacity-95"
          />
        )}

        {/* Right Forensic Badge */}
        <div className="pointer-events-none absolute right-3 top-3 z-20 flex flex-col items-end gap-1.5">
          <div className="flex items-center gap-1.5 rounded-md border border-[#FF3B5C]/40 bg-[#090B10]/85 px-2.5 py-1 font-mono text-[11px] font-semibold text-[#FF3B5C] backdrop-blur-md">
            <AlertTriangle className="h-3.5 w-3.5" />
            {t.redBadge} · {activeCase.attack.name.toUpperCase()}
          </div>
          <div className="rounded-md border border-white/10 bg-[#090B10]/80 px-2 py-0.5 font-mono text-[10px] text-slate-300 tabular-nums backdrop-blur-md">
            ATK PSNR {m.attack_psnr.toFixed(2)} dB · SSIM {m.attack_ssim.toFixed(4)}
            {m.iou !== null ? ` · IoU ${(m.iou * 100).toFixed(1)}%` : ""}
          </div>
        </div>

        {/* LEFT LAYER (Clipped): Blue Watermarked Authentic Image + Cyan Optical Frequency Grid */}
        <div
          className="absolute inset-0 overflow-hidden"
          style={{ clipPath: `inset(0 ${100 - splitPct}% 0 0)` }}
        >
          <img
            src={activeCase.images.watermarked}
            alt="Blue Team Watermarked Authentic"
            draggable={false}
            className="h-full w-full object-cover"
          />
          {showCyanGrid && (
            <>
              <img
                src={activeCase.images.residual}
                alt="Optical Watermark Residual"
                draggable={false}
                className="pointer-events-none absolute inset-0 h-full w-full object-cover mix-blend-screen opacity-80"
              />
              {/* Subtle reticle & calibration grid overlay */}
              <div className="forensic-grid-bg pointer-events-none absolute inset-0 opacity-75" />
              <div className="pointer-events-none absolute left-4 top-14 h-14 w-14 border-l border-t border-[#00E5FF]/50" />
              <div className="pointer-events-none absolute bottom-12 left-4 h-14 w-14 border-b border-l border-[#00E5FF]/50" />
            </>
          )}

          {/* Left Forensic Badge */}
          <div className="pointer-events-none absolute left-3 top-3 z-20 flex flex-col items-start gap-1.5">
            <div className="flex items-center gap-1.5 rounded-md border border-[#00E5FF]/40 bg-[#090B10]/85 px-2.5 py-1 font-mono text-[11px] font-semibold text-[#00E5FF] backdrop-blur-md">
              <ShieldCheck className="h-3.5 w-3.5" />
              {t.blueBadge}
            </div>
            <div className="rounded-md border border-white/10 bg-[#090B10]/80 px-2 py-0.5 font-mono text-[10px] text-slate-300 tabular-nums backdrop-blur-md">
              PSNR {m.psnr.toFixed(2)} dB · SSIM {m.ssim.toFixed(4)} · DECODE {m.decode_ms.toFixed(2)} ms
            </div>
          </div>
        </div>

        {/* Center Draggable Curtain Divider */}
        <div
          className="pointer-events-none absolute bottom-0 top-0 z-30 w-[2px] bg-gradient-to-b from-[#00E5FF] via-white to-[#FF3B5C] shadow-[0_0_16px_rgba(0,229,255,0.8)]"
          style={{ left: `${splitPct}%` }}
        >
          <div className="absolute left-1/2 top-1/2 flex h-10 w-6 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full border border-white/30 bg-[#090B10]/90 shadow-lg backdrop-blur">
            <div className="flex gap-0.5">
              <span className="h-3.5 w-[2px] rounded-full bg-[#00E5FF]" />
              <span className="h-3.5 w-[2px] rounded-full bg-[#FF3B5C]" />
            </div>
          </div>
        </div>

        {/* Bottom Status Strip Inside Viewport */}
        <div className="pointer-events-none absolute bottom-3 left-3 right-3 z-20 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 rounded-lg border border-white/10 bg-[#090B10]/85 px-3 py-1.5 font-mono text-[11px] backdrop-blur-md">
            <Eye className="h-3.5 w-3.5 text-[#00E5FF]" />
            <span className="text-slate-400">{t.drandPayload}</span>
            <span className="font-semibold text-white tabular-nums">{activeCase.payload_hex}</span>
            <span className="text-slate-500">→</span>
            <span
              className={`font-semibold tabular-nums ${
                m.bits_recovered === 64 ? "text-[#10B981]" : "text-[#F59E0B]"
              }`}
            >
              {activeCase.decoded_hex} ({m.bits_recovered}/64 bits)
            </span>
          </div>

          <div
            className={`rounded-lg border px-3 py-1.5 font-mono text-[11px] font-semibold backdrop-blur-md ${
              m.detected
                ? "border-[#10B981]/40 bg-[#10B981]/15 text-[#10B981]"
                : "border-[#FF3B5C]/40 bg-[#FF3B5C]/15 text-[#FF3B5C]"
            }`}
          >
            {m.detected
              ? m.iou !== null
                ? `${t.tamperLocalized} (IoU ${(m.iou * 100).toFixed(1)}%)`
                : `${t.verifiedRecovery} · ${(m.bit_accuracy * 100).toFixed(1)}%`
              : t.watermarkErased}
          </div>
        </div>
      </div>

      {/* Optional Case 3 Duel Comparison Strip */}
      {activeCase.duel_comparison && (
        <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-3">
          {activeCase.duel_comparison.map((row) => {
            const strong = row.post_attack_bit_acc >= 0.9;
            return (
              <div
                key={row.miner}
                className={`rounded-xl border px-3 py-2 font-mono text-xs ${
                  strong
                    ? "border-[#00E5FF]/30 bg-[#00E5FF]/5"
                    : "border-[#FF3B5C]/30 bg-[#FF3B5C]/5"
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-white">{row.miner}</span>
                  <span
                    className={`rounded px-1.5 py-0.5 text-[10px] font-bold ${
                      strong
                        ? "bg-[#10B981]/20 text-[#10B981]"
                        : "bg-[#FF3B5C]/20 text-[#FF3B5C]"
                    }`}
                  >
                    {strong ? t.survived : t.wiped}
                  </span>
                </div>
                <div className="mt-1.5 flex items-center justify-between text-[11px] text-slate-400 tabular-nums">
                  <span>PSNR {row.psnr} dB</span>
                  <span>SSIM {row.ssim}</span>
                  <span className={strong ? "font-bold text-[#00E5FF]" : "font-bold text-[#FF3B5C]"}>
                    {(row.post_attack_bit_acc * 100).toFixed(1)}% Acc
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
