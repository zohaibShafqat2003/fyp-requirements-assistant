// apps/ui/src/components/pipeline/PipelineNodeRail.tsx
// Vertical left sidebar showing pipeline nodes as a step list.
"use client";

import { motion, AnimatePresence } from "framer-motion";
import {
  Search, Map, Brain, BookOpen, Layers, BarChart2,
  Layout, Code2, ShieldCheck, RefreshCw, Package,
  CheckCircle2, AlertCircle, Clock, type LucideIcon
} from "lucide-react";
import type { NodeState } from "@/types/pipeline";
import { NODE_META } from "@/types/pipeline";

// ── Lucide icon map ───────────────────────────────────────────────────────────
const NODE_ICON: Record<string, LucideIcon> = {
  NodeA:            Search,
  NodeB:            Map,
  DDA_Prepare:      Brain,
  RAG_Search:       BookOpen,
  System_Analyze:   Layers,
  Business_Analyze: BarChart2,
  UIUX_Design:      Layout,
  LeadDev_Plan:     Code2,
  Validate:         ShieldCheck,
  Gap_Apply:        RefreshCw,
  Compose:          Package,
};

// ── Layer group colours ───────────────────────────────────────────────────────
const LAYER_COLOR: Record<string, string> = {
  Extraction: "text-sky-400",
  Domain:     "text-violet-400",
  Agent:      "text-accent",
  Quality:    "text-amber-400",
  Output:     "text-emerald-400",
};

interface Props {
  nodes:          NodeState[];
  isDone?: boolean;
  selectedNodeId: string | null;
  onSelectNode:   (id: string) => void;
  hoveredNodeId:  string | null;
  setHoveredNodeId: (id: string | null) => void;
}

function formatLatency(ms: number): string {
  return ms < 1000 ? `${ms}ms` : `${(ms / 1000).toFixed(1)}s`;
}

export function PipelineNodeRail({ nodes, isDone = false, selectedNodeId, onSelectNode, hoveredNodeId, setHoveredNodeId }: Props) {
  const completedCount = nodes.filter(n => n.status === "completed").length;
  const accountedCount = nodes.filter(n => n.status !== "pending").length;
  const totalCount = isDone ? Math.max(accountedCount, completedCount, 1) : nodes.length;
  const shownCompleted = isDone ? totalCount : completedCount;

  return (
    <aside
      className="w-full lg:w-[220px] shrink-0 flex flex-col max-h-[240px] lg:max-h-none overflow-y-auto"
      style={{ backgroundColor: "transparent", borderRight: "1px solid rgba(255,255,255,0.07)", backdropFilter: "blur(12px)" }}
    >
      {/* Rail header */}
      <div
        className="px-4 py-3 shrink-0"
        style={{ borderBottom: "1px solid rgba(255,255,255,0.07)", backgroundColor: "transparent" }}
      >
        <p className="text-[9px] font-bold uppercase tracking-widest text-text-5">Pipeline Agents</p>
        <p className="text-[11px] text-text-4 mt-0.5">
          {shownCompleted} / {totalCount} complete
        </p>
      </div>

      {/* Node list */}
      <div className="flex-1 py-2 space-y-0.5 px-2">
        {NODE_META.map((meta, idx) => {
          const node = nodes.find(n => n.id === meta.id);
          const status = node?.status ?? "pending";
          const isSelected  = selectedNodeId === meta.id;
          const isRunning   = status === "running";
          const isCompleted = status === "completed";
          const isFailed    = status === "failed";
          const isPending   = status === "pending";
          const Icon = NODE_ICON[meta.id] ?? Package;
          const layerColor = LAYER_COLOR[meta.layer] ?? "text-text-4";

          return (
            <motion.button
              key={meta.id}
              onClick={() => node && status !== "pending" && onSelectNode(meta.id)}
              onMouseEnter={() => setHoveredNodeId(meta.id)}
              onMouseLeave={() => setHoveredNodeId(null)}
              disabled={isPending}
              className={[
                "w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-left transition-all duration-200 group relative outline-none focus:outline-none",
                isPending
                  ? "opacity-35 cursor-not-allowed"
                  : "cursor-pointer",
                isRunning
                  ? "bg-accent-bg/60"
                  : isSelected && !isPending
                    ? "bg-accent/10"
                    : !isPending
                      ? "hover:bg-white/[0.03]"
                      : "",
              ].join(" ")}
              animate={isRunning ? { opacity: [0.85, 1, 0.85] } : { opacity: 1 }}
              transition={isRunning ? { duration: 2, repeat: Infinity } : { duration: 0.15 }}
            >
              {/* Left accent bar for selected */}
              {isSelected && (
                <motion.div
                  layoutId="node-rail-selected"
                  className="absolute left-0 top-0 bottom-0 w-0.5 rounded-r bg-blue-500"
                />
              )}

              {/* Icon */}
              <div 
                className={[
                  "w-7 h-7 flex items-center justify-center shrink-0 rounded-full",
                  isRunning   ? "bg-accent-solid text-white"
                    : isCompleted ? "text-success bg-success/10"
                      : isFailed    ? "text-danger bg-danger/10"
                        : "text-text-5",
                ].join(" ")}
                style={isRunning ? { boxShadow: "0 0 10px var(--btn-glow)" } : {}}
              >
                {isRunning ? (
                  <motion.div
                    animate={{ rotate: 360 }}
                    transition={{ duration: 2, repeat: Infinity, ease: "linear" }}
                  >
                    <Icon className="w-3.5 h-3.5" strokeWidth={1.75} />
                  </motion.div>
                ) : (
                  <Icon className="w-3.5 h-3.5" strokeWidth={1.75} />
                )}
              </div>

              {/* Text */}
              <div className="flex-1 min-w-0">
                <p className={[
                  "text-[11px] font-semibold leading-tight truncate",
                  isRunning   ? "text-accent"
                    : isSelected  ? "text-blue-300"
                      : isCompleted ? "text-text-1"
                        : isFailed    ? "text-danger"
                          : "text-text-5",
                ].join(" ")}>
                  {meta.label}
                </p>
                <p className={`text-[9px] mt-0.5 font-medium ${layerColor} opacity-70`}>
                  {meta.layer}
                </p>
              </div>

              {/* Status badge */}
              <div className="shrink-0">
                {isRunning && (
                  <span className="relative flex h-2 w-2">
                    <motion.span
                      className="absolute inline-flex h-full w-full rounded-full bg-accent opacity-75"
                      animate={{ scale: [1, 2.2, 1], opacity: [0.7, 0, 0.7] }}
                      transition={{ duration: 1.5, repeat: Infinity }}
                    />
                    <span className="relative inline-flex h-2 w-2 rounded-full bg-accent" />
                  </span>
                )}
                {isCompleted && <CheckCircle2 className="w-3.5 h-3.5 text-success" />}
                {isFailed    && <AlertCircle  className="w-3.5 h-3.5 text-danger" />}
                {isPending   && <div className="w-1.5 h-1.5 rounded-full bg-white/10" />}
              </div>
            </motion.button>
          );
        })}
      </div>

      {/* Bottom latency summary */}
      <AnimatePresence>
        {nodes.some(n => n.latencyMs != null) && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            className="px-4 py-3 shrink-0 space-y-1"
            style={{ borderTop: "1px solid rgba(255,255,255,0.07)", backgroundColor: "transparent" }}
          >
            <p className="text-[9px] uppercase tracking-widest font-bold text-text-5 mb-2">Latency</p>
            {nodes
              .filter(n => n.latencyMs != null)
              .map(n => {
                const m = NODE_META.find(mm => mm.id === n.id);
                return (
                  <div key={n.id} className="flex items-center justify-between gap-2">
                    <span className="text-[10px] text-text-5 truncate">{m?.label ?? n.id}</span>
                    <span className="text-[10px] font-mono text-text-3 shrink-0 flex items-center gap-1">
                      <Clock className="w-2.5 h-2.5" />
                      {formatLatency(n.latencyMs!)}
                    </span>
                  </div>
                );
              })}
          </motion.div>
        )}
      </AnimatePresence>
    </aside>
  );
}
