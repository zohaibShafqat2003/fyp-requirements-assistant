"use client";

import { useEffect, useRef, useState, useCallback } from "react";
import { API_ROUTES, withApiBase } from "@/lib/api/routes";

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

export interface DebugStateEvent {
  run_id: string;
  node_id: string;
  /** "running" while the node is executing, "completed" on success, "failed" on error */
  status: "running" | "completed" | "failed";
  /** 0.0 – 1.0  overall pipeline progress fraction */
  progress: number;
  inputs_summary: {
    stories?: number;
    rag_hits?: number;
    domain?: string;
    iter_no?: number;
    /** Number of UI screens discovered (available after UIUX_Design) */
    screens?: number;
    /** Number of API endpoints drafted (available after LeadDev_Plan) */
    endpoints?: number;
    /** Number of NFR controls (available after LeadDev_Plan) */
    nfrs?: number;
  } | null;
  rag_evidence: number;
  working: { current_task: string | null } | null;
  latest_partial: Record<string, unknown> | null;
  /** ISO-8601 timestamp from the server */
  ts: string;
}

export interface UseDebugStateSSEResult {
  /** Last 50 debug state events in arrival order */
  events: DebugStateEvent[];
  /** The most-recently received event */
  latest: DebugStateEvent | null;
  isConnected: boolean;
  isCompleted: boolean;
}

// ---------------------------------------------------------------------------
// Hook
// ---------------------------------------------------------------------------

const MAX_EVENTS = 50;

/**
 * Connects to `GET {apiBase}/maf/debug/stream/{runId}?agent={nodeId}` and
 * collects `debug_state` SSE events.
 *
 * Reconnects automatically whenever `runId` or `nodeId` changes.
 * Closes the stream once a `completed` or `failed` status is received (when
 * subscribing to a specific agent via `nodeId`).
 *
 * @param runId   The pipeline run id.
 * @param apiBase Base URL for the API (e.g. `http://localhost:8000`).
 * @param nodeId  Optional agent/node id to filter.  Pass `null` to subscribe
 *                to the run-level catch-all stream.
 */
export function useDebugStateSSE(
  runId: string,
  apiBase: string,
  nodeId: string | null,
): UseDebugStateSSEResult {
  const [events, setEvents] = useState<DebugStateEvent[]>([]);
  const [isConnected, setIsConnected] = useState(false);
  const [isCompleted, setIsCompleted] = useState(false);

  // Keep a ref to the active EventSource so we can close it on cleanup.
  const esRef = useRef<EventSource | null>(null);

  const close = useCallback(() => {
    if (esRef.current) {
      esRef.current.close();
      esRef.current = null;
    }
    setIsConnected(false);
  }, []);

  useEffect(() => {
    if (!runId) return;

    // Reset state for new subscription
    setEvents([]);
    setIsCompleted(false);
    setIsConnected(false);
    close(); // close any previous connection

    const base = withApiBase(apiBase, API_ROUTES.maf.debugStream(encodeURIComponent(runId)));
    const url = new URL(base);
    if (nodeId) {
      url.searchParams.set("agent", nodeId);
    }

    const es = new EventSource(url.toString());
    esRef.current = es;

    es.addEventListener("open", () => {
      setIsConnected(true);
    });

    es.addEventListener("debug_state", (e: MessageEvent) => {
      try {
        const evt: DebugStateEvent = JSON.parse(e.data as string);
        setEvents((prev) => {
          const next = [...prev, evt];
          return next.length > MAX_EVENTS ? next.slice(next.length - MAX_EVENTS) : next;
        });

        // When subscribing to a specific agent, close after terminal status
        if (nodeId && (evt.status === "completed" || evt.status === "failed")) {
          setIsCompleted(true);
          // Keep stream open so run-level listeners can continue; just mark done
          if (nodeId) {
            es.close();
            esRef.current = null;
            setIsConnected(false);
          }
        }
      } catch {
        // Malformed event — ignore
      }
    });

    es.addEventListener("error", () => {
      setIsConnected(false);
      // EventSource auto-reconnects unless we explicitly close it; leave it.
    });

    return () => {
      es.close();
      esRef.current = null;
      setIsConnected(false);
    };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [runId, nodeId, apiBase]);

  const latest = events.length > 0 ? events[events.length - 1] : null;

  return { events, latest, isConnected, isCompleted };
}
