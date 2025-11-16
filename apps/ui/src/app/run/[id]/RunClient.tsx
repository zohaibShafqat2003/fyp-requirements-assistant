// apps/ui/src/app/run/[id]/RunClient.tsx
"use client";
import { useEffect, useState } from "react";

export default function RunClient({ sid }: { sid: string }) {
  const [events, setEvents] = useState<any[]>([]);
  const [links, setLinks] = useState<any | null>(null);

  useEffect(() => {
    const base = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
    const es = new EventSource(`${base}/trace/${sid}/stream`);
    const onTrace = (e: MessageEvent) => {
      try {
        setEvents((prev) => [...prev, JSON.parse(e.data)]);
      } catch {}
    };
    es.addEventListener("trace", onTrace);
    fetch(`${base}/download/${sid}`).then((r) => r.json()).then(setLinks).catch(() => {});
    return () => {
      es.removeEventListener("trace", onTrace as any);
      es.close();
    };
  }, [sid]);

  return (
    <div className="p-6 space-y-4">
      <h1 className="text-xl font-semibold">Run: {sid}</h1>

      <div className="border rounded p-3 max-h-80 overflow-auto bg-white">
        {events.map((e) => (
          <div key={e.idx}>
            <b>#{e.idx}</b> [{e.agent}] — {e.data?.msg}
          </div>
        ))}
        {events.length === 0 && <div className="text-gray-500">Waiting for events…</div>}
      </div>

      <h2 className="text-lg font-medium">Artifacts</h2>
      {links ? (
        <ul className="list-disc pl-6">
          <li><a className="underline" href={links.stories_url}>Stories</a></li>
          <li><a className="underline" href={links.srs_url}>SRS</a></li>
          <li><a className="underline" href={links.matrix_url}>Traceability</a></li>
          <li><a className="underline" href={links.quality_url}>Quality</a></li>
          <li><a className="underline" href={links.trace_url}>Trace</a></li>
          <li><a className="underline" href={links.zip_url}>ZIP Bundle</a></li>
        </ul>
      ) : (
        <p className="text-gray-500">Preparing links…</p>
      )}
    </div>
  );
}
