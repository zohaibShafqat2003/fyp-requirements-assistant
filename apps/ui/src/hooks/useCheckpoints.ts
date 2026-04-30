// apps/ui/src/hooks/useCheckpoints.ts
"use client";
import { useEffect, useState, useRef } from "react";
import type { CheckpointSummary } from "@/types/pipeline";
import { API_ROUTES, withApiBase } from "@/lib/api/routes";

export function useCheckpoints(
  runId: string,
  apiBase: string,
  active: boolean,
): CheckpointSummary[] {
  const [checkpoints, setCheckpoints] = useState<CheckpointSummary[]>([]);
  const [sseConnected, setSseConnected] = useState(false);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    if (!active) return;

    async function poll() {
      try {
        const res = await fetch(withApiBase(apiBase, API_ROUTES.maf.checkpoints(runId)));
        const json = await res.json();
        if (json.ok) setCheckpoints(json.data.checkpoints ?? []);
      } catch {
        // ignore network errors — retry on next interval
      }
    }

    poll();
    intervalRef.current = setInterval(poll, sseConnected ? 10000 : 3000);
    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [runId, apiBase, active, sseConnected]);

  useEffect(() => {
    const markConnected = () => {
      setSseConnected(true);
    };
    window.addEventListener("maf-sse-connected", markConnected, { once: true });
    return () => window.removeEventListener("maf-sse-connected", markConnected);
  }, []);

  return checkpoints;
}
