// apps/ui/src/components/blueprint/TraceabilityPanel.tsx
"use client";

import { useCallback, useMemo, useState, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  ReactFlow,
  Background,
  Controls,
  MiniMap,
  useNodesState,
  useEdgesState,
  BackgroundVariant,
  ReactFlowProvider,
} from "@xyflow/react";
import { Canvas } from "@react-three/fiber";
import { OrbitControls, Line, Stars } from "@react-three/drei";
import "@xyflow/react/dist/style.css";
import { useTheme } from "@/components/ThemeProvider";

import type { Node } from "@xyflow/react";
import type { BlueprintData, Story, ScreenSpec, ApiEndpoint, DataModelEntity, NfrControl } from "@/types/blueprint";
import type { TraceNodeData, TraceGraph, UniverseGraph, UniverseNode } from "@/types/traceability";
import { buildTraceGraph, getJourneys } from "@/lib/buildTraceGraph";
import { buildCoverageUniverse, type UniverseStoryInput } from "@/lib/buildCoverageUniverse";
import { TraceNodeComponent } from "./nodes/TraceNode";

// ── View modes ────────────────────────────────────────────────────────────────
type TraceView = "chain" | "graph";

// ── Story trace: all artifacts linked to a single story ───────────────────────
interface StoryTrace {
  story: Story;
  screens: ScreenSpec[];
  apis: ApiEndpoint[];
  models: DataModelEntity[];
  nfrs: NfrControl[];
}

function norm(s: string) {
  return s.trim().toLowerCase().replace(/\/$/, "");
}

function buildStoryTraces(data: BlueprintData): StoryTrace[] {
  const uiContracts = [
    ...(data.devPlan?.ui_contracts ?? []),
    ...(data.uiuxPack?.ui_contracts ?? []),
  ];
  const screens    = data.uiuxPack?.screens ?? [];
  const endpoints  = data.devPlan?.api_endpoints ?? [];
  const dataModels = data.devPlan?.data_models ?? [];
  const nfrControls = data.devPlan?.nfr_controls ?? [];

  const screenByName   = new Map(screens.map(s => [norm(s.name), s]));
  const screenById     = new Map(screens.filter(s => s.screen_id).map(s => [s.screen_id!, s]));
  const nfrByCat       = new Map(nfrControls.map(n => [n.category.toLowerCase(), n]));

  // Pre-build: journey → screens for hint-based fallback
  const screenByJourney = new Map<string, ScreenSpec[]>();
  for (const scr of screens) {
    const j = norm(scr.journey ?? "");
    if (j) { screenByJourney.set(j, [...(screenByJourney.get(j) ?? []), scr]); }
  }

  return data.stories.map(story => {
    // ── Screens ─────────────────────────────────────────────────────────────
    // Strategy 1: UIContract.derived_from_story_ids → screen name lookup
    // Strategy 2: ScreenSpec.derived_from_story_ids direct match
    // Strategy 3 (Phase 2): ScreenSpec.screen_id via UIContract.screen_id
    // Strategy 4 (fallback): journey-name match when all IDs are empty
    const seenScr = new Set<string>();
    const storyScreens: ScreenSpec[] = [];

    for (const uc of uiContracts) {
      if ((uc.derived_from_story_ids ?? []).includes(story.id)) {
        // Phase 2: prefer screen_id join if available
        const scr = (uc.screen_id ? screenById.get(uc.screen_id) : undefined)
          ?? screenByName.get(norm(uc.screen_name));
        if (scr && !seenScr.has(scr.name)) { seenScr.add(scr.name); storyScreens.push(scr); }
      }
    }
    for (const scr of screens) {
      if ((scr.derived_from_story_ids ?? []).includes(story.id) && !seenScr.has(scr.name)) {
        seenScr.add(scr.name); storyScreens.push(scr);
      }
    }
    // Fallback: match by journey name when no ID-based link found
    if (storyScreens.length === 0 && story.journey) {
      const journeyScreens = screenByJourney.get(norm(story.journey)) ?? [];
      for (const scr of journeyScreens) {
        if (!seenScr.has(scr.name)) { seenScr.add(scr.name); storyScreens.push(scr); }
      }
    }

    // ── APIs ─────────────────────────────────────────────────────────────────
    // Strategy 1: screen → UIContract → api_calls → endpoint path match
    // Strategy 2 (Phase 3): endpoint.derived_from_story_ids direct match
    // Strategy 3 (fallback): endpoint resource matches story journey keyword
    const seenApi = new Set<string>();
    const storyApis: ApiEndpoint[] = [];

    const addEndpoint = (ep: ApiEndpoint) => {
      const key = `${ep.method}__${ep.path}`;
      if (!seenApi.has(key)) { seenApi.add(key); storyApis.push(ep); }
    };

    for (const scr of storyScreens) {
      const uc = uiContracts.find(u =>
        (u.screen_id && scr.screen_id && u.screen_id === scr.screen_id) ||
        norm(u.screen_name) === norm(scr.name)
      );
      for (const call of uc?.api_calls ?? []) {
        const ep = endpoints.find(e =>
          e.path === call.path && (!call.method || e.method === call.method.toUpperCase())
        );
        if (ep) addEndpoint(ep);
      }
    }
    // Phase 3: direct story ID link on endpoints
    for (const ep of endpoints) {
      if ((ep.derived_from_story_ids ?? []).includes(story.id)) addEndpoint(ep);
    }

    // ── Data Models ──────────────────────────────────────────────────────────
    const seenDm = new Set<string>();
    const storyModels: DataModelEntity[] = [];
    for (const ep of storyApis) {
      if (ep.resource) {
        const dm = dataModels.find(m => norm(m.name) === norm(ep.resource));
        if (dm && !seenDm.has(dm.name)) { seenDm.add(dm.name); storyModels.push(dm); }
      }
    }

    // ── NFRs ─────────────────────────────────────────────────────────────────
    const storyNfrs: NfrControl[] = [];
    const seenNfr = new Set<string>();
    for (const ref of story.linked_nfr_ids ?? []) {
      const parts = ref.split("-");
      if (parts.length >= 2) {
        const cat = parts[1].toLowerCase();
        const nfr = nfrByCat.get(cat);
        if (nfr && !seenNfr.has(nfr.category)) { seenNfr.add(nfr.category); storyNfrs.push(nfr); }
      }
    }

    return { story, screens: storyScreens, apis: storyApis, models: storyModels, nfrs: storyNfrs };
  });
}

// ── HTTP method badge ─────────────────────────────────────────────────────────
const METHOD_CLS: Record<string, string> = {
  GET:    "bg-emerald-700 text-emerald-100",
  POST:   "bg-blue-700    text-blue-100",
  PUT:    "bg-amber-700   text-amber-100",
  PATCH:  "bg-orange-700  text-orange-100",
  DELETE: "bg-rose-700    text-rose-100",
};

// ── Generic artifact card ─────────────────────────────────────────────────────
function ArtifactCard({
  color, icon, type, title, sub, tags = [], badge,
}: {
  color: string; icon: string; type: string;
  title: string; sub?: string; tags?: string[]; badge?: string;
}) {
  const { theme } = useTheme();
  const isLight = theme === "light";
  return (
    <div className={`rounded-xl border ${color} ${isLight ? "bg-white/90" : "bg-zinc-900/60"} backdrop-blur-md px-3.5 py-3 min-w-[180px] max-w-[220px] shrink-0`}>
      <div className="flex items-center gap-1.5 mb-1.5">
        <span className="text-[10px]">{icon}</span>
        <span className={`text-[7px] font-black uppercase tracking-widest ${isLight ? "text-slate-500" : "text-zinc-500"}`}>{type}</span>
        {badge && (
          <span className={`ml-auto text-[7px] font-mono font-bold border px-1.5 py-0.5 rounded-sm truncate max-w-[80px] ${isLight ? "text-slate-600 border-slate-200 bg-slate-50" : "text-zinc-600 border-white/5 bg-zinc-950/50"}`} title={badge}>{badge}</span>
        )}
      </div>
      <p className={`text-[8px] font-bold leading-snug line-clamp-2 ${isLight ? "text-slate-900" : "text-zinc-200"}`} title={title}>{title}</p>
      {sub && <p className={`text-[7px] font-medium mt-0.5 truncate ${isLight ? "text-slate-500" : "text-zinc-500"}`}>{sub}</p>}
      {tags.length > 0 && (
        <div className="flex flex-wrap gap-1 mt-2">
          {tags.slice(0, 3).map(t => (
            <span key={t} className={`text-[7px] border font-bold px-1.5 py-0.5 rounded-sm uppercase tracking-wider shadow-sm ${isLight ? "bg-slate-100 border-slate-200 text-slate-500" : "bg-zinc-800 border-white/5 text-zinc-400"}`}>{t}</span>
          ))}
        </div>
      )}
    </div>
  );
}

// ── Coverage badge ────────────────────────────────────────────────────────────
function CovBadge({ ok, label }: { ok: boolean; label: string }) {
  return ok
    ? <span className="text-[7px] bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 font-black uppercase tracking-widest px-1.5 py-0.5 rounded-md shadow-[inset_0_1px_0_rgba(52,211,153,0.2)]">{label}</span>
    : <span className="text-[7px] bg-zinc-800 border border-white/5 text-zinc-600 px-1.5 py-0.5 rounded-md font-black">—</span>;
}

// ── Chain right panel: trace chain for a selected story ───────────────────────
function ChainPanel({ trace }: { trace: StoryTrace }) {
  const { theme } = useTheme();
  const isLight = theme === "light";
  const { story, screens, apis, models, nfrs } = trace;

  const layerEmpty = screens.length === 0 && apis.length === 0 && models.length === 0;

  return (
    <motion.div
      key={story.id}
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -8 }}
      transition={{ duration: 0.22 }}
      className="flex-1 overflow-y-auto p-6 space-y-6"
    >
      {/* Story header */}
      <div className="rounded-xl border border-blue-500/30 bg-blue-500/10 px-5 py-4 shadow-[0_0_15px_rgba(59,130,246,0.15)] relative overflow-hidden">
        <div className="absolute inset-0 bg-gradient-to-r from-blue-500/10 to-transparent pointer-events-none" />
        <div className="flex items-start gap-4 relative z-10">
          <div className="w-10 h-10 rounded-xl bg-blue-600/30 border border-blue-500/30 flex items-center justify-center shrink-0 shadow-inner">
            <span className="text-[10px]">📖</span>
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2 flex-wrap mb-1.5">
              <span className="text-[7px] font-black uppercase tracking-widest bg-blue-600 border border-blue-500 shadow-sm text-white px-2 py-0.5 rounded-md">User Story</span>
              {story.persona && (
                <span className="text-[7px] bg-teal-500/10 border border-teal-500/20 text-teal-400 font-bold uppercase tracking-widest px-2 py-0.5 rounded-md shadow-[inset_0_1px_0_rgba(45,212,191,0.2)]">{story.persona}</span>
              )}
              {story.journey && (
                <span className="text-[7px] bg-zinc-800 border border-white/5 text-zinc-300 font-bold uppercase tracking-widest px-2 py-0.5 rounded-md">{story.journey}</span>
              )}
            </div>
            <p className={`text-[12px] font-black ${isLight ? "text-slate-900" : "text-white"}`}>{story.title || story.id}</p>
            {story.story && (
              <p className={`text-[8px] mt-1.5 leading-relaxed font-medium italic border-l-2 border-blue-500/40 pl-3 ${isLight ? "text-slate-600" : "text-zinc-300"}`}>"{story.story}"</p>
            )}
          </div>
        </div>
      </div>

      {layerEmpty ? (
        <div className={`flex flex-col items-center justify-center py-12 rounded-xl border border-dashed ${isLight ? "text-slate-500 bg-slate-100/50 border-slate-300" : "text-zinc-600 bg-zinc-900/20 border-zinc-800/60"}`}>
          <span className="text-[10px] mb-2 grayscale opacity-50">🔗</span>
          <p className={`text-[9px] font-black uppercase tracking-widest ${isLight ? "text-slate-500" : "text-zinc-500"}`}>No trace graph generated</p>
          <p className={`text-[7px] mt-1 font-medium ${isLight ? "text-slate-500" : "text-zinc-600"}`}>This node has no active topological links.</p>
        </div>
      ) : (
        <div className="space-y-6">
          {/* ── Layer 1: Screens ────────────────────────────── */}
          {screens.length > 0 && (
            <LayerRow icon="🖥️" label="Interface Contracts" color="border-emerald-500/30" count={screens.length}>
              {screens.map(scr => (
                <ArtifactCard
                  key={scr.name}
                  color="border-emerald-500/30 ring-1 ring-inset ring-emerald-500/10 shadow-[0_4px_15px_rgba(52,211,153,0.1)]"
                  icon="🖥️" type="Screen"
                  title={scr.name}
                  sub={scr.purpose}
                  tags={scr.permissions_required}
                  badge={scr.screen_id}
                />
              ))}
            </LayerRow>
          )}

          {/* ── Layer 2: APIs ────────────────────────────────── */}
          {apis.length > 0 && (
            <LayerRow icon="🔗" label="API Routes" color="border-teal-500/30" count={apis.length}>
              {apis.map(ep => (
                <div
                  key={`${ep.method}__${ep.path}`}
                  className={`rounded-xl border border-teal-500/30 backdrop-blur-md px-3.5 py-3 min-w-[200px] max-w-[240px] shrink-0 ring-1 ring-inset ring-teal-500/10 shadow-[0_4px_15px_rgba(45,212,191,0.1)] ${isLight ? "bg-white/90" : "bg-zinc-900/60"}`}
                >
                  <div className="flex items-center gap-1.5 mb-1.5">
                    <span className={`text-[7px] font-black px-1.5 py-0.5 rounded-sm shadow-sm ${METHOD_CLS[ep.method] ?? (isLight ? "bg-slate-200 text-slate-700" : "bg-zinc-700 text-zinc-200")}`}>{ep.method}</span>
                    <span className={`text-[7px] font-black uppercase tracking-widest ${isLight ? "text-slate-500" : "text-zinc-500"}`}>API ROUTE</span>
                    {ep.endpoint_id && (
                      <span className={`ml-auto text-[7px] font-mono font-bold border px-1.5 py-0.5 rounded-sm truncate max-w-[80px] ${isLight ? "text-slate-600 border-slate-200 bg-slate-50" : "text-zinc-600 border-white/5 bg-zinc-950/50"}`} title={ep.endpoint_id}>{ep.endpoint_id}</span>
                    )}
                  </div>
                  <p className="text-[9px] font-mono font-bold text-teal-500 break-all line-clamp-2" title={ep.path}>{ep.path}</p>
                  {ep.purpose && <p className={`text-[7px] font-medium mt-1 truncate ${isLight ? "text-slate-500" : "text-zinc-500"}`}>{ep.purpose}</p>}
                  {ep.authz.length > 0 && (
                    <div className="flex flex-wrap gap-1 mt-2">
                      {ep.authz.slice(0, 2).map(a => (
                        <span key={a} className={`text-[7px] border font-bold px-1.5 py-0.5 rounded-sm uppercase tracking-wider shadow-sm ${isLight ? "bg-slate-100 border-slate-200 text-slate-500" : "bg-zinc-800 border-white/5 text-zinc-400"}`}>{a}</span>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </LayerRow>
          )}

          {/* ── Layer 3: Data Models ────────────────────────── */}
          {models.length > 0 && (
            <LayerRow icon="🗃️" label="Data Models" color="border-amber-500/30" count={models.length}>
              {models.map(dm => (
                <ArtifactCard
                  key={dm.name}
                  color="border-amber-500/30 ring-1 ring-inset ring-amber-500/10 shadow-[0_4px_15px_rgba(251,191,36,0.1)]"
                  icon="🗃️" type="Model"
                  title={dm.name}
                  sub={`${dm.fields?.length ?? 0} fields · keys: ${dm.key_fields.join(", ")}`}
                />
              ))}
            </LayerRow>
          )}

          {/* ── Layer 4: NFRs ────────────────────────────────── */}
          {nfrs.length > 0 && (
            <LayerRow icon="⚙️" label="NFR Controls" color="border-rose-500/30" count={nfrs.length}>
              {nfrs.map(nfr => (
                <ArtifactCard
                  key={nfr.category}
                  color="border-rose-500/30 ring-1 ring-inset ring-rose-500/10 shadow-[0_4px_15px_rgba(244,63,94,0.1)]"
                  icon="⚙️" type="NFR"
                  title={nfr.category.charAt(0).toUpperCase() + nfr.category.slice(1)}
                  sub={nfr.requirement}
                  tags={nfr.controls.slice(0, 2)}
                />
              ))}
            </LayerRow>
          )}
        </div>
      )}

      {/* Acceptance Criteria */}
      {story.ac && story.ac.length > 0 && (
        <div className={`rounded-xl border px-5 py-5 backdrop-blur-md ${isLight ? "border-slate-200 bg-white/50" : "border-white/5 bg-zinc-900/30"}`}>
          <p className={`text-[7px] font-black uppercase tracking-[0.2em] mb-3 flex items-center gap-2 ${isLight ? "text-slate-500" : "text-zinc-500"}`}>
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-500"></span>
            Acceptance Criteria ({story.ac.length})
          </p>
          <ul className="space-y-2">
            {story.ac.map((ac, i) => (
              <li key={i} className={`flex gap-2.5 text-[8px] font-medium leading-relaxed ${isLight ? "text-slate-700" : "text-zinc-300"}`}>
                <span className={`flex-shrink-0 w-4 h-4 rounded border flex items-center justify-center text-[7px] font-bold tabular-nums shadow-[inset_0_1px_0_rgba(255,255,255,0.05)] mt-0.5 ${isLight ? "bg-slate-100 border-slate-200 text-slate-500" : "bg-zinc-800 border-white/5 text-zinc-500"}`}>{i + 1}</span>
                <span>{ac}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </motion.div>
  );
}

function LayerRow({
  icon, label, color, count, children,
}: {
  icon: string; label: string; color: string; count: number; children: React.ReactNode;
}) {
  const { theme } = useTheme();
  const isLight = theme === "light";
  return (
    <div>
      <div className="flex items-center gap-2.5 mb-3">
        <span className="text-[10px] drop-shadow-sm">{icon}</span>
        <span className={`text-[9px] font-black uppercase tracking-widest ${isLight ? "text-slate-700" : "text-zinc-300"}`}>{label}</span>
        <span className={`text-[7px] font-black rounded-lg px-2 py-0.5 border ${color} shadow-inner font-mono tabular-nums ${isLight ? "bg-white text-slate-500" : "bg-zinc-950/50 text-zinc-400"}`}>{count}</span>
        <div className={`flex-1 h-px bg-gradient-to-r ${isLight ? "from-slate-200" : "from-zinc-800/80"} to-transparent`} />
      </div>
      <div className="flex gap-4 overflow-x-auto pb-2 pr-4 snap-x snap-mandatory" style={{ scrollBehavior: 'smooth' }}>
        {children}
      </div>
    </div>
  );
}

// ── Coverage matrix view ──────────────────────────────────────────────────────
function CoverageView({
  traces, activeJourney,
}: {
  traces: StoryTrace[];
  activeJourney: string | null;
}) {
  const { theme } = useTheme();
  const isLight = theme === "light";
  const filtered = activeJourney
    ? traces.filter(t => t.story.journey === activeJourney)
    : traces;

  const withScreen = filtered.filter(t => t.screens.length > 0).length;
  const withApi    = filtered.filter(t => t.apis.length > 0).length;
  const withModel  = filtered.filter(t => t.models.length > 0).length;
  const total = filtered.length || 1;

  function pct(n: number) { return Math.round((n / total) * 100); }

  return (
    <div className="flex flex-col flex-1 overflow-hidden">
      {/* Coverage summary */}
      <div className={`px-5 py-3 border-b shrink-0 ${isLight ? "border-slate-200 bg-slate-50/50" : "border-slate-800/60 bg-slate-900/40"}`}>
        <div className="grid grid-cols-3 gap-4">
          {([
            { label: "Screen Coverage", value: withScreen, pct: pct(withScreen), color: "bg-emerald-400" },
            { label: "API Coverage",    value: withApi,    pct: pct(withApi),    color: "bg-teal-400"   },
            { label: "Model Coverage",  value: withModel,  pct: pct(withModel),  color: "bg-amber-400"  },
          ]).map(({ label, value, pct: p, color }) => (
            <div key={label} className="space-y-1.5">
              <div className="flex justify-between text-[8px]">
                <span className={`font-black uppercase tracking-widest ${isLight ? "text-slate-500" : "text-zinc-500"}`}>{label}</span>
                <span className={`font-bold tabular-nums ${isLight ? "text-slate-900" : "text-zinc-300"}`}>{value}/{total} · {p}%</span>
              </div>
              <div className={`h-1.5 rounded-full overflow-hidden shadow-inner flex ${isLight ? "bg-slate-200" : "bg-zinc-800/80"}`}>
                <motion.div
                  className={`h-1.5 rounded-full ${color}`}
                  initial={{ width: 0 }}
                  animate={{ width: `${p}%` }}
                  transition={{ duration: 0.5, ease: "easeOut" }}
                />
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Table */}
      <div className="flex-1 overflow-auto">
        <table className="w-full text-[8px]">
          <thead className={`sticky top-0 backdrop-blur-xl border-b z-10 shadow-sm ${isLight ? "bg-white/90 border-slate-200" : "bg-zinc-950/90 border-white/5"}`}>
            <tr>
              <th className={`text-left px-5 py-3 text-[7px] font-black uppercase tracking-widest w-1/3 ${isLight ? "text-slate-500" : "text-zinc-500"}`}>Story Node</th>
              <th className={`text-left px-3 py-3 text-[7px] font-black uppercase tracking-widest ${isLight ? "text-slate-500" : "text-zinc-500"}`}>Journey Stream</th>
              <th className="text-center px-3 py-3 text-[7px] font-black uppercase tracking-widest text-emerald-500 drop-shadow-sm">UI/UX</th>
              <th className="text-center px-3 py-3 text-[7px] font-black uppercase tracking-widest text-teal-500 drop-shadow-sm">APIs</th>
              <th className="text-center px-3 py-3 text-[7px] font-black uppercase tracking-widest text-amber-500 drop-shadow-sm">Models</th>
              <th className="text-center px-3 py-3 text-[7px] font-black uppercase tracking-widest text-rose-500 drop-shadow-sm">NFRs</th>
              <th className={`text-left px-5 py-3 text-[7px] font-black uppercase tracking-widest ${isLight ? "text-slate-500" : "text-zinc-500"}`}>Coverage Score</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map((t, i) => {
              const linked = [t.screens.length > 0, t.apis.length > 0, t.models.length > 0].filter(Boolean).length;
              const covPct = Math.round((linked / 3) * 100);
              return (
                <tr
                  key={t.story.id}
                  className={`border-b transition-colors ${isLight ? "border-slate-100 hover:bg-slate-50" + (i % 2 === 0 ? " bg-white" : " bg-slate-50/50") : "border-white/5 hover:bg-zinc-800/40" + (i % 2 === 0 ? "" : " bg-zinc-900/20")}`}
                >
                  <td className="px-5 py-3">
                    <p className={`font-bold truncate max-w-sm ${isLight ? "text-slate-900" : "text-zinc-200"}`} title={t.story.title || t.story.id}>
                      {t.story.title || t.story.id}
                    </p>
                    {t.story.persona && (
                      <p className="text-[7px] font-black uppercase tracking-widest text-teal-500/80 mt-1">{t.story.persona}</p>
                    )}
                  </td>
                  <td className="px-3 py-3">
                    <span className={`text-[7px] font-black tracking-widest uppercase border px-2 py-1 rounded-md whitespace-nowrap shadow-sm ${isLight ? "bg-slate-100 border-slate-200 text-slate-500" : "bg-zinc-900/80 border-white/5 text-zinc-400"}`}>
                      {t.story.journey || "—"}
                    </span>
                  </td>
                  <td className="px-3 py-2.5 text-center">
                    <CovBadge ok={t.screens.length > 0} label={`✓ ${t.screens.length}`} />
                  </td>
                  <td className="px-3 py-3 text-center">
                    {t.apis.length > 0
                      ? <span className="text-[7px] bg-teal-500/10 border border-teal-500/20 text-teal-400 px-1.5 py-0.5 rounded-md font-black shadow-[inset_0_1px_0_rgba(45,212,191,0.2)]">{t.apis.length}</span>
                      : <span className="text-[7px] text-zinc-700">—</span>}
                  </td>
                  <td className="px-3 py-3 text-center">
                    {t.models.length > 0
                      ? <span className="text-[7px] bg-amber-500/10 border border-amber-500/20 text-amber-400 px-1.5 py-0.5 rounded-md font-black shadow-[inset_0_1px_0_rgba(251,191,36,0.2)]">{t.models.length}</span>
                      : <span className="text-[7px] text-zinc-700">—</span>}
                  </td>
                  <td className="px-3 py-3 text-center">
                    {t.nfrs.length > 0
                      ? <span className="text-[7px] bg-rose-500/10 border border-rose-500/20 text-rose-400 px-1.5 py-0.5 rounded-md font-black shadow-[inset_0_1px_0_rgba(244,63,94,0.2)]">{t.nfrs.length}</span>
                      : <span className="text-[7px] text-zinc-700">—</span>}
                  </td>
                  <td className="px-5 py-3">
                    <div className="flex items-center gap-3">
                      <div className="w-24 h-2 rounded-full bg-zinc-800 overflow-hidden shadow-inner flex">
                        <div
                          className={`h-1.5 rounded-full transition-all ${covPct >= 80 ? "bg-emerald-500" : covPct >= 40 ? "bg-amber-500" : "bg-rose-500"}`}
                          style={{ width: `${covPct}%` }}
                        />
                      </div>
                      <span className="text-[8px] text-zinc-400 font-mono font-bold tabular-nums">{covPct}%</span>
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

// ── Requirements Coverage Universe (3D) ─────────────────────────────────────
function CoverageUniverseView({ traces }: { traces: StoryTrace[] }) {
  const { theme } = useTheme();
  const isLight = theme === "light";
  const [riskyOnly, setRiskyOnly] = useState(false);
  const [underCoveredOnly, setUnderCoveredOnly] = useState(false);
  const [showNfrOverlay, setShowNfrOverlay] = useState(true);
  const [hoveredNodeId, setHoveredNodeId] = useState<string | null>(null);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);

  const universeInput = useMemo<UniverseStoryInput[]>(() => traces.map(t => ({
    id: t.story.id,
    title: t.story.title || t.story.id,
    journey: t.story.journey || "Other",
    persona: t.story.persona || "Unknown",
    screensCount: t.screens.length,
    apisCount: t.apis.length,
    modelsCount: t.models.length,
    nfrCount: t.nfrs.length,
  })), [traces]);

  const universe = useMemo(() => buildCoverageUniverse(universeInput, {
    riskyOnly,
    underCoveredOnly,
  }), [universeInput, riskyOnly, underCoveredOnly]);

  const selectedNode = useMemo(
    () => universe.nodes.find(n => n.id === selectedNodeId) ?? null,
    [universe.nodes, selectedNodeId],
  );

  const highlightedIds = useMemo(() => {
    const activeId = hoveredNodeId ?? selectedNodeId;
    if (!activeId) return new Set<string>();
    const set = new Set<string>([activeId]);
    for (const link of universe.links) {
      if (link.source === activeId) set.add(link.target);
      if (link.target === activeId) set.add(link.source);
    }
    const active = universe.nodes.find(n => n.id === activeId);
    if (active) {
      for (const node of universe.nodes) {
        if (node.journey === active.journey) set.add(node.id);
      }
    }
    return set;
  }, [hoveredNodeId, selectedNodeId, universe.links, universe.nodes]);

  return (
    <div className={`flex-1 overflow-hidden flex ${isLight ? "bg-slate-50" : "bg-zinc-950"}`}>
      <div className="flex-1 min-w-0 flex flex-col">
        <div className={`shrink-0 px-5 py-3 border-b space-y-3 ${isLight ? "border-slate-200 bg-white/40" : "border-white/5 bg-zinc-900/40"}`}>
          <div className="grid grid-cols-2 lg:grid-cols-5 gap-2">
            <MetricCard label="Requirement Nodes" value={universe.summary.requirementNodes} tone="blue" />
            <MetricCard label="Coverage Gaps" value={universe.summary.coverageGaps} tone="rose" />
            <MetricCard label="Risky Nodes" value={universe.summary.riskyNodes} tone="amber" />
            <MetricCard label="NFR Links" value={universe.summary.nfrLinks} tone="emerald" />
            <MetricCard label="Avg Coverage" value={`${universe.summary.averageCoverage}%`} tone="indigo" />
          </div>

          <div className="flex items-center gap-3 flex-wrap">
            <label className="flex items-center gap-1.5 text-[8px] text-zinc-400 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={riskyOnly}
                onChange={(e) => setRiskyOnly(e.target.checked)}
                className="accent-rose-500 w-3.5 h-3.5"
              />
              Risky only
            </label>
            <label className="flex items-center gap-1.5 text-[8px] text-zinc-400 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={underCoveredOnly}
                onChange={(e) => setUnderCoveredOnly(e.target.checked)}
                className="accent-amber-500 w-3.5 h-3.5"
              />
              Under-covered clusters
            </label>
            <label className="flex items-center gap-1.5 text-[8px] text-zinc-400 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={showNfrOverlay}
                onChange={(e) => setShowNfrOverlay(e.target.checked)}
                className="accent-emerald-500 w-3.5 h-3.5"
              />
              NFR overlay
            </label>
          </div>
        </div>

        <div className="flex-1 relative">
          {universe.nodes.length === 0 ? (
            <div className="absolute inset-0 flex items-center justify-center text-zinc-500 text-[10px] font-semibold">
              No requirement nodes available for the current filters.
            </div>
          ) : (
            <Canvas camera={{ position: [0, 16, 34], fov: 50 }}>
              <color attach="background" args={[isLight ? "#f8fafc" : "#09090b"]} />
              <ambientLight intensity={isLight ? 0.75 : 0.55} />
              <pointLight position={[20, 26, 16]} intensity={2.2} color="#60a5fa" />
              <pointLight position={[-16, -8, -18]} intensity={0.8} color="#f43f5e" />
              <Stars radius={95} depth={40} count={1700} factor={3} saturation={0} fade speed={0.5} />

              <UniverseLinks
                graph={universe}
                highlightedIds={highlightedIds}
              />

              <UniverseClusters graph={universe} />

              <UniverseNodes
                graph={universe}
                highlightedIds={highlightedIds}
                showNfrOverlay={showNfrOverlay}
                selectedNodeId={selectedNodeId}
                onHover={setHoveredNodeId}
                onSelect={setSelectedNodeId}
              />

              <OrbitControls
                makeDefault
                enablePan
                enableRotate
                enableZoom
                minDistance={12}
                maxDistance={85}
                maxPolarAngle={Math.PI * 0.49}
              />
            </Canvas>
          )}
        </div>
      </div>

      {selectedNode && (
        <aside className={`w-80 shrink-0 border-l backdrop-blur-md p-4 overflow-y-auto ${isLight ? "border-slate-200 bg-white/95 text-slate-900" : "border-white/5 bg-zinc-900/60 text-zinc-100"}`}>
          <div className="flex items-start justify-between gap-2">
            <div>
              <p className={`text-[7px] font-black uppercase tracking-widest ${isLight ? "text-blue-600" : "text-blue-300"}`}>Requirement Node</p>
              <h3 className={`text-[10px] font-black mt-1 leading-snug ${isLight ? "text-slate-900" : "text-zinc-100"}`}>{selectedNode.title}</h3>
              <p className={`text-[7px] uppercase tracking-wider mt-1 ${isLight ? "text-slate-500" : "text-zinc-500"}`}>{selectedNode.journey}</p>
            </div>
            <button
              onClick={() => setSelectedNodeId(null)}
              className={`w-6 h-6 flex items-center justify-center rounded transition-colors ${isLight ? "text-slate-500 hover:text-slate-900 hover:bg-slate-100" : "text-zinc-500 hover:text-zinc-200 hover:bg-zinc-800"}`}
            >
              ✕
            </button>
          </div>

          <div className="mt-4 space-y-3 text-[8px]">
            <div className={`rounded-md p-2.5 ${isLight ? "border border-slate-200 bg-slate-50" : "border border-white/5 bg-zinc-950/60"}`}>
              <p className={`font-black uppercase tracking-widest text-[7px] ${isLight ? "text-slate-500" : "text-zinc-500"}`}>Coverage Score</p>
              <p className={`font-black text-[10px] tabular-nums mt-1 ${isLight ? "text-slate-900" : "text-zinc-100"}`}>{selectedNode.coverageScore}%</p>
            </div>

            <div className={`rounded-md p-2.5 ${isLight ? "border border-slate-200 bg-slate-50" : "border border-white/5 bg-zinc-950/60"}`}>
              <p className={`font-black uppercase tracking-widest text-[7px] ${isLight ? "text-slate-500" : "text-zinc-500"}`}>Risk Score</p>
              <p className="text-rose-300 font-black text-[10px] tabular-nums mt-1">{Math.round(selectedNode.riskScore * 100)}%</p>
            </div>

            <div className={`rounded-md p-2.5 space-y-1.5 ${isLight ? "border border-slate-200 bg-slate-50" : "border border-white/5 bg-zinc-950/60"}`}>
              <p className={`font-black uppercase tracking-widest text-[7px] ${isLight ? "text-slate-500" : "text-zinc-500"}`}>Coverage Matrix</p>
              <CoverageRow label="UI" ok={selectedNode.coverage.ui} />
              <CoverageRow label="API" ok={selectedNode.coverage.api} />
              <CoverageRow label="Model" ok={selectedNode.coverage.model} />
            </div>

            <div className={`rounded-md p-2.5 ${isLight ? "border border-slate-200 bg-slate-50" : "border border-white/5 bg-zinc-950/60"}`}>
              <p className={`font-black uppercase tracking-widest text-[7px] ${isLight ? "text-slate-500" : "text-zinc-500"}`}>Linked NFR Controls</p>
              <p className={`font-bold mt-1 tabular-nums ${isLight ? "text-slate-900" : "text-zinc-200"}`}>{selectedNode.nfrCount}</p>
            </div>

            <div className={`rounded-md p-2.5 ${isLight ? "border border-slate-200 bg-slate-50" : "border border-white/5 bg-zinc-950/60"}`}>
              <p className={`font-black uppercase tracking-widest text-[7px] ${isLight ? "text-slate-500" : "text-zinc-500"}`}>Gap Reasons</p>
              {selectedNode.gapReasons.length > 0 ? (
                <ul className="mt-1.5 space-y-1">
                  {selectedNode.gapReasons.map(reason => (
                    <li key={reason} className={isLight ? "text-rose-600" : "text-rose-300"}>• {reason}</li>
                  ))}
                </ul>
              ) : (
                <p className={isLight ? "text-emerald-700 mt-1" : "text-emerald-300 mt-1"}>No critical gaps.</p>
              )}
            </div>
          </div>
        </aside>
      )}
    </div>
  );
}

function MetricCard({
  label,
  value,
  tone,
}: {
  label: string;
  value: string | number;
  tone: "blue" | "rose" | "amber" | "emerald" | "indigo";
}) {
  const tones = {
    blue: "border-blue-500/20 bg-blue-500/10 text-blue-200",
    rose: "border-rose-500/20 bg-rose-500/10 text-rose-200",
    amber: "border-amber-500/20 bg-amber-500/10 text-amber-200",
    emerald: "border-emerald-500/20 bg-emerald-500/10 text-emerald-200",
    indigo: "border-indigo-500/20 bg-indigo-500/10 text-indigo-200",
  } as const;

  return (
    <div className={`rounded-lg border px-3 py-2 ${tones[tone]}`}>
      <p className="text-[7px] font-black uppercase tracking-widest opacity-85">{label}</p>
      <p className="text-[10px] font-black tabular-nums">{value}</p>
    </div>
  );
}

function CoverageRow({ label, ok }: { label: string; ok: boolean }) {
  return (
    <div className="flex items-center justify-between">
      <span className="text-zinc-300">{label}</span>
      <span className={`text-[7px] font-black uppercase tracking-widest px-1.5 py-0.5 rounded ${ok ? "bg-emerald-500/20 text-emerald-300" : "bg-rose-500/20 text-rose-300"}`}>
        {ok ? "Linked" : "Missing"}
      </span>
    </div>
  );
}

function UniverseClusters({ graph }: { graph: UniverseGraph }) {
  return (
    <group>
      {graph.clusters.map((cluster) => (
        <mesh key={cluster.id} position={cluster.position as [number, number, number]}>
          <sphereGeometry args={[cluster.radius, 32, 32]} />
          <meshStandardMaterial
            color={cluster.averageCoverage >= 70 ? "#2563eb" : "#b45309"}
            emissive={cluster.averageCoverage >= 70 ? "#1d4ed8" : "#7c2d12"}
            emissiveIntensity={0.18}
            transparent
            opacity={0.09}
            wireframe
          />
        </mesh>
      ))}
    </group>
  );
}

function UniverseLinks({
  graph,
  highlightedIds,
}: {
  graph: UniverseGraph;
  highlightedIds: Set<string>;
}) {
  const nodeById = useMemo(() => new Map(graph.nodes.map(n => [n.id, n])), [graph.nodes]);

  return (
    <group>
      {graph.links.map((link) => {
        const a = nodeById.get(link.source);
        const b = nodeById.get(link.target);
        if (!a || !b) return null;
        const highlighted = highlightedIds.size === 0 || (highlightedIds.has(a.id) && highlightedIds.has(b.id));
        return (
          <Line
            key={`${link.source}-${link.target}`}
            points={[a.position, b.position]}
            color={highlighted ? "#818cf8" : "#3f3f46"}
            lineWidth={highlighted ? 2.2 : 0.8}
            opacity={highlighted ? 0.75 : 0.2}
            transparent
          />
        );
      })}
    </group>
  );
}

function UniverseNodes({
  graph,
  highlightedIds,
  showNfrOverlay,
  selectedNodeId,
  onHover,
  onSelect,
}: {
  graph: UniverseGraph;
  highlightedIds: Set<string>;
  showNfrOverlay: boolean;
  selectedNodeId: string | null;
  onHover: (id: string | null) => void;
  onSelect: (id: string | null) => void;
}) {
  return (
    <group>
      {graph.nodes.map((node) => {
        const highlighted = highlightedIds.size === 0 || highlightedIds.has(node.id);
        const isSelected = selectedNodeId === node.id;
        const baseRadius = 0.28 + node.coverageScore / 320;
        const nfrRadius = baseRadius + Math.min(0.28, node.nfrCount * 0.04);

        return (
          <group key={node.id} position={node.position as [number, number, number]}>
            {showNfrOverlay && node.nfrCount > 0 && (
              <mesh>
                <sphereGeometry args={[nfrRadius, 24, 24]} />
                <meshBasicMaterial color="#10b981" transparent opacity={0.12} />
              </mesh>
            )}

            <mesh
              onPointerOver={(e) => {
                e.stopPropagation();
                onHover(node.id);
              }}
              onPointerOut={() => onHover(null)}
              onClick={(e) => {
                e.stopPropagation();
                onSelect(node.id);
              }}
            >
              <sphereGeometry args={[baseRadius, 24, 24]} />
              <meshStandardMaterial
                color={node.coverageScore >= 80 ? "#22c55e" : node.coverageScore >= 50 ? "#f59e0b" : "#f43f5e"}
                emissive={isSelected ? "#93c5fd" : "#000000"}
                emissiveIntensity={isSelected ? 0.45 : 0.05}
                transparent
                opacity={highlighted ? 1 : 0.2}
              />
            </mesh>
          </group>
        );
      })}
    </group>
  );
}

// ── Graph canvas ──────────────────────────────────────────────────────────────
const NODE_TYPES = { traceNode: TraceNodeComponent } as const;
const TYPE_COLORS: Record<string, string> = {
  story: "#3b82f6", screen: "#34d399", api: "#2dd4bf", 
  datamodel: "#fbbf24", nfr: "#f43f5e",
};

function GraphCanvas({
  graph,
  selectedNodeId,
  hoveredNodeId,
  onNodeHoverChange,
  onNodeClick,
  onPaneClick,
}: {
  graph: TraceGraph;
  selectedNodeId: string | null;
  hoveredNodeId: string | null;
  onNodeHoverChange: (nodeId: string | null) => void;
  onNodeClick: (_e: React.MouseEvent, node: Node) => void;
  onPaneClick: () => void;
}) {
  const { theme } = useTheme();
  const isLight = theme === "light";
  const [nodes, setNodes, onNodesChange] = useNodesState(graph.nodes);
  const [edges, setEdges, onEdgesChange] = useEdgesState(graph.edges);

  // Sync incoming graph changes
  useEffect(() => {
    setNodes(graph.nodes);
    setEdges(graph.edges);
  }, [graph.nodes, graph.edges]);

  const activeNodeId = hoveredNodeId ?? selectedNodeId;
  const connectedNodeIds = useMemo(() => {
    if (!activeNodeId) return null;
    const connectedEdges = edges.filter(e => e.source === activeNodeId || e.target === activeNodeId);
    const ids = new Set<string>();
    connectedEdges.forEach(e => {
      ids.add(e.source);
      ids.add(e.target);
    });
    ids.add(activeNodeId);
    return ids;
  }, [activeNodeId, edges]);

  const displayNodes = useMemo(() => nodes.map(n => ({
    ...n,
    style: {
      ...n.style,
      opacity: !activeNodeId || connectedNodeIds?.has(n.id) ? 1 : 0.15,
    },
  })), [nodes, activeNodeId, connectedNodeIds]);

  const displayEdges = useMemo(() => edges.map(e => {
    const isConnected = !!activeNodeId && (e.source === activeNodeId || e.target === activeNodeId);
    return {
      ...e,
      style: { ...e.style, opacity: !activeNodeId || isConnected ? 1 : 0.1 },
      animated: false,
    };
  }), [edges, activeNodeId]);

  return (
    <ReactFlow
      nodes={displayNodes} edges={displayEdges}
      onNodesChange={onNodesChange} onEdgesChange={onEdgesChange}
      onNodeClick={onNodeClick}
      onNodeMouseEnter={(_event, node) => onNodeHoverChange(node.id)}
      onNodeMouseLeave={() => onNodeHoverChange(null)}
      onPaneClick={onPaneClick}
      nodeTypes={NODE_TYPES}
      fitView fitViewOptions={{ padding: 0.2 }}
      minZoom={0.01} maxZoom={2.0}
      proOptions={{ hideAttribution: true }}
      colorMode={isLight ? "light" : "dark"}
    >
      <Background variant={BackgroundVariant.Dots} gap={24} size={1.5} color={isLight ? "#cbd5e1" : "#27272a"} />
      <Controls showInteractive={false} />
      <MiniMap
        nodeStrokeWidth={3} pannable zoomable
        nodeColor={n => TYPE_COLORS[(n.data as TraceNodeData).nodeType] ?? (isLight ? "#cbd5e1" : "#3f3f46")}
        maskColor={isLight ? "rgba(248, 250, 252, 0.7)" : "rgba(9, 9, 11, 0.7)"}
        style={{ backgroundColor: isLight ? "#f8fafc" : "#09090b", border: isLight ? "1px solid rgba(0,0,0,0.05)" : "1px solid rgba(255,255,255,0.05)", borderRadius: "12px" }}
      />
    </ReactFlow>
  );
}

// ── Main panel ────────────────────────────────────────────────────────────────
interface Props { 
  data: BlueprintData; 
  selectedId?: string | null;
  onSelectNode?: (id: string, type: string) => void;
}

export function TraceabilityPanel(props: Props) {
  return (
    <ReactFlowProvider>
      <TraceabilityPanelInner {...props} />
    </ReactFlowProvider>
  );
}

function TraceabilityPanelInner({ data, selectedId, onSelectNode }: Props) {
  const { theme } = useTheme();
  const isLight = theme === "light";
  const [view, setView] = useState<TraceView>("graph");
  const [activeJourney, setActiveJourney] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [selectedStoryId, setSelectedStoryId] = useState<string | null>(null);

  // graph-only
  const [hideOrphans, setHideOrphans] = useState(true);
  const [graphSelectedNode, setGraphSelectedNode] = useState<TraceNodeData | null>(null);
  const [hoveredNodeId, setHoveredNodeId] = useState<string | null>(null);

  const journeys = useMemo(() => getJourneys(data), [data]);

  const allTraces = useMemo(() => buildStoryTraces(data), [data]);

  const filteredTraces = useMemo(() => {
    let t = activeJourney ? allTraces.filter(t => t.story.journey === activeJourney) : allTraces;
    if (search.trim()) {
      const q = search.trim().toLowerCase();
      t = t.filter(t =>
        (t.story.title ?? t.story.id).toLowerCase().includes(q) ||
        t.story.persona.toLowerCase().includes(q) ||
        t.story.journey.toLowerCase().includes(q),
      );
    }
    return t;
  }, [allTraces, activeJourney, search]);

  const selectedTrace = useMemo(
    () => filteredTraces.find(t => t.story.id === selectedStoryId) ?? filteredTraces[0] ?? null,
    [filteredTraces, selectedStoryId],
  );

  // select first story when filters change
  useMemo(() => {
    if (filteredTraces.length > 0 && (!selectedStoryId || !filteredTraces.find(t => t.story.id === selectedStoryId))) {
      setSelectedStoryId(filteredTraces[0].story.id);
    }
  }, [filteredTraces, selectedStoryId]);

  const graph = useMemo(
    () => view === "graph" ? buildTraceGraph(data, { journey: activeJourney ?? undefined, hideOrphans, search: search.trim() || undefined }) : { nodes: [], edges: [] },
    [data, activeJourney, hideOrphans, search, view],
  );

  const onGraphNodeClick = useCallback((_e: React.MouseEvent, node: Node) => {
    const d = node.data as TraceNodeData;
    if (onSelectNode) {
      // For stories, node.id is just the story ID. For others, it's prefixed.
      onSelectNode(node.id, d.nodeType);
    }
  }, [onSelectNode]);

  // Stats
  const stats = useMemo(() => ({
    stories:  data.stories.length,
    screens:  data.uiuxPack?.screens.length ?? 0,
    apis:     data.devPlan?.api_endpoints.length ?? 0,
    models:   data.devPlan?.data_models.length ?? 0,
    nfrs:     data.devPlan?.nfr_controls.length ?? 0,
  }), [data]);

  // Group stories by journey for the left-panel list
  const byJourney = useMemo(() => {
    const map = new Map<string, StoryTrace[]>();
    for (const t of filteredTraces) {
      const j = t.story.journey || "Other";
      if (!map.has(j)) map.set(j, []);
      map.get(j)!.push(t);
    }
    return Array.from(map.entries());
  }, [filteredTraces]);

  return (
    <div className={`traceability-panel flex flex-col h-full overflow-hidden ${isLight ? "bg-[#f7f9fc] text-slate-900" : "bg-[#09090b] text-zinc-100"}`}>

      {/* ── Toolbar ─────────────────────────────────────────────────────── */}
      <div className={`traceability-toolbar shrink-0 px-5 py-3 flex items-center gap-4 flex-wrap z-20 ${isLight ? "border-b border-slate-200 bg-white/90 backdrop-blur-xl" : "border-b border-white/5 bg-zinc-950/80 backdrop-blur-xl"}`}>
        <h2 className={`text-[10px] font-black uppercase tracking-[0.1em] shrink-0 ${isLight ? "text-slate-900" : "text-transparent bg-clip-text bg-gradient-to-r from-zinc-100 to-zinc-400"}`}>Command Traces</h2>

        <div className={`flex items-center gap-1.5 p-1 rounded-lg ${isLight ? "border border-slate-200 bg-slate-100" : "border border-white/5 bg-zinc-900/60"}`}>
          {([
            { id: "graph", label: "Graph" },
            { id: "chain", label: "Chain" },
          ] as Array<{ id: TraceView; label: string }>).map(mode => (
            <button
              key={mode.id}
              onClick={() => setView(mode.id)}
              className={`px-2.5 py-1 rounded-md text-[7px] font-black uppercase tracking-widest transition-all ${view === mode.id ? "bg-blue-600 text-white shadow-[0_0_10px_rgba(37,99,235,0.45)]" : (isLight ? "text-slate-500 hover:text-slate-900 hover:bg-white" : "text-zinc-500 hover:text-zinc-200 hover:bg-zinc-800/70")}`}
            >
              {mode.label}
            </button>
          ))}
        </div>



        {/* Search */}
        <div className="relative shrink-0 ml-auto">
          <span className={`absolute left-3 top-1/2 -translate-y-1/2 text-[8px] pointer-events-none ${isLight ? "text-slate-400" : "text-zinc-500"}`}>⌕</span>
          <input
            type="text"
            value={search}
            onChange={e => setSearch(e.target.value)}
            placeholder="Trace search..."
            className={`pl-8 pr-7 py-1.5 rounded-lg text-[8px] font-black tracking-widest uppercase w-48 transition-all shadow-inner focus:outline-none ${isLight ? "bg-slate-100 border border-slate-300 text-slate-700 placeholder:text-slate-500 focus:border-blue-400 focus:bg-white" : "bg-zinc-900/40 border border-white/5 text-zinc-200 placeholder:text-zinc-600 focus:border-blue-500/50 focus:bg-zinc-800/60"}`}
          />
          {search && (
            <button onClick={() => setSearch("")} className={`absolute right-2.5 top-1/2 -translate-y-1/2 transition-colors text-[8px] font-black ${isLight ? "text-slate-400 hover:text-slate-600" : "text-zinc-500 hover:text-white"}`}>✕</button>
          )}
        </div>

        {/* Graph-only: orphan toggle */}
        {view === "graph" && (
          <label className="flex items-center gap-1.5 text-[8px] text-slate-400 cursor-pointer select-none">
            <input
              type="checkbox" checked={hideOrphans}
              onChange={e => setHideOrphans(e.target.checked)}
              className="accent-indigo-500 w-3.5 h-3.5"
            />
            Connected only
          </label>
        )}
      </div>

      {/* ── Journey filter ───────────────────────────────────────────────── */}
      {journeys.length > 1 && (
        <div className={`traceability-journeys shrink-0 border-b px-5 py-2.5 flex items-center gap-2 overflow-x-auto scrollbar-none z-10 ${isLight ? "border-slate-200 bg-slate-50/30" : "border-white/5 bg-zinc-900/20 shadow-[inset_0_1px_0_rgba(255,255,255,0.02)]"}`}>
          <span className={`text-[7px] font-black uppercase tracking-[0.2em] shrink-0 border-r pr-3 mr-1 ${isLight ? "text-slate-500 border-slate-200" : "text-zinc-600 border-zinc-800"}`}>Journey Focus</span>
          <button
            onClick={() => setActiveJourney(null)}
            className={`shrink-0 px-3 py-1 rounded-md text-[7px] font-black uppercase tracking-widest transition-all ${activeJourney === null ? "bg-blue-600 text-white shadow-[0_0_10px_rgba(37,99,235,0.4)]" : (isLight ? "bg-white border border-slate-200 text-slate-500 hover:bg-slate-50 hover:text-slate-900" : "bg-zinc-900/60 border border-white/5 text-zinc-400 hover:bg-zinc-800/80 hover:text-zinc-200")}`}
          >
            GLOBAL MAP
          </button>
          {journeys.map(j => (
            <button
              key={j}
              onClick={() => setActiveJourney(j)}
              className={`shrink-0 px-3 py-1 rounded-md text-[7px] font-black uppercase tracking-widest transition-all whitespace-nowrap ${activeJourney === j ? "bg-blue-600 text-white shadow-[0_0_10px_rgba(37,99,235,0.4)]" : (isLight ? "bg-white border border-slate-200 text-slate-500 hover:bg-slate-50 hover:text-slate-900" : "bg-zinc-900/60 border border-white/5 text-zinc-400 hover:bg-zinc-800/80 hover:text-zinc-200")}`}
            >
              {j.replace(/_/g, " ")}
            </button>
          ))}
        </div>
      )}

      {/* ── Main body ─────────────────────────────────────────────────────── */}
      <div className="flex flex-1 overflow-hidden">

        {/* ── Chain View ─────────────────────────────────────────────────── */}
        {view === "chain" && (
          <div className="flex flex-1 overflow-hidden flex-col lg:flex-row">
            {/* Left: story list */}
            <div className={`w-full lg:w-[320px] shrink-0 border-r flex flex-col overflow-hidden backdrop-blur-md ${isLight ? "border-slate-200 bg-white/50" : "border-white/5 bg-zinc-900/30"}`}>
              <div className={`px-5 py-3.5 border-b shrink-0 ${isLight ? "border-slate-200 bg-slate-50/50" : "border-white/5 bg-zinc-900/20"}`}>
                <p className={`text-[7px] font-black uppercase tracking-[0.2em] ${isLight ? "text-slate-500" : "text-zinc-500"}`}>
                  {filteredTraces.length} Available Nodes
                </p>
              </div>
              <div className="flex-1 overflow-y-auto py-2 scrollbar-none max-h-[280px] lg:max-h-none">
                {byJourney.map(([journey, traces]) => (
                  <div key={journey} className="mb-2">
                    <div className="px-5 py-2.5">
                      <p className={`text-[7px] font-black uppercase tracking-[0.15em] text-transparent bg-clip-text bg-gradient-to-r ${isLight ? "from-slate-500 to-slate-700" : "from-zinc-500 to-zinc-700"}`}>
                        {journey.replace(/_/g, " ")}
                      </p>
                    </div>
                    {traces.map(t => {
                      const isSelected = selectedTrace?.story.id === t.story.id;
                      const hasCov = t.screens.length > 0 || t.apis.length > 0;
                      return (
                        <button
                          key={t.story.id}
                          onClick={() => setSelectedStoryId(t.story.id)}
                          className={[
                            "w-full text-left px-5 py-3 transition-colors border-l-2 relative overflow-hidden group",
                            isSelected
                              ? (isLight ? "bg-slate-100 border-l-blue-500" : "bg-zinc-800/80 border-l-blue-500")
                              : (isLight ? "border-l-transparent hover:bg-slate-50" : "border-l-transparent hover:bg-zinc-800/40"),
                          ].join(" ")}
                        >
                          {isSelected && <div className={`absolute inset-0 bg-gradient-to-r ${isLight ? "from-blue-500/5" : "from-blue-500/10"} to-transparent pointer-events-none`} />}
                          <div className="flex items-start gap-3 min-w-0 relative z-10">
                            <span className={`shrink-0 mt-1 h-2 w-2 rounded-full shadow-[inset_0_1px_0_rgba(255,255,255,0.4)] ${hasCov ? "bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.4)]" : "bg-zinc-700"}`} />
                            <div className="min-w-0">
                              <p className={`text-[9px] font-bold leading-snug truncate ${isSelected ? (isLight ? "text-slate-900" : "text-zinc-100") : (isLight ? "text-slate-600 group-hover:text-slate-900" : "text-zinc-400 group-hover:text-zinc-300")}`}>
                                {t.story.title || t.story.id}
                              </p>
                              <p className={`text-[7px] font-black uppercase tracking-widest mt-1 truncate ${isLight ? "text-slate-500" : "text-zinc-600"}`}>{t.story.persona}</p>
                              <div className="flex items-center gap-2 mt-2">
                                {t.screens.length > 0 && <span className="text-[7px] font-black text-emerald-400/80 bg-emerald-500/10 px-1.5 py-0.5 rounded-sm">{t.screens.length} SRC</span>}
                                {t.apis.length > 0 && <span className="text-[7px] font-black text-teal-400/80 bg-teal-500/10 px-1.5 py-0.5 rounded-sm">{t.apis.length} API</span>}
                                {t.models.length > 0 && <span className="text-[7px] font-black text-amber-400/80 bg-amber-500/10 px-1.5 py-0.5 rounded-sm">{t.models.length} MDL</span>}
                                {t.nfrs.length > 0 && <span className="text-[7px] font-black text-rose-400/80 bg-rose-500/10 px-1.5 py-0.5 rounded-sm">{t.nfrs.length} NFR</span>}
                              </div>
                            </div>
                          </div>
                        </button>
                      );
                    })}
                  </div>
                ))}
                {filteredTraces.length === 0 && (
                  <p className="text-[8px] font-bold text-zinc-600 uppercase tracking-widest px-5 py-6">No mapped data detected.</p>
                )}
              </div>
            </div>

            {/* Right: chain panel */}
            <div className="flex-1 overflow-hidden flex flex-col">
              <AnimatePresence mode="wait">
                {selectedTrace ? (
                  <ChainPanel key={selectedTrace.story.id} trace={selectedTrace} />
                ) : (
                  <div key="empty" className="flex flex-col items-center justify-center flex-1 text-slate-600">
                    <span className="text-3xl mb-3">⛓️</span>
                    <p className="text-[10px] font-medium">Select a story</p>
                    <p className="text-[8px] mt-1">Choose a story on the left to see its full trace chain.</p>
                  </div>
                )}
              </AnimatePresence>
            </div>
          </div>
        )}



        {/* ── Graph View ──────────────────────────────────────────────────── */}
        {view === "graph" && (
          <div className="flex flex-1 overflow-hidden flex-col lg:flex-row">
            <div
              className={`traceability-graph flex-1 relative ${isLight ? "bg-slate-50" : "bg-slate-950"}`}
              key={`${activeJourney ?? "__all__"}_${hideOrphans}_${search}`}
            >
              {graph.nodes.length > 0 ? (
                <GraphCanvas 
                  graph={graph} 
                  selectedNodeId={selectedId ?? null}
                  hoveredNodeId={hoveredNodeId}
                  onNodeHoverChange={setHoveredNodeId}
                  onNodeClick={onGraphNodeClick} 
                  onPaneClick={() => onSelectNode && selectedId ? onSelectNode("", "") : null}
                />
              ) : (
                <div className="flex flex-col items-center justify-center h-full text-slate-600">
                  <span className="text-3xl mb-3">🕸️</span>
                  <p className="text-[10px] font-medium">No connected nodes</p>
                  <p className="text-[8px] mt-1 text-center max-w-xs">
                    {activeJourney
                      ? `No connected nodes for "${activeJourney}". Try "All" or disable "Connected only".`
                      : "No traceability data found."}
                  </p>
                </div>
              )}
            </div>

            {/* Graph detail drawer */}
            {graphSelectedNode && (
              <aside className={`traceability-drawer w-full lg:w-80 shrink-0 border-t lg:border-t-0 lg:border-l flex flex-col overflow-hidden max-h-[320px] lg:max-h-none ${isLight ? "border-slate-200 bg-white" : "border-slate-800 bg-slate-900"}`}>
                <div className={`flex items-center justify-between px-4 py-3 border-b ${isLight ? "border-slate-200" : "border-slate-800"}`}>
                  <div>
                    <span className={`text-[7px] font-bold uppercase px-2 py-0.5 rounded text-white ${
                      { story: "bg-indigo-500", screen: "bg-violet-500", api: "bg-teal-500", datamodel: "bg-amber-500", nfr: "bg-rose-500" }[graphSelectedNode.nodeType]
                    }`}>
                      {graphSelectedNode.nodeType}
                    </span>
                    <p className={`text-[10px] font-semibold mt-1 break-words ${isLight ? "text-slate-900" : "text-slate-100"}`}>
                      {graphSelectedNode.nodeType === "api"
                        ? graphSelectedNode.label.split(" ").slice(1).join(" ")
                        : graphSelectedNode.label}
                    </p>
                  </div>
                  <button onClick={() => setGraphSelectedNode(null)} className={`w-6 h-6 flex items-center justify-center rounded transition-colors ${isLight ? "text-slate-500 hover:text-slate-900 hover:bg-slate-100" : "text-slate-500 hover:text-slate-200 hover:bg-slate-700"}`}>✕</button>
                </div>
                <div className={`flex-1 overflow-y-auto p-4 text-[8px] space-y-2 ${isLight ? "text-slate-600" : "text-slate-400"}`}>
                  <p className={`text-[7px] italic ${isLight ? "text-slate-500" : "text-slate-600"}`}>Click a node in the graph to inspect its details here.</p>
                </div>
              </aside>
            )}
          </div>
        )}
      </div>

      {/* ── Legend (always visible) ───────────────────────────────────────── */}
      <div className={`traceability-legend shrink-0 border-t px-5 py-2 flex items-center gap-4 flex-wrap ${isLight ? "border-slate-200 bg-white" : "border-slate-800/60 bg-slate-900/60"}`}>
        {[
          { dot: "bg-indigo-500",  label: "Story" },
          { dot: "bg-violet-500",  label: "Screen" },
          { dot: "bg-teal-500",    label: "API Endpoint" },
          { dot: "bg-amber-500",   label: "Data Model" },
          { dot: "bg-rose-500",    label: "NFR Control" },
        ].map(({ dot, label }) => (
          <div key={label} className="flex items-center gap-1.5">
            <span className={`h-2 w-2 rounded-full ${dot}`} />
            <span className={`text-[7px] ${isLight ? "text-slate-600" : "text-slate-400"}`}>{label}</span>
          </div>
        ))}
        <span className={`ml-auto text-[7px] ${isLight ? "text-slate-600" : "text-slate-500"}`}>
          ● = linked · ○ = no artifacts
        </span>
      </div>
    </div>
  );
}
