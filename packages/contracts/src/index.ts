import { z } from "zod";

/**
 * Brief — what user submits from UI
 */
export const BriefSchema = z.object({
  domain_hint: z.string().optional(),
  title: z.string().min(3, "Title must be at least 3 characters"),
  scope: z.string().min(10, "Scope must be at least 10 characters"),
  constraints: z.array(z.string()).optional()
});
export type Brief = z.infer<typeof BriefSchema>;

/**
 * Session — server representation
 */
export const SessionStatusSchema = z.enum([
  "idle",
  "running",
  "done",
  "error"
]);
export type SessionStatus = z.infer<typeof SessionStatusSchema>;

export const SessionSchema = z.object({
  session_id: z.string(),
  status: SessionStatusSchema,
  created_at: z.string() // ISO-8601
});
export type Session = z.infer<typeof SessionSchema>;

/**
 * TraceEvent — SSE events
 */
export const TraceEventSchema = z.object({
  idx: z.number(),
  ts: z.string(), // ISO-8601
  agent: z.string(),
  type: z.string(), // event type: domain_detected, run_started, run_completed, run_failed, etc.
  data: z.record(z.string(), z.unknown()) // flexible object with optional "message" field
});
export type TraceEvent = z.infer<typeof TraceEventSchema>;

/**
 * BundleLinks — download URLs
 */
export const BundleLinksSchema = z.object({
  stories_url: z.string(),
  srs_url: z.string(),
  matrix_url: z.string(),
  quality_url: z.string(),
  trace_url: z.string(),
  zip_url: z.string()
});
export type BundleLinks = z.infer<typeof BundleLinksSchema>;

/**
 * Error envelope
 */
export const ErrorEnvelopeSchema = z.object({
  ok: z.literal(false),
  error: z.object({
    code: z.string(),
    message: z.string(),
    // record<string, unknown>
    details: z.record(z.string(), z.unknown()).optional()
  })
});
export type ErrorEnvelope = z.infer<typeof ErrorEnvelopeSchema>;

/**
 * Generic OK envelope helper & type
 */
export const OkEnvelopeSchema = <T extends z.ZodTypeAny>(inner: T) =>
  z.object({
    ok: z.literal(true),
    data: inner
  });

export type OkEnvelope<T> = {
  ok: true;
  data: T;
};

/**
 * L1 DDA Contracts — Domain detection and agent generation
 */
export * from "./dda";

// ── RichBrief V2 ─────────────────────────────────────────────────────────────
// Structured payload sent by the UI to the MAF backend.
// schema_version / domain_config_version / compiler_version enable
// deterministic replay and future migration without breaking existing runs.

export const RichBriefCapabilitySchema = z.object({
  module_id:      z.string(),
  label:          z.string(),
  selected_flows: z.array(z.string()).default([]),
  custom_flows:   z.array(z.string()).default([]),
  integrations:   z.array(z.string()).default([]),
  edge_cases:     z.string().optional(),
  entities:       z.array(z.string()).default([]),
});
export type RichBriefCapability = z.infer<typeof RichBriefCapabilitySchema>;

export const RichBriefQualityFlagsSchema = z.object({
  rbac:             z.boolean().default(false),
  mfa:              z.boolean().default(false),
  audit_logs:       z.boolean().default(false),
  rate_limits:      z.boolean().default(false),
  availability:     z.string().default("business_hours"),
  backups:          z.boolean().default(false),
  dr:               z.boolean().default(false),
  monitoring:       z.boolean().default(false),
  caching:          z.boolean().default(false),
  compliance_level: z.string().default("none"),
  concurrent_users: z.number().int().min(0).default(0),
  latency_ms:       z.number().int().min(0).default(0),
  payment_provider: z.boolean().default(false),
  sms_email:        z.boolean().default(false),
  external_api:     z.boolean().default(false),
});
export type RichBriefQualityFlags = z.infer<typeof RichBriefQualityFlagsSchema>;

export const RichBriefSchema = z.object({
  // Version pins — never remove these
  schema_version:        z.literal("v2"),
  domain_config_version: z.string(),
  compiler_version:      z.literal("v2"),

  // Core
  title:             z.string().min(1),
  primary_objective: z.string().default(""),
  domain:            z.string().default(""),
  region:            z.string().optional(),
  roles:             z.array(z.string()).default([]),
  capabilities:      z.array(RichBriefCapabilitySchema).default([]),
  constraints:       z.array(z.string()).default([]),
  quality_flags:     RichBriefQualityFlagsSchema.default(() => RichBriefQualityFlagsSchema.parse({})),
  output_pack:       z.string().default("stories"),
  depth:             z.string().default("standard"),
  max_stories:       z.number().int().default(20),
  success_metrics:   z.array(z.string()).default([]),

  // Backward-compat fields for existing MAF agents
  scope:        z.string().default(""),
  domain_hint:  z.string().optional(),
});
export type RichBrief = z.infer<typeof RichBriefSchema>;