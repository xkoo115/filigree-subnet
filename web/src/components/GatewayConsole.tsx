"use client";

import React, { useEffect, useRef, useState } from "react";
import { Upload, Server, ShieldCheck, AlertTriangle, Link2, RefreshCw } from "lucide-react";

interface GatewayHealth {
  status: string;
  metrics_backend: string;
  netuid: number | null;
  network: string;
  evm_registry_contract: string | null;
  evm_chain_id: number;
}

interface VerifyResponse {
  model: string;
  detected: boolean;
  confidence: number;
  payload_hex: string;
  bits_decoded: string;
  decode_ms: number;
  tampered_area_pct: number | null;
  heatmap_png_b64: string | null;
  evm_provenance: {
    is_anchored?: boolean;
    issuer?: string;
    content_hash?: string;
    c2pa_manifest_uri?: string;
    anchored_at?: number;
    error?: string;
  } | null;
}

interface EmbedResponse {
  model: string;
  drand_round: number;
  payload_hex: string;
  metrics: {
    psnr: number;
    ssim: number;
    clean_bit_accuracy: number;
    decode_ms: number;
    backend: string;
  };
  watermarked_png_b64: string;
}

const DEFAULT_API = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";

export default function GatewayConsole() {
  const [apiBase, setApiBase] = useState<string>(DEFAULT_API);
  const [health, setHealth] = useState<GatewayHealth | null>(null);
  const [checking, setChecking] = useState<boolean>(false);
  const [mode, setMode] = useState<"verify" | "embed">("verify");
  const [model, setModel] = useState<string>("filigree_local");
  const [busy, setBusy] = useState<boolean>(false);
  const [err, setErr] = useState<string | null>(null);
  const [verifyRes, setVerifyRes] = useState<VerifyResponse | null>(null);
  const [embedRes, setEmbedRes] = useState<EmbedResponse | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);

  const checkHealth = async (url: string) => {
    setChecking(true);
    setErr(null);
    try {
      const r = await fetch(`${url.replace(/\/$/, "")}/api/v1/health`, { signal: AbortSignal.timeout(3500) });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      setHealth(await r.json());
    } catch {
      setHealth(null);
    } finally {
      setChecking(false);
    }
  };

  useEffect(() => {
    checkHealth(apiBase);
  }, []);

  const handleFile = async (file: File) => {
    if (!health) {
      setErr("Gateway API unreachable. Start a Filigree node (`filigree serve-api`) or enter a reachable Gateway URL.");
      return;
    }
    setBusy(true);
    setErr(null);
    setVerifyRes(null);
    setEmbedRes(null);
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("model", model);
      if (mode === "verify") form.append("check_evm", "true");
      const ep = mode === "verify" ? "/api/v1/verify" : "/api/v1/embed";
      const r = await fetch(`${apiBase.replace(/\/$/, "")}${ep}`, { method: "POST", body: form });
      if (!r.ok) {
        const body = await r.text();
        throw new Error(`API error (${r.status}): ${body}`);
      }
      const data = await r.json();
      if (mode === "verify") setVerifyRes(data);
      else setEmbedRes(data);
    } catch (e) {
      setErr(String(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="obsidian-card rounded-2xl p-4 space-y-4">
      {/* Header & Gateway Connection Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 pb-3">
        <div>
          <div className="flex items-center gap-2">
            <Server className="h-4 w-4 text-[#00E5FF]" />
            <h2 className="text-sm font-semibold text-white">
              Live Subnet Gateway Console (Production Backend API)
            </h2>
          </div>
          <p className="mt-0.5 text-xs text-slate-400">
            Zero browser-side mock logic: all watermarking, Rust metrics, tamper heatmaps, and Subtensor EVM
            provenance lookups execute strictly on a connected Filigree Gateway node.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <input
            type="text"
            value={apiBase}
            onChange={(e) => setApiBase(e.target.value)}
            placeholder="http://localhost:8000"
            className="w-56 rounded-lg border border-white/15 bg-[#090B10] px-2.5 py-1.5 font-mono text-xs text-white focus:border-[#00E5FF] focus:outline-none"
          />
          <button
            type="button"
            onClick={() => checkHealth(apiBase)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-white/15 bg-white/5 px-2.5 py-1.5 font-mono text-xs text-slate-200 hover:border-[#00E5FF]/50 hover:text-white"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${checking ? "animate-spin" : ""}`} />
            Connect
          </button>
          <span
            className={`rounded-full border px-2.5 py-1 font-mono text-[10px] font-semibold ${
              health
                ? "border-[#10B981]/40 bg-[#10B981]/15 text-[#10B981]"
                : "border-[#F59E0B]/40 bg-[#F59E0B]/10 text-[#F59E0B]"
            }`}
          >
            {health
              ? `CONNECTED · ${health.metrics_backend.toUpperCase()}`
              : "READ-ONLY EXPLORER MODE"}
          </span>
        </div>
      </div>

      {/* Mode + Model Controls */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setMode("verify")}
            className={`rounded-lg border px-3 py-1.5 font-mono text-xs ${
              mode === "verify"
                ? "border-[#00E5FF]/50 bg-[#00E5FF]/15 text-[#00E5FF]"
                : "border-white/10 text-slate-400"
            }`}
          >
            POST /api/v1/verify
          </button>
          <button
            type="button"
            onClick={() => setMode("embed")}
            className={`rounded-lg border px-3 py-1.5 font-mono text-xs ${
              mode === "embed"
                ? "border-[#10B981]/50 bg-[#10B981]/15 text-[#10B981]"
                : "border-white/10 text-slate-400"
            }`}
          >
            POST /api/v1/embed
          </button>
        </div>

        <select
          value={model}
          onChange={(e) => setModel(e.target.value)}
          className="rounded-lg border border-white/15 bg-[#090B10] px-2.5 py-1.5 font-mono text-xs text-slate-200 focus:border-[#00E5FF] focus:outline-none"
        >
          <option value="filigree_local">Blue-2 · filigree_local (64-bit + Tamper Heatmap)</option>
          <option value="trustmark">Blue-1 · Adobe TrustMark Q (64-bit BCH_4)</option>
          <option value="dwtdct">Blue-0 · DWT-DCT Frequency Baseline</option>
        </select>
      </div>

      {!health && (
        <div className="rounded-xl border border-[#F59E0B]/30 bg-[#F59E0B]/5 p-3 font-mono text-xs text-amber-200">
          <p className="font-semibold text-[#F59E0B]">No Live Inference Gateway Attached</p>
          <p className="mt-1 text-slate-300">
            This public Vercel deployment operates in <strong>Read-Only Subnet Explorer</strong> mode
            (inspecting verified Finney Testnet / Subtensor EVM telemetry). To execute live watermarking
            and verification against your own images, start the backend API locally and click Connect:
          </p>
          <code className="mt-2 block rounded bg-[#090B10] px-3 py-2 text-[#00E5FF]">
            $ filigree serve-api --host 127.0.0.1 --port 8000
          </code>
        </div>
      )}

      {/* Upload Dropzone */}
      <div
        onClick={() => inputRef.current?.click()}
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => {
          e.preventDefault();
          const f = e.dataTransfer.files?.[0];
          if (f) handleFile(f);
        }}
        className={`flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed py-10 text-center transition ${
          health
            ? "border-[#00E5FF]/40 bg-[#090B10]/70 hover:border-[#00E5FF] hover:bg-[#00E5FF]/5"
            : "border-white/15 bg-[#090B10]/40 opacity-65"
        }`}
      >
        <Upload className="mb-2 h-7 w-7 text-[#00E5FF]" />
        <p className="text-sm font-medium text-white">
          {busy
            ? "Executing on Filigree Rust + ML Gateway..."
            : mode === "verify"
              ? "Upload an image to verify 64-bit C2PA payload & Subtensor EVM provenance"
              : "Upload an image to embed a Drand-derived 64-bit invisible watermark"}
        </p>
        <p className="mt-1 font-mono text-[11px] text-slate-400">
          Routes directly to {apiBase.replace(/\/$/, "")}/api/v1/{mode}
        </p>
        <input
          ref={inputRef}
          type="file"
          accept="image/*"
          className="hidden"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) handleFile(f);
          }}
        />
      </div>

      {err && (
        <div className="rounded-xl border border-[#FF3B5C]/40 bg-[#FF3B5C]/10 p-3 font-mono text-xs text-[#FF3B5C]">
          {err}
        </div>
      )}

      {/* Real Verification Response */}
      {verifyRes && (
        <div className="grid grid-cols-1 gap-4 rounded-xl border border-white/10 bg-[#090B10] p-4 md:grid-cols-2">
          <div className="space-y-2 font-mono text-xs">
            <div className="flex items-center gap-2">
              {verifyRes.detected ? (
                <ShieldCheck className="h-4 w-4 text-[#10B981]" />
              ) : (
                <AlertTriangle className="h-4 w-4 text-[#FF3B5C]" />
              )}
              <span className="font-bold text-white">
                {verifyRes.detected ? "WATERMARK DETECTED" : "NO WATERMARK DETECTED"}
              </span>
            </div>
            <p className="text-slate-300">Model: {verifyRes.model} · Decode: {verifyRes.decode_ms} ms</p>
            <p className="text-[#00E5FF]">Payload Hex: {verifyRes.payload_hex}</p>
            {verifyRes.tampered_area_pct !== null && (
              <p className="text-[#F59E0B]">Flagged Tampered Area: {verifyRes.tampered_area_pct}%</p>
            )}
            {verifyRes.evm_provenance && (
              <div className="mt-2 rounded-lg border border-white/10 bg-[#111520] p-2.5 text-[11px]">
                <div className="flex items-center gap-1.5 font-semibold text-[#00E5FF]">
                  <Link2 className="h-3.5 w-3.5" /> Subtensor EVM FiligreeRegistry.sol
                </div>
                {verifyRes.evm_provenance.is_anchored ? (
                  <div className="mt-1 space-y-0.5 text-emerald-300">
                    <p>Status: ANCHORED ON-CHAIN</p>
                    <p className="truncate">Issuer: {verifyRes.evm_provenance.issuer}</p>
                    <p className="truncate">C2PA URI: {verifyRes.evm_provenance.c2pa_manifest_uri}</p>
                  </div>
                ) : (
                  <p className="mt-1 text-slate-400">Payload ID not anchored in registry.</p>
                )}
              </div>
            )}
          </div>
          {verifyRes.heatmap_png_b64 && (
            <img
              src={`data:image/png;base64,${verifyRes.heatmap_png_b64}`}
              alt="Backend Computed Tamper Heatmap"
              className="w-full rounded-lg border border-[#FF3B5C]/30 object-cover"
            />
          )}
        </div>
      )}

      {/* Real Embed Response */}
      {embedRes && (
        <div className="grid grid-cols-1 gap-4 rounded-xl border border-white/10 bg-[#090B10] p-4 md:grid-cols-2">
          <div className="space-y-2 font-mono text-xs">
            <p className="font-bold text-[#10B981]">EMBEDDING COMPLETE ({embedRes.model})</p>
            <p className="text-[#00E5FF]">Drand #{embedRes.drand_round} · Payload {embedRes.payload_hex}</p>
            <p className="text-slate-300">
              PSNR {embedRes.metrics.psnr} dB · SSIM {embedRes.metrics.ssim} · Clean Acc{" "}
              {(embedRes.metrics.clean_bit_accuracy * 100).toFixed(1)}% · Decode {embedRes.metrics.decode_ms} ms
            </p>
            <a
              download={`filigree_${embedRes.payload_hex}.png`}
              href={`data:image/png;base64,${embedRes.watermarked_png_b64}`}
              className="inline-block rounded-lg border border-[#00E5FF]/50 bg-[#00E5FF]/15 px-3 py-1.5 text-[#00E5FF] hover:bg-[#00E5FF]/25"
            >
              Download Watermarked PNG
            </a>
          </div>
          <img
            src={`data:image/png;base64,${embedRes.watermarked_png_b64}`}
            alt="Backend Watermarked Output"
            className="w-full rounded-lg border border-[#00E5FF]/30 object-cover"
          />
        </div>
      )}
    </div>
  );
}
