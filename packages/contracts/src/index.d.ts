import { z } from "zod";
/**
 * Brief — what user submits from UI
 */
export declare const BriefSchema: z.ZodObject<{
    domain_hint: z.ZodOptional<z.ZodString>;
    title: z.ZodString;
    scope: z.ZodString;
    constraints: z.ZodOptional<z.ZodArray<z.ZodString>>;
}, z.core.$strip>;
export type Brief = z.infer<typeof BriefSchema>;
/**
 * Session — server representation
 */
export declare const SessionStatusSchema: z.ZodEnum<{
    error: "error";
    idle: "idle";
    running: "running";
    done: "done";
}>;
export type SessionStatus = z.infer<typeof SessionStatusSchema>;
export declare const SessionSchema: z.ZodObject<{
    session_id: z.ZodString;
    status: z.ZodEnum<{
        error: "error";
        idle: "idle";
        running: "running";
        done: "done";
    }>;
    created_at: z.ZodString;
}, z.core.$strip>;
export type Session = z.infer<typeof SessionSchema>;
/**
 * TraceEvent — SSE events
 */
export declare const TraceEventSchema: z.ZodObject<{
    idx: z.ZodNumber;
    ts: z.ZodString;
    agent: z.ZodString;
    type: z.ZodEnum<{
        error: "error";
        info: "info";
        warn: "warn";
    }>;
    data: z.ZodUnknown;
}, z.core.$strip>;
export type TraceEvent = z.infer<typeof TraceEventSchema>;
/**
 * BundleLinks — download URLs
 */
export declare const BundleLinksSchema: z.ZodObject<{
    stories_url: z.ZodString;
    srs_url: z.ZodString;
    matrix_url: z.ZodString;
    quality_url: z.ZodString;
    trace_url: z.ZodString;
    zip_url: z.ZodString;
}, z.core.$strip>;
export type BundleLinks = z.infer<typeof BundleLinksSchema>;
/**
 * Error envelope
 */
export declare const ErrorEnvelopeSchema: z.ZodObject<{
    ok: z.ZodLiteral<false>;
    error: z.ZodObject<{
        code: z.ZodString;
        message: z.ZodString;
        details: z.ZodOptional<z.ZodRecord<z.ZodString, z.ZodUnknown>>;
    }, z.core.$strip>;
}, z.core.$strip>;
export type ErrorEnvelope = z.infer<typeof ErrorEnvelopeSchema>;
/**
 * Generic OK envelope helper & type
 */
export declare const OkEnvelopeSchema: <T extends z.ZodTypeAny>(inner: T) => z.ZodObject<{
    ok: z.ZodLiteral<true>;
    data: T;
}, z.core.$strip>;
export type OkEnvelope<T> = {
    ok: true;
    data: T;
};
//# sourceMappingURL=index.d.ts.map