// apps/ui/src/components/pipeline/PipelineTimeline.tsx
"use client";

import { useEffect, useRef, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { CheckCircle2, AlertCircle, Zap } from "lucide-react";
import type { NodeState } from "@/types/pipeline";
import { NODE_META, NODE_TASK_HINT } from "@/types/pipeline";

// ─── Node metadata ────────────────────────────────────────────────────────────

const NODE_ICON: Record<string, string> = {
  NodeA:            "🔍",
  NodeB:            "🗺️",
  DDA_Prepare:      "🧠",
  RAG_Search:       "📚",
  System_Analyze:   "🏗️",
  Business_Analyze: "📝",
  UIUX_Design:      "🎨",
  LeadDev_Plan:     "💻",
  Validate:         "✅",
  Gap_Apply:        "🔄",
  Compose:          "📦",
};

const LAYER_COLOR: Record<string, { text: string; dot: string }> = {
  Extraction: { text: "text-sky-500",     dot: "bg-sky-500"     },
  Domain:     { text: "text-violet-500",  dot: "bg-violet-500"  },
  Agent:      { text: "text-indigo-400",  dot: "bg-indigo-400"  },
  Quality:    { text: "text-amber-500",   dot: "bg-amber-500"   },
  Output:     { text: "text-emerald-500", dot: "bg-emerald-500" },
};

// ─── Sequential thinking dots ●○○ → ○●○ → ○○● ────────────────────────────────

function ThinkingDots() {
  const [step, setStep] = useState(0);

  useEffect(() => {
    const id = setInterval(() => setStep(s => (s + 1) % 3), 380);
    return () => clearInterval(id);
  }, []);

  return (
    <span className="inline-flex items-center gap-[3px]">
      {[0, 1, 2].map(i => (
        <motion.span
          key={i}
          className="inline-block h-[5px] w-[5px] rounded-full"
          animate={{
            backgroundColor: step === i ? "#60a5fa" : "#1e3a5f",
            scale:           step === i ? 1.3 : 0.85,
          }}
          transition={{ duration: 0.2 }}
        />
      ))}
    </span>
  );
}

// ─── Agent-specific running icon effect ──────────────────────────────────────

function AgentIconEffect({ nodeId, icon }: { nodeId: string; icon: string }) {
  // Different animation per agent category
  const isScan   = nodeId === "NodeA" || nodeId === "NodeB";
  const isRadar  = nodeId === "DDA_Prepare" || nodeId === "RAG_Search";
  const isCursor = nodeId === "LeadDev_Plan";
  const isShield = nodeId === "Validate" || nodeId === "Gap_Apply";

  return (
    <div className="relative w-7 h-7 flex items-center justify-center shrink-0">
      {/* Base emoji */}
      <span className="text-base leading-none z-10 relative">{icon}</span>

      {/* Scanning line overlay (Extraction agents) */}
      {isScan && (
        <motion.div
          className="absolute left-0 right-0 h-[2px] bg-sky-400/70 z-20 rounded-full"
          animate={{ top: ["10%", "90%", "10%"] }}
          transition={{ duration: 1.4, repeat: Infinity, ease: "easeInOut" }}
          style={{ boxShadow: "0 0 4px #38bdf8" }}
        />
      )}

      {/* Radar ring (Domain agents) */}
      {isRadar && (
        <motion.div
          className="absolute inset-0 rounded-full border border-violet-400/60 z-20"
          animate={{ scale: [0.4, 1.6], opacity: [0.8, 0] }}
          transition={{ duration: 1.2, repeat: Infinity, ease: "easeOut" }}
        />
      )}

      {/* Blinking cursor badge (Lead Dev) */}
      {isCursor && (
        <motion.span
          className="absolute -bottom-1 -right-1 text-[8px] font-mono text-blue-300 z-20 leading-none"
          animate={{ opacity: [1, 0, 1] }}
          transition={{ duration: 0.8, repeat: Infinity }}
        >
          _
        </motion.span>
      )}

      {/* Shield sweep (Validator / Gap) */}
      {isShield && (
        <motion.div
          className="absolute inset-0 rounded overflow-hidden z-20 pointer-events-none"
          aria-hidden
        >
          <motion.div
            className="absolute top-0 bottom-0 w-1.5 bg-gradient-to-b from-transparent via-amber-400/70 to-transparent"
            animate={{ left: ["-20%", "110%"] }}
            transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
          />
        </motion.div>
      )}

      {/* Generic glow for other running agents (Brain, UI/UX, Compose) */}
      {!isScan && !isRadar && !isCursor && !isShield && (
        <motion.div
          className="absolute inset-0 rounded-full z-0"
          animate={{ opacity: [0, 0.5, 0] }}
          transition={{ duration: 1.6, repeat: Infinity, ease: "easeInOut" }}
          style={{ background: "radial-gradient(circle, #6366f140, transparent 70%)" }}
        />
      )}
    </div>
  );
}

// ─── Completion flash (brief green highlight when a node just finished) ────────

function CompletedFlash() {
  return (
    <motion.div
      className="absolute inset-0 rounded-xl bg-emerald-400/20 pointer-events-none z-10"
      initial={{ opacity: 1 }}
      animate={{ opacity: 0 }}
      transition={{ duration: 0.7, ease: "easeOut" }}
    />
  );
}

// ─── Trail connector between two adjacent nodes ───────────────────────────────

function TrailConnector({ firing }: { firing: boolean }) {
  return (
    <div className="relative flex justify-center mx-5 h-3 my-0.5 overflow-hidden">
      {/* Static dim line */}
      <div className="absolute inset-x-0 top-1/2 -translate-y-1/2 mx-auto w-px h-full bg-slate-800" />

      {/* Energy pulse traveling downward when trail fires */}
      <AnimatePresence>
        {firing && (
          <motion.div
            key="trail"
            className="absolute top-0 left-1/2 -translate-x-1/2 w-px"
            style={{ background: "linear-gradient(to bottom, transparent, #6366f1, transparent)" }}
            initial={{ height: 0, opacity: 1 }}
            animate={{ height: "100%", opacity: [1, 1, 0] }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.45, ease: "easeIn" }}
          />
        )}
      </AnimatePresence>
    </div>
  );
}

// ─── Elapsed timer hook ────────────────────────────────────────────────────────

function useElapsed(startedAt: string | null | undefined, active: boolean) {
  const [elapsed, setElapsed] = useState(0);
  const ref = useRef<number | null>(null);

  useEffect(() => {
    if (!active) { setElapsed(0); ref.current = null; return; }
    const origin = startedAt ? new Date(startedAt).getTime() : Date.now();
    ref.current = origin;
    setElapsed(Math.floor((Date.now() - origin) / 1000));
    const id = setInterval(() => {
      if (ref.current != null) setElapsed(Math.floor((Date.now() - ref.current) / 1000));
    }, 1000);
    return () => clearInterval(id);
  }, [active, startedAt]);

  return elapsed;
}

// ─── Single node card ─────────────────────────────────────────────────────────

interface NodeCardProps {
  node: NodeState;
  idx: number;
  isSelected: boolean;
  justCompleted: boolean;
  onSelect: () => void;
}

function NodeCard({ node, idx, isSelected, justCompleted, onSelect }: NodeCardProps) {
  const meta      = NODE_META.find(m => m.id === node.id)!;
  const icon      = NODE_ICON[node.id] ?? "⚙️";
  const taskHint  = NODE_TASK_HINT[node.id] ?? "";
  const layerCfg  = LAYER_COLOR[meta.layer] ?? { text: "text-slate-600", dot: "bg-slate-600" };

  const isRunning   = node.status === "running";
  const isCompleted = node.status === "completed";
  const isFailed    = node.status === "failed";
  const isPending   = node.status === "pending";

  const elapsed = useElapsed(node.startedAt, isRunning);
  const elapsedStr = elapsed > 0
    ? elapsed < 60 ? `${elapsed}s` : `${Math.floor(elapsed / 60)}m ${elapsed % 60}s`
    : null;

  const latencyStr = node.latencyMs != null
    ? node.latencyMs < 1000 ? `${node.latencyMs}ms` : `${(node.latencyMs / 1000).toFixed(1)}s`
    : null;

  return (
    <motion.div
      layout
      initial={{ opacity: 0, x: -10 }}
      animate={{ opacity: 1, x: 0 }}
      exit={{ opacity: 0, x: -10 }}
      transition={{ duration: 0.22, delay: isPending ? 0 : idx * 0.025, ease: "easeOut" }}
    >
      <motion.button
        onClick={onSelect}
        // ── Floating / elevation when running ──
        animate={isRunning ? { y: [0, -2, 0] } : { y: 0 }}
        transition={isRunning ? { duration: 2.4, repeat: Infinity, ease: "easeInOut" } : { duration: 0.2 }}
        className={[
          "relative w-full rounded-xl text-left transition-colors duration-200 overflow-hidden focus:outline-none",
          "px-3.5 py-3",
          isRunning
            ? "bg-gradient-to-br from-blue-950/80 to-slate-950 border border-blue-600/50"
            : isSelected && isCompleted
            ? "bg-indigo-950/30 border border-indigo-600/30"
            : isCompleted
            ? "bg-slate-900/30 border border-slate-800/40 hover:border-emerald-800/30"
            : isFailed
            ? "bg-red-950/25 border border-red-800/35"
            : "bg-slate-900/20 border border-slate-800/20 opacity-40",
        ].join(" ")}
      >
        {/* Completion flash */}
        {justCompleted && <CompletedFlash />}

        {/* Running glow border pulse */}
        {isRunning && (
          <motion.div
            className="absolute inset-0 rounded-xl pointer-events-none"
            animate={{
              boxShadow: [
                "inset 0 0 0 1px rgba(59,130,246,0.2), 0 0 8px rgba(59,130,246,0.08)",
                "inset 0 0 0 1px rgba(59,130,246,0.7), 0 0 20px rgba(59,130,246,0.25)",
                "inset 0 0 0 1px rgba(59,130,246,0.2), 0 0 8px rgba(59,130,246,0.08)",
              ],
            }}
            transition={{ duration: 2.2, repeat: Infinity, ease: "easeInOut" }}
          />
        )}

        {/* Failed shake */}
        {isFailed && (
          <motion.div
            className="absolute inset-0 rounded-xl pointer-events-none"
            animate={{ x: [-3, 3, -2, 2, 0] }}
            transition={{ duration: 0.4 }}
          />
        )}

        <div className="flex items-start gap-3">

          {/* Step badge */}
          <div className={[
            "shrink-0 flex items-center justify-center w-6 h-6 rounded-full text-[9px] font-bold tabular-nums mt-px",
            isRunning   ? "bg-blue-600 text-white"
            : isCompleted ? "bg-emerald-900/50 text-emerald-400"
            : isFailed   ? "bg-red-900/50 text-red-400"
            : "bg-slate-800/60 text-slate-700",
          ].join(" ")}>
            {String(idx + 1).padStart(2, "0")}
          </div>

          {/* Card content */}
          <div className="flex-1 min-w-0">

            {/* Row 1: animated icon + name + right-badge */}
            <div className="flex items-center gap-2 mb-0.5">
              {/* Agent icon — animated when running, static otherwise */}
              {isRunning
                ? <AgentIconEffect nodeId={node.id} icon={icon} />
                : <span className="text-base leading-none shrink-0 w-7 text-center">{icon}</span>
              }

              <span className={[
                "text-xs font-semibold leading-tight flex-1 truncate",
                isRunning   ? "text-blue-100"
                : isCompleted ? "text-slate-300"
                : isFailed   ? "text-red-300"
                : "text-slate-600",
              ].join(" ")}>
                {meta.label}
              </span>

              {/* Right status indicator */}
              {isRunning && (
                <motion.span
                  className="shrink-0 text-[9px] font-bold text-blue-400 bg-blue-900/40 border border-blue-700/40 px-1.5 py-0.5 rounded-full"
                  animate={{ opacity: [0.6, 1, 0.6] }}
                  transition={{ duration: 1.4, repeat: Infinity }}
                >
                  ⚡
                </motion.span>
              )}
              {isCompleted && (
                <motion.div
                  initial={{ scale: 0, rotate: -20 }}
                  animate={{ scale: 1, rotate: 0 }}
                  transition={{ type: "spring", stiffness: 450, damping: 20 }}
                >
                  <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400 shrink-0" />
                </motion.div>
              )}
              {isFailed && <AlertCircle className="h-3.5 w-3.5 text-red-400 shrink-0" />}
              {isPending && (
                <span className="h-2.5 w-2.5 rounded-full border border-slate-700 shrink-0" />
              )}
            </div>

            {/* Row 2: layer label */}
            <div className="flex items-center gap-1.5 mb-1">
              <span className={`h-1 w-1 rounded-full shrink-0 ${layerCfg.dot}`} />
              <span className={`text-[9px] uppercase tracking-widest font-bold ${layerCfg.text} opacity-75`}>
                {meta.layer}
              </span>
            </div>

            {/* Row 3: state-specific content */}

            {/* RUNNING: task hint + dots + elapsed */}
            {isRunning && (
              <div className="space-y-1.5 mt-1">
                <div className="flex items-center gap-2">
                  <ThinkingDots />
                  <span className="text-[10px] text-blue-300/80 font-medium leading-snug line-clamp-2 flex-1">
                    {taskHint}
                  </span>
                </div>
                {elapsedStr && (
                  <p className="text-[10px] text-blue-600/80 font-mono pl-0.5">
                    {elapsedStr} elapsed
                  </p>
                )}
                {/* Activity shimmer line */}
                <div className="relative h-[2px] rounded-full overflow-hidden bg-blue-900/30">
                  <motion.div
                    className="absolute inset-y-0 w-1/3 rounded-full bg-gradient-to-r from-transparent via-blue-400 to-transparent"
                    animate={{ left: ["-33%", "100%"] }}
                    transition={{ duration: 1.5, repeat: Infinity, ease: "easeInOut" }}
                  />
                </div>
              </div>
            )}

            {/* COMPLETED: latency */}
            {isCompleted && latencyStr && (
              <motion.p
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                transition={{ delay: 0.3 }}
                className="text-[10px] text-slate-600 font-mono"
              >
                ✓ done in {latencyStr}
              </motion.p>
            )}

            {/* FAILED */}
            {isFailed && (
              <p className="text-[10px] text-red-400/60 italic mt-0.5">
                Execution failed
              </p>
            )}
          </div>
        </div>
      </motion.button>
    </motion.div>
  );
}

// ─── Main timeline component ──────────────────────────────────────────────────

interface PipelineTimelineProps {
  nodes: NodeState[];
  selectedNodeId: string | null;
  onSelectNode: (id: string) => void;
}

export function PipelineTimeline({ nodes, selectedNodeId, onSelectNode }: PipelineTimelineProps) {
  const completedCount = nodes.filter(n => n.status === "completed").length;
  const totalCount     = nodes.length;
  const pct            = totalCount > 0 ? Math.round((completedCount / totalCount) * 100) : 0;
  const runningNode    = nodes.find(n => n.status === "running");

  // Track which nodes just completed (to trigger flash + trail)
  const prevStatusRef  = useRef<Record<string, string>>({});
  const [justCompleted, setJustCompleted] = useState<Set<string>>(new Set());
  const [firingTrail, setFiringTrail]     = useState<Set<string>>(new Set());

  useEffect(() => {
    const prev = prevStatusRef.current;
    const newlyDone: string[] = [];

    for (const node of nodes) {
      if (prev[node.id] === "running" && node.status === "completed") {
        newlyDone.push(node.id);
      }
      prev[node.id] = node.status;
    }

    if (newlyDone.length === 0) return;

    // Completion flash
    setJustCompleted(s => { const n = new Set(s); newlyDone.forEach(id => n.add(id)); return n; });
    setTimeout(() => {
      setJustCompleted(s => { const n = new Set(s); newlyDone.forEach(id => n.delete(id)); return n; });
    }, 800);

    // Trail pulse
    setFiringTrail(s => { const n = new Set(s); newlyDone.forEach(id => n.add(id)); return n; });
    setTimeout(() => {
      setFiringTrail(s => { const n = new Set(s); newlyDone.forEach(id => n.delete(id)); return n; });
    }, 500);
  }, [nodes]);

  return (
    <aside className="w-[340px] shrink-0 flex flex-col border-r border-slate-700/40 bg-[#0d1018] overflow-hidden">

      {/* ── Header ─────────────────────────────────────────────────────── */}
      <div className="border-b border-slate-700/40 px-4 py-3.5 shrink-0 bg-slate-900/60">
        <div className="flex items-center gap-2 mb-3">
          <Zap className="h-3.5 w-3.5 text-indigo-400 shrink-0" />
          <span className="text-sm font-bold text-slate-100 tracking-tight">AI Pipeline</span>

          <AnimatePresence>
            {runningNode && (
              <motion.span
                key="live"
                initial={{ opacity: 0, scale: 0.75 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0, scale: 0.75 }}
                className="ml-auto flex items-center gap-1.5 text-[9px] font-bold text-blue-300 bg-blue-900/40 border border-blue-700/40 px-2 py-0.5 rounded-full"
              >
                <motion.span
                  className="h-1.5 w-1.5 rounded-full bg-blue-400 inline-block"
                  animate={{ opacity: [1, 0.2, 1] }}
                  transition={{ duration: 1, repeat: Infinity }}
                />
                LIVE
              </motion.span>
            )}
          </AnimatePresence>
        </div>

        {/* Progress bar with flowing shimmer */}
        <div className="space-y-1.5">
          <div className="flex justify-between items-baseline text-[11px]">
            <span className="text-slate-500 font-medium">{completedCount} of {totalCount} agents</span>
            <span className="font-mono font-bold text-slate-300">{pct}%</span>
          </div>
          <div className="relative h-1.5 rounded-full bg-slate-800 overflow-hidden">
            {/* Filled portion */}
            <motion.div
              className="absolute inset-y-0 left-0 rounded-full bg-gradient-to-r from-indigo-700 to-indigo-400"
              animate={{ width: `${pct}%` }}
              transition={{ duration: 0.5, ease: "easeOut" }}
            />
            {/* Flowing shimmer on top */}
            {runningNode && (
              <motion.div
                className="absolute inset-y-0 w-16 bg-gradient-to-r from-transparent via-white/25 to-transparent rounded-full"
                animate={{ left: ["-20%", "110%"] }}
                transition={{ duration: 1.8, repeat: Infinity, ease: "linear" }}
              />
            )}
          </div>
        </div>
      </div>

      {/* ── Node list with trail connectors ─────────────────────────────── */}
      <div className="flex-1 overflow-y-auto py-2 px-2.5">
        <AnimatePresence initial={false}>
          {nodes.map((node, idx) => (
            <div key={node.id}>
              <NodeCard
                node={node}
                idx={idx}
                isSelected={selectedNodeId === node.id}
                justCompleted={justCompleted.has(node.id)}
                onSelect={() => onSelectNode(node.id)}
              />
              {/* Trail connector between this node and the next */}
              {idx < nodes.length - 1 && (
                <TrailConnector firing={firingTrail.has(node.id)} />
              )}
            </div>
          ))}
        </AnimatePresence>
      </div>
    </aside>
  );
}
