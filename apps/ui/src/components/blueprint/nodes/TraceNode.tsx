// apps/ui/src/components/blueprint/nodes/TraceNode.tsx
"use client";

import { memo } from "react";
import { Handle, Position } from "@xyflow/react";
import type { NodeProps, Node } from "@xyflow/react";
import type { TraceNodeData } from "@/types/traceability";

// ── Style config per node type ────────────────────────────────────────────────

const STYLE_MAP: Record<
  TraceNodeData["nodeType"],
  { border: string; bg: string; accent: string; badgeBg: string; icon: string; label: string }
> = {
  story:     { border: "border-indigo-600/60",  bg: "bg-indigo-950/70",  accent: "text-indigo-300", badgeBg: "bg-indigo-600",  icon: "📖", label: "Story"  },
  screen:    { border: "border-violet-600/60",  bg: "bg-violet-950/70",  accent: "text-violet-300", badgeBg: "bg-violet-600",  icon: "🖥️",  label: "Screen" },
  api:       { border: "border-teal-600/60",    bg: "bg-teal-950/70",    accent: "text-teal-300",   badgeBg: "bg-teal-600",    icon: "🔗",  label: "API"    },
  datamodel: { border: "border-amber-600/60",   bg: "bg-amber-950/70",   accent: "text-amber-300",  badgeBg: "bg-amber-600",   icon: "🗃️",  label: "Model"  },
  nfr:       { border: "border-rose-600/60",    bg: "bg-rose-950/70",    accent: "text-rose-300",   badgeBg: "bg-rose-600",    icon: "⚙️",  label: "NFR"    },
};

// ── HTTP method colours ────────────────────────────────────────────────────────
const METHOD_CLS: Record<string, string> = {
  GET:    "bg-emerald-700 text-emerald-100",
  POST:   "bg-blue-700    text-blue-100",
  PUT:    "bg-amber-700   text-amber-100",
  PATCH:  "bg-orange-700  text-orange-100",
  DELETE: "bg-rose-700    text-rose-100",
};

function subLine(data: TraceNodeData): string {
  switch (data.nodeType) {
    case "story":     return data.persona;
    case "screen":    return `${data.componentCount} component${data.componentCount !== 1 ? "s" : ""}`;
    case "api":       return data.purpose ? data.purpose.slice(0, 42) : data.resource;
    case "datamodel": return `${data.fieldCount} field${data.fieldCount !== 1 ? "s" : ""}`;
    case "nfr":       return `${data.controlCount} control${data.controlCount !== 1 ? "s" : ""}`;
  }
}

type TraceNodeType = Node<TraceNodeData, "traceNode">;

export const TraceNodeComponent = memo(function TraceNodeComponent({
  data,
  selected,
}: NodeProps<TraceNodeType>) {
  const s = STYLE_MAP[data.nodeType];

  return (
    <div
      className={[
        "relative rounded-xl border px-3.5 py-3 w-[220px] cursor-pointer",
        "shadow-lg transition-all duration-150",
        s.border, s.bg,
        "hover:brightness-125 hover:-translate-y-px hover:shadow-xl",
        selected ? "ring-2 ring-white/60 shadow-2xl brightness-110" : "",
      ].join(" ")}
    >
      <Handle type="target" position={Position.Top}    className="!bg-slate-500 !w-2 !h-2 !border-0 !rounded-full" />
      <Handle type="source" position={Position.Bottom} className="!bg-slate-500 !w-2 !h-2 !border-0 !rounded-full" />

      {/* Header: icon + type badge + (API) method badge */}
      <div className="flex items-center gap-1.5 mb-2">
        <span className="text-sm leading-none">{s.icon}</span>
        <span className={`text-[9px] font-bold uppercase tracking-widest px-1.5 py-0.5 rounded text-white ${s.badgeBg}`}>
          {s.label}
        </span>
        {data.nodeType === "api" && (
          <span className={`text-[9px] font-bold uppercase px-1.5 py-0.5 rounded ${METHOD_CLS[data.method] ?? "bg-slate-600 text-slate-100"}`}>
            {data.method}
          </span>
        )}
      </div>

      {/* Main label */}
      <p
        className={`text-xs font-semibold leading-snug ${s.accent} ${data.nodeType === "api" ? "font-mono break-all line-clamp-2 text-[10px]" : "truncate"}`}
        title={data.label}
      >
        {data.nodeType === "api" ? data.label.split(" ").slice(1).join(" ") : data.label}
      </p>

      {/* Secondary line */}
      <p className="text-[10px] text-slate-500 mt-1 truncate leading-tight" title={subLine(data)}>
        {subLine(data)}
      </p>
    </div>
  );
});
