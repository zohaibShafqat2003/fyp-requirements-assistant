"use client";

import { useEventSource } from "@/hooks/useEventSource";
import type { TraceEvent, BundleLinks } from "@aimares/contracts";
import { useEffect, useState } from "react";
import { getBundleLinks } from "@aimares/client";
import { QualityPanel } from "@/components/QualityPanel";
import { GapPanel } from "@/components/GapPanel";
import type { QualityReport } from "@/types/quality";
import type { GapReport } from "@/types/gaps";

type Props = {
  sessionId: string;
  apiBase: string;
};

type RunInfo = {
  session_id: string;
  status: string;
  bundle: {
    domain: string;
    summary: string;
    stats: Record<string, unknown>;
    story_count?: number;
    version?: number;
  } | null;
  quality_report?: QualityReport | null;
  gap_report?: GapReport | null;
};

// Agent color mapping for visual distinction
const getAgentColor = (agent: string) => {
  const colors: Record<string, string> = {
    Orchestrator: "border-purple-500 bg-purple-50",
    SystemAgent: "border-cyan-500 bg-cyan-50",
    SystemAnalyst: "border-emerald-500 bg-emerald-50",
    BusinessAnalyst: "border-amber-500 bg-amber-50",
  };
  return colors[agent] || "border-blue-500 bg-blue-50";
};

const getAgentBadge = (agent: string) => {
  const badges: Record<string, string> = {
    Orchestrator: "bg-purple-100 text-purple-800",
    SystemAgent: "bg-cyan-100 text-cyan-800",
    SystemAnalyst: "bg-emerald-100 text-emerald-800",
    BusinessAnalyst: "bg-amber-100 text-amber-800",
  };
  return badges[agent] || "bg-blue-100 text-blue-800";
};

export function RunClient({ sessionId, apiBase }: Props) {
  const [links, setLinks] = useState<BundleLinks | null>(null);
  const [status, setStatus] = useState<"running" | "done">("running");
  const [runInfo, setRunInfo] = useState<RunInfo | null>(null);
  const [activeTab, setActiveTab] = useState<"trace" | "quality" | "gaps">("trace");

  const events: TraceEvent[] = useEventSource(
    `${apiBase}/trace/${sessionId}/stream`
  );

  // Check for run completion events and fetch run info
  useEffect(() => {
    const lastEvent = events[events.length - 1];
    if (lastEvent?.type === "run_completed" || lastEvent?.type === "run_failed") {
      (async () => {
        const data = await getBundleLinks(sessionId);
        setLinks(data);
        setStatus("done");
        
        // Fetch extended run info with L4 reports
        try {
          const infoRes = await fetch(`${apiBase}/download/${sessionId}/info`);
          const infoJson = await infoRes.json();
          if (infoJson.ok && infoJson.data) {
            setRunInfo(infoJson.data);
          }
        } catch (err) {
          console.error("Failed to fetch run info:", err);
        }
      })();
    }
  }, [events, sessionId, status, apiBase]);

  return (
    <div className="min-h-screen bg-linear-to-br from-slate-50 to-slate-100">
      <div className="max-w-5xl mx-auto py-8 px-4 space-y-6">
        {/* Header Card */}
        <div className="bg-white rounded-lg shadow-md p-6 border border-slate-200">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-2xl font-bold text-slate-800">
                L3 Orchestrator Run
              </h1>
              <p className="text-sm text-slate-500 mt-1 font-mono">
                Session: {sessionId}
              </p>
            </div>
            <div className="flex items-center gap-3">
              {status === "running" ? (
                <div className="flex items-center gap-2 px-4 py-2 bg-amber-100 text-amber-700 rounded-full">
                  <div className="w-2 h-2 bg-amber-500 rounded-full animate-pulse" />
                  <span className="font-medium">Running</span>
                </div>
              ) : (
                <div className="flex items-center gap-2 px-4 py-2 bg-emerald-100 text-emerald-700 rounded-full">
                  <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 20 20">
                    <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clipRule="evenodd" />
                  </svg>
                  <span className="font-medium">Complete</span>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Tab Navigation */}
        <div className="bg-white rounded-t-lg shadow-md border border-slate-200 border-b-0">
          <div className="flex gap-1 px-6 pt-4">
            <button
              className={`pb-3 px-4 text-sm font-medium transition-colors border-b-2 ${
                activeTab === "trace"
                  ? "border-blue-500 text-blue-600"
                  : "border-transparent text-slate-500 hover:text-slate-700"
              }`}
              onClick={() => setActiveTab("trace")}
            >
              <span className="flex items-center gap-2">
                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2" />
                </svg>
                Trace ({events.length})
              </span>
            </button>
            <button
              className={`pb-3 px-4 text-sm font-medium transition-colors border-b-2 ${
                activeTab === "quality"
                  ? "border-blue-500 text-blue-600"
                  : "border-transparent text-slate-500 hover:text-slate-700"
              } ${!runInfo?.quality_report ? "opacity-50 cursor-not-allowed" : ""}`}
              onClick={() => runInfo?.quality_report && setActiveTab("quality")}
              disabled={!runInfo?.quality_report}
            >
              <span className="flex items-center gap-2">
                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                </svg>
                Quality
              </span>
            </button>
            <button
              className={`pb-3 px-4 text-sm font-medium transition-colors border-b-2 ${
                activeTab === "gaps"
                  ? "border-blue-500 text-blue-600"
                  : "border-transparent text-slate-500 hover:text-slate-700"
              } ${!runInfo?.gap_report ? "opacity-50 cursor-not-allowed" : ""}`}
              onClick={() => runInfo?.gap_report && setActiveTab("gaps")}
              disabled={!runInfo?.gap_report}
            >
              <span className="flex items-center gap-2">
                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
                </svg>
                Gaps
              </span>
            </button>
          </div>
        </div>

        {/* Tab Content */}
        <div className="bg-white rounded-b-lg shadow-md border border-slate-200 border-t-0 overflow-hidden">
          {activeTab === "trace" && (
            <>
              <div className="bg-slate-800 text-white px-6 py-3 flex items-center justify-between">
                <h2 className="font-semibold flex items-center gap-2">
                  <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2" />
                  </svg>
                  Live Execution Trace
                </h2>
                <span className="text-xs text-slate-300">
                  {events.length} events
                </span>
              </div>

              <div className="p-4 max-h-128 overflow-auto bg-slate-50 space-y-3">
            {events.map((ev, i) => (
              <div
                key={`${ev.idx}-${i}`}
                className={`border-l-4 bg-white p-4 rounded-r-lg shadow-sm hover:shadow-md transition-shadow ${getAgentColor(ev.agent)}`}
              >
                <div className="flex items-center gap-3 mb-2">
                  <span className="font-mono text-xs text-slate-400 bg-slate-100 px-2 py-1 rounded">
                    #{ev.idx}
                  </span>
                  <span className={`px-3 py-1 rounded-full text-xs font-semibold ${getAgentBadge(ev.agent)}`}>
                    {ev.agent}
                  </span>
                  <span className="text-xs text-slate-400 font-mono bg-slate-100 px-2 py-1 rounded">
                    {ev.type}
                  </span>
                </div>

                <div className="text-sm text-slate-700 leading-relaxed">
                  {(ev.data as any)?.message ?? (
                    <span className="text-slate-400 italic">No message</span>
                  )}
                </div>

                {ev.data && (
                  <details className="mt-3 group">
                    <summary className="cursor-pointer text-xs font-medium text-slate-600 hover:text-blue-600 transition-colors flex items-center gap-1">
                      <svg className="w-4 h-4 group-open:rotate-90 transition-transform" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
                      </svg>
                      View Details
                    </summary>
                    <pre className="mt-3 whitespace-pre-wrap overflow-wrap-anywhere bg-slate-800 text-slate-100 p-3 rounded text-xs overflow-auto max-h-96 border border-slate-700">
                      {JSON.stringify(ev.data, null, 2)}
                    </pre>
                  </details>
                )}
              </div>
            ))}

                {events.length === 0 && (
                  <div className="text-center py-12">
                    <svg className="w-12 h-12 text-slate-300 mx-auto mb-3 animate-pulse" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
                    </svg>
                    <p className="text-slate-400">Waiting for events…</p>
                  </div>
                )}
              </div>
            </>
          )}

          {activeTab === "quality" && runInfo?.quality_report && (
            <div className="p-6 bg-slate-50 min-h-128">
              <QualityPanel report={runInfo.quality_report} />
            </div>
          )}

          {activeTab === "gaps" && runInfo?.gap_report && (
            <div className="p-6 bg-slate-50 min-h-128">
              <GapPanel report={runInfo.gap_report} />
            </div>
          )}

          {activeTab === "quality" && !runInfo?.quality_report && (
            <div className="p-12 text-center text-slate-400">
              <svg className="w-16 h-16 mx-auto mb-4 text-slate-300" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
              </svg>
              <p>Quality report will be available once the pipeline completes.</p>
            </div>
          )}

          {activeTab === "gaps" && !runInfo?.gap_report && (
            <div className="p-12 text-center text-slate-400">
              <svg className="w-16 h-16 mx-auto mb-4 text-slate-300" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
              </svg>
              <p>Gap report will be available once the pipeline completes.</p>
            </div>
          )}
        </div>

        {/* Artifacts Card */}
        <div className="bg-white rounded-lg shadow-md border border-slate-200 p-6">
          <h2 className="font-semibold text-lg text-slate-800 mb-4 flex items-center gap-2">
            <svg className="w-5 h-5 text-slate-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M7 21h10a2 2 0 002-2V9.414a1 1 0 00-.293-.707l-5.414-5.414A1 1 0 0012.586 3H7a2 2 0 00-2 2v14a2 2 0 002 2z" />
            </svg>
            Generated Artifacts
          </h2>

          {!links ? (
            <div className="flex items-center gap-3 text-slate-500 bg-slate-50 p-4 rounded-lg">
              <svg className="w-5 h-5 animate-spin" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
              </svg>
              <span>Artifacts will be ready once the pipeline completes…</span>
            </div>
          ) : (
            <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
              {[
                { label: "User Stories", url: links.stories_url, icon: "📝" },
                { label: "SRS Document", url: links.srs_url, icon: "📄" },
                { label: "Matrix", url: links.matrix_url, icon: "📊" },
                { label: "Quality Report", url: links.quality_url, icon: "✅" },
                { label: "Trace Log", url: links.trace_url, icon: "🔍" },
                { label: "Bundle (ZIP)", url: links.zip_url, icon: "📦" },
              ].map((item) => (
                <a
                  key={item.label}
                  href={item.url}
                  className="flex items-center gap-2 p-3 border border-slate-200 rounded-lg hover:border-blue-500 hover:bg-blue-50 transition-colors group"
                >
                  <span className="text-2xl">{item.icon}</span>
                  <span className="text-sm font-medium text-slate-700 group-hover:text-blue-700">
                    {item.label}
                  </span>
                </a>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
