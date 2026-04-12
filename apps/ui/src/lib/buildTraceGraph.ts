// apps/ui/src/lib/buildTraceGraph.ts
import dagre from "@dagrejs/dagre";
import type { Edge } from "@xyflow/react";
import type { BlueprintData } from "@/types/blueprint";
import type { TraceGraph, TraceNode } from "@/types/traceability";

// ── Constants ────────────────────────────────────────────────────────────────

const NODE_W = 340;
const NODE_H = 160;

// ── Helpers ──────────────────────────────────────────────────────────────────

/** Lowercase + trim + strip trailing slash for fuzzy matching */
function norm(s: string): string {
  return s.trim().toLowerCase().replace(/\/$/, "");
}

const STOP = new Set([
  "and", "or", "the", "a", "an", "of", "in", "for", "to", "by", "with",
  "management", "handling", "processing", "sync", "reconciliation",
  "scheduling", "ordering", "reporting", "filtering", "deployment",
  "resilience", "scalability",
]);

/**
 * Heuristic: does this screen's journey suggest it uses this API resource?
 * Used as fallback when UIContracts are absent.
 *
 * Strategy:
 *  1. Extract meaningful tokens from journey name (split on "_", drop stopwords).
 *  2. Extract tokens from resource (split on "-").
 *  3. Match if any journey token starts with any resource token or vice-versa.
 *  4. Also extract keywords from the screen's PascalCase name.
 */
function screenMatchesResource(
  screenName: string,
  journey: string,
  resource: string,
): boolean {
  const res = resource.toLowerCase();
  if (!res) return false;

  const resTokens = res.split("-").filter(Boolean);

  // Journey tokens
  const jTokens = journey
    .split("_")
    .filter((t) => t.length > 2 && !STOP.has(t));

  // Screen name tokens (split PascalCase, drop "Screen", short words)
  const scrTokens = screenName
    .replace(/([A-Z])/g, " $1")
    .trim()
    .toLowerCase()
    .split(/\s+/)
    .filter((t) => t.length > 3 && t !== "screen");

  const allTerms = [...jTokens, ...scrTokens];

  return allTerms.some((term) =>
    resTokens.some(
      (rt) => term.startsWith(rt) || rt.startsWith(term) || res.includes(term),
    ),
  );
}

/** Create a styled smoothstep edge */
function mkEdge(
  source: string,
  target: string,
  color: string,
  opts?: { dash?: boolean; width?: number; opacity?: number },
): Edge {
  const { dash = false, width = 1.5, opacity = 0.55 } = opts ?? {};
  return {
    id: `e__${source}__${target}`,
    source,
    target,
    type: "smoothstep",
    animated: true,
    style: {
      stroke: color,
      strokeWidth: width,
      opacity,
      ...(dash ? { strokeDasharray: "6 4" } : {}),
    },
  };
}

// ── Dagre auto-layout (Wide TB) ──────────────────────────────────────────

function layoutGraph(nodes: TraceNode[], edges: Edge[]): TraceNode[] {
  if (nodes.length === 0) return [];

  const g = new dagre.graphlib.Graph();
  g.setDefaultEdgeLabel(() => ({}));

  // Using TB (Top-to-Bottom) with massive NODESEP (horizontal spacing)
  // this results in a wide "landscape" graph which feels more horizontal 
  // on a standard monitor than a tall LR column stack.
  g.setGraph({
    rankdir: "TB",       
    ranksep: 500,        // Huge vertical gaps between layers
    nodesep: 400,        // Huge horizontal gaps between nodes in a layer
    marginx: 200,
    marginy: 200,
    ranker: "network-simplex",
  });

  // Stratify by type: Stories (Top) -> Screens -> APIs -> Models -> NFRs (Bottom)
  const TYPE_MAP: Record<string, number> = {
    story: 0,
    screen: 1,
    api: 2,
    datamodel: 3,
    nfr: 4,
  };

  for (const n of nodes) {
    g.setNode(n.id, { 
      width: NODE_W, 
      height: NODE_H,
      rank: TYPE_MAP[n.data?.nodeType as string] ?? 0
    });
  }

  for (const e of edges) {
    if (g.hasNode(e.source) && g.hasNode(e.target)) {
      g.setEdge(e.source, e.target);
    }
  }

  dagre.layout(g);

  const positioned: TraceNode[] = [];
  const overflow: TraceNode[] = [];

  for (const n of nodes) {
    const pos = g.node(n.id);
    if (pos && Number.isFinite(pos.x) && Number.isFinite(pos.y)) {
      positioned.push({
        ...n,
        position: { 
          x: pos.x - NODE_W / 2, 
          y: pos.y - NODE_H / 2 
        },
      });
    } else {
      overflow.push(n);
    }
  }

  // Position overflow nodes (orphans) in a neat separate block
  const maxY = Math.max(...positioned.map(n => n.position.y)) + NODE_H + 400;
  const COLS = 5; 
  overflow.forEach((n, i) => {
    positioned.push({
      ...n,
      position: {
        x: (i % COLS) * (NODE_W + 100),
        y: maxY + Math.floor(i / COLS) * (NODE_H + 80),
      },
    });
  });

  return positioned;
}

// ── Public: extract unique journeys from stories ─────────────────────────────

export function getJourneys(data: BlueprintData): string[] {
  const set = new Set<string>();
  for (const s of data.stories) if (s.journey) set.add(s.journey);
  return Array.from(set).sort();
}

// ── Public: build options ────────────────────────────────────────────────────

export interface BuildOptions {
  /** Filter the graph to a single journey (story.journey value) */
  journey?: string;
  /** When true, remove nodes that have zero edges */
  hideOrphans?: boolean;
  /** Case-insensitive substring search — only include nodes whose label matches */
  search?: string;
}

// ── Public: build the trace graph ────────────────────────────────────────────

export function buildTraceGraph(
  data: BlueprintData,
  options?: BuildOptions,
): TraceGraph {
  const { journey, hideOrphans = false, search } = options ?? {};
  const searchLower = search?.trim().toLowerCase() ?? "";

  const nodes: TraceNode[] = [];
  const edges: Edge[] = [];

  // === 1. Stories ============================================================

  const storiesBase = journey
    ? data.stories.filter((s) => s.journey === journey)
    : data.stories;
  const stories = searchLower
    ? storiesBase.filter(
        (s) =>
          (s.title ?? s.id).toLowerCase().includes(searchLower) ||
          s.id.toLowerCase().includes(searchLower) ||
          (s.persona ?? "").toLowerCase().includes(searchLower),
      )
    : storiesBase;
  const storyIdSet = new Set(stories.map((s) => s.id));

  for (const s of stories) {
    nodes.push({
      id: s.id,
      type: "traceNode",
      position: { x: 0, y: 0 },
      data: {
        nodeType: "story",
        label: s.title || s.id,
        persona: s.persona,
        journey: s.journey,
        storyText: s.story,
        acceptanceCriteria: s.ac ?? [],
        flow: s.flow ?? [],
      },
    });
  }

  // === 2. Screens ============================================================

  const allScreens = data.uiuxPack?.screens ?? [];
  const uiContracts = data.devPlan?.ui_contracts ?? [];

  // Determine which screens connect to in-scope stories
  const linkedScreenNames = new Set<string>();
  for (const uc of uiContracts) {
    if ((uc.derived_from_story_ids ?? []).some((id) => storyIdSet.has(id))) {
      linkedScreenNames.add(norm(uc.screen_name));
    }
  }
  for (const scr of allScreens) {
    if ((scr.derived_from_story_ids ?? []).some((id) => storyIdSet.has(id))) {
      linkedScreenNames.add(norm(scr.name));
    }
  }

  const screens = journey
    ? allScreens.filter((s) => linkedScreenNames.has(norm(s.name)))
    : allScreens;

  const screenNodeId = new Map<string, string>(); // norm(name) -> nodeId
  for (const scr of screens) {
    const nid = `screen__${scr.name}`;
    screenNodeId.set(norm(scr.name), nid);
    nodes.push({
      id: nid,
      type: "traceNode",
      position: { x: 0, y: 0 },
      data: {
        nodeType: "screen",
        label: scr.name,
        purpose: scr.purpose,
        journey: scr.journey,
        componentCount: scr.components?.length ?? 0,
        components: scr.components ?? [],
        permissions: scr.permissions_required ?? [],
        domain: data.meta.domain ?? undefined,
      },
    });
  }

  // === 3. Story --> Screen edges =============================================

  // Primary source: UIContract.derived_from_story_ids
  for (const uc of uiContracts) {
    const sid = screenNodeId.get(norm(uc.screen_name));
    if (!sid) continue;
    for (const storyId of uc.derived_from_story_ids ?? []) {
      if (storyIdSet.has(storyId)) {
        edges.push(mkEdge(storyId, sid, "#818cf8"));
      }
    }
  }
  // Supplement 1: screen.derived_from_story_ids
  for (const scr of screens) {
    const sid = screenNodeId.get(norm(scr.name));
    if (!sid) continue;
    for (const storyId of scr.derived_from_story_ids ?? []) {
      if (storyIdSet.has(storyId)) {
        edges.push(mkEdge(storyId, sid, "#818cf8"));
      }
    }
  }
  // Supplement 2 (Aggressive Fallback): Link stories to screens in the same journey if no explicit link exists
  for (const story of stories) {
    const hasScreenLink = edges.some(e => e.source === story.id && e.target.startsWith("screen__"));
    if (!hasScreenLink && story.journey) {
      for (const scr of screens) {
        if (norm(scr.journey ?? "") === norm(story.journey)) {
          const sid = screenNodeId.get(norm(scr.name));
          if (sid) edges.push(mkEdge(story.id, sid, "#4f46e5", { dash: true, opacity: 0.3 }));
        }
      }
    }
  }

  // === 4. API Endpoints ======================================================

  const allEndpoints = data.devPlan?.api_endpoints ?? [];

  // Index by normalised path for fuzzy matching
  const epByPath = new Map<string, (typeof allEndpoints)[number][]>();
  for (const ep of allEndpoints) {
    const k = norm(ep.path);
    if (!epByPath.has(k)) epByPath.set(k, []);
    epByPath.get(k)!.push(ep);
  }

  // Index screens by their story journey for heuristic matching
  const storyById = new Map(stories.map((s) => [s.id, s]));

  // Collect (screenNid → screen) for heuristic fallback
  const screenByNid = new Map<string, (typeof screens)[number]>();
  for (const scr of screens) {
    const nid = screenNodeId.get(norm(scr.name));
    if (nid) screenByNid.set(nid, scr);
  }

  // Track which API keys are reachable (for journey-filtered mode)
  const reachableApiKeys = new Set<string>();

  // --- Pass A: UIContracts (exact, high-fidelity) ---
  for (const uc of uiContracts) {
    const screenNid = screenNodeId.get(norm(uc.screen_name));

    for (const call of uc.api_calls ?? []) {
      const candidates = epByPath.get(norm(call.path)) ?? [];
      const m = call.method?.toUpperCase();
      const ep =
        candidates.find((e) => !m || e.method === m) ?? candidates[0];
      if (!ep) continue;

      const apiKey = `${ep.method}__${ep.path}`;
      reachableApiKeys.add(apiKey);

      if (screenNid) {
        edges.push(mkEdge(screenNid, `api__${apiKey}`, "#a78bfa"));
      } else {
        for (const storyId of uc.derived_from_story_ids ?? []) {
          if (storyIdSet.has(storyId)) {
            edges.push(
              mkEdge(storyId, `api__${apiKey}`, "#818cf8", { dash: true }),
            );
          }
        }
      }
    }
  }

  // --- Pass B: Direct API -> Story IDs ---
  for (const ep of allEndpoints) {
    const apiKey = `${ep.method}__${ep.path}`;
    for (const storyId of ep.derived_from_story_ids ?? []) {
      if (storyIdSet.has(storyId)) {
        reachableApiKeys.add(apiKey);
        edges.push(mkEdge(storyId, `api__${apiKey}`, "#2dd4bf", { dash: true, width: 2 }));
      }
    }
  }

  // --- Pass C: Journey/name heuristic (fallback when UIContracts absent) ---
  if (uiContracts.length === 0) {
    for (const [screenNid, scr] of screenByNid) {
      // Get all journeys for this screen (from its stories)
      const screenJourneys = (scr.derived_from_story_ids ?? [])
        .map((id) => storyById.get(id)?.journey)
        .filter((j): j is string => Boolean(j));

      const scrJourney = scr.journey ?? screenJourneys[0] ?? "";

      for (const ep of allEndpoints) {
        if (!ep.resource) continue;
        if (screenMatchesResource(scr.name, scrJourney, ep.resource)) {
          const apiKey = `${ep.method}__${ep.path}`;
          reachableApiKeys.add(apiKey);
          edges.push(mkEdge(screenNid, `api__${apiKey}`, "#a78bfa", { opacity: 0.45 }));
        }
      }
    }
  }

  // --- Pass D (Aggressive Fallback): Link stories directly to APIs by Resource/Journey matching ---
  for (const story of stories) {
    const hasApiLink = edges.some(e => e.source === story.id && e.target.startsWith("api__"));
    if (!hasApiLink && story.journey) {
      for (const ep of allEndpoints) {
        if (ep.resource && (
          norm(story.journey).includes(norm(ep.resource)) || 
          norm(ep.resource).includes(norm(story.journey))
        )) {
          const apiKey = `${ep.method}__${ep.path}`;
          reachableApiKeys.add(apiKey);
          edges.push(mkEdge(story.id, `api__${apiKey}`, "#2dd4bf", { dash: true, opacity: 0.25 }));
        }
      }
    }
  }

  // Which endpoints to render (all if no journey filter; reachable subset otherwise)
  const endpoints =
    journey && reachableApiKeys.size > 0
      ? allEndpoints.filter((ep) =>
          reachableApiKeys.has(`${ep.method}__${ep.path}`),
        )
      : allEndpoints;

  for (const ep of endpoints) {
    nodes.push({
      id: `api__${ep.method}__${ep.path}`,
      type: "traceNode",
      position: { x: 0, y: 0 },
      data: {
        nodeType: "api",
        label: `${ep.method} ${ep.path}`,
        method: ep.method,
        purpose: ep.purpose,
        resource: ep.resource ?? "",
        authz: ep.authz ?? [],
        requestSchema: ep.request_schema ?? {},
      },
    });
  }

  // === 5. Data Models ========================================================

  const allDataModels = data.devPlan?.data_models ?? [];
  const dmByName = new Map(allDataModels.map((dm) => [norm(dm.name), dm]));
  const reachableDmNames = new Set<string>();

  for (const ep of endpoints) {
    if (ep.resource) {
      const dm = dmByName.get(norm(ep.resource));
      if (dm) {
        reachableDmNames.add(dm.name);
        edges.push(
          mkEdge(`api__${ep.method}__${ep.path}`, `dm__${dm.name}`, "#fbbf24"),
        );
      }
    }
  }
  
  // Direct Story -> Data Model fallback
  for (const story of stories) {
    for (const dm of allDataModels) {
      if (norm(story.journey).includes(norm(dm.name)) || story.entities?.includes(dm.name)) {
        reachableDmNames.add(dm.name);
        edges.push(mkEdge(story.id, `dm__${dm.name}`, "#d97706", { dash: true, opacity: 0.2 }));
      }
    }
  }

  const dataModels = journey
    ? allDataModels.filter((dm) => reachableDmNames.has(dm.name))
    : allDataModels;

  for (const dm of dataModels) {
    nodes.push({
      id: `dm__${dm.name}`,
      type: "traceNode",
      position: { x: 0, y: 0 },
      data: {
        nodeType: "datamodel",
        label: dm.name,
        fieldCount: dm.fields?.length ?? 0,
        keyFields: dm.key_fields ?? [],
        fields: (dm.fields ?? []).map((f) => ({ name: f.name, type: f.type ?? "string" })),
      },
    });
  }

  // DataModel --> DataModel relation edges
  const dmNodeIds = new Set(dataModels.map((dm) => `dm__${dm.name}`));
  for (const dm of dataModels) {
    for (const rel of dm.relations ?? []) {
      const target = dmByName.get(norm(rel.target));
      if (target && dmNodeIds.has(`dm__${target.name}`)) {
        edges.push(
          mkEdge(`dm__${dm.name}`, `dm__${target.name}`, "#fbbf24", {
            dash: true,
            opacity: 0.3,
          }),
        );
      }
    }
  }

  // === 6. NFR Controls =======================================================

  const nfrControls = data.devPlan?.nfr_controls ?? [];
  const seenNfr = new Set<string>();

  for (const ctrl of nfrControls) {
    const nid = `nfr__${ctrl.category.toLowerCase()}`;
    if (seenNfr.has(nid)) continue;
    seenNfr.add(nid);
    nodes.push({
      id: nid,
      type: "traceNode",
      position: { x: 0, y: 0 },
      data: {
        nodeType: "nfr",
        label:
          ctrl.category.charAt(0).toUpperCase() + ctrl.category.slice(1),
        requirement: ctrl.requirement,
        controlCount: ctrl.controls?.length ?? 0,
        controls: ctrl.controls ?? [],
      },
    });
  }

  // Story --> NFR edges (Category match)
  for (const s of stories) {
    // 1. Direct ID link
    for (const ref of s.linked_nfr_ids ?? []) {
      const parts = ref.split("-");
      if (parts.length < 2) continue;
      const nid = `nfr__${parts[1].toLowerCase()}`;
      if (seenNfr.has(nid)) {
        edges.push(
          mkEdge(s.id, nid, "#fb7185", { dash: true, width: 1.5, opacity: 0.5 }),
        );
      }
    }

    // 2. Fallback: Category Keyword match in story text
    for (const ctrl of nfrControls) {
      const cat = ctrl.category.toLowerCase();
      const nid = `nfr__${cat}`;
      if (seenNfr.has(nid) && s.story.toLowerCase().includes(cat)) {
        edges.push(
          mkEdge(s.id, nid, "#fb7185", { dash: true, width: 1, opacity: 0.3 }),
        );
      }
    }
  }

  // === 7. Deduplicate edges ==================================================

  const seen = new Set<string>();
  const uniqEdges = edges.filter((e) => {
    const k = `${e.source}->${e.target}`;
    if (seen.has(k)) return false;
    seen.add(k);
    return true;
  });

  // === 8. Remove orphan nodes (optional) =====================================

  let finalNodes = nodes;
  if (hideOrphans) {
    const connected = new Set<string>();
    for (const e of uniqEdges) {
      connected.add(e.source);
      connected.add(e.target);
    }
    finalNodes = nodes.filter((n) => connected.has(n.id));
  }

  // === 9. Layout =============================================================

  return { nodes: layoutGraph(finalNodes, uniqEdges), edges: uniqEdges };
}
