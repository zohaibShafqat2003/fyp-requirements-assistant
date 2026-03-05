// apps/ui/src/hooks/useRunStatus.ts
"use client";
import { useEffect, useState, useRef } from "react";
import type { RunMeta } from "@/types/blueprint";

interface RunStatusResult {
  meta: RunMeta | null;
  sessionId: string | null;
  isLoading: boolean;
}

export function useRunStatus(runId: string, apiBase: string): RunStatusResult {
  const [meta, setMeta] = useState<RunMeta | null>(null);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    async function poll() {
      try {
        const res = await fetch(`${apiBase}/runs/${runId}`);
        const json = await res.json();
        if (json.ok) {
          setMeta(json.data);
          setSessionId(json.data.session_id ?? null);
          // Stop polling once terminal
          if (
            json.data.status === "complete" ||
            json.data.status === "error" ||
            json.data.status === "failed"
          ) {
            if (intervalRef.current) clearInterval(intervalRef.current);
          }
        }
      } finally {
        setIsLoading(false);
      }
    }

    poll();
    intervalRef.current = setInterval(poll, 3000);
    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [runId, apiBase]);

  return { meta, sessionId, isLoading };
}
