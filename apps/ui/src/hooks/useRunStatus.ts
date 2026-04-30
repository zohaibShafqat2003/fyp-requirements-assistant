// apps/ui/src/hooks/useRunStatus.ts
"use client";
import { useEffect, useState, useRef } from "react";
import type { RunMeta } from "@/types/blueprint";
import { API_ROUTES, withApiBase } from "@/lib/api/routes";

interface RunStatusResult {
  meta: RunMeta | null;
  sessionId: string | null;
  isLoading: boolean;
}

export function useRunStatus(runId: string, apiBase: string): RunStatusResult {
  const [meta, setMeta] = useState<RunMeta | null>(null);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [sseConnected, setSseConnected] = useState(false);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    let isTerminal = false;
    async function poll() {
      try {
        const res = await fetch(withApiBase(apiBase, API_ROUTES.runs.meta(runId)));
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
            isTerminal = true;
            if (intervalRef.current) clearInterval(intervalRef.current);
          }
        }
      } finally {
        setIsLoading(false);
      }
    }

    const pollMs = sseConnected ? 12000 : 3000;
    poll();
    intervalRef.current = setInterval(() => {
      if (!isTerminal) poll();
    }, pollMs);
    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [runId, apiBase, sseConnected]);

  useEffect(() => {
    const markConnected = () => {
      setSseConnected(true);
    };
    window.addEventListener("maf-sse-connected", markConnected, { once: true });
    return () => window.removeEventListener("maf-sse-connected", markConnected);
  }, []);

  return { meta, sessionId, isLoading };
}
