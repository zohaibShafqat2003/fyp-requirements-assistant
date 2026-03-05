// apps/ui/src/lib/contracts/intakeSchemaV2.ts
// V2 intake schema — domain-reactive, with version pins for determinism.

import { z } from "zod";
import type { DomainId } from "@/lib/domainConfig";

// ── Version pins ──────────────────────────────────────────────────────────────
export const INTAKE_VERSION       = "v2" as const;
export const DOMAIN_CONFIG_VERSION = "2026-03-04" as const;
export const COMPILER_VERSION     = "v2" as const;

export const DRAFT_KEY_V2         = "aimares_intake_v3";
export const DRAFT_TS_KEY_V2      = "aimares_intake_v3_ts";

// ── Enums ─────────────────────────────────────────────────────────────────────
export const DomainEnum = z.enum(["healthcare", "finance", "ecommerce"]);

export const RegionEnum = z.enum([
  "pakistan", "usa", "uk_eu", "middle_east", "other",
]);

export const AvailabilityEnum   = z.enum(["business_hours", "extended", "24x7"]);
export const ComplianceLevelEnum = z.enum(["none", "basic", "strict"]);
export const OutputPackEnum     = z.enum(["stories", "spec", "build"]);
export const OutputDepthEnum    = z.enum(["quick", "standard", "detailed"]);
export const MaxStoriesEnum     = z.union([z.literal(10), z.literal(20), z.literal(30)]);
export const WizardModeEnum     = z.enum(["guided", "expert"]);

// ── Capability item (canonical shape — module_id everywhere) ──────────────────
export const CapabilityItemSchema = z.object({
  module_id:      z.string().min(1),       // from DOMAIN_CONFIG or "custom:<slug>"
  label:          z.string().optional(),   // user-facing label (stored for display)
  selected_flows: z.array(z.string()).default([]),
  custom_flows:   z.array(z.string()).default([]),
  integrations:   z.array(z.string()).default([]),
  edge_cases:     z.string().optional(),
});
export type CapabilityItem = z.infer<typeof CapabilityItemSchema>;

// ── Quality section ───────────────────────────────────────────────────────────
export const QualitySecuritySchema = z.object({
  rbac:        z.boolean().default(false),
  mfa:         z.boolean().default(false),
  audit_logs:  z.boolean().default(false),
  rate_limits: z.boolean().default(false),
});

export const QualityPerformanceSchema = z.object({
  latency_ms:       z.number().int().min(0).optional(),
  concurrent_users: z.number().int().min(1).optional(),
  caching:          z.boolean().default(false),
});

export const QualityReliabilitySchema = z.object({
  availability: AvailabilityEnum.default("business_hours"),
  backups:      z.boolean().default(false),
  dr:           z.boolean().default(false),
  monitoring:   z.boolean().default(false),
});

export const QualityComplianceSchema = z.object({
  level:             ComplianceLevelEnum.default("none"),
  known_constraints: z.array(z.string()).default([]),
});

export const QualityIntegrationsSchema = z.object({
  payment_provider: z.boolean().default(false),
  sms_email:        z.boolean().default(false),
  external_api:     z.boolean().default(false),
  notes:            z.string().optional(),
});

export const QualitySchema = z.object({
  security:     QualitySecuritySchema.default(() => QualitySecuritySchema.parse({})),
  performance:  QualityPerformanceSchema.default(() => QualityPerformanceSchema.parse({})),
  reliability:  QualityReliabilitySchema.default(() => QualityReliabilitySchema.parse({})),
  compliance:   QualityComplianceSchema.default(() => QualityComplianceSchema.parse({})),
  integrations: QualityIntegrationsSchema.default(() => QualityIntegrationsSchema.parse({})),
});

// ── Output preferences ────────────────────────────────────────────────────────
export const OutputPrefsSchema = z.object({
  pack:        OutputPackEnum.default("stories"),
  depth:       OutputDepthEnum.default("standard"),
  max_stories: MaxStoriesEnum.default(20),
});

// ── North Star (Step 1) ───────────────────────────────────────────────────────
export const NorthStarSchema = z.object({
  project_name:      z.string().default(""),
  primary_objective: z.string().default(""),
  success_metrics:   z.array(z.string()).default([]),
  audience:          z.array(z.string()).default([]),
  region:            RegionEnum.optional(),
});

// ── Roles (Step 3) ────────────────────────────────────────────────────────────
export const RolesSchema = z.object({
  selected: z.array(z.string()).default([]),
  custom:   z.array(z.string()).default([]),
});

// ── Root IntakeV2 ─────────────────────────────────────────────────────────────
export const IntakeV2Schema = z.object({
  _meta: z.object({
    intake_version:        z.literal(INTAKE_VERSION).default(INTAKE_VERSION),
    domain_config_version: z.literal(DOMAIN_CONFIG_VERSION).default(DOMAIN_CONFIG_VERSION),
  }).default(() => ({ intake_version: INTAKE_VERSION, domain_config_version: DOMAIN_CONFIG_VERSION })),

  mode:         WizardModeEnum.default("guided"),
  north_star:   NorthStarSchema.default(() => NorthStarSchema.parse({})),
  domain:       DomainEnum.optional(),            // required before submit, optional during fill
  roles:        RolesSchema.default(() => RolesSchema.parse({})),
  capabilities: z.array(CapabilityItemSchema).default([]),
  quality:      QualitySchema.default(() => QualitySchema.parse({})),
  output:       OutputPrefsSchema.default(() => OutputPrefsSchema.parse({})),
  expert_raw:   z.string().optional(),            // Expert Mode free text
});

export type IntakeV2          = z.infer<typeof IntakeV2Schema>;
export type NorthStar         = z.infer<typeof NorthStarSchema>;
export type IntakeRoles       = z.infer<typeof RolesSchema>;
export type IntakeQuality     = z.infer<typeof QualitySchema>;
export type IntakeOutputPrefs = z.infer<typeof OutputPrefsSchema>;

// ── Default state ─────────────────────────────────────────────────────────────
export const DEFAULT_INTAKE_V2: IntakeV2 = IntakeV2Schema.parse({});

// ── Helper: all roles (selected + custom, deduped, sorted) ───────────────────
export function allRoles(roles: IntakeRoles): string[] {
  return [...new Set([...roles.selected, ...roles.custom])].sort();
}

// ── Validation helpers ────────────────────────────────────────────────────────

/** True if the intake has enough data to enable the Generate button. */
export function canSubmit(intake: IntakeV2): boolean {
  return (
    intake.north_star.project_name.trim().length >= 2 &&
    intake.north_star.primary_objective.trim().length >= 10 &&
    !!intake.domain &&
    intake.capabilities.length > 0
  );
}

/** Per-step status for stepper badges. */
export type StepStatusV2 = "done" | "warn" | "empty";

export function computeStepStatusesV2(intake: IntakeV2): StepStatusV2[] {
  const { north_star: ns, domain, roles, capabilities, quality, output } = intake;

  // Step 1 — North Star
  const s1 = (() => {
    if (!ns.project_name.trim() || !ns.primary_objective.trim()) return "empty";
    if (!ns.region || ns.audience.length === 0) return "warn";
    return "done";
  })();

  // Step 2 — Domain
  const s2 = domain ? "done" : "empty";

  // Step 3 — Roles
  const s3 = (() => {
    const total = roles.selected.length + roles.custom.length;
    if (total === 0) return "empty";
    return total >= 2 ? "done" : "warn";
  })();

  // Step 4 — Capabilities
  const s4 = (() => {
    if (capabilities.length === 0) return "empty";
    const anyWithFlows = capabilities.some(c => c.selected_flows.length > 0 || c.custom_flows.length > 0);
    return anyWithFlows ? "done" : "warn";
  })();

  // Step 5 — Quality & Constraints
  const s5 = (() => {
    const { security, reliability, compliance } = quality;
    const anyToggle = security.rbac || security.audit_logs || security.mfa;
    const hasAvail  = reliability.availability !== "business_hours";
    const hasComp   = compliance.level !== "none";
    if (!anyToggle && !hasAvail && !hasComp) return "empty";
    return "done";
  })();

  // Step 6 — Output Mode
  const s6 = (() => {
    const hasNonDefault = output.pack !== "stories" || output.depth !== "standard" || output.max_stories !== 20;
    return hasNonDefault ? "done" : "warn";
  })();

  // Step 7 — Review (done = canSubmit)
  const s7 = canSubmit(intake) ? "done" : "warn";

  return [s1, s2, s3, s4, s5, s6, s7];
}
