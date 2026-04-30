"use client";

import { useState, useCallback } from "react";
import { API_ROUTES, withApiBase } from "@/lib/api/routes";

export interface NodeDebugDiffState {
  loading: boolean;
  data: Record<string, unknown> | null;
  error: string | null;
  nodeId: string | null;
}

export function useNodeDebugDiff(runId: string, apiBase: string) {
  const [state, setState] = useState<NodeDebugDiffState>({
    loading: false,
    data: null,
    error: null,
    nodeId: null,
  });

  const load = useCallback(
    async (nodeId: string) => {
      setState({ loading: true, data: null, error: null, nodeId });
      try {
        const res = await fetch(withApiBase(apiBase, API_ROUTES.maf.debugDiff(runId, nodeId)));
        const json = await res.json();
        if (json.ok) {
          setState({ loading: false, data: json.data, error: null, nodeId });
        } else {
          setState({ loading: false, data: null, error: `No diff for ${nodeId}`, nodeId });
        }
      } catch (e) {
        setState({ loading: false, data: null, error: String(e), nodeId });
      }
    },
    [runId, apiBase],
  );

  return { ...state, load };
}
