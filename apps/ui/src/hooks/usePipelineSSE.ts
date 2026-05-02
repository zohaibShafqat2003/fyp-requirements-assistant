// apps/ui/src/hooks/usePipelineSSE.ts
"use client";
import { useEffect, useState, useCallback } from "react";
import type { TraceEvent, NodeState, PipelineNodeId, UiProgressEvent } from "@/types/pipeline";
import { PIPELINE_NODES } from "@/types/pipeline";
import { API_ROUTES, withApiBase } from "@/lib/api/routes";

function initNodes(): NodeState[] {
  return PIPELINE_NODES.map((id) => ({ id, status: "pending" as const }));
}

export interface UsePipelineSSEResult {
  nodes: NodeState[];
  events: TraceEvent[];
  isConnected: boolean;
  isDone: boolean;
  /** Latest ui.node.progress event from the backend, or null */
  uiProgress: UiProgressEvent | null;
}

export function usePipelineSSE(
  sessionId: string | null,
  apiBase: string,
  /** Fallback: used when sessionId not yet available. In this project session_id === run_id */
  runId?: string,
): UsePipelineSSEResult {
  const [nodes, setNodes] = useState<NodeState[]>(initNodes);
  const [events, setEvents] = useState<TraceEvent[]>([]);
  const [isConnected, setIsConnected] = useState(false);
  const [isDone, setIsDone] = useState(false);
  const [uiProgress, setUiProgress] = useState<UiProgressEvent | null>(null);

  const applyEvent = useCallback((ev: TraceEvent) => {
    setEvents((prev) => [...prev.slice(-199), ev]);

    if (ev.type === "step_started" && ev.step_name) {
      const id = ev.step_name as PipelineNodeId;
      setNodes((prev) =>
        prev.map((n) =>
          n.id === id ? { ...n, status: "running", startedAt: ev.ts } : n,
        ),
      );
    }

    if (ev.type === "step_completed" && ev.step_name) {
      const id = ev.step_name as PipelineNodeId;
      setNodes((prev) =>
        prev.map((n) => {
          if (n.id !== id) return n;
          const latencyMs =
            n.startedAt && ev.ts
              ? new Date(ev.ts).getTime() - new Date(n.startedAt).getTime()
              : undefined;
          return {
            ...n,
            status: "completed" as const,
            completedAt: ev.ts,
            latencyMs,
            stateSha256: ev.state_sha256,
          };
        }),
      );
    }

    if (ev.type === "step_failed" && ev.step_name) {
      const id = ev.step_name as PipelineNodeId;
      setNodes((prev) =>
        prev.map((n) =>
          n.id === id
            ? { ...n, status: "failed", errorMessage: ev.error_message }
            : n,
        ),
      );
    }

    if (ev.type === "run_completed" || ev.type === "run_failed") {
      setIsDone(true);
    }

    if (ev.type === "ui.node.progress") {
      setUiProgress({
        node_id:  String(ev.node_id  ?? ""),
        agent:    String(ev.agent    ?? ""),
        message:  String(ev.message  ?? ""),
        progress: (ev.progress as { done: number; total: number }) ?? { done: 0, total: 11 },
        next:     (ev.next as { node_id: string; agent: string } | null) ?? null,
      });
    }
  }, []);

  useEffect(() => {
    // session_id === run_id in this project, so runId is a valid fallback
    const effectiveId = sessionId ?? runId ?? null;
    if (!effectiveId) return;

    const url = withApiBase(apiBase, API_ROUTES.trace.stream(effectiveId));
    const es = new EventSource(url);

    es.addEventListener("trace", (e: MessageEvent) => {
      try {
        const raw = JSON.parse(e.data) as Record<string, unknown>;
        // Backend shape: { idx, ts, agent, type, data: { step_name, ... } }
        // Flatten `data` sub-object into the top level so downstream
        // field lookups like ev.step_name / ev.node_id / ev.message work.
        const nested = (raw.data && typeof raw.data === "object" && !Array.isArray(raw.data))
          ? (raw.data as Record<string, unknown>)
          : {};
        const ev: TraceEvent = { ...nested, ...raw } as TraceEvent;
        applyEvent(ev);
      } catch {
        // malformed event — ignore
      }
    });

    es.onopen = () => {
      setIsConnected(true);
      window.dispatchEvent(new Event("maf-sse-connected"));
    };
    es.onerror = () => setIsConnected(false);

    return () => es.close();
  }, [sessionId, runId, apiBase, applyEvent]);

  return { nodes, events, isConnected, isDone, uiProgress };
}
