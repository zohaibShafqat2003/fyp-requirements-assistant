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