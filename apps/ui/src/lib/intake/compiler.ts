// apps/ui/src/lib/intake/compiler.ts
// ─────────────────────────────────────────────────────────────────────────────
// DETERMINISTIC COMPILER: RequirementsIntake → Brief
//
// Rules:
//   1. Constraints are CONDITIONALLY gated — nothing fires unless the user
//      explicitly selected/enabled the triggering field.
//   2. Constraints are deduped (Set) and sorted alphabetically (determinism).
//   3. Title is normalised (trim, collapse whitespace, title case).
//   4. Scope is built from actual actor + capability selections, not a template.
//   5. Region compliance is generic — no framework names (GDPR/PDPA) hardcoded
//      here; that vocabulary lives in the backend.
// ─────────────────────────────────────────────────────────────────────────────

import type { RequirementsIntake } from "@/lib/contracts/requirementsIntake.schema";

// ── Fix 1: Title Normalisation ────────────────────────────────────────────────
export function normalizeTitle(title: string): string {
    return title
        .trim()
        .replace(/\s+/g, " ")
        .replace(/\b\w/g, (c) => c.toUpperCase());
}

// ── Capability module → short action label ────────────────────────────────────
const MODULE_LABELS: Record<string, string> = {
    identity_access: "identity and access management",
    records_management: "core record management",
    transactions: "transaction processing",
    search: "search and filtering",
    notifications: "notifications and communications",
    reporting: "reporting and analytics",
    integrations: "third-party integrations",
};

// ── Fix 2: Region compliance map — generic, no framework names ────────────────
// Actual regulation names (GDPR, PDPA, etc.) are injected by the backend from
// contracts; the UI only captures intent.
const REGION_COMPLIANCE: Record<string, string> = {
    uk_eu: "System must comply with applicable data protection and consent regulations in the UK/EU region.",
    usa: "System must comply with applicable federal and state-level privacy regulations in the United States.",
    pakistan: "System must comply with applicable national data protection and privacy regulations.",
    middle_east: "System must comply with applicable data protection and sovereignty regulations in the Middle East region.",
    other: "System must comply with applicable data protection regulations in the deployment region.",
};

// ── Fix 3: Data classification → security constraints ─────────────────────────
// Each entry fires ONLY if the user selected that data class.
const DATA_CONSTRAINTS: Record<string, string> = {
    pii: "Personal Identifiable Information must be encrypted at rest and in transit with strict access controls.",
    sensitive_personal: "Sensitive personal data must be handled with heightened confidentiality and restricted access policies.",
    financial_info: "Financial information must be protected with integrity controls, encryption, and access logging.",
    transaction_data: "Transaction records must be integrity-protected, auditable, and tamper-evident.",
    health_data: "Health data must be handled with strict confidentiality, role-based access controls, and access logging.",
    public_data: "Publicly accessible data must be clearly separated from confidential data in storage and APIs.",
};

// ── Fix 4: Quality attributes → NFR constraints ──────────────────────────────
// Each fires ONLY when that attribute is in top_quality_attributes.
const QUALITY_CONSTRAINTS: Record<string, string> = {
    security: "System must enforce strong authentication, role-based authorisation, and threat-aware access controls.",
    reliability: "System must ensure high availability and fault tolerance aligned with business-criticality requirements.",
    performance: null!, // injected dynamically with peak users if available
    usability: "System must meet accessibility and usability standards with clear error messaging and responsive design.",
    scalability: "System architecture must support horizontal scaling to handle increasing user and data loads.",
    maintainability: "System must be built with modular, well-documented code enabling straightforward maintenance and updates.",
};

// ── Fix 5: Smart scope from actors + capabilities ─────────────────────────────
export function compileScope(intake: RequirementsIntake): string {
    const modules = Object.keys(intake.capabilities.selected_modules ?? {}).sort();

    // Gather all actor types (primary + operator + external + custom)
    const allActors: string[] = [
        ...(intake.actors.primary_users ?? []),
        ...(intake.actors.operator_roles ?? []),
        ...(intake.actors.external_stakeholders ?? []),
        ...(intake.actors.custom_roles ?? []),
    ].filter(Boolean);

    // ── No selections at all
    if (modules.length === 0 && allActors.length === 0) {
        const name = intake.context.project_name?.trim();
        return name
            ? `${name} — requirements scope to be defined.`
            : "Requirements scope not yet defined.";
    }

    // ── Build actor clause
    let actorClause = "";
    if (allActors.length === 1) {
        actorClause = `enables ${allActors[0]}`;
    } else if (allActors.length === 2) {
        actorClause = `enables ${allActors[0]} and ${allActors[1]}`;
    } else if (allActors.length > 2) {
        const rest = [...allActors];
        const last = rest.pop();
        actorClause = `enables ${rest.join(", ")}, and ${last}`;
    }

    // ── Build capability clause
    const capLabels = modules.map(m => MODULE_LABELS[m] ?? m.replace(/_/g, " "));
    let capClause = "";
    if (capLabels.length === 1) {
        capClause = `with support for ${capLabels[0]}`;
    } else if (capLabels.length === 2) {
        capClause = `with support for ${capLabels[0]} and ${capLabels[1]}`;
    } else if (capLabels.length > 2) {
        const rest = [...capLabels];
        const last = rest.pop();
        capClause = `with support for ${rest.join(", ")}, and ${last}`;
    }

    // ── Compose final scope sentence
    if (actorClause && capClause) {
        return `This system ${actorClause} to perform core operational workflows, ${capClause}.`;
    }
    if (actorClause) {
        return `This system ${actorClause} to perform core operational workflows.`;
    }
    if (capClause) {
        return `This system provides ${capClause.replace("with support for ", "")} capabilities.`;
    }
    return `${intake.context.project_name?.trim() ?? "System"} — capabilities to be defined.`;
}

// ── Primary compiler ──────────────────────────────────────────────────────────
export function compileConstraints(intake: RequirementsIntake): string[] {
    const constraints = new Set<string>();

    // ── Region compliance (ONLY if region selected)
    if (intake.context.region && REGION_COMPLIANCE[intake.context.region]) {
        constraints.add(REGION_COMPLIANCE[intake.context.region]);
    }

    // ── Data classification (ONLY for each selected class)
    for (const dc of intake.data_compliance.data_classes ?? []) {
        const c = DATA_CONSTRAINTS[dc];
        if (c) constraints.add(c);
    }

    // ── Audit logging (ONLY if toggled ON)
    if (intake.data_compliance.audit_logging === true) {
        constraints.add(
            "All critical operations must be audit-logged with tamper-evident, non-repudiable records."
        );
    }

    // ── Regulatory strictness (ONLY if strict selected)
    if (intake.data_compliance.regulatory_awareness === "strict") {
        constraints.add(
            "System must meet strict regulatory compliance requirements with documented evidence of conformance."
        );
    }

    // ── Data retention (ONLY if a period is specified)
    if (intake.data_compliance.retention_years != null && intake.data_compliance.retention_years > 0) {
        constraints.add(
            `Data must be retained for a minimum of ${intake.data_compliance.retention_years} year(s) in accordance with compliance requirements.`
        );
    }

    // ── Offline mode (ONLY if toggled ON)
    if (intake.operations.offline_mode === true) {
        constraints.add(
            "System must support offline operation with secure data synchronisation upon reconnect."
        );
    }

    // ── Multi-region (ONLY if toggled ON)
    if (intake.operations.multi_region === true) {
        constraints.add(
            "System must support multi-region deployment with data residency controls and cross-region consistency."
        );
    }

    // ── Multi-language (ONLY if more than one language added)
    const langs = intake.operations.languages ?? ["English"];
    if (langs.length > 1) {
        constraints.add(
            "System must support multi-language interfaces with locale-appropriate date, number, and currency formatting."
        );
    }

    // ── Availability
    if (intake.operations.availability === "24x7") {
        constraints.add(
            "System must maintain 24×7 availability with automated failover, incident management, and recovery capabilities."
        );
    } else if (intake.operations.availability === "extended") {
        constraints.add(
            "System must maintain extended-hours availability beyond standard business hours with defined SLA."
        );
    }

    // ── Quality attributes (ONLY the selected ones)
    const qAttrs = intake.quality_risk.top_quality_attributes ?? [];
    for (const attr of qAttrs) {
        if (attr === "performance") {
            const peak = intake.operations.peak_concurrent_users;
            if (peak && peak > 0) {
                constraints.add(
                    `System must support at least ${peak} concurrent users without performance degradation under normal load.`
                );
            } else {
                constraints.add(
                    "System must meet defined response-time and throughput targets under projected peak load."
                );
            }
        } else {
            const c = QUALITY_CONSTRAINTS[attr];
            if (c) constraints.add(c);
        }
    }

    // ── Risk tolerance (ONLY if "low")
    if (intake.quality_risk.risk_tolerance === "low") {
        constraints.add(
            "Acceptance criteria must be unambiguous and strictly defined; no assumptions should be made without explicit confirmation."
        );
    }

    // ── Assumption policy (ONLY if "ask_when_unclear")
    if (intake.quality_risk.assumption_policy === "ask_when_unclear") {
        constraints.add(
            "Ambiguous requirements must produce clarification questions rather than defaulting to assumptions."
        );
    }

    // ── Business criticality (ONLY if mission_critical)
    if (intake.quality_risk.business_criticality === "mission_critical") {
        constraints.add(
            "System is mission-critical; unplanned downtime or data loss is not acceptable and recovery objectives must be explicitly defined."
        );
    }

    // ── Delivery preference (ONLY if lean_mvp)
    if (intake.quality_risk.delivery_preference === "lean_mvp") {
        constraints.add(
            "Initial release must focus on essential workflows; non-critical features must be explicitly deferred to future iterations."
        );
    }

    // ── Integrations module selected (not just chip — module is authoritative)
    const hasIntegrationsModule = !!(intake.capabilities.selected_modules ?? {})["integrations"];
    const hasIntegrationsChip = (intake.custom_needs.selected_chips ?? []).includes("integration_required");
    if (hasIntegrationsModule || hasIntegrationsChip) {
        constraints.add(
            "System must support third-party integrations via documented, versioned, and secure APIs."
        );
    }

    // ── Custom needs chips → constraints
    const CHIP_CONSTRAINTS: Record<string, string> = {
        offline_mode: "System must support offline operation with secure data synchronisation upon reconnect.",
        multi_language: "System must support multi-language interfaces with locale-appropriate formatting.",
        audit_logs: "All critical operations must be audit-logged with tamper-evident, non-repudiable records.",
        data_export: "System must support structured data export in standard formats (CSV, JSON, or PDF).",
        admin_dashboard: "System must include an administrative dashboard for operational monitoring and management.",
    };
    for (const chip of intake.custom_needs.selected_chips ?? []) {
        const c = CHIP_CONSTRAINTS[chip];
        if (c) constraints.add(c);
    }

    // ── Known constraints (user-typed — pass through directly)
    for (const kc of intake.data_compliance.known_constraints ?? []) {
        if (kc.trim()) constraints.add(kc.trim());
    }

    // Fix 3: Sort for determinism, Set dedupes automatically
    return [...constraints].sort();
}

// ── Final compiler entry point ────────────────────────────────────────────────
export function compileBriefInput(intake: RequirementsIntake): {
    title: string;
    scope: string;
    constraints: string[];
    domain_hint?: string;
} {
    return {
        title: normalizeTitle(intake.context.project_name ?? ""),
        scope: compileScope(intake),
        constraints: compileConstraints(intake),
        domain_hint: (intake.context.domain_override && intake.context.domain)
            ? intake.context.domain
            : undefined,
    };
}
