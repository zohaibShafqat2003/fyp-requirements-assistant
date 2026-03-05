// apps/ui/src/components/pipeline/CompletionCTA.tsx
"use client";
import {
  CheckCircle2,
  ExternalLink,
  Download,
  Network,
} from "lucide-react";

interface CompletionCTAProps {
  runId: string;
  apiBase: string;
}

export function CompletionCTA({ runId, apiBase }: CompletionCTAProps) {
  return (
    <div className="shrink-0 border-t border-emerald-700/40 bg-emerald-950/70 backdrop-blur-sm px-4 py-3">
      <div className="flex flex-wrap items-center justify-between gap-4">
        {/* Status */}
        <div className="flex items-center gap-2.5">
          <CheckCircle2 className="h-5 w-5 text-emerald-400 shrink-0" />
          <div>
            <p className="text-sm font-semibold text-emerald-300">
              Run Completed — Artefacts Ready
            </p>
            <p className="text-[10px] text-slate-500">
              Click any button below to explore the results.
            </p>
          </div>
        </div>

        {/* Action buttons */}
        <div className="flex flex-wrap items-center gap-2">
          <a
            href={`/run/${runId}?view=blueprint`}
            className="flex items-center gap-1.5 rounded-md bg-emerald-600 hover:bg-emerald-500 px-3 py-1.5 text-xs font-semibold text-white transition-colors"
          >
            <ExternalLink className="h-3.5 w-3.5" />
            View Artefacts
          </a>

          <a
            href={`/run/${runId}?view=traceability`}
            className="flex items-center gap-1.5 rounded-md bg-slate-700 hover:bg-slate-600 px-3 py-1.5 text-xs font-medium text-slate-200 transition-colors"
          >
            <Network className="h-3.5 w-3.5" />
            Traceability
          </a>

          <a
            href={`${apiBase}/maf/runs/${runId}/bundle`}
            target="_blank"
            rel="noopener noreferrer"
            className="flex items-center gap-1.5 rounded-md bg-slate-700 hover:bg-slate-600 px-3 py-1.5 text-xs font-medium text-slate-200 transition-colors"
          >
            <Download className="h-3.5 w-3.5" />
            Download Bundle
          </a>
        </div>
      </div>
    </div>
  );
}
