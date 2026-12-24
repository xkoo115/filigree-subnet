"use client";

import React, { useEffect, useState } from "react";
import { Shield, Flame, Swords, FlaskConical, Radio, Lock, Globe } from "lucide-react";
import ForensicSplitView from "@/components/ForensicSplitView";
import TelemetryStrip from "@/components/TelemetryStrip";
import ArenaPanel from "@/components/ArenaPanel";
import GatewayConsole from "@/components/GatewayConsole";
import { DICT, LOCALES, getLocaleMeta, type Locale } from "@/lib/i18n";
import type { ArenaData, ChainStatus, ForensicCase } from "@/lib/types";

export default function HomePage() {
  const [locale, setLocale] = useState<Locale>("en");
  const [selectedTab, setSelectedTab] = useState<string>("local-tamper");
  const [cases, setCases] = useState<Record<string, ForensicCase>>({});
  const [arena, setArena] = useState<ArenaData | null>(null);
  const [chain, setChain] = useState<ChainStatus | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    try {
      const saved = window.localStorage.getItem("filigree_locale") as Locale | null;
      if (saved && saved in DICT) {
        setLocale(saved);
      }
    } catch {
      // ignore storage errors
    }
  }, []);

  useEffect(() => {
    const meta = getLocaleMeta(locale);
    document.documentElement.lang = meta.code;
    document.documentElement.dir = meta.dir;
    try {
      window.localStorage.setItem("filigree_locale", locale);
    } catch {
      // ignore storage errors
    }
  }, [locale]);

  useEffect(() => {
    let alive = true;
    async function loadAll() {
      try {
        const [c1, c2, c3, ar, ch] = await Promise.all([
          fetch("/telemetry/social-wash/case.json").then((r) => r.json()),
          fetch("/telemetry/local-tamper/case.json").then((r) => r.json()),
          fetch("/telemetry/red-blue-duel/case.json").then((r) => r.json()),
          fetch("/telemetry/arena.json").then((r) => r.json()),
          fetch("/telemetry/chain.json").then((r) => r.json()),
        ]);
        if (!alive) return;
        setCases({
          "social-wash": c1,
          "local-tamper": c2,
          "red-blue-duel": c3,
        });
        setArena(ar);
        setChain(ch);
      } catch (e) {
        if (alive) setError(String(e));
      }
    }
    loadAll();
    return () => {
      alive = false;
    };
  }, []);

  const t = DICT[locale];
  const activeCase = cases[selectedTab] ?? cases["local-tamper"];

  const CASE_TABS = [
    { id: "local-tamper", label: t.tabLocalTamper, icon: Flame },
    { id: "social-wash", label: t.tabSocialWash, icon: Shield },
    { id: "red-blue-duel", label: t.tabDuel, icon: Swords },
    { id: "gateway", label: t.tabGateway, icon: FlaskConical },
  ] as const;

  return (
    <div className="min-h-screen bg-[#090B10] pb-10">
      {/* ZONE 1: 56px Global On-Chain Telemetry Bar */}
      <header className="sticky top-0 z-50 h-14 border-b border-white/10 bg-[#090B10]/90 backdrop-blur-md">
        <div className="mx-auto flex h-full max-w-[1440px] items-center justify-between gap-3 px-4">
          {/* Left: Brand Logo */}
          <div className="flex items-center gap-2.5">
            <img
              src="/brand/filigree-logo.png"
              alt="Filigree Logo"
              className="h-8 w-8 rounded-lg border border-white/10 bg-white/5 p-0.5 object-contain"
            />
            <div className="leading-tight">
              <div className="flex items-center gap-1.5">
                <span className="text-sm font-bold tracking-[0.14em] text-white">FILIGREE</span>
                <span className="rounded border border-[#00E5FF]/35 bg-[#00E5FF]/10 px-1.5 py-0.5 font-mono text-[9px] font-semibold text-[#00E5FF]">
                  SUBNET
                </span>
              </div>
              <p className="hidden font-mono text-[10px] text-slate-400 sm:block">{t.subtitle}</p>
            </div>
          </div>

          {/* Center: Dynamic 50% Blue vs 50% Red Emission Split Bar */}
          <div className="hidden flex-1 max-w-md flex-col gap-1 lg:flex">
            <div className="flex items-center justify-between font-mono text-[10px] tabular-nums">
              <span className="font-semibold text-[#00E5FF]">{t.blueSplit}</span>
              <span className="font-semibold text-[#FF3B5C]">{t.redSplit}</span>
            </div>
            <div className="relative flex h-2 w-full overflow-hidden rounded-full bg-white/10">
              <div className="h-full w-1/2 bg-gradient-to-r from-[#00E5FF]/70 to-[#00E5FF] shadow-[0_0_12px_#00E5FF]" />
              <div className="h-full w-1/2 bg-gradient-to-r from-[#FF3B5C] to-[#FF3B5C]/70 shadow-[0_0_12px_#FF3B5C]" />
              <div className="absolute left-1/2 top-1/2 h-3.5 w-3.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-white bg-[#090B10] shadow-[0_0_10px_rgba(255,255,255,0.8)]" />
            </div>
          </div>

          {/* Right: Live Network Pills + 12-Language Selector */}
          <div className="flex items-center gap-2 font-mono text-[11px] tabular-nums">
            <div className="flex items-center gap-1.5 rounded-full border border-[#10B981]/35 bg-[#10B981]/10 px-2.5 py-1 text-[#10B981]">
              <span className="h-2 w-2 rounded-full bg-[#10B981] animate-live-dot" />
              <span>
                {chain?.netuid !== null && chain?.netuid !== undefined
                  ? `FINNEY SN${chain.netuid}`
                  : t.finneyReady}
              </span>
            </div>
            <div className="hidden items-center gap-1 rounded-full border border-white/10 bg-white/5 px-2.5 py-1 text-slate-300 sm:flex">
              <Lock className="h-3 w-3 text-[#00E5FF]" />
              <span>CRv4</span>
            </div>
            <div className="hidden items-center gap-1 rounded-full border border-white/10 bg-white/5 px-2.5 py-1 text-slate-300 xl:flex">
              <Radio className="h-3 w-3 text-[#F59E0B]" />
              <span>DRAND #{arena?.drand_latest_round ?? "—"}</span>
            </div>

            {/* 12-Language Switcher */}
            <label className="relative inline-flex items-center rounded-full border border-white/15 bg-[#111520] px-2 py-1 text-slate-200 transition hover:border-[#00E5FF]/50">
              <Globe className="mr-1.5 h-3.5 w-3.5 text-[#00E5FF]" />
              <select
                aria-label="Language"
                value={locale}
                onChange={(e) => setLocale(e.target.value as Locale)}
                className="cursor-pointer bg-transparent pr-1 font-sans text-xs font-medium text-white focus:outline-none"
              >
                {LOCALES.map((l) => (
                  <option key={l.code} value={l.code} className="bg-[#0D1018] text-white">
                    {l.native}
                  </option>
                ))}
              </select>
            </label>
          </div>
        </div>
      </header>

      {/* Main Forensic Workspace */}
      <main className="mx-auto mt-4 max-w-[1440px] space-y-4 px-4">
        {/* Case Switcher Bar */}
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            {CASE_TABS.map((item) => {
              const Icon = item.icon;
              const active = selectedTab === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setSelectedTab(item.id)}
                  className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 font-mono text-xs font-medium transition ${
                    active
                      ? "border-[#00E5FF]/50 bg-[#00E5FF]/15 text-white shadow-[0_0_16px_rgba(0,229,255,0.18)]"
                      : "border-white/10 bg-[#111520]/80 text-slate-400 hover:border-white/20 hover:text-white"
                  }`}
                >
                  <Icon className={`h-3.5 w-3.5 ${active ? "text-[#00E5FF]" : "text-slate-400"}`} />
                  {item.label}
                </button>
              );
            })}
          </div>

          <div className="font-mono text-[11px] text-slate-400">{t.complianceTag}</div>
        </div>

        {error && (
          <div className="rounded-xl border border-[#FF3B5C]/40 bg-[#FF3B5C]/10 p-4 font-mono text-xs text-[#FF3B5C]">
            Failed to load forensic telemetry: {error}
          </div>
        )}

        {/* ZONE 2: Forensic Split-View Inspector or Live Production Gateway Console */}
        {selectedTab === "gateway" ? (
          <GatewayConsole t={t} />
        ) : activeCase ? (
          <ForensicSplitView activeCase={activeCase} t={t} />
        ) : (
          <div className="obsidian-card flex h-96 items-center justify-center rounded-2xl font-mono text-xs text-slate-400">
            {t.loadingTelemetry}
          </div>
        )}

        {/* ZONE 3: 4-Card Live Mathematical Telemetry Strip */}
        {activeCase && arena && <TelemetryStrip activeCase={activeCase} arena={arena} t={t} />}

        {/* ZONE 4: Arena Leaderboard, 12/12 Anti-Gaming Proofs & Receipt Verifier */}
        {arena && chain && <ArenaPanel arena={arena} chain={chain} t={t} />}
      </main>
    </div>
  );
}
