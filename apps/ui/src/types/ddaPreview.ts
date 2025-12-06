/**
 * DDA Preview Types
 * 
 * Types for the L1 DDA preview response from /sessions/{id}/preview-dda
 */

export interface AgentPreview {
  id: string;
  role: string;
  persona: string;
  kp_ids: string[];
  tools: string[];
  triggers: string[];
}

export interface DDAPreviewData {
  session_id: string;
  domain: string;
  journey: string | null;
  ontology_ref: string | null;
  confidence: number;
  rationale: string;
  roles: string[];
  agent_count: number;
  agents: AgentPreview[];
}

export interface Envelope<T> {
  ok: boolean;
  data: T | null;
  error: { code: string; message: string } | null;
}

