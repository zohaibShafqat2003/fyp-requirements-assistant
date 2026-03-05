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
      <div className="flex-1 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 flex items-start gap-3">
        <CheckCircle2 className="h-5 w-5 text-emerald-400 shrink-0 mt-0.5" />
        <div>
          <p className="text-sm font-bold text-emerald-300">
            Passed on iteration {iterNo}
          </p>
          {stopReason && (
            <p className="text-xs text-emerald-400/70 mt-0.5">{stopReason}</p>
          )}
        </div>
      </div>
    );
  }

  const hitMaxIter =
    finalDecision.includes("max") || iterNo >= 2;
  if (hitMaxIter) {
    return (
      <div className="flex-1 rounded-lg border border-amber-500/30 bg-amber-500/10 px-4 py-3 flex items-start gap-3">
        <AlertTriangle className="h-5 w-5 text-amber-400 shrink-0 mt-0.5" />
        <div>
          <p className="text-sm font-bold text-amber-300">
            Max iterations reached ({iterNo})
          </p>
          {stopReason && (
            <p className="text-xs text-amber-400/70 mt-0.5">{stopReason}</p>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="flex-1 rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-3 flex items-start gap-3">
      <XCircle className="h-5 w-5 text-red-400 shrink-0 mt-0.5" />
      <div>
        <p className="text-sm font-bold text-red-300">
          Quality check did not pass
        </p>
        {stopReason && (
          <p className="text-xs text-red-400/70 mt-0.5">{stopReason}</p>
        )}
      </div>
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
    <div className="h-full overflow-y-auto px-6 py-5 space-y-6">
      {/* Panel header */}
      <div className="flex items-center gap-3">
        <ShieldCheck className="h-5 w-5 text-emerald-400 shrink-0" />
        <div>
          <h2 className="text-base font-bold text-slate-100">Quality Report</h2>
          <p className="text-xs text-slate-500">
            {iterNo} iteration{iterNo !== 1 ? "s" : ""} ·{" "}
            {loopHistory.length} loop record
            {loopHistory.length !== 1 ? "s" : ""}
          </p>
        </div>
      </div>

      {/* Gauge + Routing Banner row */}
      {qualityScore !== null && (
        <div className="flex items-center gap-6">
          <QualityGauge score={score} size={120} />
          <RoutingBanner
            score={qualityScore}
            iterNo={iterNo}
            loopHistory={loopHistory}
          />
        </div>
      )}

      {/* Loop Timeline (collapsible) */}
      {loopHistory.length > 0 && (
        <div>
          <button
            onClick={() => setTimelineOpen((o) => !o)}
            className="w-full flex items-center gap-2 text-left py-1.5 group"
          >
            <span className="text-slate-400 group-hover:text-slate-300 transition-colors">
              {timelineOpen ? (
                <ChevronDown className="h-4 w-4" />
              ) : (
                <ChevronRight className="h-4 w-4" />
              )}
            </span>
            <span className="font-semibold text-sm text-slate-300">
              Validation Loop History
            </span>
            <span className="rounded-full bg-slate-700 text-slate-400 text-xs px-2 py-0.5">
              {loopHistory.length}
            </span>
          </button>
          {timelineOpen && (
            <div className="mt-3">
              <LoopTimeline records={loopHistory} />
            </div>
          )}
        </div>
      )}

      <div className="border-t border-slate-800" />

      {/* Existing Quality + Gap panels */}
      {qualityReport && <QualityPanel report={qualityReport} />}
      {gapReport && <GapPanel report={gapReport} />}
      {!qualityReport && !gapReport && (
        <p className="text-xs text-slate-500 italic py-4 text-center">
          No quality data available for this run.
        </p>
      )}

      <div className="h-8" />
    </div>
  );
}
