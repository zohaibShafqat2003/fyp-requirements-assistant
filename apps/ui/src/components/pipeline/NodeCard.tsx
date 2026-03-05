// apps/ui/src/components/pipeline/NodeCard.tsx
"use client";
import { CheckCircle2, Loader2, AlertCircle, Circle, Clock, Hash } from "lucide-react";
import type { NodeState, NodeMeta } from "@/types/pipeline";
import { NODE_TASK_HINT } from "@/types/pipeline";

interface NodeCardProps {
  node: NodeState;
  meta: NodeMeta;
  isSelected: boolean;
  onSelect: () => void;
}

function StatusIcon({ status }: { status: NodeState["status"] }) {
  switch (status) {
    case "running":
      return <Loader2 className="h-3.5 w-3.5 text-blue-400 animate-spin shrink-0" />;
    case "completed":
      return <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400 shrink-0" />;
    case "failed":
      return <AlertCircle className="h-3.5 w-3.5 text-red-400 shrink-0" />;
    default:
      return <Circle className="h-3.5 w-3.5 text-slate-600 shrink-0" />;
  }
}

export function NodeCard({ node, meta, isSelected, onSelect }: NodeCardProps) {
  const isRunning = node.status === "running";
  const isCompleted = node.status === "completed";
  const isFailed = node.status === "failed";

  return (
    <button
      onClick={onSelect}
      className={[
        "w-full rounded-lg border px-3 py-2.5 text-left transition-colors",
        isSelected
          ? "border-indigo-500/60 bg-indigo-900/30"
          : isRunning
          ? "border-blue-500/50 bg-blue-900/20 animate-pulse"
          : isCompleted
          ? "border-emerald-700/40 bg-emerald-900/10 hover:border-emerald-600/60"
          : isFailed
          ? "border-red-700/40 bg-red-900/10"
          : "border-slate-700/40 bg-slate-800/30 hover:border-slate-600/60",
      ].join(" ")}
    >
      {/* Row: icon + label + layer badge */}
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0">
          <StatusIcon status={node.status} />
          <span
            className={[
              "text-sm font-medium truncate",
              isRunning
                ? "text-blue-300"
                : isCompleted
                ? "text-emerald-300"
                : isFailed
                ? "text-red-300"
                : "text-slate-400",
            ].join(" ")}
          >
            {meta.label}
          </span>
        </div>
        <span className="shrink-0 text-[10px] text-slate-500 font-mono">
          {meta.layer}
        </span>
      </div>

      {/* Running: task hint */}
      {isRunning && (
        <p className="mt-1 text-xs text-blue-400/80 italic leading-tight">
          {NODE_TASK_HINT[node.id] ?? "Processing…"}
        </p>
      )}

      {/* Completed: latency + state hash */}
      {isCompleted && (
        <div className="mt-1 flex items-center gap-3 text-xs text-slate-500">
          {node.latencyMs !== undefined && (
            <span className="flex items-center gap-0.5">
              <Clock className="h-2.5 w-2.5" />
              {node.latencyMs < 1000
                ? `${node.latencyMs}ms`
                : `${(node.latencyMs / 1000).toFixed(1)}s`}
            </span>
          )}
          {node.stateSha256 && (
            <span className="flex items-center gap-0.5 font-mono">
              <Hash className="h-2.5 w-2.5" />
              {node.stateSha256.slice(0, 8)}
            </span>
          )}
        </div>
      )}

      {/* Failed: error message */}
      {isFailed && node.errorMessage && (
        <p className="mt-1 text-[10px] text-red-400/80 truncate">
          {node.errorMessage}
        </p>
      )}
    </button>
  );
}
