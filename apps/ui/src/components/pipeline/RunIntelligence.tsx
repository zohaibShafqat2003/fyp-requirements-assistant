// apps/ui/src/components/pipeline/RunIntelligence.tsx
// Right panel — proper flex aside, no absolute positioning.
"use client";
import { motion } from "framer-motion";
import { RefreshCw, Download, Activity, Cpu, BookOpen, Layers, Database, ShieldCheck, RotateCcw } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import type { RunMeta } from "@/types/blueprint";
import type { CheckpointSummary } from "@/types/pipeline";
import type { DebugStateEvent } from "@/hooks/useDebugStateSSE";
import { NODE_META, NODE_TASK_HINT } from "@/types/pipeline";
import { API_ROUTES, withApiBase } from "@/lib/api/routes";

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
  ragManifestHash?: string | null;
  screens: number;
  endpoints: number;
  models?: number;
  tasks?: number;
  nfrs: number;
  iterNo: number;
  domain?: string | null;
  officialQualityScore?: number | null;
  coverageAdjustedScore?: number | null;
  repairAdviceCount?: number;
  patchAccepted?: boolean | null;
  gapsBefore?: number | null;
  gapsAfter?: number | null;
  finalDecision?: string | null;
  finalGuard?: string | null;
  bestEffort?: boolean;
}

interface RunIntelligenceProps {
  meta: RunMeta | null;
  latestCheckpoint: CheckpointSummary | null;
  quality: QualitySnapshot | null;
  runId: string;
  apiBase: string;
  onAbort?: () => void;
  liveEvent?: DebugStateEvent | null;
  fallbackStats?: FallbackStats | null;
  activeNodeId?: string | null;
  nodesCompleted?: number;
  totalNodes?: number;
  isDone?: boolean;
}

function SectionLabel({ children }: { children: React.ReactNode }) {
  return (
    <p className="text-[9px] font-bold uppercase tracking-widest text-text-5 mb-2">{children}</p>
  );
}

function StatRow({ label, value, mono = false }: { label: string; value: React.ReactNode; mono?: boolean }) {
  return (
    <div className="flex items-center justify-between gap-2">
      <span className="text-[11px] text-text-5">{label}</span>
      <span className={`text-[11px] font-semibold text-text-2 ${mono ? "font-mono" : ""}`}>{value}</span>
    </div>
  );
}

function MiniBar({ value, max, color = "bg-accent-solid" }: { value: number; max: number; color?: string }) {
  const pct = max > 0 ? Math.min(100, Math.round((value / max) * 100)) : 0;
  return (
    <div className="h-1 rounded-full bg-white/[0.06] overflow-hidden">
      <motion.div
        className={`h-full rounded-full ${color}`}
        initial={{ width: 0 }}
        animate={{ width: `${pct}%` }}
        transition={{ duration: 0.7, ease: "easeOut" }}
      />
    </div>
  );
}

function CounterCard({ icon: Icon, label, value, color }: { icon: LucideIcon; label: string; value: number | string; color: string }) {
  return (
    <div className="flex items-center gap-2.5 rounded-lg px-3 py-2 border" style={{ backgroundColor: "rgba(255,255,255,0.025)", borderColor: "rgba(255,255,255,0.06)" }}>
      <div className={`w-6 h-6 rounded-md flex items-center justify-center shrink-0 ${color} bg-current/10`}>
        <Icon className={`w-3 h-3 ${color}`} strokeWidth={1.75} />
      </div>
      <div className="min-w-0">
        <p className="text-[9px] text-text-5 uppercase tracking-wider leading-none mb-0.5">{label}</p>
        <p className="text-base font-bold text-text-1 tabular-nums leading-none">{value}</p>
      </div>
    </div>
  );
}

const TOTAL = 11;

export function RunIntelligence({
  meta,
  latestCheckpoint,
  quality,
  runId,
  apiBase,
  liveEvent,
  fallbackStats,
  activeNodeId,
  nodesCompleted = 0,
  totalNodes,
  isDone = false,
}: RunIntelligenceProps) {
  const live = liveEvent?.inputs_summary ?? null;
  const stories   = live?.stories   ?? fallbackStats?.stories   ?? 0;
  const ragHits   = live?.rag_hits  ?? fallbackStats?.ragHits   ?? 0;
  const domain    = live?.domain    ?? meta?.domain ?? fallbackStats?.domain ?? null;
  const iterNo    = live?.iter_no   ?? fallbackStats?.iterNo    ?? 0;
  const screens   = live?.screens   ?? fallbackStats?.screens   ?? 0;
  const endpoints = live?.endpoints ?? fallbackStats?.endpoints ?? 0;
  const models    = fallbackStats?.models ?? 0;
  const tasks     = fallbackStats?.tasks ?? 0;
  const nfrs      = live?.nfrs      ?? fallbackStats?.nfrs      ?? 0;
  const officialQuality = fallbackStats?.officialQualityScore ?? null;
  const coverageAdjustedQuality = fallbackStats?.coverageAdjustedScore ?? null;
  const repairAdviceCount = fallbackStats?.repairAdviceCount ?? 0;
  const patchAccepted = fallbackStats?.patchAccepted ?? null;
  const gapsBefore = fallbackStats?.gapsBefore ?? null;
  const gapsAfter = fallbackStats?.gapsAfter ?? null;
  const finalDecision = fallbackStats?.finalDecision ?? null;
  const finalGuard = fallbackStats?.finalGuard ?? null;
  const bestEffort = Boolean(fallbackStats?.bestEffort);

  const activeMeta = activeNodeId ? NODE_META.find(m => m.id === activeNodeId) : null;
  const agentLabel = activeMeta?.label ?? activeNodeId?.replace(/_/g, " ") ?? null;
  const taskHint   = activeNodeId ? (NODE_TASK_HINT[activeNodeId] ?? "Working…") : null;

  const globalPct = quality?.globalScore != null ? Math.round(quality.globalScore * 100) : null;
  const total = totalNodes ?? TOTAL;
  const progressPct = Math.round((nodesCompleted / total) * 100);

  const statusColor = quality?.status === "pass" ? "text-success border-success/30 bg-success/10"
    : quality?.status === "warn" ? "text-warning border-warning/30 bg-warning/10"
      : quality?.status === "fail" ? "text-danger border-danger/30 bg-danger/10"
        : "";

  return (
    <aside
      className="w-full lg:w-[280px] shrink-0 flex flex-col max-h-[360px] lg:max-h-none overflow-hidden"
      style={{ backgroundColor: "transparent", borderLeft: "1px solid rgba(255,255,255,0.07)", backdropFilter: "blur(16px)" }}
    >
      {/* Header */}
      <div className="px-4 py-3 shrink-0 flex items-center gap-2"
        style={{ borderBottom: "1px solid rgba(255,255,255,0.07)", backgroundColor: "transparent" }}>
        <Activity className="w-3.5 h-3.5 text-accent" />
        <div>
          <h2 className="text-xs font-bold text-text-1 tracking-tight">Run Intelligence</h2>
          <p className="text-[9px] text-text-5">Live metrics</p>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-4 scrollbar-none">

        {/* ── Active Agent ─────────────────────────────────────────── */}
        {(agentLabel || isDone) && (
          <div>
            <SectionLabel>Active Agent</SectionLabel>
            <div className="rounded-lg border px-3 py-2.5"
              style={{ backgroundColor: "rgba(255,255,255,0.025)", borderColor: "rgba(255,255,255,0.06)" }}>
              {isDone ? (
                <div className="flex items-center gap-2">
                  <div className="w-5 h-5 rounded bg-success/15 flex items-center justify-center">
                    <ShieldCheck className="w-3 h-3 text-success" strokeWidth={2} />
                  </div>
                  <div>
                    <p className="text-xs font-bold text-success">Pipeline Complete</p>
                    <p className="text-[10px] text-text-5">All {total} agents finished</p>
                  </div>
                </div>
              ) : agentLabel ? (
                <div>
                  <div className="flex items-center gap-2 mb-1.5">
                    <span className="relative flex h-2 w-2 shrink-0">
                      <motion.span className="absolute inline-flex h-full w-full rounded-full bg-accent opacity-75"
                        animate={{ scale: [1, 2, 1], opacity: [0.75, 0, 0.75] }}
                        transition={{ duration: 1.5, repeat: Infinity }} />
                      <span className="relative inline-flex h-2 w-2 rounded-full bg-accent" />
                    </span>
                    <span className="text-xs font-bold text-accent truncate">{agentLabel}</span>
                  </div>
                  {taskHint && (
                    <p className="text-[10px] text-text-5 italic leading-relaxed border-l-2 border-accent/30 pl-2">{taskHint}</p>
                  )}
                </div>
              ) : (
                <p className="text-xs text-text-5 italic">Starting pipeline…</p>
              )}
            </div>
          </div>
        )}

        {/* ── Pipeline Progress ──────────────────────────────────────── */}
        <div>
          <SectionLabel>Progress</SectionLabel>
          <div className="space-y-2">
            <div className="flex justify-between items-baseline">
              <span className="text-xs text-text-3">{nodesCompleted} / {total} agents</span>
              <span className="font-mono text-lg font-bold text-text-1">{progressPct}%</span>
            </div>
            <div className="h-1.5 rounded-full bg-white/[0.06] overflow-hidden">
              <motion.div
                className="h-full rounded-full bg-accent-solid"
                initial={{ width: 0 }}
                animate={{ width: `${progressPct}%` }}
                transition={{ duration: 0.5, ease: "easeOut" }}
                style={{ boxShadow: "0 0 8px var(--btn-glow)" }}
              />
            </div>
            {latestCheckpoint && (
              <p className="text-[9px] text-text-5 font-mono">
                Last: <span className="text-text-4">{latestCheckpoint.node_id}</span>
                <span className="text-text-5 ml-1.5">#{latestCheckpoint.idx} · {latestCheckpoint.state_sha256.slice(0, 6)}</span>
              </p>
            )}
          </div>
        </div>

        {/* ── Domain ────────────────────────────────────────────────── */}
        {domain && (
          <div>
            <SectionLabel>Domain</SectionLabel>
            <div className="flex items-center gap-2.5 rounded-lg border px-3 py-2"
              style={{ backgroundColor: "rgba(255,255,255,0.025)", borderColor: "rgba(255,255,255,0.06)" }}>
              <div className="w-6 h-6 rounded-md bg-accent-bg flex items-center justify-center">
                <Database className="w-3 h-3 text-accent" strokeWidth={1.75} />
              </div>
              <p className="text-sm font-bold text-accent capitalize">{domain}</p>
            </div>
          </div>
        )}

        {/* ── Requirements Built ─────────────────────────────────────── */}
        {(stories > 0 || screens > 0 || endpoints > 0 || nfrs > 0 || ragHits > 0) && (
          <div>
            <SectionLabel>Requirements Built</SectionLabel>
            <div className="grid grid-cols-2 gap-1.5">
              {stories   > 0 && <CounterCard icon={BookOpen}    label="Stories"   value={stories}   color="text-accent"    />}
              {screens   > 0 && <CounterCard icon={Layers}      label="Screens"   value={screens}   color="text-pink-400"  />}
              {endpoints > 0 && <CounterCard icon={Cpu}         label="Endpoints" value={endpoints} color="text-emerald-400" />}
              {models    > 0 && <CounterCard icon={Database}    label="Models"    value={models}    color="text-violet-400" />}
              {tasks     > 0 && <CounterCard icon={Activity}    label="Tasks"     value={tasks}     color="text-rose-400" />}
              {nfrs      > 0 && <CounterCard icon={ShieldCheck} label="NFRs"      value={nfrs}      color="text-amber-400" />}
              {ragHits   > 0 && <CounterCard icon={Database}    label="RAG Hits"  value={ragHits}   color="text-violet-400" />}
              {iterNo    > 0 && <CounterCard icon={RotateCcw}   label="Iteration" value={`#${iterNo}`} color="text-orange-400" />}
            </div>
          </div>
        )}

        {(officialQuality != null || coverageAdjustedQuality != null || finalDecision || repairAdviceCount > 0) && (
          <div>
            <SectionLabel>Governance Outcome</SectionLabel>
            <div className="rounded-lg border px-3 py-3 space-y-1.5"
              style={{ backgroundColor: "rgba(255,255,255,0.025)", borderColor: "rgba(255,255,255,0.06)" }}>
              <StatRow
                label="Coverage-Adjusted Score"
                value={coverageAdjustedQuality != null ? `${Math.round(coverageAdjustedQuality * 100)}%` : "-"}
                mono
              />
              <StatRow
                label="Official Score"
                value={officialQuality != null ? `${Math.round(officialQuality * 100)}%` : "-"}
                mono
              />
              <StatRow label="Repair Advice" value={repairAdviceCount} mono />
              <StatRow
                label="Patch"
                value={patchAccepted == null ? "-" : patchAccepted ? "accepted" : "rejected"}
              />
              <StatRow
                label="Gaps"
                value={(gapsBefore != null || gapsAfter != null) ? `${gapsBefore ?? "-"} → ${gapsAfter ?? "-"}` : "-"}
                mono
              />
              <StatRow
                label="Decision"
                value={`${finalDecision ?? "-"}${bestEffort ? " (best-effort)" : ""}`}
              />
              {finalGuard && <p className="text-[10px] text-text-5">guard: {finalGuard}</p>}
            </div>
          </div>
        )}

        {/* ── Quality Score ──────────────────────────────────────────── */}
        {globalPct !== null && quality && (
          <div>
            <SectionLabel>Quality Score</SectionLabel>
            <div className="rounded-lg border px-3 py-3 space-y-3"
              style={{ backgroundColor: "rgba(255,255,255,0.025)", borderColor: "rgba(255,255,255,0.06)" }}>
              <div className="flex items-center justify-between">
                <span className="text-3xl font-bold text-text-1 tabular-nums">{globalPct}%</span>
                {quality.status && (
                  <span className={`text-[9px] px-2 py-0.5 rounded-full border font-bold ${statusColor}`}>
                    {quality.status.toUpperCase()}
                  </span>
                )}
              </div>
              <div className="space-y-2">
                <div>
                  <div className="flex justify-between text-[10px] text-text-5 mb-1">
                    <span>INVEST</span><span className="font-mono">{quality.avgInvest.toFixed(1)} / 6.0</span>
                  </div>
                  <MiniBar value={quality.avgInvest} max={6} color="bg-accent-solid" />
                </div>
                <div>
                  <div className="flex justify-between text-[10px] text-text-5 mb-1">
                    <span>ISO 25010</span><span className="font-mono">{quality.avgIso.toFixed(1)} / 5.0</span>
                  </div>
                  <MiniBar value={quality.avgIso} max={5} color="bg-violet-500" />
                </div>
              </div>
              {quality.iteration > 0 && (
                <div className="flex items-center gap-1.5 text-[10px] text-warning">
                  <RefreshCw className="w-3 h-3" />
                  <span>Iteration #{quality.iteration}</span>
                </div>
              )}
              {quality.gapReason && (
                <p className="text-[10px] text-warning/70 italic leading-tight">"{quality.gapReason}"</p>
              )}
            </div>
          </div>
        )}

        {/* ── Config ────────────────────────────────────────────────── */}
        {meta?.config_json && (
          <div>
            <SectionLabel>Config</SectionLabel>
            <div className="space-y-1.5">
              {meta.config_json.model_id && (
                <StatRow label="Model" value={String(meta.config_json.model_id)} mono />
              )}
              {meta.config_json.seed !== undefined && (
                <StatRow label="Seed" value={String(meta.config_json.seed)} mono />
              )}
              {meta.config_json.temperature !== undefined && (
                <StatRow label="Temp" value={String(meta.config_json.temperature)} mono />
              )}
            </div>
          </div>
        )}
      </div>

      {/* Footer controls */}
      <div className="px-4 py-3 space-y-2 shrink-0"
        style={{ borderTop: "1px solid rgba(255,255,255,0.07)", backgroundColor: "rgba(0,0,0,0.2)" }}>
        {meta?.status === "complete" && (
          <a
            href={withApiBase(apiBase, API_ROUTES.maf.bundle(runId))}
            target="_blank"
            rel="noopener noreferrer"
            className="flex w-full items-center justify-center gap-2 rounded-lg border px-4 py-2 text-xs font-semibold text-success hover:bg-success/10 transition-colors"
            style={{ borderColor: "rgba(52,211,153,0.25)", backgroundColor: "rgba(52,211,153,0.06)" }}
          >
            <Download className="w-3.5 h-3.5" /> Download Bundle
          </a>
        )}
        <p className="text-center font-mono text-[9px] text-text-5 select-all break-all leading-relaxed">{runId}</p>
      </div>
    </aside>
  );
}
