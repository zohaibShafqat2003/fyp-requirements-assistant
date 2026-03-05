// apps/ui/src/components/pipeline/NodeConsole.tsx
"use client";
import { useState, useEffect } from "react";
import { Terminal, Braces, Info, Loader2, AlertCircle, Brain } from "lucide-react";
import { StreamLog } from "./StreamLog";
import type { TraceEvent, NodeState } from "@/types/pipeline";
import type { NodeDebugState } from "@/hooks/useNodeDebugState";
import type { UseDebugStateSSEResult } from "@/hooks/useDebugStateSSE";

interface NodeConsoleProps {
  selectedNode: NodeState | null;
  selectedNodeLabel: string;
  activeModel: string | null;
  events: TraceEvent[];
  debugState: NodeDebugState;
  isConnected: boolean;
  liveDebugState?: UseDebugStateSSEResult | null;
  /** Raw checkpoint data from the selected node — passed in from PipelineView */
  qualityData?: Record<string, unknown> | null;
}

type ConsoleTab = "stream" | "json" | "metadata" | "debug";

const TABS: {
  id: ConsoleTab;
  label: string;
  Icon: React.ComponentType<{ className?: string }>;
}[] = [
  { id: "stream",   label: "Live Stream",     Icon: Terminal },
  { id: "debug",    label: "Live State",      Icon: Brain    },
  { id: "json",     label: "Checkpoint JSON", Icon: Braces   },
  { id: "metadata", label: "Metadata",        Icon: Info     },
];

export function NodeConsole({
  selectedNode,
  selectedNodeLabel,
  activeModel,
  events,
  debugState,
  isConnected,
  liveDebugState,
  qualityData,
}: NodeConsoleProps) {
  const [tab, setTab] = useState<ConsoleTab>("stream");

  // Auto-switch to Live State tab when a node starts running
  useEffect(() => {
    if (selectedNode?.status === "running") {
      setTab("debug");
    }
  }, [selectedNode?.status]);

  const liveEvt = liveDebugState?.latest ?? null;

  return (
    <div className="flex-1 flex flex-col min-w-0 bg-slate-950">
      {/* Console header */}
      <div className="border-b border-slate-700/50 px-4 py-3 flex items-center justify-between shrink-0 bg-slate-900/70">
        <div className="flex items-center gap-3">
          {/* Live indicator */}
          <span className="flex items-center gap-1.5">
            <span
              className={[
                "inline-block h-2.5 w-2.5 rounded-full",
                isConnected
                  ? "bg-emerald-400 animate-pulse"
                  : "bg-slate-600",
              ].join(" ")}
            />
            <span className={`text-xs font-bold tracking-widest ${isConnected ? "text-emerald-400" : "text-slate-600"}`}>
              {isConnected ? "LIVE" : "DISCONNECTED"}
            </span>
          </span>

          {selectedNode && (
            <>
              <span className="text-slate-600">›</span>
              <span className="text-sm font-semibold text-slate-100">
                {selectedNodeLabel}
              </span>
            </>
          )}

          {activeModel && (
            <span className="rounded-md bg-indigo-900/40 px-2 py-0.5 text-[10px] text-indigo-300 border border-indigo-800/40">
              {activeModel}
            </span>
          )}
        </div>

        {selectedNode && (
          <span
            className={[
              "text-xs px-2.5 py-0.5 rounded-full font-semibold border",
              selectedNode.status === "running"
                ? "text-blue-300 border-blue-600/50 bg-blue-900/30"
                : selectedNode.status === "completed"
                ? "text-emerald-300 border-emerald-600/50 bg-emerald-900/30"
                : selectedNode.status === "failed"
                ? "text-red-300 border-red-600/50 bg-red-900/30"
                : "text-slate-400 border-slate-700 bg-slate-800/40",
            ].join(" ")}
          >
            {selectedNode.status.toUpperCase()}
          </span>
        )}
      </div>

      {/* Tab bar */}
      <div className="flex border-b border-slate-700/50 bg-slate-900/60 shrink-0 overflow-x-auto">
        {TABS.map(({ id, label, Icon }) => (
          <button
            key={id}
            onClick={() => setTab(id)}
            className={[
              "flex items-center gap-1.5 px-4 py-2.5 text-xs font-semibold transition-colors border-b-2 whitespace-nowrap",
              tab === id
                ? "border-indigo-400 text-indigo-300 bg-indigo-950/40"
                : "border-transparent text-slate-500 hover:text-slate-200 hover:bg-slate-800/50",
            ].join(" ")}
          >
            <Icon className="h-3.5 w-3.5" />
            {label}
          </button>
        ))}
      </div>

      {/* Tab content */}
      <div className="flex-1 overflow-hidden">
        {tab === "stream" && <StreamLog events={events} />}

        {tab === "debug" && (
          <div className="h-full overflow-y-auto p-4 space-y-4">
            {!liveDebugState?.isConnected && !liveEvt && (
              <p className="text-xs text-slate-600">
                Waiting for live debug events… Select a node and start a run.
              </p>
            )}

            {liveEvt && (
              <>
                {/* Progress bar */}
                <div className="space-y-1">
                  <div className="flex justify-between text-[10px] text-slate-500">
                    <span>Overall progress</span>
                    <span>{Math.round((liveEvt.progress ?? 0) * 100)}%</span>
                  </div>
                  <div className="h-1.5 rounded-full bg-slate-800 overflow-hidden">
                    <div
                      className="h-full rounded-full bg-indigo-500 transition-all duration-500"
                      style={{ width: `${Math.round((liveEvt.progress ?? 0) * 100)}%` }}
                    />
                  </div>
                </div>

                {/* Status pill */}
                <div className="flex items-center gap-2">
                  <span
                    className={[
                      "text-[10px] px-2 py-0.5 rounded border",
                      liveEvt.status === "running"
                        ? "text-blue-400 border-blue-700/40 bg-blue-900/20"
                        : liveEvt.status === "completed"
                        ? "text-emerald-400 border-emerald-700/40 bg-emerald-900/20"
                        : "text-red-400 border-red-700/40 bg-red-900/20",
                    ].join(" ")}
                  >
                    {liveEvt.status.toUpperCase()}
                  </span>
                  <span className="text-xs text-slate-400 font-mono">{liveEvt.node_id}</span>
                </div>

                {/* Current task */}
                {liveEvt.working?.current_task && (
                  <div className="rounded-md bg-slate-900 border border-slate-700/50 p-3">
                    <p className="text-[10px] text-slate-500 mb-1">CURRENT TASK</p>
                    <p className="text-xs text-slate-200">{liveEvt.working.current_task}</p>
                  </div>
                )}

                {/* Output Growth — inputs_summary + richer counters */}
                {liveEvt.inputs_summary && (
                  <div className="rounded-md bg-slate-900 border border-slate-700/50 p-3">
                    <p className="text-[10px] text-slate-500 mb-2">OUTPUT GROWTH</p>
                    <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-xs">
                      {liveEvt.inputs_summary.domain && (
                        <>
                          <dt className="text-slate-500">Domain</dt>
                          <dd className="text-slate-200 font-mono truncate">{liveEvt.inputs_summary.domain}</dd>
                        </>
                      )}
                      {liveEvt.inputs_summary.stories != null && (
                        <>
                          <dt className="text-slate-500">Stories finalised</dt>
                          <dd className="text-slate-200 font-mono">{liveEvt.inputs_summary.stories}</dd>
                        </>
                      )}
                      {liveEvt.inputs_summary.rag_hits != null && (
                        <>
                          <dt className="text-slate-500">RAG hits loaded</dt>
                          <dd className="text-slate-200 font-mono">{liveEvt.inputs_summary.rag_hits}</dd>
                        </>
                      )}
                      {liveEvt.inputs_summary.screens != null && (
                        <>
                          <dt className="text-slate-500">Screens discovered</dt>
                          <dd className="text-slate-200 font-mono">{liveEvt.inputs_summary.screens}</dd>
                        </>
                      )}
                      {liveEvt.inputs_summary.endpoints != null && (
                        <>
                          <dt className="text-slate-500">Endpoints drafted</dt>
                          <dd className="text-slate-200 font-mono">{liveEvt.inputs_summary.endpoints}</dd>
                        </>
                      )}
                      {liveEvt.inputs_summary.nfrs != null && (
                        <>
                          <dt className="text-slate-500">NFR controls</dt>
                          <dd className="text-slate-200 font-mono">{liveEvt.inputs_summary.nfrs}</dd>
                        </>
                      )}
                      {liveEvt.inputs_summary.iter_no != null && (
                        <>
                          <dt className="text-slate-500">Iteration</dt>
                          <dd className="text-slate-200 font-mono">{liveEvt.inputs_summary.iter_no}</dd>
                        </>
                      )}
                    </dl>
                  </div>
                )}

                {/* Latest partial */}
                {liveEvt.latest_partial && (
                  <div className="rounded-md bg-slate-900 border border-slate-700/50 p-3">
                    <p className="text-[10px] text-slate-500 mb-2">CHECKPOINT</p>
                    <pre className="text-[10px] font-mono text-slate-400 whitespace-pre-wrap break-words">
                      {JSON.stringify(liveEvt.latest_partial, null, 2)}
                    </pre>
                  </div>
                )}

                {/* Timestamp */}
                <p className="text-[10px] text-slate-700 font-mono">
                  {new Date(liveEvt.ts).toLocaleTimeString()}
                </p>
              </>
            )}

            {/* Quality Signals panel — from checkpoint state.quality_report */}
            {qualityData && (() => {
              const s = qualityData.state as Record<string, unknown> | undefined;
              const qr = s?.quality_report as Record<string, unknown> | undefined;
              const gs = qr?.global_summary as Record<string, unknown> | undefined;
              if (!gs) return null;
              const invest = (gs.avg_invest as number) ?? 0;
              const iso = (gs.avg_iso as number) ?? 0;
              const coverage = Math.round(((invest + iso) / 11) * 100);
              const status = gs.status as string | undefined;
              const schemaValid = (gs.schema_valid as boolean | undefined) ?? true;
              const vagueTerms = (gs.vague_terms_count as number | undefined) ?? 0;
              return (
                <div className="rounded-md bg-slate-900 border border-slate-700/50 p-3">
                  <p className="text-[10px] text-slate-500 mb-2">QUALITY SIGNALS</p>
                  <div className="space-y-2.5">
                    {/* Status + coverage */}
                    <div className="flex items-center justify-between">
                      <span className="text-xs text-slate-500">Coverage</span>
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-mono font-semibold text-slate-200">{coverage}%</span>
                        {status && (
                          <span className={[
                            "text-[9px] px-1.5 py-0.5 rounded border",
                            status === "pass"
                              ? "text-emerald-400 border-emerald-700/40 bg-emerald-900/20"
                              : status === "warn"
                              ? "text-yellow-400 border-yellow-700/40 bg-yellow-900/20"
                              : "text-red-400 border-red-700/40 bg-red-900/20",
                          ].join(" ")}>
                            {status.toUpperCase()}
                          </span>
                        )}
                      </div>
                    </div>

                    {/* INVEST bar */}
                    <div>
                      <div className="flex justify-between text-[10px] text-slate-600 mb-0.5">
                        <span>INVEST</span>
                        <span>{invest.toFixed(1)} / 6.0</span>
                      </div>
                      <div className="h-1 rounded-full bg-slate-800">
                        <div
                          className="h-1 rounded-full bg-blue-500 transition-all duration-700"
                          style={{ width: `${Math.min(100, (invest / 6) * 100)}%` }}
                        />
                      </div>
                    </div>

                    {/* ISO bar */}
                    <div>
                      <div className="flex justify-between text-[10px] text-slate-600 mb-0.5">
                        <span>ISO 25010</span>
                        <span>{iso.toFixed(1)} / 5.0</span>
                      </div>
                      <div className="h-1 rounded-full bg-slate-800">
                        <div
                          className="h-1 rounded-full bg-purple-500 transition-all duration-700"
                          style={{ width: `${Math.min(100, (iso / 5) * 100)}%` }}
                        />
                      </div>
                    </div>

                    {/* Schema valid + vague terms */}
                    <div className="flex gap-4 text-[10px]">
                      <span className={schemaValid ? "text-emerald-400" : "text-red-400"}>
                        {schemaValid ? "✅" : "❌"} Schema valid
                      </span>
                      {vagueTerms > 0 && (
                        <span className="text-yellow-400">
                          ⚠️ {vagueTerms} vague term{vagueTerms !== 1 ? "s" : ""}
                        </span>
                      )}
                    </div>
                  </div>
                </div>
              );
            })()}
          </div>
        )}

        {tab === "json" && (
          <div className="h-full overflow-y-auto p-4">
            {debugState.loading && (
              <div className="flex items-center gap-2 text-slate-500 text-xs">
                <Loader2 className="h-4 w-4 animate-spin" />
                Loading checkpoint state…
              </div>
            )}
            {debugState.error && (
              <div className="flex items-center gap-2 text-slate-500 text-xs">
                <AlertCircle className="h-4 w-4" />
                {debugState.error}
              </div>
            )}
            {!debugState.loading && !debugState.error && debugState.data && (
              <pre className="text-[11px] text-slate-300 font-mono leading-relaxed whitespace-pre-wrap break-words">
                {JSON.stringify(
                  (debugState.data.state as unknown) ?? debugState.data,
                  null,
                  2,
                )}
              </pre>
            )}
            {!debugState.loading && !debugState.error && !debugState.data && (
              <p className="text-xs text-slate-600">
                Select a completed node from the timeline to inspect its
                checkpoint state.
              </p>
            )}
          </div>
        )}

        {tab === "metadata" && (
          <div className="h-full overflow-y-auto p-4">
            {debugState.data ? (
              (() => {
                const s = debugState.data.state as
                  | Record<string, unknown>
                  | undefined;
                const pins = (s?.pins as Record<string, unknown>) ?? {};
                const cp = s?.context_pack as
                  | Record<string, unknown>
                  | undefined;
                const ragHits = cp?.rag_hits as
                  | Record<string, unknown>
                  | undefined;
                const rows: [string, unknown][] = [
                  ["Model",        pins.model_id],
                  ["Seed",         pins.seed],
                  ["Temperature",  pins.temperature],
                  ["Domain",       cp?.domain],
                  ["Confidence",
                    cp?.domain_confidence != null
                      ? `${Math.round((cp.domain_confidence as number) * 100)}%`
                      : undefined],
                  ["RAG Hits",     ragHits?.count],
                  ["Workflow ver", (pins.workflow_version as string | undefined)?.slice(0, 12)],
                  ["Prompts ver",  (pins.prompts_version as string | undefined)?.slice(0, 12)],
                  ["Checkpoint",   debugState.data.idx],
                  ["Created",
                    debugState.data.created_at
                      ? new Date(debugState.data.created_at as string).toLocaleString()
                      : undefined],
                ];
                return (
                  <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-xs">
                    {rows
                      .filter(([, v]) => v !== undefined && v !== null)
                      .map(([label, value]) => [
                        <dt key={`dt-${label}`} className="text-slate-500">{label}</dt>,
                        <dd key={`dd-${label}`} className="text-slate-200 font-mono">{String(value)}</dd>,
                      ])}
                  </dl>
                );
              })()
            ) : (
              <p className="text-xs text-slate-600">
                Select a completed node to view its metadata.
              </p>
            )}
          </div>
        )}

      </div>
    </div>
  );
}
