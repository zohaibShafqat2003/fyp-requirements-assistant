// apps/ui/src/types/blueprint.ts
// Mirrors MAF RunState shape returned by:
//   GET /maf/debug/state/{run_id}/Compose
// and GET /runs/{run_id}

import type { QualityReport } from "./quality";
import type { GapReport } from "./gaps";

// ─── Run Metadata (from GET /runs/{run_id}) ────────────────────────────────────

export interface RunConfig {
  seed: number;
  temperature: number;
  model_id: string;
}

export interface RunMeta {
  run_id: string;
  session_id: string;
  status: "pending" | "running" | "complete" | "error";
  domain: string | null;
  summary: string | null;
  config_json: RunConfig | null;
  stats_json: Record<string, unknown> | null;
  bundle_version: number | null;
  bundle_checksum: string | null;
}

// ─── Story (from state.stories[]) ─────────────────────────────────────────────

export interface StoryTraceHints {
  screen_hints: string[];
  api_hints: string[];
  entity_hints: string[];
  nfr_hint_ids: string[];
}

export interface Story {
  id: string;
  persona: string;
  journey: string;
  title?: string;               // optional short label e.g. "Account Authentication"
  story: string;                // full "As a…" text
  objective: string;
  flow: string[];
  ac: string[];
  tags: string[];
  linked_nfr_ids: string[];
  // Phase 1 — trace completeness fields
  primary_action?: string;
  business_value?: string;
  preconditions?: string[];
  postconditions?: string[];
  entities?: string[];
  trace_hints?: StoryTraceHints;
}

// ─── UIUXPack (from state.uiux_pack) ──────────────────────────────────────────

// Exact match to maf/state/contracts.py ScreenSpec
export interface ScreenSpec {
  name: string;
  purpose: string;
  journey: string | null;
  components: string[];
  derived_from_story_ids: string[];
  ui_acceptance_criteria: string[];       // was: ui_ac
  states: Record<string, string>;         // dict[str,str] e.g. {loading:"Spinner..."}
  permissions_required: string[];         // was: permissions (string)
  // Phase 2 — stable traceability IDs
  screen_id?: string;
  derived_from_journeys?: string[];
  derived_from_personas?: string[];
  linked_entity_hints?: string[];
  priority?: string;
}

// Exact match to maf/state/contracts.py IASection
export interface IASection {
  name: string;
  purpose?: string | null;
}

// Exact match to maf/state/contracts.py DesignTokens
export interface DesignTokens {
  colors: string[];       // was: primary_color
  typography: string[];   // was: font_size_base
  spacing: string[];      // was: spacing_unit
}

// Exact match to maf/state/contracts.py InformationArchitecture
export interface InformationArchitecture {
  sections: IASection[];   // was: string[] / IANode[]
  navigation: string[];    // was: nav_items
}

// Exact match to maf/state/contracts.py UIUXPack
export interface UIUXPack {
  information_architecture: InformationArchitecture;
  screens: ScreenSpec[];
  design_tokens: DesignTokens;
  ui_acceptance_criteria: Record<string, string[]>;  // global dict keyed by screen name
  ui_contracts: UIContract[];                        // screen → API calls mapping (from UIUX agent)
  risks: string[];
}

// ─── DevPlan (from state.dev_plan) ────────────────────────────────────────────

export interface ApiEndpoint {
  method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  path: string;
  purpose: string;
  authz: string[];
  request_schema: Record<string, string>;
  response_schema: Record<string, string>;
  resource: string;
  // Phase 3 — stable traceability IDs
  endpoint_id?: string;
  derived_from_story_ids?: string[];
  derived_from_screen_ids?: string[];
  derived_from_contract_ids?: string[];
}

export interface DataModelField {
  name: string;
  type: string;                // default "string"
  constraints: string[];       // e.g. ["NOT NULL", "UNIQUE", "FK→Patient"]
}

export interface DataModelRelation {
  target: string;              // Target model name
  type: string;                // "many-to-one" | "one-to-many" | "many-to-many"
  foreign_key: string | null;
}

export interface DataModelEntity {
  name: string;
  key_fields: string[];                  // primary key field names
  fields: DataModelField[];              // was DataField[]
  relations: DataModelRelation[];        // was string[]
}

export interface UIContract {
  screen_name: string;
  derived_from_story_ids: string[];
  api_calls: Array<{ method: string; path: string; purpose?: string }>;
  permissions_required: string[];        // ADDED
  audit_events_emitted: string[];        // was audit_events
  // Phase 2 — stable traceability IDs
  contract_id?: string;
  screen_id?: string;
}

export interface NfrControl {
  category: string;
  requirement: string;
  controls: string[];
}

export interface DevTask {
  id: string;          // matches backend DevTask.id
  title: string;
  category: string;
  depends_on: string[];
  story_ids: string[];
  // Phase 3 — stable traceability IDs
  linked_screen_ids?: string[];
  linked_endpoint_ids?: string[];
  linked_contract_ids?: string[];
}

export interface DevPlan {
  architecture_notes: string[];
  api_endpoints: ApiEndpoint[];
  data_models: DataModelEntity[];
  tasks: DevTask[];
  non_functional_plan: string[];              // high-level NFR prose notes
  nfr_controls: NfrControl[];
  ui_contracts: UIContract[];
  error_envelope: Record<string, unknown>;     // standard error response template
  deployment_notes: string[];
}

// ─── ArtifactRef (from state.artifacts[]) ─────────────────────────────────────

export interface ArtifactRef {
  kind: string;
  filename: string;
  sha256: string;
  size_bytes: number;
  url?: string;
}

// ─── LoopRecord (from state.loop_history[]) ───────────────────────────────────

export interface LoopRecord {
  iter_no: number;
  decision: string;               // "pass" | "loop" | "route_to_compose" | etc.
  guard: string | null;           // guard expression that triggered decision
  reason: string | null;          // human-readable reason
  quality_score: number | null;   // score AFTER this iteration
  coverage_adjusted_score?: number | null; // alias for quality_score (preferred display name)
  quality_score_prev: number | null; // score BEFORE this iteration
  delta: number | null;           // quality_score - quality_score_prev
}

// ─── Full Blueprint Data (assembled by useBlueprintData hook) ─────────────────

export interface BlueprintData {
  meta: RunMeta;
  stories: Story[];
  uiuxPack: UIUXPack | null;
  devPlan: DevPlan | null;
  qualityReport: QualityReport | null;
  gapReport: GapReport | null;
  artifacts: ArtifactRef[];
  loopHistory: LoopRecord[];
  qualityScore: number | null;
  coverageAdjustedScore?: number | null;
  iterNo: number;
  brief: Record<string, unknown> | null;
}

// ─── Sidebar Module IDs ────────────────────────────────────────────────────────

export type ModuleId =
  | "overview"
  | "stories"
  | "uiux"
  | "technical"
  | "quality"
  | "artifacts"
  | "prototype"
  | "traceability";

// ─── Blueprint View Modes ─────────────────────────────────────────────────────

export type ViewMode = "blueprint" | "traceability" | "document" | "board" | "heatmap" | "pipeline";
