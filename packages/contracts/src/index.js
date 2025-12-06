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
/**
 * Session — server representation
 */
export const SessionStatusSchema = z.enum([
    "idle",
    "running",
    "done",
    "error"
]);
export const SessionSchema = z.object({
    session_id: z.string(),
    status: SessionStatusSchema,
    created_at: z.string() // ISO-8601
});
/**
 * TraceEvent — SSE events
 */
export const TraceEventSchema = z.object({
    idx: z.number(),
    ts: z.string(), // ISO-8601
    agent: z.string(),
    type: z.enum(["info", "warn", "error"]),
    data: z.unknown()
});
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
/**
 * Generic OK envelope helper & type
 */
export const OkEnvelopeSchema = (inner) => z.object({
    ok: z.literal(true),
    data: inner
});
