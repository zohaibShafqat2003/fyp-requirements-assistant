// apps/ui/src/components/blueprint/BlueprintHeader.tsx
import type { ReactNode } from "react";
import type { RunMeta } from "@/types/blueprint";
import { Badge } from "@/components/ui/badge";
import { CheckCircle2, Clock, AlertCircle, Loader2 } from "lucide-react";

interface BlueprintHeaderProps {
  meta: RunMeta;
  projectTitle: string | null;
  storyCount: number;
  viewModeSlot?: ReactNode;
}

function StatusBadge({ status }: { status: RunMeta["status"] }) {
  switch (status) {
    case "complete":
      return (
        <span className="inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-[8px] font-semibold bg-emerald-500/20 text-emerald-400 border border-emerald-500/40">
          <CheckCircle2 className="w-3 h-3" />
          Generation Complete
        </span>
      );
    case "running":
      return (
        <span className="inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-[8px] font-semibold bg-blue-500/20 text-blue-400 border border-blue-500/40">
          <Loader2 className="w-3 h-3 animate-spin" />
          Running
        </span>
      );
    case "error":
      return (
        <span className="inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-[8px] font-semibold bg-red-500/20 text-red-400 border border-red-500/40">
          <AlertCircle className="w-3 h-3" />
          Error
        </span>
      );
    default:
      return (
        <span className="inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-[8px] font-semibold bg-slate-700/60 text-slate-400 border border-slate-600">
          <Clock className="w-3 h-3" />
          Pending
        </span>
      );
  }
}

export function BlueprintHeader({
  meta,
  projectTitle,
  storyCount,
  viewModeSlot,
}: BlueprintHeaderProps) {
  const shortRunId = meta.run_id;
  const seed = meta.config_json?.seed;
  const model = meta.config_json?.model_id;

  return (
    <header className="border-b border-slate-700/60 bg-slate-900/80 px-6 py-3 shrink-0">
      {/* Top row: branding + status */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <span className="text-[7px] font-bold tracking-widest text-slate-500 uppercase">
            AIMARES
          </span>
          <span className="text-slate-600">·</span>
          <h1 className="text-[10px] font-semibold text-slate-100">
            {projectTitle ?? "Project Blueprint"}
          </h1>
        </div>
        <div className="flex items-center gap-3">
          {viewModeSlot}
          <StatusBadge status={meta.status} />
        </div>
      </div>

      {/* Bottom row: metadata pills */}
      <div className="mt-1.5 flex flex-wrap items-center gap-3 text-[8px] text-slate-500">
        <span>
          Run:{" "}
          <code className="font-mono text-slate-300 select-all">{shortRunId}</code>
        </span>
        {meta.domain && (
          <>
            <span className="text-slate-700">|</span>
            <span>
              Domain:{" "}
              <strong className="text-slate-300 font-medium">{meta.domain}</strong>
            </span>
          </>
        )}
        {storyCount > 0 && (
          <>
            <span className="text-slate-700">|</span>
            <span>
              Stories:{" "}
              <strong className="text-slate-300 font-medium">{storyCount}</strong>
            </span>
          </>
        )}
        {seed !== undefined && (
          <>
            <span className="text-slate-700">|</span>
            <span title="Determinism seed">Seed: {seed}</span>
          </>
        )}
        {model && (
          <>
            <span className="text-slate-700">|</span>
            <span className="text-slate-400">{model}</span>
          </>
        )}
      </div>
    </header>
  );
}
