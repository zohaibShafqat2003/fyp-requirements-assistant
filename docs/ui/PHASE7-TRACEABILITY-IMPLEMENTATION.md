# Phase 7 — Traceability Blueprint Visualizer

> **Date**: March 2, 2026  
> **Target**: `apps/ui` (Next.js 16, React 19, Tailwind v4)  
> **Branch**: `agent-completion`  
> **Status**: Phases 1–6 complete. Phase 7 adds the interactive traceability graph panel.

---

## Table of Contents

1. [Goal & Visual Design](#1-goal--visual-design)
2. [Data Model — How the Links Form](#2-data-model--how-the-links-form)
3. [Dependencies to Install](#3-dependencies-to-install)
4. [TypeScript Types](#4-typescript-types)
5. [Graph Data Builder](#5-graph-data-builder)
6. [Custom Node Components](#6-custom-node-components)
   - [StoryNode](#storynode)
   - [ScreenNode](#screennode)
   - [ApiNode](#apinode)
   - [DataModelNode](#datamodelnode)
   - [NfrNode](#nfrnode)
7. [TraceabilityPanel Component](#7-traceabilitypanel-component)
8. [Legend Component](#8-legendcomponent)
9. [Extend ModuleId Type](#9-extend-moduleid-type)
10. [Wire into BlueprintClient.tsx](#10-wire-into-blueprintclienttsx)
11. [Wire into BlueprintSidebar.tsx](#11-wire-into-blueprintsidebartsx)
12. [Completion Checklist](#12-completion-checklist)

---

## 1. Goal & Visual Design

Render an **interactive left-to-right directed graph** that lets users trace a requirement from its origin (User Story) through the full stack:

```
[Story] ──► [Screen / UI] ──► [API Endpoint] ──► [Data Model]
   └─────────────────────────────────────────────► [NFR Control]
```

**Node colours:**

| Column | Node Type | Colour | Data Source |
|--------|-----------|--------|-------------|
| 1 | Story | Indigo `#6366f1` | `state.stories[]` |
| 2 | Screen | Violet `#7c3aed` | `state.uiux_pack.screens[]` |
| 3 | API Endpoint | Teal `#0d9488` | `state.dev_plan.api_endpoints[]` |
| 4 | Data Model | Amber `#d97706` | `state.dev_plan.data_models[]` |
| 5 | NFR Control | Rose `#e11d48` | `state.dev_plan.nfr_controls[]` |

**Interactions:**
- Click any node → right-side detail drawer slides in
- Hover node → connected nodes highlight (dimming others)
- Mini-map (bottom-right) for large graphs
- Controls: fit-view, zoom in/out, horizontal layout toggle

**Technology**: `@xyflow/react` (React Flow v12) with `@dagrejs/dagre` for automatic layout.  
Both are lightweight, MIT licensed, and work with React 19 server/client model.

---

## 2. Data Model — How the Links Form

All edge derivation is done **client-side** from the data already in `BlueprintData`:

### Story → Screen
`ScreenSpec.derived_from_story_ids[]` lists the story IDs that drove each screen.

```
screens.forEach(screen =>
  screen.derived_from_story_ids.forEach(sid =>
    edge: sid → screen.name
  )
)
```

### Story → NFR
`Story.linked_nfr_ids[]` lists NFR identifiers. These are matched to `NfrControl.category`
(NFR IDs follow the pattern `nfr-{category}-{n}`, e.g. `nfr-security-001` → category `security`).

```
stories.forEach(story =>
  story.linked_nfr_ids.forEach(nfrId =>
    const category = nfrId.split("-")[1]   // "nfr-security-001" → "security"
    edge: story.id → nfr_{category}
  )
)
```

### Screen → API Endpoint
`UIContract` links screens to API calls.  
`UIContract.derived_from_story_ids` shows which stories use those APIs.  
`UIContract.api_calls[].path` identifies the endpoint.

```
uiContracts.forEach(uc =>
  uc.api_calls.forEach(call =>
    edge: uc.screen_name → call.path
  )
)
```

### API Endpoint → Data Model
`ApiEndpoint.resource` names the data model that endpoint operates on
(e.g. `resource: "Patient"` → `DataModelEntity.name === "Patient"`).

```
apiEndpoints.forEach(ep =>
  if (ep.resource && dataModelNames.has(ep.resource))
    edge: ep.path → ep.resource
)
```

---

## 3. Dependencies to Install

```bash
# in apps/ui/
pnpm add @xyflow/react @dagrejs/dagre
pnpm add -D @types/dagre
```

> **React Flow v12 (`@xyflow/react`)** supports React 19 and Next.js App Router with `"use client"`.  
> **Dagre** provides the directed-graph auto-layout algorithm (left-to-right, rank-based).

---

## 4. TypeScript Types

**File**: `apps/ui/src/types/traceability.ts`

```typescript
// apps/ui/src/types/traceability.ts
import type { Node, Edge } from "@xyflow/react";

// ── Node payload types ─────────────────────────────────────────────────────────

export type StoryNodeData = {
  label: string;       // story.id
  persona: string;
  journey: string;
  storyText: string;
};

export type ScreenNodeData = {
  label: string;       // screen.name
  purpose: string;
  journey: string | null;
  componentCount: number;
};

export type ApiNodeData = {
  label: string;       // endpoint.path
  method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  purpose: string;
  resource: string;
};

export type DataModelNodeData = {
  label: string;       // entity.name
  fieldCount: number;
  keyFields: string[];
};

export type NfrNodeData = {
  label: string;       // nfrControl.category (capitalised)
  requirement: string;
  controlCount: number;
};

export type TraceNodeData =
  | ({ nodeType: "story" }     & StoryNodeData)
  | ({ nodeType: "screen" }    & ScreenNodeData)
  | ({ nodeType: "api" }       & ApiNodeData)
  | ({ nodeType: "datamodel" } & DataModelNodeData)
  | ({ nodeType: "nfr" }       & NfrNodeData);

// React Flow typed node and edge aliases
export type TraceNode = Node<TraceNodeData, "traceNode">;
export type TraceEdge = Edge;

export interface TraceGraph {
  nodes: TraceNode[];
  edges: TraceEdge[];
}
```

---

## 5. Graph Data Builder

**File**: `apps/ui/src/lib/buildTraceGraph.ts`

This is a **pure function** — no React, no side effects. It converts `BlueprintData` into a
positioned `{ nodes, edges }` object using Dagre layout.

```typescript
// apps/ui/src/lib/buildTraceGraph.ts
import dagre from "@dagrejs/dagre";
import type { BlueprintData } from "@/types/blueprint";
import type { TraceGraph, TraceNode, TraceEdge } from "@/types/traceability";

// Node dimensions (used by Dagre + React Flow)
const NODE_W = 200;
const NODE_H = 72;

// Dagre layout: left-to-right, generous spacing
function layoutGraph(
  nodes: TraceNode[],
  edges: TraceEdge[]
): TraceNode[] {
  const g = new dagre.graphlib.Graph();
  g.setDefaultEdgeLabel(() => ({}));
  g.setGraph({ rankdir: "LR", ranksep: 140, nodesep: 52 });

  nodes.forEach((n) => g.setNode(n.id, { width: NODE_W, height: NODE_H }));
  edges.forEach((e) => g.setEdge(e.source, e.target));

  dagre.layout(g);

  return nodes.map((n) => {
    const pos = g.node(n.id);
    return {
      ...n,
      position: {
        x: pos.x - NODE_W / 2,
        y: pos.y - NODE_H / 2,
      },
    };
  });
}

export function buildTraceGraph(data: BlueprintData): TraceGraph {
  const rawNodes: TraceNode[] = [];
  const edges: TraceEdge[] = [];

  // ── Story nodes ──────────────────────────────────────────────────────────────
  for (const story of data.stories) {
    rawNodes.push({
      id: story.id,
      type: "traceNode",
      position: { x: 0, y: 0 }, // overwritten by dagre
      data: {
        nodeType: "story",
        label: story.id,
        persona: story.persona,
        journey: story.journey,
        storyText: story.story,
      },
    });
  }

  // ── Screen nodes + Story → Screen edges ─────────────────────────────────────
  const screens = data.uiuxPack?.screens ?? [];
  for (const screen of screens) {
    const screenId = `screen_${screen.name}`;
    rawNodes.push({
      id: screenId,
      type: "traceNode",
      position: { x: 0, y: 0 },
      data: {
        nodeType: "screen",
        label: screen.name,
        purpose: screen.purpose,
        journey: screen.journey,
        componentCount: screen.components.length,
      },
    });

    for (const sid of screen.derived_from_story_ids) {
      if (data.stories.find((s) => s.id === sid)) {
        edges.push({
          id: `e_${sid}_${screenId}`,
          source: sid,
          target: screenId,
          type: "smoothstep",
          animated: false,
          style: { stroke: "#6366f1", strokeWidth: 1.5, opacity: 0.6 },
        });
      }
    }
  }

  // ── API nodes + Screen → API edges ──────────────────────────────────────────
  const endpoints = data.devPlan?.api_endpoints ?? [];
  const uiContracts = data.devPlan?.ui_contracts ?? [];

  for (const ep of endpoints) {
    const apiId = `api_${ep.method}_${ep.path}`;
    rawNodes.push({
      id: apiId,
      type: "traceNode",
      position: { x: 0, y: 0 },
      data: {
        nodeType: "api",
        label: `${ep.method} ${ep.path}`,
        method: ep.method,
        purpose: ep.purpose,
        resource: ep.resource ?? "",
      },
    });
  }

  for (const uc of uiContracts) {
    const screenId = `screen_${uc.screen_name}`;
    // Only add edge if the screen node exists
    if (!rawNodes.find((n) => n.id === screenId)) continue;

    for (const call of uc.api_calls) {
      // Match call.path + call.method to an endpoint
      const ep = endpoints.find(
        (e) =>
          e.path === call.path &&
          (call.method
            ? e.method === call.method.toUpperCase()
            : true)
      );
      if (!ep) continue;
      const apiId = `api_${ep.method}_${ep.path}`;
      edges.push({
        id: `e_${screenId}_${apiId}`,
        source: screenId,
        target: apiId,
        type: "smoothstep",
        animated: false,
        style: { stroke: "#7c3aed", strokeWidth: 1.5, opacity: 0.6 },
      });
    }
  }

  // ── Data Model nodes + API → DataModel edges ─────────────────────────────────
  const dataModels = data.devPlan?.data_models ?? [];
  const dataModelNames = new Set(dataModels.map((m) => m.name));

  for (const entity of dataModels) {
    rawNodes.push({
      id: `dm_${entity.name}`,
      type: "traceNode",
      position: { x: 0, y: 0 },
      data: {
        nodeType: "datamodel",
        label: entity.name,
        fieldCount: entity.fields.length,
        keyFields: entity.key_fields,
      },
    });
  }

  for (const ep of endpoints) {
    if (ep.resource && dataModelNames.has(ep.resource)) {
      const apiId = `api_${ep.method}_${ep.path}`;
      edges.push({
        id: `e_${apiId}_dm_${ep.resource}`,
        source: apiId,
        target: `dm_${ep.resource}`,
        type: "smoothstep",
        animated: false,
        style: { stroke: "#0d9488", strokeWidth: 1.5, opacity: 0.6 },
      });
    }
  }

  // ── NFR nodes + Story → NFR edges ────────────────────────────────────────────
  const nfrControls = data.devPlan?.nfr_controls ?? [];
  const seenNfr = new Set<string>();

  for (const ctrl of nfrControls) {
    const nfrId = `nfr_${ctrl.category.toLowerCase()}`;
    if (!seenNfr.has(nfrId)) {
      seenNfr.add(nfrId);
      rawNodes.push({
        id: nfrId,
        type: "traceNode",
        position: { x: 0, y: 0 },
        data: {
          nodeType: "nfr",
          label: ctrl.category.charAt(0).toUpperCase() + ctrl.category.slice(1),
          requirement: ctrl.requirement,
          controlCount: ctrl.controls.length,
        },
      });
    }
  }

  for (const story of data.stories) {
    for (const nfrRef of story.linked_nfr_ids) {
      // "nfr-security-001" → category "security" → node id "nfr_security"
      const parts = nfrRef.split("-");
      if (parts.length < 2) continue;
      const category = parts[1].toLowerCase();
      const nfrId = `nfr_${category}`;
      if (seenNfr.has(nfrId)) {
        edges.push({
          id: `e_${story.id}_${nfrId}`,
          source: story.id,
          target: nfrId,
          type: "smoothstep",
          animated: false,
          style: { stroke: "#e11d48", strokeWidth: 1, opacity: 0.4, strokeDasharray: "4 3" },
        });
      }
    }
  }

  // Deduplicate edges (same source+target can appear multiple times)
  const seenEdgeKeys = new Set<string>();
  const uniqueEdges = edges.filter((e) => {
    const key = `${e.source}→${e.target}`;
    if (seenEdgeKeys.has(key)) return false;
    seenEdgeKeys.add(key);
    return true;
  });

  // Run Dagre layout
  const positionedNodes = layoutGraph(rawNodes, uniqueEdges);

  return { nodes: positionedNodes, edges: uniqueEdges };
}
```

---

## 6. Custom Node Components

All five node types share one React Flow `nodeType` key (`"traceNode"`) and dispatch on `data.nodeType`.

**File**: `apps/ui/src/components/blueprint/nodes/TraceNode.tsx`

```tsx
// apps/ui/src/components/blueprint/nodes/TraceNode.tsx
"use client";

import { memo } from "react";
import { Handle, Position } from "@xyflow/react";
import type { NodeProps } from "@xyflow/react";
import type { TraceNodeData } from "@/types/traceability";

// ── Colour config per nodeType ─────────────────────────────────────────────────

const STYLE_MAP: Record<
  TraceNodeData["nodeType"],
  { border: string; bg: string; badge: string; badgeText: string; label: string }
> = {
  story:     { border: "border-indigo-500",  bg: "bg-indigo-950",  badge: "bg-indigo-500",  badgeText: "Story",      label: "text-indigo-100" },
  screen:    { border: "border-violet-500",  bg: "bg-violet-950",  badge: "bg-violet-500",  badgeText: "Screen",     label: "text-violet-100" },
  api:       { border: "border-teal-500",    bg: "bg-teal-950",    badge: "bg-teal-500",    badgeText: "API",        label: "text-teal-100"   },
  datamodel: { border: "border-amber-500",   bg: "bg-amber-950",   badge: "bg-amber-500",   badgeText: "Model",      label: "text-amber-100"  },
  nfr:       { border: "border-rose-500",    bg: "bg-rose-950",    badge: "bg-rose-500",    badgeText: "NFR",        label: "text-rose-100"   },
};

// ── Sub-line (secondary info per type) ────────────────────────────────────────

function subLine(data: TraceNodeData): string {
  switch (data.nodeType) {
    case "story":     return data.persona;
    case "screen":    return `${data.componentCount} components`;
    case "api":       return data.method;
    case "datamodel": return `${data.fieldCount} fields`;
    case "nfr":       return `${data.controlCount} controls`;
  }
}

// ── The node ──────────────────────────────────────────────────────────────────

export const TraceNodeComponent = memo(function TraceNodeComponent({
  data,
  selected,
}: NodeProps<TraceNodeData>) {
  const s = STYLE_MAP[data.nodeType];

  return (
    <div
      className={`
        relative rounded-lg border ${s.border} ${s.bg}
        px-3 py-2 w-[196px] shadow-md transition-shadow
        ${selected ? "ring-2 ring-white/60 shadow-lg" : ""}
      `}
    >
      {/* Source handle (right) */}
      <Handle type="source" position={Position.Right} className="!bg-slate-400 !w-2 !h-2" />
      {/* Target handle (left) */}
      <Handle type="target" position={Position.Left} className="!bg-slate-400 !w-2 !h-2" />

      {/* Type badge */}
      <span
        className={`inline-block rounded text-[9px] font-bold uppercase tracking-wider px-1.5 py-0.5 mb-1.5 ${s.badge} text-white`}
      >
        {s.badgeText}
      </span>

      {/* Main label */}
      <p className={`text-xs font-semibold leading-tight truncate ${s.label}`} title={data.label}>
        {data.label}
      </p>

      {/* Secondary line */}
      <p className="text-[10px] text-slate-400 mt-0.5 truncate">{subLine(data)}</p>
    </div>
  );
});
```

---

## 7. TraceabilityPanel Component

**File**: `apps/ui/src/components/blueprint/TraceabilityPanel.tsx`

This is the main React Flow canvas. It is a `"use client"` component.

```tsx
// apps/ui/src/components/blueprint/TraceabilityPanel.tsx
"use client";

import { useCallback, useMemo, useState } from "react";
import ReactFlow, {
  Background,
  Controls,
  MiniMap,
  useNodesState,
  useEdgesState,
  BackgroundVariant,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";

import type { BlueprintData } from "@/types/blueprint";
import type { TraceNodeData } from "@/types/traceability";
import { buildTraceGraph } from "@/lib/buildTraceGraph";
import { TraceNodeComponent } from "./nodes/TraceNode";
import { TraceabilityLegend } from "./TraceabilityLegend";
import { TraceDetailDrawer } from "./TraceDetailDrawer";

// Register custom node type
const NODE_TYPES = { traceNode: TraceNodeComponent };

interface Props {
  data: BlueprintData;
}

export function TraceabilityPanel({ data }: Props) {
  const graph = useMemo(() => buildTraceGraph(data), [data]);

  const [nodes, , onNodesChange] = useNodesState(graph.nodes);
  const [edges, , onEdgesChange] = useEdgesState(graph.edges);

  const [selectedNode, setSelectedNode] = useState<TraceNodeData | null>(null);

  const onNodeClick = useCallback(
    (_event: React.MouseEvent, node: { data: TraceNodeData }) => {
      setSelectedNode((prev) =>
        prev?.label === node.data.label ? null : node.data
      );
    },
    []
  );

  const isEmpty = nodes.length === 0;

  if (isEmpty) {
    return (
      <div className="flex flex-col items-center justify-center h-full py-32 text-slate-500">
        <span className="text-4xl mb-3">🌐</span>
        <p className="text-base font-medium">No traceability data</p>
        <p className="text-sm mt-1">
          This run has no stories or dev plan — nothing to trace.
        </p>
      </div>
    );
  }

  return (
    <div className="relative flex h-full w-full flex-col">
      {/* ── Toolbar ─────────────────────────────────────────────────── */}
      <div className="flex items-center gap-3 border-b border-slate-800 px-6 py-3 bg-slate-950 shrink-0">
        <h2 className="text-base font-bold text-slate-100">Traceability Graph</h2>
        <span className="text-xs text-slate-400">
          {nodes.length} nodes · {edges.length} edges
        </span>
        <span className="ml-auto text-xs text-slate-500">
          Click a node to inspect · Scroll to zoom · Drag to pan
        </span>
      </div>

      {/* ── Canvas + Drawer ─────────────────────────────────────────── */}
      <div className="flex flex-1 overflow-hidden">
        {/* React Flow Canvas */}
        <div className="flex-1 bg-slate-950">
          <ReactFlow
            nodes={nodes}
            edges={edges}
            onNodesChange={onNodesChange}
            onEdgesChange={onEdgesChange}
            onNodeClick={onNodeClick}
            nodeTypes={NODE_TYPES}
            fitView
            fitViewOptions={{ padding: 0.15 }}
            minZoom={0.1}
            maxZoom={2}
            proOptions={{ hideAttribution: true }}
          >
            <Background
              variant={BackgroundVariant.Dots}
              gap={20}
              size={1}
              color="#334155"
            />
            <Controls
              className="!bg-slate-900 !border-slate-700 !rounded-lg"
              showInteractive={false}
            />
            <MiniMap
              nodeStrokeWidth={3}
              className="!bg-slate-900 !border-slate-700 !rounded-lg"
              nodeColor={(node) => {
                const d = node.data as TraceNodeData;
                switch (d.nodeType) {
                  case "story":     return "#6366f1";
                  case "screen":    return "#7c3aed";
                  case "api":       return "#0d9488";
                  case "datamodel": return "#d97706";
                  case "nfr":       return "#e11d48";
                  default:          return "#475569";
                }
              }}
            />
          </ReactFlow>
        </div>

        {/* Detail Drawer */}
        {selectedNode && (
          <TraceDetailDrawer
            node={selectedNode}
            onClose={() => setSelectedNode(null)}
          />
        )}
      </div>

      {/* ── Legend ──────────────────────────────────────────────────── */}
      <TraceabilityLegend />
    </div>
  );
}
```

---

## 8. Legend Component

**File**: `apps/ui/src/components/blueprint/TraceabilityLegend.tsx`

```tsx
// apps/ui/src/components/blueprint/TraceabilityLegend.tsx

const LEGEND_ITEMS = [
  { color: "bg-indigo-500",  label: "User Story" },
  { color: "bg-violet-500",  label: "Screen / UI" },
  { color: "bg-teal-500",    label: "API Endpoint" },
  { color: "bg-amber-500",   label: "Data Model" },
  { color: "bg-rose-500",    label: "NFR Control" },
];

export function TraceabilityLegend() {
  return (
    <div className="flex items-center gap-4 border-t border-slate-800 bg-slate-950 px-6 py-2.5 shrink-0 flex-wrap">
      <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider mr-1">
        Legend
      </span>
      {LEGEND_ITEMS.map(({ color, label }) => (
        <div key={label} className="flex items-center gap-1.5">
          <span className={`inline-block w-3 h-3 rounded-sm ${color}`} />
          <span className="text-[11px] text-slate-400">{label}</span>
        </div>
      ))}
    </div>
  );
}
```

---

## 9. Detail Drawer Component

**File**: `apps/ui/src/components/blueprint/TraceDetailDrawer.tsx`

Slides in from the right when a node is clicked. Shows full node data without leaving the graph.

```tsx
// apps/ui/src/components/blueprint/TraceDetailDrawer.tsx
import type { TraceNodeData } from "@/types/traceability";

interface Props {
  node: TraceNodeData;
  onClose: () => void;
}

function DrawerRow({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="flex flex-col gap-0.5">
      <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">{label}</span>
      <span className="text-sm text-slate-200 break-words">{value}</span>
    </div>
  );
}

function NodeBody({ node }: { node: TraceNodeData }) {
  switch (node.nodeType) {
    case "story":
      return (
        <div className="space-y-4">
          <DrawerRow label="Story ID" value={node.label} />
          <DrawerRow label="Persona" value={node.persona} />
          <DrawerRow label="Journey" value={node.journey} />
          <div className="flex flex-col gap-0.5">
            <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">Story Text</span>
            <p className="text-sm text-slate-300 leading-relaxed italic">{node.storyText}</p>
          </div>
        </div>
      );
    case "screen":
      return (
        <div className="space-y-4">
          <DrawerRow label="Screen Name" value={node.label} />
          <DrawerRow label="Purpose" value={node.purpose} />
          {node.journey && <DrawerRow label="Journey" value={node.journey} />}
          <DrawerRow label="Components" value={node.componentCount} />
        </div>
      );
    case "api":
      return (
        <div className="space-y-4">
          <DrawerRow label="Endpoint" value={node.label} />
          <DrawerRow label="Method" value={node.method} />
          <DrawerRow label="Purpose" value={node.purpose} />
          {node.resource && <DrawerRow label="Resource" value={node.resource} />}
        </div>
      );
    case "datamodel":
      return (
        <div className="space-y-4">
          <DrawerRow label="Entity" value={node.label} />
          <DrawerRow label="Fields" value={node.fieldCount} />
          <DrawerRow label="Primary Keys" value={node.keyFields.join(", ") || "—"} />
        </div>
      );
    case "nfr":
      return (
        <div className="space-y-4">
          <DrawerRow label="Category" value={node.label} />
          <DrawerRow label="Requirement" value={node.requirement} />
          <DrawerRow label="Controls" value={node.controlCount} />
        </div>
      );
  }
}

const TYPE_BADGE: Record<TraceNodeData["nodeType"], { text: string; cls: string }> = {
  story:     { text: "Story",      cls: "bg-indigo-500" },
  screen:    { text: "Screen",     cls: "bg-violet-500" },
  api:       { text: "API",        cls: "bg-teal-500" },
  datamodel: { text: "Data Model", cls: "bg-amber-500" },
  nfr:       { text: "NFR",        cls: "bg-rose-500" },
};

export function TraceDetailDrawer({ node, onClose }: Props) {
  const badge = TYPE_BADGE[node.nodeType];

  return (
    <aside className="w-72 shrink-0 border-l border-slate-800 bg-slate-900 flex flex-col overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-slate-800">
        <span className={`text-[10px] font-bold uppercase px-2 py-0.5 rounded ${badge.cls} text-white`}>
          {badge.text}
        </span>
        <button
          onClick={onClose}
          className="text-slate-500 hover:text-slate-200 text-lg leading-none"
          aria-label="Close detail drawer"
        >
          ✕
        </button>
      </div>

      {/* Body */}
      <div className="flex-1 overflow-y-auto p-4">
        <NodeBody node={node} />
      </div>
    </aside>
  );
}
```

---

## 10. Extend ModuleId Type

**File**: `apps/ui/src/types/blueprint.ts`

Add `"traceability"` to the `ModuleId` union:

```typescript
// ─── Sidebar Module IDs ────────────────────────────────────────────────────────

export type ModuleId =
  | "stories"
  | "uiux"
  | "technical"
  | "quality"
  | "artifacts"
  | "traceability";   // ← ADD THIS
```

---

## 11. Wire into BlueprintClient.tsx

**File**: `apps/ui/src/app/run/[id]/BlueprintClient.tsx`

Two changes:

### 11a. Import

```tsx
import { TraceabilityPanel } from "@/components/blueprint/TraceabilityPanel";
```

### 11b. Add case (insert after `case "artifacts"`)

```tsx
case "traceability":
  return <TraceabilityPanel data={data!} />;
```

---

## 12. Wire into BlueprintSidebar.tsx

**File**: `apps/ui/src/components/blueprint/BlueprintSidebar.tsx`

Add the traceability module entry to the `MODULES` array (after `"artifacts"`).

First, read the current `MODULES` array in `BlueprintSidebar.tsx` to find the exact shape, then add:

```typescript
{ id: "traceability", label: "Traceability", icon: "🌐", section: "graph" }
```

The exact insertion depends on the array structure already in place — check the file before editing.

---

## 13. Completion Checklist

- [ ] `pnpm add @xyflow/react @dagrejs/dagre` in `apps/ui`
- [ ] `pnpm add -D @types/dagre` in `apps/ui`
- [ ] Create `apps/ui/src/types/traceability.ts`
- [ ] Create `apps/ui/src/lib/buildTraceGraph.ts`
- [ ] Create `apps/ui/src/components/blueprint/nodes/TraceNode.tsx`
- [ ] Create `apps/ui/src/components/blueprint/TraceabilityPanel.tsx`
- [ ] Create `apps/ui/src/components/blueprint/TraceabilityLegend.tsx`
- [ ] Create `apps/ui/src/components/blueprint/TraceDetailDrawer.tsx`
- [ ] Edit `apps/ui/src/types/blueprint.ts` — add `"traceability"` to `ModuleId`
- [ ] Edit `apps/ui/src/app/run/[id]/BlueprintClient.tsx` — import + case
- [ ] Edit `apps/ui/src/components/blueprint/BlueprintSidebar.tsx` — add module entry
- [ ] Run `node_modules\.bin\tsc --noEmit` — confirm exit 0
- [ ] Open a completed run → navigate to **Traceability** tab
- [ ] Verify: nodes render in 5 columns, edges connect correctly, click opens drawer

---

## Notes on `@xyflow/react` with Next.js App Router

React Flow renders the canvas via `useEffect` and accesses `ResizeObserver` — both are browser APIs.
The component must be `"use client"` (already specified above). Because `TraceabilityPanel` is
`"use client"`, Next.js will not SSR it, so there is no `window is not defined` crash.

The CSS import (`@xyflow/react/dist/style.css`) in `TraceabilityPanel.tsx` is allowed in
`"use client"` components in Next.js 16 App Router.

If you encounter the `ResizeObserver` error in tests, mock it:
```typescript
global.ResizeObserver = class { observe() {} unobserve() {} disconnect() {} };
```
