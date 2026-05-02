// apps/ui/src/hooks/useNodeDebugState.ts
"use client";
import { useState, useCallback, useRef } from "react";
import { API_ROUTES, withApiBase } from "@/lib/api/routes";

export interface NodeDebugState {
  loading: boolean;
  data: Record<string, unknown> | null;
  error: string | null;
  nodeId: string | null;
}

export function useNodeDebugState(runId: string, apiBase: string) {
  const cacheRef = useRef(new Map<string, { at: number; payload: Record<string, unknown> | null }>());
  const [state, setState] = useState<NodeDebugState>({
    loading: false,
    data: null,
    error: null,
    nodeId: null,
  });

  const load = useCallback(
    async (nodeId: string) => {
      const now = Date.now();
      const cached = cacheRef.current.get(nodeId);
      if (cached && now - cached.at < 2000) {
        setState({ loading: false, data: cached.payload, error: null, nodeId });
        return;
      }
      setState({ loading: true, data: null, error: null, nodeId });
      try {
        const res = await fetch(
          withApiBase(apiBase, API_ROUTES.maf.debugState(runId, nodeId)),
        );
        const json = await res.json();
        if (json.ok) {
          cacheRef.current.set(nodeId, { at: Date.now(), payload: json.data });
          setState({ loading: false, data: json.data, error: null, nodeId });
        } else {
          setState({
            loading: false,
            data: null,
            error: `No checkpoint yet for ${nodeId}`,
            nodeId,
          });
        }
      } catch (e) {
        setState({
          loading: false,
          data: null,
          error: String(e),
          nodeId,
        });
      }
    },
    [runId, apiBase],
  );

  return { ...state, load };
}
