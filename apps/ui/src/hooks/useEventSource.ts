"use client";

import { useEffect, useState } from "react";
import type { TraceEvent } from "@aimares/contracts";

export function useEventSource(url?: string) {
  const [events, setEvents] = useState<TraceEvent[]>([]);

  useEffect(() => {
    if (!url) return;

    const es = new EventSource(url);

    const handler = (e: MessageEvent) => {
      try {
        const parsed = JSON.parse(e.data) as TraceEvent;
        setEvents(prev => [...prev, parsed]);
      } catch {
        // ignore bad events
      }
    };

    es.addEventListener("trace", handler);

    es.onerror = () => {
      // L0: do NOT reconnect, do not error
      es.close();
    };

    return () => {
      es.removeEventListener("trace", handler);
      es.close();
    };
  }, [url]);

  return events;
}
