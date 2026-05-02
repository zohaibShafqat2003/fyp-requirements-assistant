// apps/ui/src/components/pipeline/AgentOutputFeed.tsx
"use client";

import { useEffect, useRef, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Loader2, AlertCircle, Search, Map, Brain, BookOpen,
  Layers, BarChart2, Layout, Code2, ShieldCheck, RefreshCw, Package, Settings,
  Braces, AlignLeft, Copy, Check,
  type LucideIcon,
} from "lucide-react";
import type { NodeState, UiProgressEvent } from "@/types/pipeline";
import type { DebugStateEvent } from "@/hooks/useDebugStateSSE";
import { NODE_META, NODE_TASK_HINT } from "@/types/pipeline";
import { extractGovernanceMetrics, getCheckpointFingerprint } from "@/lib/pipeline/governance";

// ── Safe state accessors ──────────────────────────────────────────────────────
type RS = Record<string, unknown>;
function gs(o: RS, k: string): string { return typeof o[k] === "string" ? (o[k] as string) : ""; }
function gn(o: RS, k: string): number { return typeof o[k] === "number" ? (o[k] as number) : 0; }
function ga<T = unknown>(o: RS, k: string): T[] { return Array.isArray(o[k]) ? (o[k] as T[]) : []; }
function go(o: RS, k: string): RS { const v = o[k]; return v && typeof v === "object" && !Array.isArray(v) ? (v as RS) : {}; }

// ── Colour / icon config per node ─────────────────────────────────────────────
const NODE_THEME: Record<string, { Icon: LucideIcon; iconColor: string; card: string; badge: string; dot: string }> = {
  NodeA:            { Icon: Search,     iconColor: "text-sky-400",     card: "border-border-default/40 bg-card",     badge: "text-sky-300 border-sky-800/40 bg-sky-950/40",         dot: "bg-sky-400"     },
  NodeB:            { Icon: Map,        iconColor: "text-cyan-400",    card: "border-border-default/40 bg-card",    badge: "text-cyan-300 border-cyan-800/40 bg-cyan-950/40",       dot: "bg-cyan-400"    },
  DDA_Prepare:      { Icon: Brain,      iconColor: "text-indigo-400",  card: "border-border-default/40 bg-card",  badge: "text-indigo-300 border-indigo-800/40 bg-indigo-950/40", dot: "bg-indigo-400"  },
  RAG_Search:       { Icon: BookOpen,   iconColor: "text-violet-400",  card: "border-border-default/40 bg-card",  badge: "text-violet-300 border-violet-800/40 bg-violet-950/40", dot: "bg-violet-400"  },
  System_Analyze:   { Icon: Layers,     iconColor: "text-purple-400",  card: "border-border-default/40 bg-card",  badge: "text-purple-300 border-purple-800/40 bg-purple-950/40", dot: "bg-purple-400"  },
  Business_Analyze: { Icon: BarChart2,  iconColor: "text-fuchsia-400", card: "border-border-default/40 bg-card", badge: "text-fuchsia-300 border-fuchsia-800/40 bg-fuchsia-950/40",dot: "bg-fuchsia-400" },
  UIUX_Design:      { Icon: Layout,     iconColor: "text-pink-400",    card: "border-border-default/40 bg-card",    badge: "text-pink-300 border-pink-800/40 bg-pink-950/40",       dot: "bg-pink-400"    },
  LeadDev_Plan:     { Icon: Code2,      iconColor: "text-rose-400",    card: "border-border-default/40 bg-card",    badge: "text-rose-300 border-rose-800/40 bg-rose-950/40",       dot: "bg-rose-400"    },
  Validate:         { Icon: ShieldCheck,iconColor: "text-amber-400",   card: "border-border-default/40 bg-card",   badge: "text-amber-300 border-amber-800/40 bg-amber-950/40",   dot: "bg-amber-400"   },
  Gap_Apply:        { Icon: RefreshCw,  iconColor: "text-orange-400",  card: "border-border-default/40 bg-card",  badge: "text-orange-300 border-orange-800/40 bg-orange-950/40", dot: "bg-orange-400"  },
  Compose:          { Icon: Package,    iconColor: "text-emerald-400", card: "border-border-default/40 bg-card", badge: "text-emerald-300 border-emerald-800/40 bg-emerald-950/40",dot: "bg-emerald-400" },
};
const DEFAULT_THEME = { Icon: Settings, iconColor: "text-slate-400", card: "border-border-default/40 bg-card", badge: "text-slate-300 border-slate-700/40 bg-slate-900/40", dot: "bg-slate-400" };

// ── Micro primitives ──────────────────────────────────────────────────────────
function Chip({ children, color = "default" }: { children: React.ReactNode; color?: "blue" | "green" | "purple" | "amber" | "pink" | "default" }) {
  const cls = {
    default: "bg-slate-200/50 dark:bg-slate-800/80 text-slate-700 dark:text-slate-300 border-slate-300/60 dark:border-slate-700/60",
    blue: "bg-blue-100/50 dark:bg-blue-900/50 text-blue-700 dark:text-blue-300 border-border-default/40",
    green: "bg-emerald-100/50 dark:bg-emerald-900/50 text-emerald-700 dark:text-emerald-300 border-border-default/40",
    purple: "bg-purple-100/50 dark:bg-purple-900/50 text-purple-700 dark:text-purple-300 border-border-default/40",
    amber: "bg-amber-100/50 dark:bg-amber-900/50 text-amber-700 dark:text-amber-300 border-border-default/40",
    pink: "bg-pink-100/50 dark:bg-pink-900/50 text-pink-700 dark:text-pink-300 border-border-default/40",
  }[color];
  return <span className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[10px] font-medium ${cls}`}>{children}</span>;
}

function MiniBar({ value, max, color = "bg-indigo-500" }: { value: number; max: number; color?: string }) {
  const pct = max > 0 ? Math.min(100, (value / max) * 100) : 0;
  return (
    <div className="h-1.5 rounded-full bg-slate-800 overflow-hidden">
      <div className={`h-1.5 rounded-full transition-all duration-700 ${color}`} style={{ width: `${pct}%` }} />
    </div>
  );
}

function Lbl({ children }: { children: React.ReactNode }) {
  return <p className="text-[9px] font-bold uppercase tracking-widest text-slate-500 dark:text-slate-600 mb-1.5">{children}</p>;
}

function SourceProof({ sourceLabel, state }: { sourceLabel: string; state: RS }) {
  const fp = getCheckpointFingerprint(state);
  return (
    <div className="rounded-lg border border-border-default/40 bg-chip px-3 py-2">
      <p className="text-[10px] text-slate-600 dark:text-slate-400">Source: {sourceLabel} checkpoint</p>
      <p className="text-[9px] font-mono text-slate-600">
        idx={fp.idx ?? "-"} · sha={fp.sha ? fp.sha.slice(0, 8) : "-"}
      </p>
    </div>
  );
}

// ── Per-agent content components ──────────────────────────────────────────────

function BriefCard({ state }: { state: RS }) {
  const brief = go(state, "brief");
  const title = gs(brief, "title") || "Untitled Project";
  const scope = gs(brief, "scope");
  const constraints = ga<string>(brief, "constraints");
  const domain = gs(brief, "domain_hint");
  return (
    <div className="space-y-3">
      <div className="flex items-start gap-3">
        <div>
          <p className="text-sm font-bold text-slate-100">{title}</p>
          {domain && <span className="mt-1 inline-block"><Chip color="blue">{domain}</Chip></span>}
        </div>
      </div>
      {scope && (
        <div>
          <Lbl>Scope extracted</Lbl>
          <p className="text-xs text-slate-700 dark:text-slate-300 leading-relaxed line-clamp-3">{scope}</p>
        </div>
      )}
      {constraints.length > 0 && (
        <div>
          <Lbl>{constraints.length} constraints identified</Lbl>
          <div className="flex flex-wrap gap-1">
            {constraints.slice(0, 5).map((c, i) => (
              <Chip key={i}>{c.length > 40 ? c.slice(0, 40) + "…" : c}</Chip>
            ))}
            {constraints.length > 5 && <Chip>+{constraints.length - 5} more</Chip>}
          </div>
        </div>
      )}
    </div>
  );
}

function DomainCard({ state }: { state: RS }) {
  const dp = go(state, "domain_pack");
  const domain = gs(dp, "domain");
  const confidence = gn(dp, "confidence");
  const pct = Math.round(confidence * 100);
  if (!domain) return <p className="text-xs text-slate-500 italic">Domain data not available yet.</p>;
  return (
    <div className="space-y-3">
      <div className="flex items-center gap-3">
        <span className="text-2xl font-bold text-indigo-300 capitalize">{domain}</span>
        <span className="text-[10px] font-mono font-bold text-indigo-400 bg-indigo-100/50 dark:bg-indigo-900/30 border border-border-default/40 px-2 py-0.5 rounded-full">EXPLICITLY SET</span>
      </div>
      <p className="text-xs text-slate-500 italic">Domain context will strictly bind all downstream agents.</p>
    </div>
  );
}

function RagCard({ state }: { state: RS }) {
  const cp = go(state, "context_pack");
  const ragFromCp = go(cp, "rag_hits");
  const ragDirect = go(state, "rag_hits");
  const count = gn(ragFromCp, "count") || gn(ragDirect, "count") || 0;
  const hash = gs(ragFromCp, "manifest_hash") || gs(ragDirect, "manifest_hash");
  return (
    <div className="space-y-3">
      <div className="flex items-center gap-3">
        <span className="text-3xl font-bold text-violet-300 tabular-nums">{count}</span>
        <div>
          <p className="text-sm text-slate-200 font-medium">knowledge patterns loaded</p>
          <p className="text-xs text-slate-500">Domain-specific regulatory &amp; structural context</p>
        </div>
      </div>
      {hash && (
        <p className="text-[10px] font-mono text-slate-600">
          Manifest: <span className="text-slate-500">{hash.slice(0, 24)}…</span>
        </p>
      )}
    </div>
  );
}

function ContextCard({ state }: { state: RS }) {
  const cp = go(state, "context_pack");
  const personas = ga<string>(cp, "key_personas");
  const journeys = ga<string>(cp, "core_journeys");
  const goals = ga<string>(cp, "main_goals");
  const constraints = ga<string>(cp, "constraints");
  return (
    <div className="space-y-3">
      {personas.length > 0 && (
        <div>
          <Lbl>Personas ({personas.length})</Lbl>
          <div className="flex flex-wrap gap-1">{personas.map((p, i) => <Chip key={i} color="purple">{p}</Chip>)}</div>
        </div>
      )}
      {journeys.length > 0 && (
        <div>
          <Lbl>User Journeys ({journeys.length})</Lbl>
          <div className="flex flex-wrap gap-1">
            {journeys.map((j, i) => <Chip key={i} color="blue">{j.replace(/_/g, " ")}</Chip>)}
          </div>
        </div>
      )}
      {goals.length > 0 && (
        <div>
          <Lbl>Main Goals</Lbl>
          <ul className="space-y-1">
            {goals.slice(0, 3).map((g, i) => (
              <li key={i} className="flex items-start gap-1.5 text-xs text-slate-700 dark:text-slate-300">
                <span className="text-slate-600 mt-0.5 shrink-0">›</span>
                <span className="line-clamp-1">{g}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
      {constraints.length > 0 && (
        <div>
          <Lbl>System Constraints ({constraints.length})</Lbl>
          <div className="flex flex-wrap gap-1">
            {constraints.slice(0, 4).map((c, i) => (
              <Chip key={i} color="amber">{c.length > 32 ? c.slice(0, 32) + "…" : c}</Chip>
            ))}
            {constraints.length > 4 && <Chip>+{constraints.length - 4}</Chip>}
          </div>
        </div>
      )}
    </div>
  );
}

function StoriesCard({ state }: { state: RS }) {
  type Story = { id: string; journey: string; persona: string; title?: string; story: string };
  const stories = ga<Story>(state, "stories");
  if (stories.length === 0) {
    return (
      <div className="space-y-2">
        <SourceProof sourceLabel="Business_Analyze" state={state} />
        <p className="text-xs text-amber-400 italic">No checkpoint content yet: missing Business_Analyze.stories</p>
      </div>
    );
  }

  const byJourney = stories.reduce<Record<string, Story[]>>((acc, s) => {
    const j = s.journey || "General";
    (acc[j] ??= []).push(s);
    return acc;
  }, {});

  const shownJourneys = Object.keys(byJourney).slice(0, 3);
  const shownCount = shownJourneys.reduce((sum, j) => sum + Math.min(byJourney[j].length, 2), 0);
  const moreCount = stories.length - shownCount;

  return (
    <div className="space-y-3">
      <SourceProof sourceLabel="Business_Analyze" state={state} />
      <div className="flex items-center gap-2">
        <span className="text-2xl font-bold text-fuchsia-300 tabular-nums">{stories.length}</span>
        <span className="text-sm text-slate-300 font-medium">user stories generated</span>
      </div>
      {shownJourneys.map(journey => (
        <div key={journey}>
          <Lbl>Journey: {journey.replace(/_/g, " ")}</Lbl>
          <div className="space-y-1.5">
            {byJourney[journey].slice(0, 2).map((s, i) => (
              <div key={i} className="flex items-start gap-2.5 rounded-lg bg-chip border border-border-default/40 px-3 py-2">
                <span className="text-[10px] font-mono font-bold text-fuchsia-400 shrink-0 mt-0.5">{s.id}</span>
                <div className="min-w-0">
                  <p className="text-[10px] text-slate-500">{s.persona}</p>
                  <p className="text-xs text-slate-100 line-clamp-1 font-medium">
                    {s.title || s.story.slice(0, 65) + "…"}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>
      ))}
      {moreCount > 0 && (
        <p className="text-[10px] text-slate-500 italic">+{moreCount} more stories across all journeys</p>
      )}
    </div>
  );
}

function UIUXCard({ state }: { state: RS }) {
  const uiux = go(state, "uiux_pack");
  const ia = go(uiux, "information_architecture");
  const nav = ga<string>(ia, "navigation");
  const screens = ga<{ name: string; purpose: string; journey?: string; components: string[] }>(uiux, "screens");
  const dt = go(uiux, "design_tokens");
  const colors = ga<string>(dt, "colors");
  const risks = ga<string>(uiux, "risks");

  if (screens.length === 0) {
    return (
      <div className="space-y-2">
        <SourceProof sourceLabel="UIUX_Design" state={state} />
        <p className="text-xs text-amber-400 italic">No checkpoint content yet: missing UIUX_Design.uiux_pack.screens</p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <SourceProof sourceLabel="UIUX_Design" state={state} />
      {screens.length > 0 && (
        <div className="flex items-center gap-2">
          <span className="text-2xl font-bold text-pink-300 tabular-nums">{screens.length}</span>
          <span className="text-sm text-slate-300 font-medium">screens designed</span>
        </div>
      )}
      {nav.length > 0 && (
        <div>
          <Lbl>Navigation Architecture</Lbl>
          <div className="flex items-center gap-1 flex-wrap">
            {nav.map((n, i) => (
              <span key={i} className="flex items-center gap-1">
                {i > 0 && <span className="text-slate-600 text-[10px] font-mono">→</span>}
                <Chip color="pink">{n}</Chip>
              </span>
            ))}
          </div>
        </div>
      )}
      {screens.length > 0 && (
        <div>
          <Lbl>Screen Inventory</Lbl>
          <div className="grid grid-cols-2 gap-1.5">
            {screens.slice(0, 4).map((sc, i) => (
              <div key={i} className="rounded-lg bg-chip border border-border-default/40 p-2.5">
                <p className="text-[10px] font-bold text-pink-300 truncate">{sc.name.replace(/_/g, " ")}</p>
                <p className="text-[10px] text-slate-500 truncate mt-0.5">{sc.journey || sc.purpose.slice(0, 30)}</p>
                {sc.components.length > 0 && (
                  <p className="text-[9px] text-slate-600 truncate mt-1">
                    {sc.components.slice(0, 3).join(" · ")}
                    {sc.components.length > 3 ? ` +${sc.components.length - 3}` : ""}
                  </p>
                )}
              </div>
            ))}
          </div>
          {screens.length > 4 && <p className="text-[10px] text-slate-500 mt-1">+{screens.length - 4} more screens</p>}
        </div>
      )}
      {colors.length > 0 && (
        <div>
          <Lbl>Design Tokens</Lbl>
          <div className="flex items-center gap-2 flex-wrap">
            {colors.slice(0, 6).map((c, i) => (
              <div key={i} className="flex items-center gap-1.5">
                {c.startsWith("#") && (
                  <div className="h-3.5 w-3.5 rounded border border-slate-700/60" style={{ backgroundColor: c }} />
                )}
                <span className="text-[10px] font-mono text-slate-400">{c}</span>
              </div>
            ))}
          </div>
        </div>
      )}
      {risks.length > 0 && (
        <div className="flex items-start gap-2 rounded-lg bg-chip border border-border-default/40 px-3 py-2">
          <span className="text-amber-400 shrink-0 text-sm">⚠</span>
          <p className="text-[11px] text-amber-700 dark:text-amber-300/80 italic leading-snug">{risks[0]}</p>
        </div>
      )}
    </div>
  );
}

function DevPlanCard({ state }: { state: RS }) {
  const dp = go(state, "dev_plan");
  const apis = ga<{ method: string; path: string; purpose: string; resource: string }>(dp, "api_endpoints");
  const models = ga<{ name: string; fields: unknown[] }>(dp, "data_models");
  const nfrs = ga<{ category: string; requirement: string }>(dp, "nfr_controls");
  const notes = ga<string>(dp, "architecture_notes");
  const nfrByCategory = nfrs.reduce<Record<string, number>>((acc, n) => {
    acc[n.category] = (acc[n.category] ?? 0) + 1;
    return acc;
  }, {});

  if (apis.length === 0 && models.length === 0 && nfrs.length === 0) {
    return (
      <div className="space-y-2">
        <SourceProof sourceLabel="LeadDev_Plan" state={state} />
        <p className="text-xs text-amber-400 italic">No checkpoint content yet: missing LeadDev_Plan.dev_plan</p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <SourceProof sourceLabel="LeadDev_Plan" state={state} />
      {/* Summary row */}
      <div className="grid grid-cols-3 gap-2">
        {apis.length > 0 && (
          <div className="rounded-lg bg-chip border border-border-default/40 p-2.5 text-center">
            <p className="text-xl font-bold text-rose-300">{apis.length}</p>
            <p className="text-[9px] text-slate-500 uppercase tracking-wide">API Endpoints</p>
          </div>
        )}
        {models.length > 0 && (
          <div className="rounded-lg bg-chip border border-border-default/40 p-2.5 text-center">
            <p className="text-xl font-bold text-purple-300">{models.length}</p>
            <p className="text-[9px] text-slate-500 uppercase tracking-wide">Data Models</p>
          </div>
        )}
        {nfrs.length > 0 && (
          <div className="rounded-lg bg-chip border border-border-default/40 p-2.5 text-center">
            <p className="text-xl font-bold text-amber-300">{nfrs.length}</p>
            <p className="text-[9px] text-slate-500 uppercase tracking-wide">NFR Controls</p>
          </div>
        )}
      </div>

      {apis.length > 0 && (
        <div>
          <Lbl>API Endpoints</Lbl>
          <div className="space-y-1">
            {apis.slice(0, 5).map((api, i) => (
              <div key={i} className="flex items-center gap-2 text-xs">
                <span className={[
                  "shrink-0 rounded px-1.5 py-0.5 text-[9px] font-bold font-mono border",
                  api.method === "GET" ? "text-emerald-300 border-emerald-700/50 bg-emerald-900/30" :
                    api.method === "POST" ? "text-blue-300 border-blue-700/50 bg-blue-900/30" :
                      api.method === "PUT" || api.method === "PATCH"
                        ? "text-amber-300 border-amber-700/50 bg-amber-900/30" :
                        api.method === "DELETE" ? "text-red-300 border-red-700/50 bg-red-900/30" :
                          "text-slate-300 border-slate-700/50 bg-slate-800/30",
                ].join(" ")}>{api.method}</span>
                <span className="font-mono text-slate-300 truncate">{api.path}</span>
                <span className="text-slate-600 truncate hidden 2xl:block text-[10px]">{api.purpose}</span>
              </div>
            ))}
            {apis.length > 5 && <p className="text-[10px] text-slate-500">+{apis.length - 5} more endpoints</p>}
          </div>
        </div>
      )}

      {models.length > 0 && (
        <div>
          <Lbl>Data Models</Lbl>
          <div className="flex flex-wrap gap-1">
            {models.map((m, i) => (
              <Chip key={i} color="purple">
                {m.name}{m.fields?.length ? ` (${m.fields.length})` : ""}
              </Chip>
            ))}
          </div>
        </div>
      )}

      {Object.keys(nfrByCategory).length > 0 && (
        <div>
          <Lbl>NFR Control Categories</Lbl>
          <div className="flex flex-wrap gap-1">
            {Object.entries(nfrByCategory).map(([cat, count]) => (
              <Chip key={cat} color="amber">{cat} ({count})</Chip>
            ))}
          </div>
        </div>
      )}

      {notes.length > 0 && (
        <div className="rounded-lg bg-chip border border-border-default/40 px-3 py-2">
          <Lbl>Architecture Note</Lbl>
          <p className="text-[11px] text-slate-400 leading-relaxed line-clamp-2">{notes[0]}</p>
        </div>
      )}
    </div>
  );
}

function ValidateCard({ state }: { state: RS }) {
  const qr = go(state, "quality_report");
  const globalSummary = go(qr, "global_summary");
  const metrics = extractGovernanceMetrics(state);
  const rawQs = metrics.coverageAdjustedScore ?? gn(state, "quality_score");
  const invest = gn(globalSummary, "avg_invest");
  const iso = gn(globalSummary, "avg_iso");
  const status = gs(globalSummary, "status") as "pass" | "warn" | "fail" | "";
  const qs = rawQs > 0 ? rawQs : invest + iso > 0 ? (invest + iso) / 11 : 0;
  const pct = Math.round(qs * 100);

  const gapReport = go(state, "gap_report");
  const gaps = ga<{ gap_type: string; severity: string; message: string }>(gapReport, "gaps");
  const coverage = go(gapReport, "coverage");
  const covJourneys = go(coverage, "journeys");
  const covPersonas = go(coverage, "personas");
  const journeysCovered = ga<string>(covJourneys, "covered");
  const journeysMissing = ga<string>(covJourneys, "missing");
  const personasCovered = ga<string>(covPersonas, "covered");
  const storyScores = ga<unknown>(qr, "story_scores");
  const ambiguities = ga<unknown>(qr, "ambiguity_findings");

  const statusCls =
    status === "pass" ? "text-emerald-400 border-emerald-700/40 bg-emerald-100 dark:bg-emerald-900/20"
      : status === "warn" ? "text-yellow-400 border-yellow-700/40 bg-yellow-100 dark:bg-yellow-900/20"
        : status === "fail" ? "text-red-400 border-red-700/40 bg-red-100 dark:bg-red-900/20"
          : "text-slate-400 border-slate-700/40 bg-slate-100 dark:bg-slate-800/20";

  return (
    <div className="space-y-3">
      <div className="rounded-lg border border-border-default/40 bg-chip px-3 py-2">
        <div className="flex items-center justify-between">
          <span className="text-[10px] text-slate-600 dark:text-slate-400">Official Quality Score</span>
          <span className="text-[11px] font-mono text-emerald-300">
            {metrics.officialQualityScore != null ? `${Math.round(metrics.officialQualityScore * 100)}%` : "-"}
          </span>
        </div>
        <div className="flex items-center justify-between mt-1">
          <span className="text-[10px] text-slate-500">Repair Advice Count</span>
          <span className="text-[11px] font-mono text-slate-300">{metrics.repairAdviceCount}</span>
        </div>
      </div>

      <div className="flex items-center gap-4">
        <div>
          <p className="text-4xl font-bold text-slate-100 tabular-nums leading-none">{pct}%</p>
          <p className="text-[10px] text-slate-500 mt-1">Coverage-Adjusted Score</p>
        </div>
        <div className="space-y-1">
          {status && (
            <span className={`text-xs px-2.5 py-0.5 rounded-full border font-bold ${statusCls}`}>
              {status.toUpperCase()}
            </span>
          )}
          {storyScores.length > 0 && (
            <p className="text-[10px] text-slate-500">{storyScores.length} stories evaluated</p>
          )}
        </div>
      </div>

      {invest > 0 && (
        <div className="space-y-2.5">
          <div>
            <div className="flex justify-between text-xs text-slate-500 mb-1.5">
              <span>INVEST Criteria</span>
              <span className="font-mono font-semibold text-slate-300">{invest.toFixed(2)} / 6.0</span>
            </div>
            <MiniBar value={invest} max={6} color="bg-blue-500" />
          </div>
          <div>
            <div className="flex justify-between text-xs text-slate-500 mb-1.5">
              <span>ISO 25010 Quality</span>
              <span className="font-mono font-semibold text-slate-300">{iso.toFixed(2)} / 5.0</span>
            </div>
            <MiniBar value={iso} max={5} color="bg-purple-500" />
          </div>
        </div>
      )}

      {(journeysCovered.length > 0 || journeysMissing.length > 0 || personasCovered.length > 0) && (
        <div>
          <Lbl>Coverage Analysis</Lbl>
          <div className="flex flex-wrap gap-1">
            {journeysCovered.map((j, i) => <Chip key={`jc-${i}`} color="green">✓ {j.replace(/_/g, " ")}</Chip>)}
            {journeysMissing.map((j, i) => <Chip key={`jm-${i}`} color="amber">✗ {j.replace(/_/g, " ")}</Chip>)}
          </div>
          {personasCovered.length > 0 && (
            <div className="mt-1.5 flex flex-wrap gap-1">
              {personasCovered.slice(0, 4).map((p, i) => <Chip key={i} color="purple">{p}</Chip>)}
            </div>
          )}
        </div>
      )}

      {gaps.length > 0 && (
        <div>
          <Lbl>{gaps.length} coverage gap{gaps.length !== 1 ? "s" : ""} identified</Lbl>
          <div className="space-y-1">
            {gaps.slice(0, 3).map((g, i) => (
              <div key={i} className="flex items-start gap-2 text-[11px]">
                <span className={g.severity === "high" ? "text-red-400 shrink-0" : g.severity === "med" ? "text-yellow-400 shrink-0" : "text-slate-500 shrink-0"}>
                  {g.severity === "high" ? "●" : "○"}
                </span>
                <p className="text-slate-400 line-clamp-1">{g.message}</p>
              </div>
            ))}
            {gaps.length > 3 && <p className="text-[10px] text-slate-600">+{gaps.length - 3} more gaps</p>}
          </div>
        </div>
      )}

      {ambiguities.length > 0 && (
        <p className="text-xs text-amber-400">
          ⚠️ {ambiguities.length} ambiguit{ambiguities.length !== 1 ? "ies" : "y"} flagged for review
        </p>
      )}

      <div className="rounded-lg border border-border-default/40 bg-chip px-3 py-2">
        <div className="flex items-center justify-between">
          <span className="text-[10px] text-slate-600 dark:text-slate-400">Final Decision</span>
          <span className={`text-[10px] font-semibold ${metrics.bestEffort ? "text-amber-300" : "text-emerald-300"}`}>
            {metrics.finalDecision ?? "-"}{metrics.bestEffort ? " (best-effort)" : ""}
          </span>
        </div>
        <div className="text-[9px] text-slate-500 mt-1">
          guard={metrics.finalGuard ?? "-"} · blockers: gaps={metrics.blockerGaps}, fail={metrics.blockerFails}, governance={metrics.blockerGovernance}
        </div>
      </div>
    </div>
  );
}

function GapApplyCard({ state }: { state: RS }) {
  const metrics = extractGovernanceMetrics(state);
  const loops = ga<{ iter_no: number; decision: string; reason?: string | null; quality_score?: number | null; coverage_adjusted_score?: number | null; quality_score_prev?: number | null }>(state, "loop_history");
  const gapReport = go(state, "gap_report");
  const gaps = ga<unknown>(gapReport, "gaps");
  const dups = ga<unknown>(gapReport, "duplicates");
  const lastLoop = loops.at(-1);
  const prevScore = loops.length > 1
    ? (loops[loops.length - 2].coverage_adjusted_score ?? loops[loops.length - 2].quality_score ?? null)
    : null;
  const prevPct = prevScore != null ? Math.round(prevScore * 100) : null;
  const currentScore = (lastLoop?.coverage_adjusted_score ?? lastLoop?.quality_score ?? null);
  const curPct = currentScore != null ? Math.round(currentScore * 100) : null;
  const delta = prevPct != null && curPct != null ? curPct - prevPct : null;

  return (
    <div className="space-y-3">
      <div className="rounded-lg border border-border-default/40 bg-chip px-3 py-2">
        <div className="flex items-center justify-between">
          <span className="text-[10px] text-slate-600 dark:text-slate-400">Patch Evaluation</span>
          <span className={`text-[10px] font-semibold ${metrics.patchAccepted ? "text-emerald-300" : "text-amber-300"}`}>
            {metrics.patchAccepted == null ? "-" : metrics.patchAccepted ? "accepted" : "rejected"}
          </span>
        </div>
        <div className="text-[9px] text-slate-500 mt-1">
          gaps {metrics.gapsBefore ?? "-"} → {metrics.gapsAfter ?? metrics.gapsCurrent}
          {" · "}
          actions applied={metrics.actionsApplied}, rejected={metrics.actionsRejected}
        </div>
        {metrics.qualityDipToleranceApplied && (
          <p className="text-[9px] text-emerald-300 mt-1">quality dip tolerance applied</p>
        )}
        {metrics.patchRejectedReasons.length > 0 && (
          <div className="mt-1 flex flex-wrap gap-1">
            {metrics.patchRejectedReasons.slice(0, 4).map((r, i) => (
              <Chip key={`${r}-${i}`} color="amber">{r}</Chip>
            ))}
          </div>
        )}
        {(metrics.actionsApplied === 0 && metrics.actionsRejected === 0) && (
          <p className="text-[9px] text-slate-500 mt-1">No-op: no blocking gaps or failed stories.</p>
        )}
      </div>
      {loops.length > 0 && (
        <div>
          <Lbl>Validation Loop History</Lbl>
          <div className="space-y-1.5">
            {loops.map((loop, i) => (
              <div key={i} className="flex items-center gap-3 text-xs rounded-lg bg-chip border border-border-default/40 px-3 py-2">
                <span className="text-slate-500 font-mono text-[10px] shrink-0">Iter #{loop.iter_no}</span>
                <span className={`font-semibold shrink-0 ${loop.decision === "pass" ? "text-emerald-400" : "text-amber-400"}`}>
                  {loop.decision.toUpperCase()}
                </span>
                {(loop.coverage_adjusted_score != null || loop.quality_score != null) && (
                  <span className="ml-auto font-mono text-slate-400">
                    {Math.round(((loop.coverage_adjusted_score ?? loop.quality_score) as number) * 100)}%
                  </span>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {prevPct != null && curPct != null && (
        <div className="flex items-center gap-2 rounded-lg bg-chip border border-border-default/40 px-3 py-2">
          <span className="text-xs text-slate-500">Quality improvement:</span>
          <span className="text-sm font-mono text-slate-400">{prevPct}%</span>
          <span className="text-slate-600">→</span>
          <span className="text-sm font-mono font-bold text-emerald-400">{curPct}%</span>
          {delta !== null && delta > 0 && (
            <span className="text-xs text-emerald-400 font-semibold ml-1">↑ +{delta}%</span>
          )}
        </div>
      )}

      {lastLoop?.reason && (
        <div className="rounded-lg bg-chip border border-border-default/40 px-3 py-2">
          <p className="text-[10px] text-slate-500 mb-0.5">Loop rationale</p>
          <p className="text-xs text-orange-300 italic leading-snug">"{lastLoop.reason}"</p>
        </div>
      )}

      <div className="flex gap-4 text-xs text-slate-500">
        {gaps.length > 0 && <span className="text-slate-400">{gaps.length} gaps reviewed</span>}
        {dups.length > 0 && <span className="text-slate-400">{dups.length} duplicates resolved</span>}
      </div>
    </div>
  );
}

function ComposeCard({ state }: { state: RS }) {
  const artifacts = ga<{ kind: string; filename: string; sha256?: string; size_bytes?: number }>(state, "artifacts");
  const KIND_ICONS: Record<string, string> = {
    stories_md: "📝", stories_json: "📄", srs_md: "📋", api_spec_md: "🔌",
    uiux_spec_md: "🎨", uiux_pack_json: "🎨", devplan_spec_md: "💻", dev_plan_json: "💻",
    gap_report_md: "🔍", gap_report_json: "🔍", quality_report_json: "✅",
    traceability_csv: "🌐", bundle_zip: "📦", manifest_json: "📑", checksums_txt: "🔐",
    context_pack_json: "🧠", domain_pack_json: "🧠", brief_json: "📋",
    agent_kit_json: "🤖", rag_hits_json: "📚", trace_jsonl: "🔍",
  };
  const KIND_LABELS: Record<string, string> = {
    stories_md: "User Stories", stories_json: "Stories JSON", srs_md: "SRS Document",
    api_spec_md: "API Specification", uiux_spec_md: "UI/UX Spec", devplan_spec_md: "Dev Plan",
    gap_report_md: "Gap Report", quality_report_json: "Quality Report",
    traceability_csv: "Traceability Matrix", bundle_zip: "Bundle ZIP", manifest_json: "Manifest",
  };

  if (artifacts.length === 0) return <p className="text-xs text-slate-500 italic">Generating artefacts…</p>;

  const highlighted = ["stories_md", "srs_md", "api_spec_md", "uiux_spec_md", "bundle_zip", "traceability_csv"];
  const primary = artifacts.filter(a => highlighted.includes(a.kind));
  const rest = artifacts.filter(a => !highlighted.includes(a.kind));

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2">
        <span className="text-2xl font-bold text-emerald-300 tabular-nums">{artifacts.length}</span>
        <span className="text-sm text-slate-200 font-medium">artefacts generated</span>
      </div>
      {primary.length > 0 && (
        <div className="grid grid-cols-2 gap-1.5">
          {primary.map((a, i) => {
            const kb = a.size_bytes ? `${(a.size_bytes / 1024).toFixed(0)} KB` : null;
            return (
              <div key={i} className="flex items-center gap-2 rounded-lg bg-chip border border-border-default/40 px-2.5 py-2">
                <span className="text-base shrink-0">{KIND_ICONS[a.kind] ?? "📄"}</span>
                <div className="min-w-0">
                  <p className="text-[10px] font-semibold text-emerald-300 truncate">
                    {KIND_LABELS[a.kind] ?? a.filename}
                  </p>
                  {kb && <p className="text-[9px] text-slate-600 font-mono">{kb}</p>}
                </div>
                <span className="ml-auto text-emerald-400 text-sm shrink-0">✓</span>
              </div>
            );
          })}
        </div>
      )}
      {rest.length > 0 && (
        <div>
          <Lbl>Additional files ({rest.length})</Lbl>
          <div className="flex flex-wrap gap-1">
            {rest.map((a, i) => (
              <Chip key={i} color="green">{KIND_ICONS[a.kind] ?? "📄"} {a.filename}</Chip>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

// ── Live "working" card shown while a node is running ─────────────────────────
function RunningContent({
  nodeId,
  taskHint,
  uiProgress,
  liveStats,
  elapsed,
}: {
  nodeId: string;
  taskHint: string;
  uiProgress: UiProgressEvent | null;
  liveStats: DebugStateEvent | null;
  elapsed: number;
}) {
  const message = uiProgress?.node_id === nodeId
    ? (uiProgress.message || taskHint)
    : taskHint;
  const live = liveStats?.inputs_summary ?? null;
  const mm = String(Math.floor(elapsed / 60)).padStart(2, "0");
  const ss = String(elapsed % 60).padStart(2, "0");

  const counters = live ? [
    live.stories != null && { label: "Stories", value: live.stories, color: "text-fuchsia-300" },
    live.screens != null && { label: "Screens", value: live.screens, color: "text-pink-300" },
    live.endpoints != null && { label: "Endpoints", value: live.endpoints, color: "text-rose-300" },
    live.rag_hits != null && { label: "RAG Hits", value: live.rag_hits, color: "text-violet-300" },
    live.nfrs != null && { label: "NFRs", value: live.nfrs, color: "text-amber-300" },
    live.iter_no != null && live.iter_no > 0 && { label: "Iteration", value: `#${live.iter_no}`, color: "text-orange-300" },
  ].filter(Boolean) as { label: string; value: number | string; color: string }[] : [];

  return (
    <div className="space-y-3">
      {/* Pulsing task line */}
      <div className="flex items-start gap-3">
        <div className="relative flex h-3 w-3 items-center justify-center mt-1 shrink-0">
          <span className="absolute inline-flex h-3 w-3 animate-ping rounded-full bg-blue-400 opacity-50" />
          <span className="relative inline-flex h-2 w-2 rounded-full bg-blue-400" />
        </div>
        <div className="flex-1 min-w-0">
          <p className="text-sm text-slate-200 font-medium leading-snug">{message}</p>
          <p className="text-[11px] text-slate-500 font-mono mt-0.5">Elapsed: {mm}:{ss}</p>
        </div>
      </div>

      {/* Live output counters */}
      {counters.length > 0 && (
        <div className="grid grid-cols-3 gap-1.5">
          {counters.map(({ label, value, color }) => (
            <div key={label} className="rounded-lg bg-slate-900/70 border border-slate-700/40 px-2 py-2 text-center">
              <p className={`text-lg font-bold tabular-nums ${color}`}>{value}</p>
              <p className="text-[9px] text-slate-600 uppercase tracking-wide mt-0.5">{label}</p>
            </div>
          ))}
        </div>
      )}

      {/* Live Terminal Telemetry Skeleton */}
      <div className="relative overflow-hidden rounded-lg bg-card border border-border-default/40 p-4 mt-2">
        {/* Fake window controls */}
        <div className="flex items-center gap-2 mb-3 border-b border-border-default/40 pb-2">
          <div className="flex gap-1.5">
            <div className="w-2 h-2 rounded-full bg-red-500/50" />
            <div className="w-2 h-2 rounded-full bg-yellow-500/50" />
            <div className="w-2 h-2 rounded-full bg-green-500/50" />
          </div>
          <span className="text-[9px] font-mono text-slate-500 uppercase tracking-widest">agent_tty</span>
        </div>
        
        {/* Terminal Logs */}
        <div className="space-y-2 font-mono text-xs">
          <div className="flex items-center gap-2 text-slate-500">
            <span className="text-blue-500/50">❯</span>
            <span>Allocating secure compute layer...</span>
            <span className="text-emerald-500/50">OK</span>
          </div>
          <div className="flex items-center gap-2 text-slate-300">
            <span className="text-accent/80">❯</span>
            <span className="font-semibold">{message}</span>
            <span className="inline-block w-1.5 h-3.5 bg-accent/80 animate-pulse ml-0.5" />
          </div>
        </div>

        {/* Shimmer Data Wireframe */}
        <div className="mt-5 space-y-2.5 opacity-30 select-none pointer-events-none">
          <div className="h-1.5 w-1/4 rounded bg-gradient-to-r from-transparent via-white/30 to-transparent animate-[shimmer_2s_infinite]" />
          <div className="flex gap-2">
             <div className="h-5 w-16 rounded-full bg-gradient-to-r from-transparent via-white/20 to-transparent animate-[shimmer_2s_infinite_100ms]" />
             <div className="h-5 w-24 rounded-full bg-gradient-to-r from-transparent via-white/20 to-transparent animate-[shimmer_2s_infinite_200ms]" />
             <div className="h-5 w-12 rounded-full bg-gradient-to-r from-transparent via-white/20 to-transparent animate-[shimmer_2s_infinite_300ms]" />
          </div>
        </div>
      </div>
    </div>
  );
}

// ── Content router ────────────────────────────────────────────────────────────
function renderCheckpointContent(nodeId: string, state: RS): React.ReactNode {
  switch (nodeId) {
    case "NodeA":
    case "NodeB":
      return <BriefCard state={state} />;
    case "DDA_Prepare":
      return <DomainCard state={state} />;
    case "RAG_Search":
      return <RagCard state={state} />;
    case "System_Analyze":
      return <ContextCard state={state} />;
    case "Business_Analyze":
      return <StoriesCard state={state} />;
    case "UIUX_Design":
      return <UIUXCard state={state} />;
    case "LeadDev_Plan":
      return <DevPlanCard state={state} />;
    case "Validate":
      return <ValidateCard state={state} />;
    case "Gap_Apply":
      return <GapApplyCard state={state} />;
    case "Compose":
      return <ComposeCard state={state} />;
    default:
      return null;
  }
}

// ── Data Matrix JSON Renderer ───────────────────────────────────────────────────
function JsonDataMatrix({ data }: { data: unknown }) {
  if (data == null) return <span className="text-slate-500">null</span>;
  if (typeof data !== "object") {
    return <span className="text-slate-300">{String(data)}</span>;
  }
  if (Array.isArray(data)) {
    if (data.length === 0) return <span className="text-slate-500">[]</span>;
    // Auto-parse flat lists into tight matrices
    const isFlat = data.every(x => typeof x === "string" || typeof x === "number" || typeof x === "boolean");
    if (isFlat) {
      return (
        <div className="flex flex-wrap gap-1.5 py-1">
          {data.map((x, i) => (
            <span key={i} className="px-2 py-0.5 rounded border border-white/10 bg-white/5 text-[10px] font-mono text-slate-300">
              {String(x)}
            </span>
          ))}
        </div>
      );
    }
    // Complex array
    return (
      <div className="pl-3 border-l border-slate-700/50 space-y-3 mt-1">
        {data.map((x, i) => (
          <div key={i}>
            <span className="text-slate-600 text-[9px] mb-0.5 block">[{i}]</span>
            <JsonDataMatrix data={x} />
          </div>
        ))}
      </div>
    );
  }

  // Object
  const keys = Object.keys(data);
  if (keys.length === 0) return <span className="text-slate-500">{`{}`}</span>;
  return (
    <div className="space-y-2 mt-1">
      {keys.map(k => (
        <div key={k} className="flex flex-col items-start">
          <span className="text-accent/80 font-semibold text-[10px]">{k}:</span>
          <div className="pl-3 w-full">
            <JsonDataMatrix data={(data as Record<string, unknown>)[k]} />
          </div>
        </div>
      ))}
    </div>
  );
}

// ── Main component ────────────────────────────────────────────────────────────
export interface AgentOutputFeedProps {
  nodes: NodeState[];
  checkpointStates: Record<string, RS>;
  uiProgress: UiProgressEvent | null;
  liveStats: DebugStateEvent | null;
  hoveredNodeId: string | null;
}

export function AgentOutputFeed({
  nodes,
  checkpointStates,
  uiProgress,
  liveStats,
  hoveredNodeId,
}: AgentOutputFeedProps) {
  const bottomRef = useRef<HTMLDivElement>(null);
  const [elapsedMap, setElapsedMap] = useState<Record<string, number>>({});
  // Track which node cards are showing raw JSON
  const [jsonViewSet, setJsonViewSet] = useState<Set<string>>(new Set());
  const [copiedId, setCopiedId] = useState<string | null>(null);

  function toggleJson(nodeId: string) {
    setJsonViewSet(prev => {
      const next = new Set(prev);
      if (next.has(nodeId)) next.delete(nodeId); else next.add(nodeId);
      return next;
    });
  }

  function copyJson(nodeId: string, state: RS) {
    navigator.clipboard.writeText(JSON.stringify(state, null, 2)).then(() => {
      setCopiedId(nodeId);
      setTimeout(() => setCopiedId(id => id === nodeId ? null : id), 2000);
    });
  }

  // Only auto-scroll when a new agent starts running — not when checkpoint data fills in
  const activeNodeId = nodes.find(n => n.status === "running")?.id ?? null;
  useEffect(() => {
    if (activeNodeId) {
      const el = document.getElementById(`agent-card-${activeNodeId}`);
      if (el) {
        // Use a small timeout to let Framer Motion render the card
        setTimeout(() => el.scrollIntoView({ behavior: "smooth", block: "center" }), 50);
      }
    }
  }, [activeNodeId]);

  // Elapsed timer for the currently running node
  useEffect(() => {
    const running = nodes.find(n => n.status === "running");
    if (!running) return;
    const origin = running.startedAt ? new Date(running.startedAt).getTime() : Date.now();
    const tick = () =>
      setElapsedMap(prev => ({ ...prev, [running.id]: Math.floor((Date.now() - origin) / 1000) }));
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, [nodes]);

  const visibleNodes = nodes.filter(n => n.status !== "pending");

  if (visibleNodes.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center h-full gap-4 text-slate-600">
        <div className="flex gap-1.5">
          {[0, 1, 2].map(i => (
            <div key={i} className="h-1.5 w-10 rounded-full bg-slate-800 animate-pulse"
              style={{ animationDelay: `${i * 200}ms` }} />
          ))}
        </div>
        <p className="text-xs font-mono">Waiting for pipeline to start…</p>
      </div>
    );
  }

  return (
    <div className="flex-1 overflow-y-auto px-4 py-4 space-y-2.5">
      <AnimatePresence initial={false}>
        {visibleNodes.map((node, idx) => {
          const meta = NODE_META.find(m => m.id === node.id)!;
          const theme = NODE_THEME[node.id] ?? DEFAULT_THEME;
          const cpState = checkpointStates[node.id];
          const isRunning = node.status === "running";
          const isCompleted = node.status === "completed";
          const isFailed = node.status === "failed";
          const elapsed = elapsedMap[node.id] ?? 0;
          const latencyStr = node.latencyMs != null
            ? node.latencyMs < 1000 ? `${node.latencyMs}ms` : `${(node.latencyMs / 1000).toFixed(1)}s`
            : null;

          return (
            <motion.div
              id={`agent-card-${node.id}`}
              key={node.id}
              layout
              initial={{ opacity: 0, y: 30, scale: 0.95 }}
              animate={isCompleted ? { opacity: 1, y: 0, scale: [1, 1.01, 1] } : { opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: -15, scale: 0.95 }}
              transition={isCompleted ? { duration: 0.4, ease: "easeOut" } : { duration: 0.5, delay: Math.min(idx * 0.1, 1), ease: [0.16, 1, 0.3, 1] }}
              className={[
                "relative rounded-xl border overflow-clip transition-all duration-500",
                theme.card,
                isRunning ? "shadow-[0_0_30px_rgba(59,130,246,0.15)] ring-1 ring-blue-500/30 border-blue-500/30" : "",
                isCompleted ? "border-emerald-500/40" : "border-border-default/40",
                hoveredNodeId && hoveredNodeId !== node.id ? "opacity-40 grayscale-[30%] scale-[0.98]" : "opacity-100 scale-100",
              ].join(" ")}
            >
              {/* Completion reveal highlight */}
              {isCompleted && cpState && (
                <motion.div
                  className="absolute inset-0 pointer-events-none rounded-xl"
                  initial={{ opacity: 0.35 }}
                  animate={{ opacity: 0 }}
                  transition={{ duration: 1.2, ease: "easeOut" }}
                  style={{ background: "linear-gradient(135deg, rgba(16,185,129,0.15), transparent)" }}
                />
              )}

              {/* ── Card header ── */}
              <div 
                className="sticky top-0 z-10 flex items-center gap-4 px-5 py-4 border-b border-border-default/40 rounded-t-xl bg-card backdrop-blur-md"
              >
                <div className={`w-8 h-8 flex items-center justify-center shrink-0 ${theme.iconColor}`}>
                  <theme.Icon className="w-4 h-4" strokeWidth={1.75} />
                </div>
                <div className="flex-[2] min-w-0">
                  <div className="flex items-center gap-3">
                    <span className="text-base font-bold text-text-1 tracking-tight">{meta.label}</span>
                    <span className="text-[10px] font-mono text-text-3 uppercase tracking-widest border border-border-default/40 px-1.5 py-0.5 rounded bg-chip">{meta.layer}</span>
                  </div>
                </div>

                {/* Status + toggle */}
                <div className="flex items-center justify-end gap-2 flex-1 shrink-0">
                  {isRunning && (
                    <>
                      <span className="text-[10px] font-mono text-slate-500">
                        {String(Math.floor(elapsed / 60)).padStart(2, "0")}:{String(elapsed % 60).padStart(2, "0")}
                      </span>
                      <span className={`text-[10px] px-2 py-0.5 rounded-full border font-bold ${theme.badge}`}>
                        ● LIVE
                      </span>
                    </>
                  )}
                  {isCompleted && (
                    <>
                      {latencyStr && <span className="text-[10px] font-mono text-slate-600">{latencyStr}</span>}
                      <span className="text-[10px] px-2 py-0.5 rounded-full border font-bold text-emerald-300 border-emerald-700/40 bg-emerald-100 dark:bg-emerald-900/20">
                        ✓ DONE
                      </span>
                    </>
                  )}
                  {isFailed && (
                    <span className="text-[10px] px-2 py-0.5 rounded-full border font-bold text-red-300 border-red-700/40 bg-red-100 dark:bg-red-900/20">
                      ✗ FAILED
                    </span>
                  )}
                  {/* JSON / Formatted toggle — shown when any data is available */}
                  {(cpState || (isRunning && liveStats)) && (
                    <button
                      onClick={() => toggleJson(node.id)}
                      title={jsonViewSet.has(node.id) ? "Show formatted view" : "Show raw JSON"}
                      className={[
                        "flex items-center gap-1 px-2 py-1 rounded text-[10px] font-mono font-semibold border transition-all outline-none",
                        jsonViewSet.has(node.id)
                          ? "bg-slate-700/60 border-slate-600/50 text-slate-200"
                          : "bg-transparent border-border-default/40 text-slate-500 hover:border-border-default hover:text-slate-300",
                      ].join(" ")}
                    >
                      {jsonViewSet.has(node.id)
                        ? <><AlignLeft className="w-3 h-3" /> View</>
                        : <><Braces    className="w-3 h-3" /> JSON</>
                      }
                    </button>
                  )}
                </div>
              </div>

              {/* ── Card body ── */}
              <div className="px-4 py-3.5">
                {/* Decide JSON data source: running node uses liveStats, completed uses cpState */}
                {(() => {
                  const jsonData = isRunning ? (liveStats?.latest_partial as RS | null) : cpState ?? null;
                  const showJson = jsonViewSet.has(node.id) && jsonData;
                  if (showJson) {
                    return (
                      <div className="relative">
                        <button
                          onClick={() => copyJson(node.id, jsonData!)}
                          className="absolute top-2 right-2 z-10 flex items-center gap-1.5 px-2 py-1 rounded text-[10px] border border-border-default/40 bg-chip text-text-3 hover:text-text-1 hover:border-border-default transition-all outline-none"
                        >
                          {copiedId === node.id
                            ? <><Check className="w-3 h-3 text-emerald-400" /> Copied</>
                            : <><Copy  className="w-3 h-3" /> Copy</>
                          }
                        </button>
                        {isRunning && (
                          <div className="flex items-center gap-1.5 mb-3 text-[9px] font-mono text-accent">
                            <span className="inline-block w-1.5 h-1.5 rounded-full bg-accent animate-pulse" />
                            LIVE — updating as agent writes state
                          </div>
                        )}
                        <div className="overflow-auto max-h-[480px] rounded-lg bg-card border border-border-default/40 p-4">
                          <JsonDataMatrix data={jsonData} />
                        </div>
                      </div>
                    );
                  }
                  if (isRunning) {
                    return (
                      <RunningContent
                        nodeId={node.id}
                        taskHint={meta.taskHint ?? NODE_TASK_HINT[node.id] ?? "Processing…"}
                        uiProgress={uiProgress}
                        liveStats={liveStats}
                        elapsed={elapsed}
                      />
                    );
                  }
                  if (isFailed) {
                    return (
                      <div className="flex items-start gap-2">
                        <AlertCircle className="h-4 w-4 text-red-400 mt-0.5 shrink-0" />
                        <p className="text-sm text-red-300">{node.errorMessage ?? "This node encountered an error."}</p>
                      </div>
                    );
                  }
                  if (cpState) {
                    return renderCheckpointContent(node.id, cpState) ?? (
                      <p className="text-xs text-slate-500 italic">Output stored in checkpoint.</p>
                    );
                  }
                  return (
                    <div className="flex items-center gap-2 text-xs text-slate-600">
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      <span>Loading output data…</span>
                    </div>
                  );
                })()}
              </div>

              {/* ── Checkpoint hash footer ── */}
              {isCompleted && node.stateSha256 && (
                <div className="px-4 pb-2.5 border-t border-border-default/40 pt-2">
                  <p className="text-[9px] font-mono text-text-4 select-all">
                    checkpoint sha256: {node.stateSha256.slice(0, 20)}…
                  </p>
                </div>
              )}
            </motion.div>
          );
        })}
      </AnimatePresence>
      <div ref={bottomRef} />
    </div>
  );
}
