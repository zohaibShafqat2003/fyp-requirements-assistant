// apps/ui/src/components/blueprint/QualitySection.tsx
"use client";

import { useState } from "react";
import {
  ShieldCheck,
  ChevronDown,
  ChevronRight,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Activity,
} from "lucide-react";
import type { QualityReport } from "@/types/quality";
import type { GapReport } from "@/types/gaps";
import type { LoopRecord } from "@/types/blueprint";
import { QualityGauge } from "./QualityGauge";
import { LoopTimeline } from "./LoopTimeline";
import { QualityPanel } from "@/components/QualityPanel";
import { GapPanel } from "@/components/GapPanel";

interface Props {
  qualityScore: number | null;
  iterNo: number;
  loopHistory: LoopRecord[];
  qualityReport: QualityReport | null;
  gapReport: GapReport | null;
}

function RoutingBanner({
  iterNo,
  loopHistory,
}: {
  score: number | null;
  iterNo: number;
  loopHistory: LoopRecord[];
}) {
  const lastRecord =
    loopHistory.length > 0 ? loopHistory[loopHistory.length - 1] : null;
  const finalDecision = lastRecord?.decision?.toLowerCase() ?? "pass";
  const passed =
    finalDecision === "pass" || finalDecision.includes("compose");
  const stopReason = lastRecord?.reason ?? null;

  if (passed) {
    return (
      <div className="flex-1 rounded-xl border border-emerald-500/20 bg-emerald-500/5 px-5 py-4 flex flex-col justify-center items-start gap-1 shadow-[inset_1px_1px_2px_rgba(255,255,255,0.02)]">
        <div className="flex items-center gap-2 mb-1 text-emerald-400">
          <CheckCircle2 className="h-5 w-5 drop-shadow-[0_0_8px_rgba(16,185,129,0.5)]" />
          <p className="text-[14px] font-bold tracking-tight">Passed Validation</p>
        </div>
        <p className="text-[11px] font-black uppercase tracking-[0.2em] text-emerald-500/50">Iteration {iterNo}</p>
        {stopReason && (
          <p className="text-[12px] font-medium text-emerald-200/60 mt-2 leading-relaxed bg-zinc-950/40 px-3 py-2 rounded-lg border border-emerald-500/10 shadow-inner w-full">
            {stopReason}
          </p>
        )}
      </div>
    );
  }

  const hitMaxIter =
    finalDecision.includes("max") || iterNo >= 2;
  if (hitMaxIter) {
    return (
      <div className="flex-1 rounded-xl border border-amber-500/20 bg-amber-500/5 px-5 py-4 flex flex-col justify-center items-start gap-1 shadow-[inset_1px_1px_2px_rgba(255,255,255,0.02)]">
        <div className="flex items-center gap-2 mb-1 text-amber-400">
          <AlertTriangle className="h-5 w-5 drop-shadow-[0_0_8px_rgba(245,158,11,0.5)]" />
          <p className="text-[14px] font-bold tracking-tight">Max Iterations ({iterNo})</p>
        </div>
        <p className="text-[11px] font-black uppercase tracking-[0.2em] text-amber-500/50">Forced Exit</p>
        {stopReason && (
          <p className="text-[12px] font-medium text-amber-200/60 mt-2 leading-relaxed bg-zinc-950/40 px-3 py-2 rounded-lg border border-amber-500/10 shadow-inner w-full">
            {stopReason}
          </p>
        )}
      </div>
    );
  }

  return (
    <div className="flex-1 rounded-xl border border-rose-500/20 bg-rose-500/5 px-5 py-4 flex flex-col justify-center items-start gap-1 shadow-[inset_1px_1px_2px_rgba(255,255,255,0.02)]">
      <div className="flex items-center gap-2 mb-1 text-rose-400">
        <XCircle className="h-5 w-5 drop-shadow-[0_0_8px_rgba(244,63,94,0.5)]" />
        <p className="text-[14px] font-bold tracking-tight">Validation Failed</p>
      </div>
      <p className="text-[11px] font-black uppercase tracking-[0.2em] text-rose-500/50">Loop Terminated</p>
      {stopReason && (
        <p className="text-[12px] font-medium text-rose-200/60 mt-2 leading-relaxed bg-zinc-950/40 px-3 py-2 rounded-lg border border-rose-500/10 shadow-inner w-full">
          {stopReason}
        </p>
      )}
    </div>
  );
}

export function QualitySection({
  qualityScore,
  iterNo,
  loopHistory,
  qualityReport,
  gapReport,
}: Props) {
  const [timelineOpen, setTimelineOpen] = useState(false);
  const score = qualityScore ?? 0;

  return (
    <div className="quality-section h-full overflow-y-auto px-4 sm:px-6 lg:px-8 py-5 sm:py-7 bg-zinc-950 space-y-8 scrollbar-none">
      
      {/* ── MISSION HEALTH HEADER ── */}
      <div className="quality-hero rounded-2xl border border-blue-500/20 bg-zinc-900/60 backdrop-blur-md p-6 shadow-sm overflow-hidden relative">
        <div className="absolute top-0 right-0 w-[400px] h-[400px] bg-blue-500/5 blur-[100px] rounded-full pointer-events-none -translate-y-1/2 translate-x-1/2" />
        
        <div className="flex items-center gap-3 mb-6 relative">
          <div className="flex items-center justify-center w-10 h-10 rounded-xl bg-blue-500/10 border border-blue-500/20 shadow-[0_0_15px_rgba(59,130,246,0.2)]">
            <Activity className="h-5 w-5 text-blue-400" />
          </div>
          <div>
            <h2 className="quality-heading text-[16px] font-black tracking-tight text-transparent bg-clip-text bg-gradient-to-r from-zinc-100 to-zinc-400 drop-shadow-sm">Mission Health</h2>
            <p className="text-[10px] font-bold uppercase tracking-[0.2em] text-blue-500/70">
              {iterNo} iteration{iterNo !== 1 ? "s" : ""} · {loopHistory.length} Record{loopHistory.length !== 1 ? "s" : ""}
            </p>
          </div>
        </div>

        {qualityScore !== null && (
          <div className="flex flex-col sm:flex-row items-stretch gap-6 relative">
            <div className="quality-gauge-shell shrink-0 flex items-center justify-center p-4 bg-zinc-950/60 rounded-xl border border-white/5 shadow-inner min-w-[160px]">
              <QualityGauge score={score} size={110} />
            </div>
            <RoutingBanner
              score={qualityScore}
              iterNo={iterNo}
              loopHistory={loopHistory}
            />
          </div>
        )}
      </div>

      {/* ── LOOP TIMELINE TERMINAL ── */}
      {loopHistory.length > 0 && (
        <div className="quality-timeline rounded-xl border border-white/5 bg-zinc-900/30 overflow-hidden shadow-sm transition-colors hover:border-zinc-700/60">
          <button
            onClick={() => setTimelineOpen((o) => !o)}
            className="w-full flex items-center gap-3 px-5 py-4 text-left hover:bg-zinc-800/30 transition-colors"
          >
            <div className="quality-timeline-icon w-6 h-6 rounded-full bg-zinc-800/40 flex items-center justify-center border border-zinc-700/50 shrink-0">
              {timelineOpen ? (
                <ChevronDown className="h-3 w-3 text-zinc-400" />
              ) : (
                <ChevronRight className="h-3 w-3 text-zinc-400" />
              )}
            </div>
            <span className="font-bold text-[13px] text-zinc-300 flex-1 tracking-tight">
              Validation Protocol History
            </span>
            <span className="quality-timeline-badge text-[10px] font-black uppercase tracking-[0.2em] px-2 py-0.5 rounded-md bg-zinc-800 border border-white/5 text-zinc-500">
              {loopHistory.length} Tix
            </span>
          </button>
          
          {timelineOpen && (
            <div className="quality-timeline-body border-t border-white/5 bg-zinc-950/40 px-5 py-5">
              <LoopTimeline records={loopHistory} />
            </div>
          )}
        </div>
      )}

      {/* ── CORE METRICS & GAPS PANELS ── */}
      <div className="space-y-10">
        {qualityReport && <QualityPanel report={qualityReport} />}
        {gapReport && <GapPanel report={gapReport} />}
        
        {!qualityReport && !gapReport && (
          <div className="quality-empty flex flex-col items-center justify-center py-12 rounded-xl border-2 border-dashed border-white/5 bg-zinc-900/20">
             <ShieldCheck className="h-8 w-8 text-zinc-700 mb-3" />
             <p className="text-[12px] font-black uppercase tracking-widest text-zinc-600">No telemetry recorded</p>
          </div>
        )}
      </div>

      <div className="h-8" />
    </div>
  );
}
