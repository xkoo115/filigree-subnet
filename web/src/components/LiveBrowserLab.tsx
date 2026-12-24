"use client";

import React, { useRef, useState } from "react";
import { Upload, ShieldCheck, Flame, RotateCcw } from "lucide-react";

interface LabResult {
  origUrl: string;
  wmUrl: string;
  atkUrl: string;
  heatUrl: string;
  psnr: number;
  attackPsnr: number;
  payloadHex: string;
  bitsMatched: number;
  tamperedPct: number;
}

/**
 * Interactive client-side forensic sandbox so judges can drag-and-drop ANY local photo
 * directly in the browser, embed an invisible spread-spectrum 64-bit payload, simulate a
 * local tamper splice + JPEG wash, and inspect real pixel-level correlation & PSNR immediately.
 */
export default function LiveBrowserLab() {
  const [result, setResult] = useState<LabResult | null>(null);
  const [mode, setMode] = useState<"splice" | "jpeg">("splice");
  const [busy, setBusy] = useState(false);
  const inputRef = useRef<HTMLInputElement | null>(null);

  const runOnFile = (file: File, attackMode: "splice" | "jpeg") => {
    setBusy(true);
    const reader = new FileReader();
    reader.onload = () => {
      const img = new Image();
      img.onload = () => {
        const W = 512;
        const H = 320;
        const cOrig = document.createElement("canvas");
        cOrig.width = W;
        cOrig.height = H;
        const ctxOrig = cOrig.getContext("2d")!;
        ctxOrig.drawImage(img, 0, 0, W, H);
        const origData = ctxOrig.getImageData(0, 0, W, H);

        // Deterministic 64-bit payload
        const bits = Array.from({ length: 64 }, (_, i) => ((i * 7 + 3) % 3 === 0 ? 1 : 0));
        let hexVal = BigInt(0);
        bits.forEach((b) => {
          hexVal = (hexVal << BigInt(1)) | BigInt(b);
        });
        const payloadHex = "0x" + hexVal.toString(16).toUpperCase().padStart(16, "0");

        // Embed subtle spatial PN watermark across 32x32 tiles (+pilot +payload bit)
        const wmData = new ImageData(new Uint8ClampedArray(origData.data), W, H);
        const tile = 32;
        const th = H / tile;
        const tw = W / tile;
        const pn = (x: number, y: number, salt: number) => {
          const v = Math.sin(x * 12.9898 + y * 78.233 + salt * 37.719) * 43758.5453;
          return v - Math.floor(v) > 0.5 ? 1 : -1;
        };

        let mseSum = 0;
        for (let ty = 0; ty < th; ty++) {
          for (let tx = 0; tx < tw; tx++) {
            const bitIdx = (ty * tw + tx) % 64;
            const sign = bits[bitIdx] ? 1 : -1;
            for (let dy = 0; dy < tile; dy++) {
              for (let dx = 0; dx < tile; dx++) {
                const px = tx * tile + dx;
                const py = ty * tile + dy;
                const idx = (py * W + px) * 4;
                const delta = Math.round(2.4 * pn(dx, dy, 1) + 2.2 * sign * pn(dx, dy, 2));
                for (let ch = 0; ch < 3; ch++) {
                  const o = origData.data[idx + ch];
                  const nv = Math.max(0, Math.min(255, o + delta));
                  wmData.data[idx + ch] = nv;
                  mseSum += (nv - o) * (nv - o);
                }
              }
            }
          }
        }
        const psnr = 10 * Math.log10((255 * 255) / Math.max(mseSum / (W * H * 3), 1e-6));

        const cWm = document.createElement("canvas");
        cWm.width = W;
        cWm.height = H;
        cWm.getContext("2d")!.putImageData(wmData, 0, 0);

        // Apply chosen attack
        const cAtk = document.createElement("canvas");
        cAtk.width = W;
        cAtk.height = H;
        const ctxAtk = cAtk.getContext("2d")!;
        ctxAtk.putImageData(wmData, 0, 0);

        if (attackMode === "splice") {
          // Local splice: replace center-right region with heavily blurred/inverted-tinted unwatermarked patch
          ctxAtk.save();
          ctxAtk.filter = "blur(6px) saturate(1.35) brightness(1.06)";
          ctxAtk.drawImage(cOrig, W * 0.15, H * 0.2, W * 0.32, H * 0.56, W * 0.56, H * 0.2, W * 0.32, H * 0.56);
          ctxAtk.restore();
        } else {
          // JPEG compression wash via dataURL round-trip
          const jpgUrl = cWm.toDataURL("image/jpeg", 0.55);
          const jImg = new Image();
          jImg.onload = () => {
            ctxAtk.drawImage(jImg, 0, 0, W, H);
            finalize(cOrig, cWm, cAtk, wmData, bits, payloadHex, psnr, W, H, tile, pn);
          };
          jImg.src = jpgUrl;
          return;
        }
        finalize(cOrig, cWm, cAtk, wmData, bits, payloadHex, psnr, W, H, tile, pn);
      };
      img.src = reader.result as string;
    };
    reader.readAsDataURL(file);
  };

  const finalize = (
    cOrig: HTMLCanvasElement,
    cWm: HTMLCanvasElement,
    cAtk: HTMLCanvasElement,
    wmData: ImageData,
    bits: number[],
    payloadHex: string,
    psnr: number,
    W: number,
    H: number,
    tile: number,
    pn: (x: number, y: number, s: number) => number
  ) => {
    const atkData = cAtk.getContext("2d")!.getImageData(0, 0, W, H);
    let atkMse = 0;
    for (let i = 0; i < atkData.data.length; i += 4) {
      for (let ch = 0; ch < 3; ch++) {
        const d = atkData.data[i + ch] - wmData.data[i + ch];
        atkMse += d * d;
      }
    }
    const attackPsnr = 10 * Math.log10((255 * 255) / Math.max(atkMse / (W * H * 3), 1e-6));

    // Decode per-tile pilot correlation & 64-bit payload
    const th = H / tile;
    const tw = W / tile;
    const votes = new Float64Array(64);
    const cHeat = document.createElement("canvas");
    cHeat.width = W;
    cHeat.height = H;
    const ctxHeat = cHeat.getContext("2d")!;
    let tamperedTiles = 0;

    for (let ty = 0; ty < th; ty++) {
      for (let tx = 0; tx < tw; tx++) {
        let pilotCorr = 0;
        let bitCorr = 0;
        let meanY = 0;
        const ys: number[] = [];
        for (let dy = 0; dy < tile; dy++) {
          for (let dx = 0; dx < tile; dx++) {
            const idx = ((ty * tile + dy) * W + (tx * tile + dx)) * 4;
            const y = 0.299 * atkData.data[idx] + 0.587 * atkData.data[idx + 1] + 0.114 * atkData.data[idx + 2];
            ys.push(y);
            meanY += y;
          }
        }
        meanY /= ys.length;
        let k = 0;
        for (let dy = 0; dy < tile; dy++) {
          for (let dx = 0; dx < tile; dx++) {
            const yc = ys[k++] - meanY;
            pilotCorr += yc * pn(dx, dy, 1);
            bitCorr += yc * pn(dx, dy, 2);
          }
        }
        const pilotNorm = pilotCorr / (tile * tile);
        const isTampered = pilotNorm < 0.75;
        if (isTampered) {
          tamperedTiles += 1;
          ctxHeat.fillStyle = "rgba(255, 59, 92, 0.52)";
          ctxHeat.fillRect(tx * tile, ty * tile, tile, tile);
          ctxHeat.strokeStyle = "rgba(245, 158, 11, 0.75)";
          ctxHeat.strokeRect(tx * tile + 1, ty * tile + 1, tile - 2, tile - 2);
        } else {
          votes[(ty * tw + tx) % 64] += bitCorr;
        }
      }
    }

    let matched = 0;
    for (let i = 0; i < 64; i++) {
      if ((votes[i] >= 0 ? 1 : 0) === bits[i]) matched += 1;
    }

    setResult({
      origUrl: cOrig.toDataURL("image/png"),
      wmUrl: cWm.toDataURL("image/png"),
      atkUrl: cAtk.toDataURL("image/png"),
      heatUrl: cHeat.toDataURL("image/png"),
      psnr,
      attackPsnr,
      payloadHex,
      bitsMatched: matched,
      tamperedPct: (100 * tamperedTiles) / (th * tw),
    });
    setBusy(false);
  };

  return (
    <div className="obsidian-card rounded-2xl p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold text-white">
            Interactive Browser Lab · Test Your Own Photo (100% Client-Side)
          </h2>
          <p className="text-xs text-slate-400">
            Drop any local image to embed an invisible 64-bit tile-grid watermark, apply a local
            splice or JPEG-55 wash, and inspect real-time PSNR, bit recovery & tamper heatmap.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setMode("splice")}
            className={`rounded-lg border px-2.5 py-1 font-mono text-xs ${
              mode === "splice"
                ? "border-[#FF3B5C]/50 bg-[#FF3B5C]/15 text-[#FF3B5C]"
                : "border-white/10 text-slate-400"
            }`}
          >
            <Flame className="mr-1 inline h-3.5 w-3.5" />
            Local Splice
          </button>
          <button
            type="button"
            onClick={() => setMode("jpeg")}
            className={`rounded-lg border px-2.5 py-1 font-mono text-xs ${
              mode === "jpeg"
                ? "border-[#00E5FF]/50 bg-[#00E5FF]/15 text-[#00E5FF]"
                : "border-white/10 text-slate-400"
            }`}
          >
            <ShieldCheck className="mr-1 inline h-3.5 w-3.5" />
            JPEG-55 Wash
          </button>
          {result && (
            <button
              type="button"
              onClick={() => setResult(null)}
              className="rounded-lg border border-white/10 px-2 py-1 font-mono text-xs text-slate-400 hover:text-white"
            >
              <RotateCcw className="h-3.5 w-3.5" />
            </button>
          )}
        </div>
      </div>

      {!result ? (
        <div
          onClick={() => inputRef.current?.click()}
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault();
            const f = e.dataTransfer.files?.[0];
            if (f) runOnFile(f, mode);
          }}
          className="flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed border-[#00E5FF]/35 bg-[#090B10]/70 py-14 text-center transition hover:border-[#00E5FF] hover:bg-[#00E5FF]/5"
        >
          <Upload className="mb-2 h-8 w-8 text-[#00E5FF]" />
          <p className="text-sm font-medium text-white">
            {busy ? "Running client-side forensic pipeline..." : "Click or drag & drop any JPG / PNG photo"}
          </p>
          <p className="mt-1 font-mono text-xs text-slate-400">
            Processed locally in HTML5 Canvas — your photo never leaves your browser
          </p>
          <input
            ref={inputRef}
            type="file"
            accept="image/*"
            className="hidden"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) runOnFile(f, mode);
            }}
          />
        </div>
      ) : (
        <div className="space-y-3">
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            <div className="relative overflow-hidden rounded-xl border border-[#00E5FF]/30">
              <img src={result.wmUrl} alt="Watermarked" className="w-full object-cover" />
              <span className="absolute left-2 top-2 rounded bg-[#090B10]/85 px-2 py-0.5 font-mono text-[10px] text-[#00E5FF]">
                BLUE WATERMARKED · PSNR {result.psnr.toFixed(2)} dB
              </span>
            </div>
            <div className="relative overflow-hidden rounded-xl border border-[#FF3B5C]/30">
              <img src={result.atkUrl} alt="Attacked" className="w-full object-cover" />
              <img
                src={result.heatUrl}
                alt="Heatmap"
                className="pointer-events-none absolute inset-0 h-full w-full object-cover"
              />
              <span className="absolute left-2 top-2 rounded bg-[#090B10]/85 px-2 py-0.5 font-mono text-[10px] text-[#FF3B5C]">
                TAMPER OVERLAY · {result.tamperedPct.toFixed(1)}% FLAGGED
              </span>
            </div>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-white/10 bg-[#090B10] px-3 py-2 font-mono text-xs tabular-nums">
            <span className="text-slate-400">
              PAYLOAD <strong className="text-[#00E5FF]">{result.payloadHex}</strong>
            </span>
            <span className="text-[#10B981]">
              RECOVERED <strong>{result.bitsMatched}/64 bits</strong> (
              {((result.bitsMatched / 64) * 100).toFixed(1)}%)
            </span>
            <span className="text-slate-400">ATK PSNR {result.attackPsnr.toFixed(2)} dB</span>
          </div>
        </div>
      )}
    </div>
  );
}
