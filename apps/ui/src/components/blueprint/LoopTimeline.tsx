// apps/ui/src/components/blueprint/LoopTimeline.tsx
"use client";

import { ArrowRight, CheckCircle2, RefreshCw, Wrench } from "lucide-react";
import type { LoopRecord } from "@/types/blueprint";

function DecisionBadge({ decision }: { decision: string }) {
  const lower = decision.toLowerCase();
  if (lower === "pass" || lower.includes("compose")) {
    return (
      <span className="flex items-center gap-1 rounded px-2 py-0.5 text-[8px] font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
        <CheckCircle2 className="h-3 w-3" />
        {decision}
      </span>
    );
  }
  if (lower === "loop") {
    return (
      <span className="flex items-center gap-1 rounded px-2 py-0.5 text-[8px] font-bold bg-amber-500/20 text-amber-300 border border-amber-500/30">
        <RefreshCw className="h-3 w-3" />
        loop
      </span>
    );
  }
  return (
    <span className="flex items-center gap-1 rounded px-2 py-0.5 text-[8px] font-bold bg-sky-500/20 text-sky-300 border border-sky-500/30">
      <Wrench className="h-3 w-3" />
      {decision}
    </span>
  );
}

function ScoreArrow({
  prev,
  curr,
  delta,
}: {
  prev: number | null;
  curr: number | null;
  delta: number | null;
}) {
  const fmt = (n: number | null) =>
    n !== null ? `${Math.round(n * 100)}%` : "—";

  const deltaColor =
    delta === null
      ? "text-slate-500"
      : delta > 0
      ? "text-emerald-400"
      : delta < 0
      ? "text-red-400"
      : "text-slate-400";

  return (
    <div className="flex items-center gap-1.5 text-[8px] font-mono">
      <span className="text-slate-400">{fmt(prev)}</span>
      <ArrowRight className="h-3 w-3 text-slate-600" />
      <span className="text-slate-200 font-bold">{fmt(curr)}</span>
      {delta !== null && (
        <span className={`${deltaColor} text-[8px]`}>
          ({delta > 0 ? "+" : ""}
          {Math.round(delta * 100)}%)
        </span>
      )}
    </div>
  );
}

export function LoopTimeline({ records }: { records: LoopRecord[] }) {
  if (!records?.length) {
    return (
      <p className="text-[8px] text-slate-500 italic">No loop history recorded.</p>
    );
  }

  return (
    <div className="loop-timeline relative space-y-3">
      {/* Vertical connecting line */}
      {records.length > 1 && (
        <div className="loop-timeline-line absolute left-[15px] top-8 bottom-4 w-px bg-slate-700" />
      )}

      {records.map((rec: LoopRecord, i: number) => (
        <div key={i} className="flex gap-3">
          {/* Iteration circle */}
          <div className="loop-timeline-dot shrink-0 h-8 w-8 rounded-full border-2 border-slate-600 bg-slate-800 flex items-center justify-center z-10">
            <span className="text-[8px] font-bold text-slate-300">{rec.iter_no}</span>
          </div>

          {/* Content card */}
          <div className="loop-timeline-card flex-1 rounded-lg border border-slate-700/50 bg-slate-800/40 px-3 py-2 space-y-1.5">
            <div className="flex items-center gap-2 flex-wrap">
              <DecisionBadge decision={rec.decision} />
              <ScoreArrow
                prev={rec.quality_score_prev}
                curr={rec.coverage_adjusted_score ?? rec.quality_score}
                delta={rec.delta}
              />
            </div>
            {rec.guard && (
              <p className="loop-timeline-guard text-[8px] font-mono text-slate-500">
                guard: <span className="text-slate-400">{rec.guard}</span>
              </p>
            )}
            {rec.reason && (
              <p className="loop-timeline-reason text-[8px] text-slate-400 leading-relaxed">{rec.reason}</p>
            )}
          </div>
        </div>
      ))}
    </div>
  );
}
