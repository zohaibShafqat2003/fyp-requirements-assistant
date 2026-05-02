"use client";

import { useEventSource } from "@/hooks/useEventSource";
import type { TraceEvent } from "@aimares/contracts";
import { useEffect, useState } from "react";
import { API_ROUTES, withApiBase } from "@/lib/api/routes";
import { QualityPanel } from "@/components/QualityPanel";
import { GapPanel } from "@/components/GapPanel";
import type { QualityReport } from "@/types/quality";
import type { GapReport } from "@/types/gaps";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import {
  FileText,
  Download,
  CheckCircle2,
  Clock,
  ChevronDown,
  ClipboardList,
  AlertCircle,
  FileJson,
  FileCode,
  Archive,
  Zap
} from "lucide-react";

type Props = {
  runId: string;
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
  artifacts?: Array<{
    name: string;
    content_type: string;
    size_bytes: number;
    url: string;
  }>;
};

export function resolveSessionIdFromRunMetaPayload(
  runId: string,
  payload: unknown
): { sessionId: string; resolvedFromMeta: boolean } {
  const json = (payload ?? {}) as Record<string, unknown>;
  const data = (json.data ?? json) as { session_id?: unknown };
  const sessionId =
    typeof data?.session_id === "string" && data.session_id.trim()
      ? data.session_id.trim()
      : runId;
  return {
    sessionId,
    resolvedFromMeta:
      typeof data?.session_id === "string" && data.session_id.trim().length > 0,
  };
}

// Agent color mapping for visual distinction
const getAgentColor = (agent: string) => {
  const colors: Record<string, string> = {
    Orchestrator: "border-l-purple-500 bg-purple-50 dark:bg-purple-900/30",
    SystemAgent: "border-l-cyan-500 bg-cyan-50 dark:bg-cyan-900/30",
    SystemAnalyst: "border-l-emerald-500 bg-emerald-50 dark:bg-emerald-900/30",
    BusinessAnalyst: "border-l-amber-500 bg-amber-50 dark:bg-amber-900/30",
    QualityValidator: "border-l-blue-500 bg-blue-50 dark:bg-blue-900/30",
    Composer: "border-l-pink-500 bg-pink-50 dark:bg-pink-900/30",
  };
  return colors[agent] || "border-l-slate-500 bg-slate-50 dark:bg-slate-700/30";
};

const getAgentVariant = (agent: string): "default" | "secondary" | "destructive" | "outline" => {
  const variants: Record<string, "default" | "secondary" | "destructive" | "outline"> = {
    Orchestrator: "default",
    SystemAgent: "secondary",
    SystemAnalyst: "secondary",
    BusinessAnalyst: "secondary",
    QualityValidator: "outline",
    Composer: "outline",
  };
  return variants[agent] || "outline";
};

export function RunClient({ runId, apiBase }: Props) {
  const [status, setStatus] = useState<"running" | "done">("running");
  const [runInfo, setRunInfo] = useState<RunInfo | null>(null);
  const [activeTab, setActiveTab] = useState<"trace" | "quality" | "gaps">("trace");
  const [resolvedSessionId, setResolvedSessionId] = useState<string>(runId);
  const [sessionResolvedFromRunMeta, setSessionResolvedFromRunMeta] = useState<boolean>(false);

  useEffect(() => {
    let cancelled = false;
    const resolveSessionId = async () => {
      try {
        const res = await fetch(withApiBase(apiBase, API_ROUTES.runs.meta(runId)));
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const json = await res.json();
        const resolved = resolveSessionIdFromRunMetaPayload(runId, json);
        if (!cancelled) {
          setResolvedSessionId(resolved.sessionId);
          setSessionResolvedFromRunMeta(resolved.resolvedFromMeta);
        }
      } catch {
        if (!cancelled) {
          setResolvedSessionId(runId);
          setSessionResolvedFromRunMeta(false);
        }
      }
    };

    void resolveSessionId();
    return () => {
      cancelled = true;
    };
  }, [runId, apiBase]);

  const effectiveSessionId = resolvedSessionId || runId;
  const events: TraceEvent[] = useEventSource(
    withApiBase(apiBase, API_ROUTES.trace.stream(effectiveSessionId))
  );

  // Check for run completion events and fetch run info
  useEffect(() => {
    const lastEvent = events[events.length - 1];
    if (lastEvent?.type === "run_completed" || lastEvent?.type === "run_failed") {
      (async () => {
        setStatus("done");

        // Fetch extended run info with L4 reports
        try {
          const infoRes = await fetch(withApiBase(apiBase, `/download/${effectiveSessionId}/info`));
          const infoJson = await infoRes.json();
          if (infoJson.ok && infoJson.data) {
            setRunInfo(infoJson.data);
          }
        } catch (err) {
          console.error("Failed to fetch run info:", err);
        }
      })();
    }
  }, [events, effectiveSessionId, status, apiBase]);

  return (
    <div className="min-h-screen bg-linear-to-b from-slate-50 to-slate-100 dark:from-slate-900 dark:to-slate-950">
      <div className="max-w-6xl mx-auto py-8 px-4 space-y-6">
        {/* Header Card */}
        <Card className="dark:bg-slate-800 dark:border-slate-700">
          <CardHeader>
            <div className="flex items-center justify-between">
              <div>
                <CardTitle className="text-2xl flex items-center gap-2 dark:text-white">
                  <Zap className="h-6 w-6 text-blue-600 dark:text-indigo-400" />
                  L3 Orchestrator Run
                </CardTitle>
                <CardDescription className="mt-2 font-mono dark:text-slate-300">
                  Run: {runId}
                </CardDescription>
                <CardDescription className="font-mono dark:text-slate-300">
                  Session: {effectiveSessionId}
                </CardDescription>
              </div>
              <div className="flex items-center gap-3">
                {status === "running" ? (
                  <Badge variant="outline" className="gap-2 px-4 py-2 border-amber-300 dark:border-amber-600 bg-amber-50 dark:bg-amber-900/50 text-amber-700 dark:text-amber-200">
                    <Clock className="h-3 w-3 animate-pulse" />
                    Running
                  </Badge>
                ) : (
                  <Badge variant="outline" className="gap-2 px-4 py-2 border-emerald-300 dark:border-emerald-600 bg-emerald-50 dark:bg-emerald-900/50 text-emerald-700 dark:text-emerald-200">
                    <CheckCircle2 className="h-3 w-3" />
                    Complete
                  </Badge>
                )}
              </div>
            </div>
          </CardHeader>
        </Card>
        {!sessionResolvedFromRunMeta && (
          <Card className="border-amber-300 bg-amber-50 dark:border-amber-700 dark:bg-amber-900/40">
            <CardContent className="py-3 text-xs font-semibold text-amber-800 dark:text-amber-200">
              Session ID resolution fallback active: using run ID for legacy trace/download endpoints.
            </CardContent>
          </Card>
        )}

        {/* Tabs */}
        <Card className="dark:bg-slate-800 dark:border-slate-700">
          <CardHeader className="pb-3">
            <div className="flex gap-2 border-b border-slate-200 dark:border-slate-600">
              <Button
                variant={activeTab === "trace" ? "default" : "ghost"}
                className="rounded-b-none"
                onClick={() => setActiveTab("trace")}
              >
                <ClipboardList className="h-4 w-4 mr-2" />
                Trace ({events.length})
              </Button>
              <Button
                variant={activeTab === "quality" ? "default" : "ghost"}
                className="rounded-b-none"
                onClick={() => runInfo?.quality_report && setActiveTab("quality")}
                disabled={!runInfo?.quality_report}
              >
                <CheckCircle2 className="h-4 w-4 mr-2" />
                Quality
              </Button>
              <Button
                variant={activeTab === "gaps" ? "default" : "ghost"}
                className="rounded-b-none"
                onClick={() => runInfo?.gap_report && setActiveTab("gaps")}
                disabled={!runInfo?.gap_report}
              >
                <AlertCircle className="h-4 w-4 mr-2" />
                Gaps
              </Button>
            </div>
          </CardHeader>

          <CardContent className="p-0">
            {activeTab === "trace" && (
              <div>
                <div className="bg-slate-800 dark:bg-slate-700 text-white px-6 py-3 flex items-center justify-between border-y border-slate-700 dark:border-slate-600">
                  <h3 className="font-semibold flex items-center gap-2">
                    <Zap className="h-4 w-4" />
                    Live Execution Trace
                  </h3>
                  <Badge variant="secondary" className="bg-slate-700 dark:bg-slate-600 text-slate-200">
                    {events.length} events
                  </Badge>
                </div>

                <ScrollArea className="h-[600px]">
                  <div className="p-4 space-y-3">
                    {events.map((ev, i) => (
                      <div
                        key={`${ev.idx}-${i}`}
                        className={`border-l-4 rounded-r-lg ${getAgentColor(ev.agent)}`}
                      >
                        <Collapsible>
                          <div className="p-4">
                            <div className="flex items-center gap-2 mb-2 flex-wrap">
                              <Badge variant="outline" className="text-xs dark:border-slate-500 dark:bg-slate-700">
                                #{ev.idx}
                              </Badge>
                              <Badge variant={getAgentVariant(ev.agent)}>
                                {ev.agent}
                              </Badge>
                              <Badge variant="outline" className="text-xs font-mono dark:border-slate-500 dark:bg-slate-700">
                                {ev.type}
                              </Badge>
                            </div>

                            <p className="text-sm text-slate-900 dark:text-white leading-relaxed mb-2 font-medium">
                              {(ev.data as any)?.message ?? (
                                <span className="text-slate-500 dark:text-slate-300 italic">No message</span>
                              )}
                            </p>

                            {ev.data && (
                              <CollapsibleTrigger asChild>
                                <Button variant="ghost" size="sm" className="gap-2 h-7 text-xs">
                                  <ChevronDown className="h-3 w-3" />
                                  View Details
                                </Button>
                              </CollapsibleTrigger>
                            )}
                          </div>

                          {ev.data && (
                            <CollapsibleContent>
                              <div className="px-4 pb-4">
                                <pre className="bg-slate-900 text-slate-100 dark:bg-slate-950 p-3 rounded text-xs overflow-auto max-h-96 border border-slate-600 dark:border-slate-700">
                                  {JSON.stringify(ev.data, null, 2)}
                                </pre>
                              </div>
                            </CollapsibleContent>
                          )}
                        </Collapsible>
                      </div>
                    ))}

                    {events.length === 0 && (
                      <div className="text-center py-12 text-slate-400 dark:text-slate-400">
                        <Clock className="h-12 w-12 mx-auto mb-3 animate-pulse" />
                        <p>Waiting for events…</p>
                      </div>
                    )}
                  </div>
                </ScrollArea>
              </div>
            )}

            {activeTab === "quality" && (
              <CardContent className="p-6">
                {runInfo?.quality_report ? (
                  <QualityPanel report={runInfo.quality_report} />
                ) : (
                  <div className="py-12 text-center">
                    <CheckCircle2 className="w-16 h-16 mx-auto mb-4 text-slate-300 dark:text-slate-600" />
                    <p className="text-slate-400 dark:text-slate-500">
                      Quality report will be available once the pipeline completes.
                    </p>
                  </div>
                )}
              </CardContent>
            )}

            {activeTab === "gaps" && (
              <CardContent className="p-6">
                {runInfo?.gap_report ? (
                  <GapPanel report={runInfo.gap_report} />
                ) : (
                  <div className="py-12 text-center">
                    <AlertCircle className="w-16 h-16 mx-auto mb-4 text-slate-300 dark:text-slate-600" />
                    <p className="text-slate-400 dark:text-slate-500">
                      Gap report will be available once the pipeline completes.
                    </p>
                  </div>
                )}
              </CardContent>
            )}
          </CardContent>
        </Card>

        {/* Artifacts Card */}
        <Card className="dark:bg-slate-800 dark:border-slate-700">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 dark:text-white">
              <FileText className="w-5 h-5" />
              Generated Artifacts
            </CardTitle>
            <CardDescription className="dark:text-slate-300">
              Download pipeline outputs and documentation
            </CardDescription>
          </CardHeader>
          <CardContent>

            {(() => {
              // Helper to find artifact by name
              const findArtifact = (name: string) =>
                runInfo?.artifacts?.find((a) => a.name === name);

              // Define all possible artifact cards
              const artifactCards = [
                {
                  id: "stories-md",
                  label: "User Stories",
                  description: "All generated user stories (Markdown)",
                  icon: "📝",
                  artifactName: "stories.md",
                },
                {
                  id: "srs",
                  label: "SRS Document",
                  description: "IEEE-style SRS (Markdown)",
                  icon: "📄",
                  artifactName: "srs.md",
                },
                {
                  id: "matrix",
                  label: "Traceability Matrix",
                  description: "Story → Journey → Persona (CSV)",
                  icon: "📊",
                  artifactName: "traceability.csv",
                },
                {
                  id: "api-spec",
                  label: "API Specification",
                  description: "Inferred REST endpoints (Markdown)",
                  icon: "🔌",
                  artifactName: "api_spec.md",
                },
                {
                  id: "quality",
                  label: "Quality Report",
                  description: "Validation metrics (JSON)",
                  icon: "✅",
                  artifactName: "quality.json",
                },
                {
                  id: "trace",
                  label: "Trace Log",
                  description: "Full pipeline trace (JSON Lines)",
                  icon: "🔍",
                  artifactName: "trace.jsonl",
                },
                {
                  id: "bundle",
                  label: "Bundle (ZIP)",
                  description: "All artifacts + manifest",
                  icon: "📦",
                  artifactName: "bundle.zip",
                },
              ];

              return (
                <div className="grid gap-4 md:grid-cols-3">
                  {artifactCards.map((card) => {
                    const artifact = findArtifact(card.artifactName);
                    const disabled = !artifact;

                    // Handle both relative paths and absolute URLs
                    const getArtifactUrl = () => {
                      if (!artifact) return "";
                      // If URL starts with http:// or https://, it's already a full URL (e.g., Supabase signed URL)
                      if (artifact.url.startsWith("http://") || artifact.url.startsWith("https://")) {
                        return artifact.url;
                      }
                      // Otherwise, it's a relative path, prepend apiBase
                      return `${apiBase}${artifact.url}`;
                    };

                    return (
                      <Card
                        key={card.id}
                        className={`transition-all dark:bg-slate-700 dark:border-slate-600 ${disabled
                            ? "opacity-60"
                            : "cursor-pointer hover:border-indigo-500 dark:hover:border-indigo-400 hover:shadow-lg"
                          }`}
                        onClick={() => artifact && window.open(getArtifactUrl(), "_blank")}
                      >
                        <CardHeader className="space-y-1">
                          <div className="flex items-center gap-2">
                            <span className="text-2xl">{card.icon}</span>
                            <CardTitle className="text-base dark:text-white">{card.label}</CardTitle>
                          </div>
                          <CardDescription className="text-xs dark:text-slate-300">
                            {card.description}
                          </CardDescription>
                        </CardHeader>
                        <CardContent className="pt-0">
                          {!disabled && artifact ? (
                            <div className="flex items-center gap-2 text-xs text-slate-500 dark:text-slate-300">
                              <Badge variant="outline" className="text-xs dark:border-slate-500 dark:bg-slate-600">
                                {(artifact.size_bytes / 1024).toFixed(1)} KB
                              </Badge>
                              <span>·</span>
                              <span className="truncate">{artifact.content_type}</span>
                            </div>
                          ) : (
                            <p className="text-xs text-slate-400 dark:text-slate-400">
                              {runInfo?.artifacts ? "Not available for this run" : "Waiting for pipeline to complete…"}
                            </p>
                          )}
                        </CardContent>
                      </Card>
                    );
                  })}
                </div>
              );
            })()}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
