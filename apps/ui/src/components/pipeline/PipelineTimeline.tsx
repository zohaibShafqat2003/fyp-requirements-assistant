// apps/ui/src/components/pipeline/PipelineTimeline.tsx
"use client";

import { useEffect, useRef, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { CheckCircle2, AlertCircle } from "lucide-react";
import type { NodeState } from "@/types/pipeline";
import { NODE_META, NODE_TASK_HINT } from "@/types/pipeline";

// ─── Node metadata ────────────────────────────────────────────────────────────

const NODE_ICON: Record<string, string> = {
  NodeA: "🔍",
  NodeB: "🗺️",
  DDA_Prepare: "🧠",
  RAG_Search: "📚",
  System_Analyze: "🏗️",
  Business_Analyze: "📝",
  UIUX_Design: "🎨",
  LeadDev_Plan: "💻",
  Validate: "✅",
  Gap_Apply: "🔄",
  Compose: "📦",
};

// ─── Generic running flash effect ──────────────────────────────────────

function AgentIconEffect({ icon }: { icon: string }) {
  return (
    <div className="relative w-6 h-6 flex items-center justify-center shrink-0">
      <span className="text-sm leading-none z-10 relative">{icon}</span>
      <motion.div
        className="absolute inset-0 rounded-full z-0"
        animate={{ opacity: [0, 0.4, 0], scale: [0.8, 1.4, 0.8] }}
        transition={{ duration: 1.6, repeat: Infinity, ease: "easeInOut" }}
        style={{ background: "radial-gradient(circle, var(--accent) 0%, transparent 70%)" }}
      />
    </div>
  );
}

// ─── Single node pill (Horizontal) ─────────────────────────────────────────────────────────

interface NodePillProps {
  node: NodeState;
  idx: number;
  isSelected: boolean;
  justCompleted: boolean;
  onSelect: () => void;
}

function NodePill({ node, idx, isSelected, justCompleted, onSelect }: NodePillProps) {
  const meta = NODE_META.find(m => m.id === node.id)!;
  const icon = NODE_ICON[node.id] ?? "⚙️";

  const isRunning = node.status === "running";
  const isCompleted = node.status === "completed";
  const isFailed = node.status === "failed";
  const isPending = node.status === "pending";

  return (
    <motion.button
      layout
      onClick={onSelect}
      className={[
        "relative flex items-center gap-2 px-3 py-1.5 rounded-full border text-left transition-all duration-300 whitespace-nowrap shrink-0",
        isRunning
          ? "border-accent bg-accent-bg shadow-[0_0_12px_var(--btn-glow)] z-20 overflow-visible"
          : isSelected && isCompleted
            ? "border-accent/40 bg-card z-10"
            : isCompleted
              ? "border-border-default bg-card hover:border-success/40 z-10"
              : isFailed
                ? "border-danger/40 bg-danger-bg z-10"
                : "border-border-default/30 opacity-40 grayscale z-0",
      ].join(" ")}
      animate={isRunning ? { scale: [1, 1.02, 1] } : { scale: 1 }}
      transition={isRunning ? { duration: 2, repeat: Infinity, ease: "easeInOut" } : { duration: 0.2 }}
    >
      {/* Background flash for completion */}
      {justCompleted && (
        <motion.div
          className="absolute inset-0 rounded-full bg-success/30 pointer-events-none"
          initial={{ opacity: 1 }}
          animate={{ opacity: 0 }}
          transition={{ duration: 0.8 }}
        />
      )}

      {/* Index Badge */}
      <div className={[
        "flex items-center justify-center w-4 h-4 rounded-full text-[9px] font-bold tabular-nums shrink-0",
        isRunning ? "bg-accent-solid text-white"
          : isCompleted ? "bg-success/20 text-success"
            : isFailed ? "bg-danger bg-danger/20 text-danger"
              : "bg-chip text-text-4",
      ].join(" ")}>
        {idx + 1}
      </div>

      {/* Label & Icon */}
      <div className="flex items-center gap-1.5">
        {isRunning ? (
          <AgentIconEffect icon={icon} />
        ) : (
          <span className="text-xs leading-none">{icon}</span>
        )}
        <span className={[
          "text-xs font-semibold tracking-tight",
          isRunning ? "text-accent" : isCompleted ? "text-text-1" : isFailed ? "text-danger" : "text-text-4"
        ].join(" ")}>
          {meta.label}
        </span>
      </div>

      {/* Status icon (right) */}
      {isCompleted && <CheckCircle2 className="w-3.5 h-3.5 text-success ml-1 -mr-0.5" />}
      {isFailed && <AlertCircle className="w-3.5 h-3.5 text-danger ml-1 -mr-0.5" />}

    </motion.button>
  );
}

// ─── Main timeline component ──────────────────────────────────────────────────

interface PipelineTimelineProps {
  nodes: NodeState[];
  selectedNodeId: string | null;
  onSelectNode: (id: string) => void;
}

export function PipelineTimeline({ nodes, selectedNodeId, onSelectNode }: PipelineTimelineProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const prevStatusRef = useRef<Record<string, string>>({});
  const [justCompleted, setJustCompleted] = useState<Set<string>>(new Set());

  // Auto-scroll to running node
  useEffect(() => {
    const runningIdx = nodes.findIndex(n => n.status === "running");
    if (runningIdx >= 0 && containerRef.current) {
      const container = containerRef.current;
      const child = container.children[runningIdx] as HTMLElement;
      if (child) {
        const targetScroll = child.offsetLeft - (container.clientWidth / 2) + (child.clientWidth / 2);
        container.scrollTo({ left: targetScroll, behavior: "smooth" });
      }
    }
  }, [nodes]);

  // Flash completions
  useEffect(() => {
    const prev = prevStatusRef.current;
    const newlyDone: string[] = [];
    for (const node of nodes) {
      if (prev[node.id] === "running" && node.status === "completed") newlyDone.push(node.id);
      prev[node.id] = node.status;
    }
    if (newlyDone.length > 0) {
      setJustCompleted(s => { const n = new Set(s); newlyDone.forEach(id => n.add(id)); return n; });
      setTimeout(() => {
        setJustCompleted(s => { const n = new Set(s); newlyDone.forEach(id => n.delete(id)); return n; });
      }, 800);
    }
  }, [nodes]);

  return (
    <div className="w-full shrink-0 border-b relative z-10" style={{ backgroundColor: "var(--nav)", borderColor: "var(--border)" }}>
      <div
        ref={containerRef}
        className="flex items-center gap-3 px-6 py-3 overflow-x-auto scrollbar-none snap-x"
        style={{ scrollBehavior: "smooth" }}
      >
        <AnimatePresence initial={false}>
          {nodes.map((node, idx) => (
            <div key={node.id} className="flex items-center gap-3 snap-center">
              <NodePill
                node={node}
                idx={idx}
                isSelected={selectedNodeId === node.id}
                justCompleted={justCompleted.has(node.id)}
                onSelect={() => onSelectNode(node.id)}
              />
              {/* Connector */}
              {idx < nodes.length - 1 && (
                <div className="w-4 h-[2px] rounded-full shrink-0 transition-colors duration-500"
                  style={{ backgroundColor: node.status === "completed" ? "var(--success)" : "var(--border-default)" }}
                />
              )}
            </div>
          ))}
        </AnimatePresence>
      </div>

      {/* Progress shadow bar at very bottom */}
      <div className="absolute bottom-0 left-0 right-0 h-[2px] bg-bar-track">
        <motion.div
          className="h-full bg-accent-solid"
          animate={{ width: `${(nodes.filter(n => n.status === "completed").length / nodes.length) * 100}%` }}
          transition={{ duration: 0.5, ease: "easeOut" }}
          style={{ boxShadow: "0 0 10px var(--btn-glow)" }}
        />
      </div>
    </div>
  );
}
