// apps/ui/src/lib/contracts/requirementsIntake.schema.ts
import { z } from "zod";

// ─────────────────────────────────────────────
// Option enums (all domain-neutral)
// ─────────────────────────────────────────────
export const DomainEnum = z.enum(["healthcare", "finance", "ecommerce", ""]);
export const RegionEnum = z.enum(["pakistan", "usa", "uk_eu", "middle_east", "other"]);
export const OrgTypeEnum = z.enum(["public", "private", "ngo"]);
export const SystemScaleEnum = z.enum(["small", "medium", "large", "enterprise"]);
export const DeploymentEnum = z.enum(["public_cloud", "private_cloud", "on_prem", "hybrid", "unknown"]);
export const AvailabilityEnum = z.enum(["business_hours", "extended", "24x7"]);
export const RegulatoryEnum = z.enum(["none", "basic", "strict"]);
export const RiskToleranceEnum = z.enum(["low", "medium", "high"]);
export const BusinessCriticalityEnum = z.enum(["nice_to_have", "important", "mission_critical"]);
export const AssumptionPolicyEnum = z.enum(["ask_when_unclear", "assume_defaults"]);
export const DeliveryPreferenceEnum = z.enum(["lean_mvp", "balanced", "full_spec"]);
export const IntentModeEnum = z.enum(["manual", "auto_extract"]);

export const DATA_CLASS_OPTIONS = [
    "pii", "sensitive_personal", "financial_info",
    "transaction_data", "health_data", "public_data"
] as const;

export const QUALITY_ATTRIBUTE_OPTIONS = [
    "security", "reliability", "performance",
    "usability", "scalability", "maintainability"
] as const;

export const INTENT_TYPES = [
    "integration", "localization", "hosting",
    "security", "reporting", "workflow", "constraint", "other"
] as const;

// ─────────────────────────────────────────────
// Sub-schemas
// ─────────────────────────────────────────────
export const IntentItemSchema = z.object({
    type: z.enum(INTENT_TYPES),
    text: z.string(),
    priority: z.enum(["high", "medium", "low"]),
    uncertainty: z.enum(["low", "medium", "high"]),
});
export type IntentItem = z.infer<typeof IntentItemSchema>;

// ─────────────────────────────────────────────
// Step schemas (used for per-step validation)
// ─────────────────────────────────────────────
export const StepContextSchema = z.object({
    project_name: z.string().min(2, "Project name is required"),
    domain: DomainEnum.default(""),
    domain_override: z.boolean().default(false),
    region: RegionEnum.optional(),
    org_type: OrgTypeEnum.optional(),
    system_scale: SystemScaleEnum.optional(),
    deployment_model: DeploymentEnum.optional(),
});

export const StepActorsSchema = z.object({
    primary_users: z.array(z.string()).default([]),
    operator_roles: z.array(z.string()).default([]),
    external_stakeholders: z.array(z.string()).default([]),
    custom_roles: z.array(z.string()).default([]),
});

export const CapabilityModuleSchema = z.record(z.string(), z.array(z.string())); // moduleId → subOptions[]
export const StepCapabilitiesSchema = z.object({
    selected_modules: CapabilityModuleSchema.default({}),
});

export const StepOperationsSchema = z.object({
    availability: AvailabilityEnum.optional(),
    peak_concurrent_users: z.number().int().min(1).optional(),
    offline_mode: z.boolean().default(false),
    languages: z.array(z.string()).default(["English"]),
    multi_region: z.boolean().default(false),
});

export const StepDataComplianceSchema = z.object({
    data_classes: z.array(z.string()).default([]),
    audit_logging: z.boolean().default(false),
    retention_years: z.number().int().min(0).optional(),
    regulatory_awareness: RegulatoryEnum.optional(),
    known_constraints: z.array(z.string()).default([]),
    unknowns: z.string().optional(),
});

export const StepQualityRiskSchema = z.object({
    top_quality_attributes: z.array(z.string()).max(3).default([]),
    delivery_preference: DeliveryPreferenceEnum.optional(),
    risk_tolerance: RiskToleranceEnum.optional(),
    business_criticality: BusinessCriticalityEnum.optional(),
    assumption_policy: AssumptionPolicyEnum.optional(),
});

export const StepCustomNeedsSchema = z.object({
    raw_notes: z.string().optional(),
    intent_mode: IntentModeEnum.default("manual"),
    selected_chips: z.array(z.string()).default([]),
    intents: z.array(IntentItemSchema).default([]),
});

// ─────────────────────────────────────────────
// Full intake schema (RequirementsIntakeV1)
// ─────────────────────────────────────────────
export const RequirementsIntakeSchema = z.object({
    context: StepContextSchema,
    actors: StepActorsSchema,
    capabilities: StepCapabilitiesSchema,
    operations: StepOperationsSchema,
    data_compliance: StepDataComplianceSchema,
    quality_risk: StepQualityRiskSchema,
    custom_needs: StepCustomNeedsSchema,
});

export type RequirementsIntake = z.infer<typeof RequirementsIntakeSchema>;
export type StepContext = z.infer<typeof StepContextSchema>;
export type StepActors = z.infer<typeof StepActorsSchema>;
export type StepCapabilities = z.infer<typeof StepCapabilitiesSchema>;
export type StepOperations = z.infer<typeof StepOperationsSchema>;
export type StepDataCompliance = z.infer<typeof StepDataComplianceSchema>;
export type StepQualityRisk = z.infer<typeof StepQualityRiskSchema>;
export type StepCustomNeeds = z.infer<typeof StepCustomNeedsSchema>;

// ─────────────────────────────────────────────
// Default intake state
// ─────────────────────────────────────────────
export const DEFAULT_INTAKE: RequirementsIntake = {
    context: {
        project_name: "",
        domain: "",
        domain_override: false,
    },
    actors: {
        primary_users: [],
        operator_roles: [],
        external_stakeholders: [],
        custom_roles: [],
    },
    capabilities: { selected_modules: {} },
    operations: {
        offline_mode: false,
        languages: ["English"],
        multi_region: false,
    },
    data_compliance: {
        data_classes: [],
        audit_logging: false,
        known_constraints: [],
    },
    quality_risk: {
        top_quality_attributes: [],
    },
    custom_needs: {
        intent_mode: "manual",
        selected_chips: [],
        intents: [],
    },
};
