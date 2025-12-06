"use client";

import { useEventSource } from "@/hooks/useEventSource";
import type { TraceEvent, BundleLinks } from "@aimares/contracts";
import { useEffect, useState } from "react";
import { getBundleLinks } from "@aimares/client";

type Props = {
  sessionId: string;
  apiBase: string;
};

export function RunClient({ sessionId, apiBase }: Props) {
  const [links, setLinks] = useState<BundleLinks | null>(null);
  const [status, setStatus] = useState<"running" | "done">("running");

  const events: TraceEvent[] = useEventSource(
    `${apiBase}/trace/${sessionId}/stream`
  );

  // L0 rule: after fixed number of events, fetch artifacts
  useEffect(() => {
    if (status === "running" && events.length >= 12) {
      (async () => {
        const data = await getBundleLinks(sessionId);
        setLinks(data);
        setStatus("done");
      })();
    }
  }, [events.length, status, sessionId]);

  return (
    <div className="max-w-3xl mx-auto py-8 space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-semibold">Session {sessionId}</h1>
        <span
          className={
            status === "running" ? "text-amber-600" : "text-emerald-600"
          }
        >
          {status === "running" ? "Running…" : "Artifacts ready"}
        </span>
      </div>

      <div className="border rounded p-3 max-h-72 overflow-auto text-sm bg-gray-50">
        {events.map((ev, i) => (
          <div key={`${ev.idx}-${i}`} className="flex gap-2 py-0.5">
            <span className="text-gray-500 w-10">#{ev.idx}</span>
            <span className="font-mono text-xs w-28">{ev.agent}</span>
            <span>{(ev.data as any)?.msg ?? ""}</span>
          </div>
        ))}

        {events.length === 0 && (
          <p className="text-gray-400">Waiting for events…</p>
        )}
      </div>

      <div className="border rounded p-3">
        <h2 className="font-medium mb-2">Artifacts</h2>

        {!links && (
          <p className="text-sm text-gray-500">Not ready yet…</p>
        )}

        {links && (
          <div className="flex flex-wrap gap-2 text-sm">
            <a className="underline" href={links.stories_url}>Stories</a>
            <a className="underline" href={links.srs_url}>SRS</a>
            <a className="underline" href={links.matrix_url}>Matrix</a>
            <a className="underline" href={links.quality_url}>Quality</a>
            <a className="underline" href={links.trace_url}>Trace</a>
            <a className="underline" href={links.zip_url}>Bundle (ZIP)</a>
          </div>
        )}
      </div>
    </div>
  );
}
