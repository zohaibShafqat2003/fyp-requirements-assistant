// apps/ui/src/components/pipeline/ActiveAgentSpotlight.tsx
"use client";
import { useEffect, useState, useRef } from "react";
import { motion } from "framer-motion";
import { Brain } from "lucide-react";
import type { NodeState } from "@/types/pipeline";
import { NODE_TASK_HINT } from "@/types/pipeline";
import type { RunMeta } from "@/types/blueprint";

interface ActiveAgentSpotlightProps {
  activeNode: NodeState | null;
  label: string | null;
  uiMessage?: string | null;
  isDone?: boolean;
  isConnected?: boolean;
  meta?: RunMeta | null;
  nextNodeLabel?: string | null;
  runId?: string;
}

function pad2(n: number) {
  return String(n).padStart(2, "0");
}

export function ActiveAgentSpotlight({
  activeNode,
  label,
  uiMessage,
  isDone = false,
  isConnected = false,
  meta,
  nextNodeLabel,
  runId,
}: ActiveAgentSpotlightProps) {
  const [elapsed, setElapsed] = useState(0);
  const startRef = useRef<number | null>(null);
  const prevNodeIdRef = useRef<string | null>(null);

  useEffect(() => {
    if (activeNode?.status === "running") {
      if (prevNodeIdRef.current !== activeNode.id) {
        prevNodeIdRef.current = activeNode.id;
        const origin = activeNode.startedAt
          ? new Date(activeNode.startedAt).getTime()
          : Date.now();
        startRef.current = origin;
        setElapsed(Math.floor((Date.now() - origin) / 1000));
      }
      const id = setInterval(() => {
        if (startRef.current !== null) {
          setElapsed(Math.floor((Date.now() - startRef.current) / 1000));
        }
      }, 1000);
      return () => clearInterval(id);
    } else {
      startRef.current = null;
      prevNodeIdRef.current = null;
      setElapsed(0);
    }
  }, [activeNode?.status, activeNode?.id, activeNode?.startedAt]);

  const isRunning = activeNode?.status === "running";
  const taskHint =
    uiMessage ?? (activeNode ? NODE_TASK_HINT[activeNode.id] : null) ?? null;

  const mm = pad2(Math.floor(elapsed / 60));
  const ss = pad2(elapsed % 60);

  // ── Completion bar ─────────────────────────────────────────────────────────
  if (isDone) {
    return (
      <div className="shrink-0 border-b px-5 py-2" style={{ backgroundColor: "rgba(52,211,153,0.06)", borderColor: "rgba(52,211,153,0.2)" }}>
        <div className="flex items-center gap-3 flex-wrap">
          <div className="flex items-center gap-2">
            <span className="text-[9px] font-black tracking-widest text-success uppercase">
              ✓ Complete
            </span>
            <span className="text-xs font-semibold text-text-2">
              Pipeline finished
            </span>
          </div>
          {meta?.domain && (
            <>
              <span className="text-slate-700">·</span>
              <span className="text-xs text-slate-500">
                Domain: <span className="text-slate-300 font-medium capitalize">{meta.domain}</span>
              </span>
            </>
          )}
          {meta?.config_json?.model_id && (
            <>
              <span className="text-slate-700">·</span>
              <span className="text-[10px] font-mono text-indigo-400">{meta.config_json.model_id}</span>
            </>
          )}
          <span className="ml-auto text-[9px] font-mono text-slate-700 select-all hidden sm:block">
            {runId}
          </span>
        </div>
      </div>
    );
  }

  // ── No active node yet ────────────────────────────────────────────────────
  if (!activeNode) {
    return (
      <div className="shrink-0 border-b px-5 py-2" style={{ borderColor: "var(--border)", backgroundColor: "var(--card)" }}>
        <div className="flex items-center gap-3">
          <motion.div
            className="h-1.5 w-1.5 rounded-full"
            style={{ backgroundColor: "var(--text-5)" }}
            animate={{ opacity: [0.3, 1, 0.3] }}
            transition={{ duration: 1.5, repeat: Infinity }}
          />
          <span className="text-xs text-text-4 italic">
            {isConnected ? "Pipeline initializing…" : "Connecting to pipeline…"}
          </span>
          {runId && (
            <span className="ml-auto text-[9px] font-mono text-text-5 select-all hidden sm:block">
              {runId}
            </span>
          )}
        </div>
      </div>
    );
  }

  // ── Running state ─────────────────────────────────────────────────────────
  return (
    <div className={[
      "shrink-0 border-b px-5 py-2",
    ].join(" ")}
      style={{
        borderColor: isRunning ? "rgba(59,130,246,0.25)" : "rgba(52,211,153,0.2)",
        backgroundColor: isRunning ? "rgba(37,99,235,0.08)" : "rgba(52,211,153,0.05)",
      }}
    >
      <div className="flex items-center gap-3 flex-wrap min-w-0">

        {/* Status pill */}
        <div className="flex items-center gap-1.5 shrink-0">
          {isRunning ? (
            <span className="relative flex h-2 w-2">
              <motion.span
                className="absolute inline-flex h-full w-full rounded-full bg-accent opacity-75"
                animate={{ scale: [1, 2, 1], opacity: [0.75, 0, 0.75] }}
                transition={{ duration: 1.5, repeat: Infinity }}
              />
              <span className="relative inline-flex h-2 w-2 rounded-full" style={{ backgroundColor: "var(--accent-solid)" }} />
            </span>
          ) : (
            <span className="h-2 w-2 rounded-full bg-success" />
          )}
          <span className={[
            "text-[9px] font-black tracking-widest uppercase",
            isRunning ? "text-accent" : "text-success",
          ].join(" ")}>
            {isRunning ? "● Live" : "✓ Done"}
          </span>
        </div>

        <span className="text-text-5">·</span>

        {/* Active agent */}
        <span className="text-xs font-bold text-text-1 shrink-0">
          {label ?? activeNode.id}
        </span>

        {/* Task hint */}
        {taskHint && (
          <>
            <span className="text-text-5 shrink-0">—</span>
            <span className="text-xs text-text-4 italic truncate min-w-0 flex-1">
              {taskHint}
            </span>
          </>
        )}

        {/* Next agent */}
        {isRunning && nextNodeLabel && (
          <div className="flex items-center gap-1.5 shrink-0 pl-3 ml-1" style={{ borderLeft: "1px solid rgba(255,255,255,0.07)" }}>
            <span className="text-[9px] text-text-5 uppercase tracking-wider font-bold">⏭ Next</span>
            <span className="text-xs text-text-4 font-medium">{nextNodeLabel}</span>
          </div>
        )}

        {/* Domain */}
        {meta?.domain && (
          <div className="flex items-center gap-1.5 shrink-0 pl-3 ml-1" style={{ borderLeft: "1px solid rgba(255,255,255,0.07)" }}>
            <span className="text-xs text-text-4 capitalize flex items-center gap-1">
              <Brain className="w-3 h-3 text-text-5" />
              <span className="text-text-2 font-medium">{meta.domain}</span>
            </span>
          </div>
        )}

        {/* Elapsed timer + Run ID (right side) */}
        <div className="ml-auto flex items-center gap-3 shrink-0">
          {isRunning && (
            <span className="font-mono text-xs font-semibold text-text-3">
              {mm}:{ss}
            </span>
          )}
          {meta?.config_json?.model_id && (
            <span className="text-[10px] font-mono text-accent hidden md:block">
              {meta.config_json.model_id}
            </span>
          )}
          {runId && (
            <span className="text-[9px] font-mono text-text-5 select-all hidden lg:block">
              {runId}
            </span>
          )}
        </div>
      </div>
    </div>
  );
}
