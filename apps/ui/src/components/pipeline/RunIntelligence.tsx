// apps/ui/src/components/pipeline/RunIntelligence.tsx
"use client";
import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { RefreshCw, Download, Activity } from "lucide-react";
import type { RunMeta } from "@/types/blueprint";
import type { CheckpointSummary } from "@/types/pipeline";
import type { DebugStateEvent } from "@/hooks/useDebugStateSSE";
import { NODE_META, NODE_TASK_HINT } from "@/types/pipeline";

export interface QualitySnapshot {
  avgInvest: number;
  avgIso: number;
  globalScore: number | null;
  status: "pass" | "warn" | "fail" | null;
  iteration: number;
  gapReason: string | null;
}

export interface FallbackStats {
  stories: number;
  ragHits: number;
  screens: number;
  endpoints: number;
  nfrs: number;
  iterNo: number;
  domain?: string | null;
}

interface RunIntelligenceProps {
  meta: RunMeta | null;
  latestCheckpoint: CheckpointSummary | null;
  quality: QualitySnapshot | null;
  runId: string;
  apiBase: string;
  onAbort?: () => void;
  /** Latest live debug state event — drives the live counters */
  liveEvent?: DebugStateEvent | null;
  /** Fallback counters derived from checkpoint states once SSE events stop */
  fallbackStats?: FallbackStats | null;
  /** Currently running node id, e.g. "Business_Analyze" */
  activeNodeId?: string | null;
  /** Number of nodes completed */
  nodesCompleted?: number;
  /** Is the run fully complete? */
  isDone?: boolean;
}

function Card({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="rounded-xl border border-slate-700/50 bg-slate-900/60 overflow-hidden shadow-sm">
      <p className="text-[9px] font-bold uppercase tracking-widest text-slate-500 px-4 pt-3 pb-2 border-b border-slate-700/40 bg-slate-800/40">
        {label}
      </p>
      <div className="px-4 py-3">{children}</div>
    </div>
  );
}

function Bar({ value, max, color = "bg-indigo-500" }: { value: number; max: number; color?: string }) {
  const pct = max > 0 ? Math.min(100, Math.round((value / max) * 100)) : 0;
  return (
    <div className="h-1.5 rounded-full bg-slate-700 overflow-hidden">
      <div className={`h-1.5 rounded-full transition-all duration-700 ${color}`} style={{ width: `${pct}%` }} />
    </div>
  );
}

function Counter({ icon, label, value }: { icon: string; label: string; value: number | string }) {
  return (
    <div className="flex items-center gap-2.5 bg-slate-800/60 rounded-lg px-3 py-2.5 border border-slate-700/40 hover:bg-slate-800/80 transition-colors">
      <span className="text-lg shrink-0">{icon}</span>
      <div className="min-w-0">
        <p className="text-[10px] text-slate-500 uppercase tracking-wider leading-none mb-0.5">{label}</p>
        <p className="text-xl font-bold text-slate-100 tabular-nums leading-none">{value}</p>
      </div>
    </div>
  );
}

export function RunIntelligence({
  meta,
  latestCheckpoint,
  quality,
  runId,
  apiBase,
  onAbort,
  liveEvent,
  fallbackStats,
  activeNodeId,
  nodesCompleted = 0,
  isDone = false,
}: RunIntelligenceProps) {
  const TOTAL = 11;

  // ── Live counters — use SSE events while running, checkpoint data once done ──
  const live = liveEvent?.inputs_summary ?? null;
  const stories = live?.stories ?? fallbackStats?.stories ?? 0;
  const ragHits = live?.rag_hits ?? fallbackStats?.ragHits ?? 0;
  const domain = live?.domain ?? meta?.domain ?? fallbackStats?.domain ?? null;
  const iterNo = live?.iter_no ?? fallbackStats?.iterNo ?? 0;
  const screens = live?.screens ?? fallbackStats?.screens ?? 0;
  const endpoints = live?.endpoints ?? fallbackStats?.endpoints ?? 0;
  const nfrs = live?.nfrs ?? fallbackStats?.nfrs ?? 0;

  // ── Active agent label + hint ─────────────────────────────────────────
  const activeMeta = activeNodeId ? NODE_META.find((m) => m.id === activeNodeId) : null;
  const agentLabel = activeMeta?.label ?? activeNodeId?.replace(/_/g, " ") ?? null;
  const taskHint = activeNodeId ? (NODE_TASK_HINT[activeNodeId] ?? "Working…") : null;

  // ── Quality ───────────────────────────────────────────────────────────
  const globalPct = quality?.globalScore != null ? Math.round(quality.globalScore * 100) : null;

  const [isOpen, setIsOpen] = useState(true);

  return (
    <>
      {/* Overlay Toggle Button */}
      <motion.button
        onClick={() => setIsOpen(!isOpen)}
        className="absolute top-4 right-4 z-40 flex items-center gap-2 px-3 py-2 rounded-lg bg-[#05080f]/80 backdrop-blur-md border border-border-default shadow-lg hover:border-accent/40 transition-colors"
        whileHover={{ scale: 1.02 }}
        whileTap={{ scale: 0.98 }}
      >
        <Activity className={`w-4 h-4 ${isOpen ? 'text-accent' : 'text-text-4'}`} />
        <span className="text-xs font-semibold text-text-2 tracking-wide uppercase">Stats HUD</span>
      </motion.button>

      {/* Floating Panel */}
      <AnimatePresence>
        {isOpen && (
          <motion.aside
            initial={{ x: 380, opacity: 0 }}
            animate={{ x: 0, opacity: 1 }}
            exit={{ x: 380, opacity: 0 }}
            transition={{ type: "spring", stiffness: 400, damping: 30 }}
            className="absolute top-0 right-0 bottom-0 w-[380px] flex flex-col border-l z-30 shadow-2xl"
            style={{ backgroundColor: "rgba(10, 14, 23, 0.75)", backdropFilter: "blur(20px)", borderColor: "var(--border)" }}
          >
            <div className="border-b px-5 py-4 shrink-0 flex items-center justify-between" style={{ borderColor: "var(--border-default)", backgroundColor: "rgba(255,255,255,0.02)" }}>
              <div>
                <h2 className="text-sm font-bold tracking-tight" style={{ color: "var(--text-1)" }}>Run Intelligence</h2>
                <p className="text-[10px] mt-0.5" style={{ color: "var(--text-5)" }}>Live metrics and agent insights</p>
              </div>
              <button 
                onClick={() => setIsOpen(false)}
                className="p-1.5 rounded-md hover:bg-white/5 text-text-4 hover:text-text-2 transition-colors"
                title="Hide HUD"
              >
                <RefreshCw className="w-3.5 h-3.5 rotate-45" /> {/* Close-ish looking icon for now */}
              </button>
            </div>

            <div className="flex-1 overflow-y-auto p-4 space-y-4">
              {/* ── Active Agent ───────────────────────────────────────────── */}
              <Card label="Active Agent">
                {isDone ? (
                  <div className="flex items-center gap-2.5">
                    <span className="text-2xl">✅</span>
                    <div>
                      <p className="text-sm font-bold text-emerald-400">Pipeline Complete</p>
                      <p className="text-[10px] text-slate-500 mt-0.5">All {TOTAL} agents finished</p>
                    </div>
                  </div>
                ) : agentLabel ? (
                  <div>
                    <div className="flex items-center gap-2.5 mb-2">
                      <span className="relative flex h-3 w-3 shrink-0">
                        <motion.span
                          className="absolute inline-flex h-full w-full rounded-full bg-blue-400 opacity-75"
                          animate={{ scale: [1, 2, 1], opacity: [0.75, 0, 0.75] }}
                          transition={{ duration: 1.5, repeat: Infinity }}
                        />
                        <span className="relative inline-flex rounded-full h-3 w-3 bg-blue-500" />
                      </span>
                      <span className="text-sm font-bold text-blue-200 truncate">{agentLabel}</span>
                      <Activity className="h-3 w-3 text-blue-400 ml-auto shrink-0 animate-pulse" />
                    </div>
                    <p className="text-xs text-slate-400 leading-relaxed italic border-l-2 border-blue-800/60 pl-2.5">{taskHint}</p>
                  </div>
                ) : (
                  <p className="text-xs text-slate-500 italic">Starting pipeline…</p>
                )}
              </Card>

              {/* ── Pipeline Progress ──────────────────────────────────────── */}
              <Card label="Pipeline Progress">
                <div className="flex justify-between items-baseline mb-2">
                  <span className="text-sm font-semibold text-slate-300">{nodesCompleted} / {TOTAL} agents</span>
                  <span className="font-mono font-bold text-lg text-slate-200">{Math.round((nodesCompleted / TOTAL) * 100)}%</span>
                </div>
                <div className="h-2 rounded-full bg-slate-800 overflow-hidden">
                  <motion.div
                    className="h-2 rounded-full bg-gradient-to-r from-indigo-600 to-indigo-400"
                    initial={{ width: 0 }}
                    animate={{ width: `${Math.round((nodesCompleted / TOTAL) * 100)}%` }}
                    transition={{ duration: 0.5, ease: "easeOut" }}
                  />
                </div>
                {latestCheckpoint && (
                  <p className="text-[10px] text-slate-600 mt-2 font-mono">
                    Last: <span className="text-slate-500">{latestCheckpoint.node_id}</span>
                    <span className="text-slate-700 ml-1.5">#{latestCheckpoint.idx}·{latestCheckpoint.state_sha256.slice(0, 6)}</span>
                  </p>
                )}
              </Card>

              {/* ── Domain ─────────────────────────────────────────────────── */}
              <Card label="Domain">
                {domain ? (
                  <div className="flex items-center gap-2">
                    <span className="text-xl">🧠</span>
                    <p className="text-base font-bold text-indigo-300 capitalize">{domain}</p>
                  </div>
                ) : (
                  <div className="flex items-center gap-2">
                    <motion.div
                      animate={{ rotate: 360 }}
                      transition={{ duration: 1.5, repeat: Infinity, ease: "linear" }}
                      className="h-3.5 w-3.5 rounded-full border-2 border-slate-700 border-t-slate-400"
                    />
                    <p className="text-xs text-slate-500 italic">Detecting…</p>
                  </div>
                )}
              </Card>

              {/* ── Live Counters ──────────────────────────────────────────── */}
              <Card label="Requirements Built">
                <div className="grid grid-cols-2 gap-2">
                  <Counter icon="📖" label="Stories" value={stories} />
                  <Counter icon="🔍" label="RAG Hits" value={ragHits} />
                  <Counter icon="🖥️" label="Screens" value={screens} />
                  <Counter icon="🔗" label="Endpoints" value={endpoints} />
                  <Counter icon="⚙️" label="NFRs" value={nfrs} />
                  <Counter icon="🔁" label="Iteration" value={iterNo > 0 ? `#${iterNo}` : "—"} />
                </div>
              </Card>

              {/* ── Quality Score ──────────────────────────────────────────── */}
              <Card label="Quality Score">
                {globalPct !== null && quality ? (
                  <>
                    <div className="flex items-center justify-between mb-2">
                      <span className="text-3xl font-bold text-slate-200">{globalPct}%</span>
                      <span className={[
                        "text-[10px] px-1.5 py-0.5 rounded-full border font-semibold",
                        quality.status === "pass"
                          ? "text-emerald-400 border-emerald-700/40 bg-emerald-900/20"
                          : quality.status === "warn"
                            ? "text-yellow-400 border-yellow-700/40 bg-yellow-900/20"
                            : "text-red-400 border-red-700/40 bg-red-900/20",
                      ].join(" ")}>
                        {quality.status?.toUpperCase()}
                      </span>
                    </div>
                    <div className="space-y-2">
                      <div>
                        <div className="flex justify-between text-xs text-slate-500 mb-1">
                          <span>INVEST</span><span>{quality.avgInvest.toFixed(1)} / 6.0</span>
                        </div>
                        <Bar value={quality.avgInvest} max={6} color="bg-blue-500" />
                      </div>
                      <div>
                        <div className="flex justify-between text-xs text-slate-500 mb-1">
                          <span>ISO 25010</span><span>{quality.avgIso.toFixed(1)} / 5.0</span>
                        </div>
                        <Bar value={quality.avgIso} max={5} color="bg-purple-500" />
                      </div>
                    </div>
                    {quality.iteration > 0 && (
                      <div className="mt-2 flex items-center gap-1.5 text-xs text-amber-400">
                        <RefreshCw className="h-3 w-3" />
                        <span>Iteration #{quality.iteration}</span>
                      </div>
                    )}
                    {quality.gapReason && (
                      <p className="mt-1 text-xs text-amber-300/70 italic leading-tight">&ldquo;{quality.gapReason}&rdquo;</p>
                    )}
                  </>
                ) : (
                  <p className="text-sm text-slate-500 italic">Available after Validator runs…</p>
                )}
              </Card>

              {/* ── Config ─────────────────────────────────────────────────── */}
              {meta?.config_json && (
                <Card label="Config">
                  <dl className="space-y-1 text-xs">
                    {meta.config_json.model_id && (
                      <div className="flex justify-between gap-2">
                        <dt className="text-slate-500">Model</dt>
                        <dd className="text-slate-300 font-mono truncate text-right">{meta.config_json.model_id}</dd>
                      </div>
                    )}
                    {meta.config_json.seed !== undefined && (
                      <div className="flex justify-between gap-2">
                        <dt className="text-slate-500">Seed</dt>
                        <dd className="text-slate-300 font-mono">{meta.config_json.seed}</dd>
                      </div>
                    )}
                    {meta.config_json.temperature !== undefined && (
                      <div className="flex justify-between gap-2">
                        <dt className="text-slate-500">Temp</dt>
                        <dd className="text-slate-300 font-mono">{meta.config_json.temperature}</dd>
                      </div>
                    )}
                  </dl>
                </Card>
              )}
            </div>

            {/* Controls */}
            <div className="border-t px-4 py-4 space-y-2.5 shrink-0" style={{ borderColor: "var(--border-default)", backgroundColor: "rgba(0,0,0,0.2)" }}>
              {meta?.status === "complete" && (
                <a
                  href={`${apiBase}/maf/bundle/${runId}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex w-full items-center justify-center gap-2 rounded-lg bg-emerald-600/20 border border-emerald-600/30 px-4 py-2.5 text-sm font-semibold text-emerald-400 hover:bg-emerald-600/30 transition-colors"
                >
                  <Download className="h-3.5 w-3.5" />
                  Download Bundle
                </a>
              )}
              <p className="text-center font-mono text-[9px] text-slate-700 select-all break-all leading-relaxed">{runId}</p>
            </div>
          </motion.aside>
        )}
      </AnimatePresence>
    </>
  );
}
