// apps/ui/src/hooks/useCheckpoints.ts
"use client";
import { useEffect, useState, useRef } from "react";
import type { CheckpointSummary } from "@/types/pipeline";

export function useCheckpoints(
  runId: string,
  apiBase: string,
  active: boolean,
): CheckpointSummary[] {
  const [checkpoints, setCheckpoints] = useState<CheckpointSummary[]>([]);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    if (!active) return;

    async function poll() {
      try {
        const res = await fetch(`${apiBase}/maf/checkpoints/${runId}`);
        const json = await res.json();
        if (json.ok) setCheckpoints(json.data.checkpoints ?? []);
      } catch {
        // ignore network errors — retry on next interval
      }
    }

    poll();
    intervalRef.current = setInterval(poll, 3000);
    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [runId, apiBase, active]);

  return checkpoints;
}
