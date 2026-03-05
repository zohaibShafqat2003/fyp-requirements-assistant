// apps/ui/src/types/pipeline.ts

export const PIPELINE_NODES = [
  "NodeA",
  "NodeB",
  "DDA_Prepare",
  "RAG_Search",
  "System_Analyze",
  "Business_Analyze",
  "UIUX_Design",
  "LeadDev_Plan",
  "Validate",
  "Gap_Apply",
  "Compose",
] as const;

export type PipelineNodeId = typeof PIPELINE_NODES[number];

export type NodeStatus = "pending" | "running" | "completed" | "failed";

export interface NodeMeta {
  id: PipelineNodeId;
  label: string;
  layer: string;
  /** One-line human description of what this node does, shown in Now/Next banner and NodeCard */
  taskHint?: string;
}

/** Per-node human-readable task hint. Keys match PipelineNodeId values. */
export const NODE_TASK_HINT: Record<string, string> = {
  NodeA:            "Parsing brief and extracting structured intent…",
  NodeB:            "Resolving domain context and setting scope…",
  DDA_Prepare:      "Running domain-driven analysis and story extraction…",
  RAG_Search:       "Grounding requirements with 14+ regulatory patterns…",
  System_Analyze:   "Deriving system constraints, NFRs, and data models…",
  Business_Analyze: "Mapping business journeys, actors, and acceptance rules…",
  UIUX_Design:      "Building navigation map + screen acceptance contracts…",
  LeadDev_Plan:     "Inferring API endpoints, auth roles, and validations…",
  Validate:         "Scoring stories against INVEST + ISO 25010 criteria…",
  Gap_Apply:        "Applying gap corrections from validation feedback…",
  Compose:          "Assembling final requirements bundle and artefacts…",
};

export const NODE_META: NodeMeta[] = [
  { id: "NodeA",            label: "Entity Extraction",    layer: "Extraction", taskHint: NODE_TASK_HINT.NodeA            },
  { id: "NodeB",            label: "Relationship Mapping", layer: "Extraction", taskHint: NODE_TASK_HINT.NodeB            },
  { id: "DDA_Prepare",      label: "Domain Detection",     layer: "Domain",     taskHint: NODE_TASK_HINT.DDA_Prepare      },
  { id: "RAG_Search",       label: "RAG Context Search",   layer: "Domain",     taskHint: NODE_TASK_HINT.RAG_Search       },
  { id: "System_Analyze",   label: "System Analyst",       layer: "Agent",      taskHint: NODE_TASK_HINT.System_Analyze   },
  { id: "Business_Analyze", label: "Business Analyst",     layer: "Agent",      taskHint: NODE_TASK_HINT.Business_Analyze },
  { id: "UIUX_Design",      label: "UI/UX Agent",          layer: "Agent",      taskHint: NODE_TASK_HINT.UIUX_Design      },
  { id: "LeadDev_Plan",     label: "Lead Developer",       layer: "Agent",      taskHint: NODE_TASK_HINT.LeadDev_Plan     },
  { id: "Validate",         label: "Validator",            layer: "Quality",    taskHint: NODE_TASK_HINT.Validate         },
  { id: "Gap_Apply",        label: "Gap Apply",            layer: "Quality",    taskHint: NODE_TASK_HINT.Gap_Apply        },
  { id: "Compose",          label: "Compose Bundle",       layer: "Output",     taskHint: NODE_TASK_HINT.Compose          },
];

export interface TraceEvent {
  type: string;
  ts?: string;
  run_id?: string;
  step_name?: string;
  state_sha256?: string;
  error_type?: string;
  error_message?: string;
  latest_checkpoint_node_id?: string;
  [key: string]: unknown;
}

/**
 * Lightweight UI progress event emitted by the backend (type = "ui.node.progress").
 * Piggybacked on the existing trace SSE channel.
 */
export interface UiProgressEvent {
  node_id: string;
  agent: string;
  /** Short human-readable task sentence */
  message: string;
  progress: { done: number; total: number };
  next: { node_id: string; agent: string } | null;
}

export interface NodeState {
  id: PipelineNodeId;
  status: NodeStatus;
  startedAt?: string;
  completedAt?: string;
  latencyMs?: number;
  stateSha256?: string;
  errorMessage?: string;
}

export interface CheckpointSummary {
  idx: number;
  node_id: string;
  state_sha256: string;
  created_at: string;
}
