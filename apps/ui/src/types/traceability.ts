// apps/ui/src/types/traceability.ts
import type { Node, Edge } from "@xyflow/react";

// ── Node payload types ─────────────────────────────────────────────────────────

export type StoryNodeData = {
  nodeType: "story";
  label: string;       // story.id
  persona: string;
  journey: string;
  storyText: string;
  acceptanceCriteria: string[];
  flow: string[];
};

export type ScreenNodeData = {
  nodeType: "screen";
  label: string;       // screen.name
  purpose: string;
  journey: string | null;
  componentCount: number;
  components: string[];
  permissions: string[];
  domain?: string;
};

export type ApiNodeData = {
  nodeType: "api";
  label: string;       // "METHOD /path"
  method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  purpose: string;
  resource: string;
  authz: string[];
  requestSchema: Record<string, string>;
};

export type DataModelNodeData = {
  nodeType: "datamodel";
  label: string;       // entity.name
  fieldCount: number;
  keyFields: string[];
  fields: { name: string; type: string }[];
};

export type NfrNodeData = {
  nodeType: "nfr";
  label: string;       // category (capitalised)
  requirement: string;
  controlCount: number;
  controls: string[];
};

export type TraceNodeData =
  | StoryNodeData
  | ScreenNodeData
  | ApiNodeData
  | DataModelNodeData
  | NfrNodeData;

// React Flow typed node and edge aliases
export type TraceNode = Node<TraceNodeData, "traceNode">;
export type TraceEdge = Edge;

export interface TraceGraph {
  nodes: TraceNode[];
  edges: TraceEdge[];
}

// ── Universe view types (requirements-first 3D model) ──────────────────────

export interface UniverseCoverage {
  ui: boolean;
  api: boolean;
  model: boolean;
}

export interface UniverseNode {
  id: string;
  title: string;
  journey: string;
  persona: string;
  nfrCount: number;
  coverage: UniverseCoverage;
  coverageScore: number; // 0..100
  riskScore: number; // 0..1
  gapReasons: string[];
  position: [number, number, number];
}

export interface UniverseCluster {
  id: string;
  label: string;
  position: [number, number, number];
  radius: number;
  nodeIds: string[];
  fullyCoveredCount: number;
  riskyCount: number;
  averageCoverage: number; // 0..100
}

export interface UniverseLink {
  source: string;
  target: string;
}

export interface UniverseSummary {
  requirementNodes: number;
  coverageGaps: number;
  nfrLinks: number;
  riskyNodes: number;
  averageCoverage: number;
}

export interface UniverseGraph {
  nodes: UniverseNode[];
  clusters: UniverseCluster[];
  links: UniverseLink[];
  summary: UniverseSummary;
}
