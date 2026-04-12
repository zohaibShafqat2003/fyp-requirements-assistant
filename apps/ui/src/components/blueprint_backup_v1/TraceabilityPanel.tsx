// apps/ui/src/components/blueprint/TraceabilityPanel.tsx
"use client";

import { useCallback, useMemo, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  ReactFlow,
  Background,
  Controls,
  MiniMap,
  useNodesState,
  useEdgesState,
  BackgroundVariant,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";

import type { Node } from "@xyflow/react";
import type { BlueprintData, Story, ScreenSpec, ApiEndpoint, DataModelEntity, NfrControl } from "@/types/blueprint";
import type { TraceNodeData, TraceGraph } from "@/types/traceability";
import { buildTraceGraph, getJourneys } from "@/lib/buildTraceGraph";
import { TraceNodeComponent } from "./nodes/TraceNode";

// ── View modes ────────────────────────────────────────────────────────────────
type TraceView = "chain" | "coverage" | "graph";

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
  return (
    <div className={`rounded-xl border ${color} bg-slate-900/60 px-3.5 py-3 min-w-[180px] max-w-[220px] shrink-0`}>
      <div className="flex items-center gap-1.5 mb-1.5">
        <span className="text-sm">{icon}</span>
        <span className="text-[9px] font-bold uppercase tracking-widest text-slate-500">{type}</span>
        {badge && (
          <span className="ml-auto text-[8px] font-mono text-slate-600 truncate max-w-[80px]" title={badge}>{badge}</span>
        )}
      </div>
      <p className="text-xs font-semibold text-slate-100 leading-snug line-clamp-2" title={title}>{title}</p>
      {sub && <p className="text-[10px] text-slate-500 mt-0.5 truncate">{sub}</p>}
      {tags.length > 0 && (
        <div className="flex flex-wrap gap-1 mt-1.5">
          {tags.slice(0, 3).map(t => (
            <span key={t} className="text-[9px] bg-slate-800 border border-slate-700 text-slate-400 px-1.5 py-0.5 rounded-full">{t}</span>
          ))}
        </div>
      )}
    </div>
  );
}

// ── Coverage badge ────────────────────────────────────────────────────────────
function CovBadge({ ok, label }: { ok: boolean; label: string }) {
  return ok
    ? <span className="text-[9px] bg-emerald-900/50 border border-emerald-700/40 text-emerald-400 px-1.5 py-0.5 rounded font-medium">{label}</span>
    : <span className="text-[9px] bg-slate-800 border border-slate-700 text-slate-600 px-1.5 py-0.5 rounded font-medium">—</span>;
}

// ── Chain right panel: trace chain for a selected story ───────────────────────
function ChainPanel({ trace }: { trace: StoryTrace }) {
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
      <div className="rounded-xl border border-indigo-700/50 bg-indigo-950/30 px-5 py-4">
        <div className="flex items-start gap-3">
          <span className="text-2xl shrink-0">📖</span>
          <div className="min-w-0">
            <div className="flex items-center gap-2 flex-wrap mb-1">
              <span className="text-[9px] font-bold uppercase tracking-widest bg-indigo-600 text-white px-2 py-0.5 rounded">Story</span>
              {story.persona && (
                <span className="text-[9px] bg-indigo-900/60 border border-indigo-700/40 text-indigo-300 px-2 py-0.5 rounded-full">{story.persona}</span>
              )}
              {story.journey && (
                <span className="text-[9px] bg-slate-800 border border-slate-700 text-slate-400 px-2 py-0.5 rounded-full">{story.journey}</span>
              )}
            </div>
            <p className="text-sm font-bold text-slate-100">{story.title || story.id}</p>
            {story.story && (
              <p className="text-xs text-slate-400 mt-1 leading-relaxed italic">{story.story}</p>
            )}
          </div>
        </div>
      </div>

      {layerEmpty ? (
        <div className="flex flex-col items-center justify-center py-12 text-slate-600">
          <span className="text-3xl mb-2">🔗</span>
          <p className="text-sm font-medium text-slate-500">No linked artifacts found</p>
          <p className="text-xs mt-1 text-slate-600">This story has no screens, APIs, or models linked yet.</p>
        </div>
      ) : (
        <div className="space-y-6">
          {/* ── Layer 1: Screens ────────────────────────────── */}
          {screens.length > 0 && (
            <LayerRow icon="🖥️" label="Screens" color="border-violet-700/40" count={screens.length}>
              {screens.map(scr => (
                <ArtifactCard
                  key={scr.name}
                  color="border-violet-700/40"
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
            <LayerRow icon="🔗" label="API Endpoints" color="border-teal-700/40" count={apis.length}>
              {apis.map(ep => (
                <div
                  key={`${ep.method}__${ep.path}`}
                  className="rounded-xl border border-teal-700/40 bg-slate-900/60 px-3.5 py-3 min-w-[200px] max-w-[240px] shrink-0"
                >
                  <div className="flex items-center gap-1.5 mb-1.5">
                    <span className={`text-[9px] font-bold px-1.5 py-0.5 rounded ${METHOD_CLS[ep.method] ?? "bg-slate-700 text-slate-200"}`}>{ep.method}</span>
                    <span className="text-[9px] font-bold uppercase tracking-widest text-slate-500">API</span>
                    {ep.endpoint_id && (
                      <span className="ml-auto text-[8px] font-mono text-slate-600 truncate max-w-[80px]" title={ep.endpoint_id}>{ep.endpoint_id}</span>
                    )}
                  </div>
                  <p className="text-[11px] font-mono text-teal-300 break-all line-clamp-2" title={ep.path}>{ep.path}</p>
                  {ep.purpose && <p className="text-[10px] text-slate-500 mt-1 truncate">{ep.purpose}</p>}
                  {ep.authz.length > 0 && (
                    <div className="flex flex-wrap gap-1 mt-1.5">
                      {ep.authz.slice(0, 2).map(a => (
                        <span key={a} className="text-[9px] bg-teal-900/50 border border-teal-700/40 text-teal-400 px-1.5 py-0.5 rounded-full">{a}</span>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </LayerRow>
          )}

          {/* ── Layer 3: Data Models ────────────────────────── */}
          {models.length > 0 && (
            <LayerRow icon="🗃️" label="Data Models" color="border-amber-700/40" count={models.length}>
              {models.map(dm => (
                <ArtifactCard
                  key={dm.name}
                  color="border-amber-700/40"
                  icon="🗃️" type="Model"
                  title={dm.name}
                  sub={`${dm.fields?.length ?? 0} fields · keys: ${dm.key_fields.join(", ")}`}
                />
              ))}
            </LayerRow>
          )}

          {/* ── Layer 4: NFRs ────────────────────────────────── */}
          {nfrs.length > 0 && (
            <LayerRow icon="⚙️" label="NFR Controls" color="border-rose-700/40" count={nfrs.length}>
              {nfrs.map(nfr => (
                <ArtifactCard
                  key={nfr.category}
                  color="border-rose-700/40"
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
        <div className="rounded-xl border border-slate-700/50 bg-slate-900/40 px-4 py-4">
          <p className="text-[10px] font-bold uppercase tracking-widest text-slate-500 mb-2">
            Acceptance Criteria ({story.ac.length})
          </p>
          <ul className="space-y-1.5">
            {story.ac.map((ac, i) => (
              <li key={i} className="flex gap-2 text-xs text-slate-300 leading-relaxed">
                <span className="text-slate-600 shrink-0 tabular-nums">{i + 1}.</span>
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
  return (
    <div>
      <div className="flex items-center gap-2 mb-2.5">
        <span className="text-sm">{icon}</span>
        <span className="text-xs font-bold text-slate-400">{label}</span>
        <span className={`text-[9px] rounded-full px-2 py-0.5 border ${color} text-slate-400 font-mono`}>{count}</span>
        <div className="flex-1 h-px bg-slate-800/60" />
      </div>
      <div className="flex gap-3 overflow-x-auto pb-1 scrollbar-thin scrollbar-thumb-slate-700">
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
      <div className="px-5 py-3 border-b border-slate-800/60 bg-slate-900/40 shrink-0">
        <div className="grid grid-cols-3 gap-4">
          {([
            { label: "Screen Coverage", value: withScreen, pct: pct(withScreen), color: "bg-violet-500" },
            { label: "API Coverage",    value: withApi,    pct: pct(withApi),    color: "bg-teal-500"   },
            { label: "Model Coverage",  value: withModel,  pct: pct(withModel),  color: "bg-amber-500"  },
          ]).map(({ label, value, pct: p, color }) => (
            <div key={label} className="space-y-1.5">
              <div className="flex justify-between text-[11px]">
                <span className="text-slate-500">{label}</span>
                <span className="text-slate-300 font-semibold">{value}/{total} · {p}%</span>
              </div>
              <div className="h-1.5 rounded-full bg-slate-800 overflow-hidden">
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
        <table className="w-full text-xs">
          <thead className="sticky top-0 bg-slate-900/95 border-b border-slate-800 z-10">
            <tr>
              <th className="text-left px-4 py-2.5 text-[10px] font-bold uppercase tracking-wider text-slate-500 w-1/3">Story</th>
              <th className="text-left px-3 py-2.5 text-[10px] font-bold uppercase tracking-wider text-slate-500">Journey</th>
              <th className="text-center px-3 py-2.5 text-[10px] font-bold uppercase tracking-wider text-violet-500">Screen</th>
              <th className="text-center px-3 py-2.5 text-[10px] font-bold uppercase tracking-wider text-teal-500">APIs</th>
              <th className="text-center px-3 py-2.5 text-[10px] font-bold uppercase tracking-wider text-amber-500">Models</th>
              <th className="text-center px-3 py-2.5 text-[10px] font-bold uppercase tracking-wider text-rose-500">NFRs</th>
              <th className="text-left px-4 py-2.5 text-[10px] font-bold uppercase tracking-wider text-slate-500">Coverage</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map((t, i) => {
              const linked = [t.screens.length > 0, t.apis.length > 0, t.models.length > 0].filter(Boolean).length;
              const covPct = Math.round((linked / 3) * 100);
              return (
                <tr
                  key={t.story.id}
                  className={`border-b border-slate-800/40 hover:bg-slate-800/30 transition-colors ${i % 2 === 0 ? "" : "bg-slate-900/20"}`}
                >
                  <td className="px-4 py-2.5">
                    <p className="font-semibold text-slate-200 truncate max-w-xs" title={t.story.title || t.story.id}>
                      {t.story.title || t.story.id}
                    </p>
                    {t.story.persona && (
                      <p className="text-[10px] text-slate-600 mt-0.5">{t.story.persona}</p>
                    )}
                  </td>
                  <td className="px-3 py-2.5">
                    <span className="text-[10px] bg-slate-800 border border-slate-700 text-slate-400 px-1.5 py-0.5 rounded-full whitespace-nowrap">
                      {t.story.journey || "—"}
                    </span>
                  </td>
                  <td className="px-3 py-2.5 text-center">
                    <CovBadge ok={t.screens.length > 0} label={`✓ ${t.screens.length}`} />
                  </td>
                  <td className="px-3 py-2.5 text-center">
                    {t.apis.length > 0
                      ? <span className="text-[9px] bg-teal-900/50 border border-teal-700/40 text-teal-400 px-1.5 py-0.5 rounded font-medium">{t.apis.length}</span>
                      : <span className="text-[9px] text-slate-700">—</span>}
                  </td>
                  <td className="px-3 py-2.5 text-center">
                    {t.models.length > 0
                      ? <span className="text-[9px] bg-amber-900/50 border border-amber-700/40 text-amber-400 px-1.5 py-0.5 rounded font-medium">{t.models.length}</span>
                      : <span className="text-[9px] text-slate-700">—</span>}
                  </td>
                  <td className="px-3 py-2.5 text-center">
                    {t.nfrs.length > 0
                      ? <span className="text-[9px] bg-rose-900/50 border border-rose-700/40 text-rose-400 px-1.5 py-0.5 rounded font-medium">{t.nfrs.length}</span>
                      : <span className="text-[9px] text-slate-700">—</span>}
                  </td>
                  <td className="px-4 py-2.5">
                    <div className="flex items-center gap-2">
                      <div className="w-20 h-1.5 rounded-full bg-slate-800 overflow-hidden">
                        <div
                          className={`h-1.5 rounded-full transition-all ${covPct >= 80 ? "bg-emerald-500" : covPct >= 40 ? "bg-amber-500" : "bg-rose-500"}`}
                          style={{ width: `${covPct}%` }}
                        />
                      </div>
                      <span className="text-[10px] text-slate-500 font-mono">{covPct}%</span>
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

// ── Graph canvas ──────────────────────────────────────────────────────────────
const NODE_TYPES = { traceNode: TraceNodeComponent } as const;
const TYPE_COLORS: Record<string, string> = {
  story: "#6366f1", screen: "#7c3aed", api: "#0d9488",
  datamodel: "#d97706", nfr: "#e11d48",
};

function GraphCanvas({
  graph,
  onNodeClick,
}: {
  graph: TraceGraph;
  onNodeClick: (_e: React.MouseEvent, node: Node) => void;
}) {
  const [nodes, , onNodesChange] = useNodesState(graph.nodes);
  const [edges, , onEdgesChange] = useEdgesState(graph.edges);
  return (
    <ReactFlow
      nodes={nodes} edges={edges}
      onNodesChange={onNodesChange} onEdgesChange={onEdgesChange}
      onNodeClick={onNodeClick}
      nodeTypes={NODE_TYPES}
      fitView fitViewOptions={{ padding: 0.15 }}
      minZoom={0.03} maxZoom={2.5}
      proOptions={{ hideAttribution: true }}
      colorMode="dark"
    >
      <Background variant={BackgroundVariant.Dots} gap={24} size={1} color="#1e293b" />
      <Controls showInteractive={false} />
      <MiniMap
        nodeStrokeWidth={3} pannable zoomable
        nodeColor={n => TYPE_COLORS[(n.data as TraceNodeData).nodeType] ?? "#475569"}
      />
    </ReactFlow>
  );
}

// ── Main panel ────────────────────────────────────────────────────────────────
interface Props { data: BlueprintData; }

export function TraceabilityPanel({ data }: Props) {
  const [view, setView] = useState<TraceView>("chain");
  const [activeJourney, setActiveJourney] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [selectedStoryId, setSelectedStoryId] = useState<string | null>(null);

  // graph-only
  const [hideOrphans, setHideOrphans] = useState(true);
  const [graphSelectedNode, setGraphSelectedNode] = useState<TraceNodeData | null>(null);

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
    setGraphSelectedNode(prev => (prev?.label === d.label ? null : d));
  }, []);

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
    <div className="flex flex-col h-full overflow-hidden bg-slate-950 text-slate-100">

      {/* ── Toolbar ─────────────────────────────────────────────────────── */}
      <div className="shrink-0 border-b border-slate-800/60 bg-slate-900/70 px-5 py-3 flex items-center gap-3 flex-wrap">
        <h2 className="text-sm font-bold text-slate-100 shrink-0">Traceability</h2>

        {/* View toggle */}
        <div className="flex items-center rounded-lg bg-slate-800/60 border border-slate-700/40 p-0.5 gap-0.5 shrink-0">
          {([
            { id: "chain",    label: "Chain View",    icon: "⛓" },
            { id: "coverage", label: "Coverage",      icon: "📊" },
            { id: "graph",    label: "Graph",          icon: "🕸️" },
          ] as { id: TraceView; label: string; icon: string }[]).map(({ id, label, icon }) => (
            <button
              key={id}
              onClick={() => setView(id)}
              className={[
                "flex items-center gap-1.5 px-3 py-1 rounded-md text-xs font-semibold transition-all",
                view === id
                  ? "bg-indigo-600 text-white shadow-sm"
                  : "text-slate-400 hover:text-slate-200",
              ].join(" ")}
            >
              <span>{icon}</span> {label}
            </button>
          ))}
        </div>

        {/* Stats pills */}
        <div className="flex items-center gap-1.5 flex-wrap">
          {[
            { label: "Stories",  value: stats.stories,  color: "text-indigo-400" },
            { label: "Screens",  value: stats.screens,  color: "text-violet-400" },
            { label: "APIs",     value: stats.apis,     color: "text-teal-400"   },
            { label: "Models",   value: stats.models,   color: "text-amber-400"  },
            { label: "NFRs",     value: stats.nfrs,     color: "text-rose-400"   },
          ].map(({ label, value, color }, i) => (
            <span key={label} className="flex items-center gap-1 text-[11px]">
              {i > 0 && <span className="text-slate-700">·</span>}
              <span className={`font-bold ${color}`}>{value}</span>
              <span className="text-slate-600">{label}</span>
            </span>
          ))}
        </div>

        {/* Search */}
        <div className="relative shrink-0 ml-auto">
          <span className="absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-500 text-xs pointer-events-none">⌕</span>
          <input
            type="text"
            value={search}
            onChange={e => setSearch(e.target.value)}
            placeholder="Search stories…"
            className="pl-7 pr-7 py-1.5 rounded-lg bg-slate-800 border border-slate-700 text-xs text-slate-200 placeholder:text-slate-600 focus:outline-none focus:border-indigo-500 w-40 transition-colors"
          />
          {search && (
            <button onClick={() => setSearch("")} className="absolute right-2 top-1/2 -translate-y-1/2 text-slate-500 hover:text-slate-300 text-xs">✕</button>
          )}
        </div>

        {/* Graph-only: orphan toggle */}
        {view === "graph" && (
          <label className="flex items-center gap-1.5 text-[11px] text-slate-400 cursor-pointer select-none">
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
        <div className="shrink-0 border-b border-slate-800/40 bg-slate-950/60 px-5 py-2 flex items-center gap-2 overflow-x-auto scrollbar-none">
          <span className="text-[9px] font-bold uppercase tracking-widest text-slate-600 shrink-0">Journey</span>
          <button
            onClick={() => setActiveJourney(null)}
            className={`shrink-0 px-2.5 py-1 rounded-full text-[11px] font-medium transition-colors ${activeJourney === null ? "bg-indigo-600 text-white" : "bg-slate-800 text-slate-400 hover:bg-slate-700"}`}
          >
            All
          </button>
          {journeys.map(j => (
            <button
              key={j}
              onClick={() => setActiveJourney(j)}
              className={`shrink-0 px-2.5 py-1 rounded-full text-[11px] font-medium transition-colors whitespace-nowrap ${activeJourney === j ? "bg-indigo-600 text-white" : "bg-slate-800 text-slate-400 hover:bg-slate-700"}`}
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
          <>
            {/* Left: story list */}
            <div className="w-72 shrink-0 border-r border-slate-800/60 bg-slate-900/40 flex flex-col overflow-hidden">
              <div className="px-4 py-2.5 border-b border-slate-800/40 shrink-0">
                <p className="text-[10px] font-bold uppercase tracking-widest text-slate-500">
                  {filteredTraces.length} Stories
                </p>
              </div>
              <div className="flex-1 overflow-y-auto py-2">
                {byJourney.map(([journey, traces]) => (
                  <div key={journey} className="mb-1">
                    <div className="px-4 py-1.5">
                      <p className="text-[9px] font-black uppercase tracking-widest text-slate-600">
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
                            "w-full text-left px-4 py-2.5 transition-colors border-l-2",
                            isSelected
                              ? "bg-indigo-900/30 border-l-indigo-500"
                              : "border-l-transparent hover:bg-slate-800/40",
                          ].join(" ")}
                        >
                          <div className="flex items-start gap-2 min-w-0">
                            <span className={`shrink-0 mt-0.5 h-1.5 w-1.5 rounded-full ${hasCov ? "bg-emerald-500" : "bg-slate-700"}`} />
                            <div className="min-w-0">
                              <p className={`text-xs font-semibold leading-tight truncate ${isSelected ? "text-indigo-200" : "text-slate-300"}`}>
                                {t.story.title || t.story.id}
                              </p>
                              <p className="text-[10px] text-slate-600 mt-0.5 truncate">{t.story.persona}</p>
                              <div className="flex items-center gap-1.5 mt-1">
                                {t.screens.length > 0 && <span className="text-[9px] text-violet-500">{t.screens.length} scr</span>}
                                {t.apis.length > 0 && <span className="text-[9px] text-teal-500">{t.apis.length} api</span>}
                                {t.models.length > 0 && <span className="text-[9px] text-amber-500">{t.models.length} mdl</span>}
                                {t.nfrs.length > 0 && <span className="text-[9px] text-rose-500">{t.nfrs.length} nfr</span>}
                              </div>
                            </div>
                          </div>
                        </button>
                      );
                    })}
                  </div>
                ))}
                {filteredTraces.length === 0 && (
                  <p className="text-xs text-slate-600 italic px-4 py-4">No stories match the filter.</p>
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
                    <span className="text-4xl mb-3">⛓️</span>
                    <p className="text-sm font-medium">Select a story</p>
                    <p className="text-xs mt-1">Choose a story on the left to see its full trace chain.</p>
                  </div>
                )}
              </AnimatePresence>
            </div>
          </>
        )}

        {/* ── Coverage View ───────────────────────────────────────────────── */}
        {view === "coverage" && (
          <CoverageView traces={filteredTraces} activeJourney={activeJourney} />
        )}

        {/* ── Graph View ──────────────────────────────────────────────────── */}
        {view === "graph" && (
          <>
            <div
              className="flex-1 bg-slate-950"
              key={`${activeJourney ?? "__all__"}_${hideOrphans}_${search}`}
            >
              {graph.nodes.length > 0 ? (
                <GraphCanvas graph={graph} onNodeClick={onGraphNodeClick} />
              ) : (
                <div className="flex flex-col items-center justify-center h-full text-slate-600">
                  <span className="text-4xl mb-3">🕸️</span>
                  <p className="text-sm font-medium">No connected nodes</p>
                  <p className="text-xs mt-1 text-center max-w-xs">
                    {activeJourney
                      ? `No connected nodes for "${activeJourney}". Try "All" or disable "Connected only".`
                      : "No traceability data found."}
                  </p>
                </div>
              )}
            </div>

            {/* Graph detail drawer */}
            {graphSelectedNode && (
              <aside className="w-80 shrink-0 border-l border-slate-800 bg-slate-900 flex flex-col overflow-hidden">
                <div className="flex items-center justify-between px-4 py-3 border-b border-slate-800">
                  <div>
                    <span className={`text-[9px] font-bold uppercase px-2 py-0.5 rounded text-white ${
                      { story: "bg-indigo-500", screen: "bg-violet-500", api: "bg-teal-500", datamodel: "bg-amber-500", nfr: "bg-rose-500" }[graphSelectedNode.nodeType]
                    }`}>
                      {graphSelectedNode.nodeType}
                    </span>
                    <p className="text-sm font-semibold text-slate-100 mt-1 break-words">
                      {graphSelectedNode.nodeType === "api"
                        ? graphSelectedNode.label.split(" ").slice(1).join(" ")
                        : graphSelectedNode.label}
                    </p>
                  </div>
                  <button onClick={() => setGraphSelectedNode(null)} className="text-slate-500 hover:text-slate-200 w-6 h-6 flex items-center justify-center rounded hover:bg-slate-700 transition-colors">✕</button>
                </div>
                <div className="flex-1 overflow-y-auto p-4 text-xs text-slate-400 space-y-2">
                  <p className="text-[10px] text-slate-600 italic">Click a node in the graph to inspect its details here.</p>
                </div>
              </aside>
            )}
          </>
        )}
      </div>

      {/* ── Legend (always visible) ───────────────────────────────────────── */}
      <div className="shrink-0 border-t border-slate-800/60 bg-slate-900/60 px-5 py-2 flex items-center gap-4 flex-wrap">
        {[
          { dot: "bg-indigo-500",  label: "Story" },
          { dot: "bg-violet-500",  label: "Screen" },
          { dot: "bg-teal-500",    label: "API Endpoint" },
          { dot: "bg-amber-500",   label: "Data Model" },
          { dot: "bg-rose-500",    label: "NFR Control" },
        ].map(({ dot, label }) => (
          <div key={label} className="flex items-center gap-1.5">
            <span className={`h-2 w-2 rounded-full ${dot}`} />
            <span className="text-[10px] text-slate-500">{label}</span>
          </div>
        ))}
        <span className="ml-auto text-[10px] text-slate-700">
          ● = linked · ○ = no artifacts
        </span>
      </div>
    </div>
  );
}
