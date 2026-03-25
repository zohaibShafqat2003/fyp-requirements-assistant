// apps/ui/src/components/blueprint/nodes/TraceNode.tsx
"use client";

import { memo } from "react";
import { Handle, Position } from "@xyflow/react";
import type { NodeProps, Node } from "@xyflow/react";
import type { TraceNodeData } from "@/types/traceability";

// ── Style config per node type ────────────────────────────────────────────────

// ── Style config per node type ────────────────────────────────────────────────

const STYLE_MAP: Record<
  TraceNodeData["nodeType"],
  { border: string; bg: string; accent: string; badgeBg: string; icon: string; label: string; shadowHover: string }
> = {
  story:     { border: "border-indigo-500/40",  bg: "bg-indigo-950/40",  accent: "text-indigo-300", badgeBg: "bg-indigo-600",  icon: "📖", label: "Story",  shadowHover: "hover:shadow-[0_0_20px_rgba(99,102,241,0.2)]" },
  screen:    { border: "border-violet-500/40",  bg: "bg-violet-950/40",  accent: "text-violet-300", badgeBg: "bg-violet-600",  icon: "🖥️",  label: "Screen", shadowHover: "hover:shadow-[0_0_20px_rgba(139,92,246,0.2)]" },
  api:       { border: "border-teal-500/40",    bg: "bg-teal-950/40",    accent: "text-teal-300",   badgeBg: "bg-teal-600",    icon: "🔗",  label: "API",    shadowHover: "hover:shadow-[0_0_20px_rgba(20,184,166,0.2)]" },
  datamodel: { border: "border-amber-500/40",   bg: "bg-amber-950/40",   accent: "text-amber-300",  badgeBg: "bg-amber-600",   icon: "🗃️",  label: "Model",  shadowHover: "hover:shadow-[0_0_20px_rgba(245,158,11,0.2)]" },
  nfr:       { border: "border-rose-500/40",    bg: "bg-rose-950/40",    accent: "text-rose-300",   badgeBg: "bg-rose-600",    icon: "⚙️",  label: "NFR",    shadowHover: "hover:shadow-[0_0_20px_rgba(244,63,94,0.2)]" },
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
        "relative rounded-xl border px-4 py-3.5 w-[240px] cursor-pointer",
        "shadow-lg backdrop-blur-md transition-all duration-300 ease-out",
        s.border, s.bg,
        `hover:border-opacity-100 hover:-translate-y-1 ${s.shadowHover}`,
        selected ? "ring-2 ring-white/80 shadow-xl scale-[1.02] bg-opacity-80 border-opacity-100" : "",
      ].join(" ")}
    >
      <Handle type="target" position={Position.Top}    className="!bg-slate-400 !w-2.5 !h-2.5 !border-2 !border-slate-800 !rounded-full transition-transform hover:scale-125" />
      <Handle type="source" position={Position.Bottom} className="!bg-slate-400 !w-2.5 !h-2.5 !border-2 !border-slate-800 !rounded-full transition-transform hover:scale-125" />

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
