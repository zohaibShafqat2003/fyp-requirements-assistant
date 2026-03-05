// apps/ui/src/hooks/useNodeDebugState.ts
"use client";
import { useState, useCallback } from "react";

export interface NodeDebugState {
  loading: boolean;
  data: Record<string, unknown> | null;
  error: string | null;
  nodeId: string | null;
}

export function useNodeDebugState(runId: string, apiBase: string) {
  const [state, setState] = useState<NodeDebugState>({
    loading: false,
    data: null,
    error: null,
    nodeId: null,
  });

  const load = useCallback(
    async (nodeId: string) => {
      setState({ loading: true, data: null, error: null, nodeId });
      try {
        const res = await fetch(
          `${apiBase}/maf/debug/state/${runId}/${nodeId}`,
        );
        const json = await res.json();
        if (json.ok) {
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
