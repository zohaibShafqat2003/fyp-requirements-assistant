// apps/ui/src/lib/intake/impactRules.ts
import type { RequirementsIntake } from "@/lib/contracts/requirementsIntake.schema";

export type ImpactSeverity = "info" | "warning" | "tip";

export interface ImpactFlag {
    id: string;
    severity: ImpactSeverity;
    label: string;
    detail: string;
}

export interface CrossFieldWarning {
    id: string;
    message: string;
}

/** Deterministic impact flags from intake state */
export function computeImpacts(intake: RequirementsIntake): ImpactFlag[] {
    const flags: ImpactFlag[] = [];

    if (intake.context.region === "uk_eu") {
        flags.push({ id: "gdpr", severity: "info", label: "Data Protection Emphasis", detail: "GDPR-style consent, retention, and right-to-erasure requirements will be added." });
    }
    if (intake.context.region === "pakistan") {
        flags.push({ id: "pk_reg", severity: "info", label: "National Compliance Emphasis", detail: "Applicable national data protection regulations will be included in constraints." });
    }
    if (intake.data_compliance.data_classes.includes("transaction_data")) {
        flags.push({ id: "audit", severity: "info", label: "Audit + Integrity Required", detail: "Transaction data triggers integrity protection, audit trails, and fraud risk NFRs." });
    }
    if (intake.data_compliance.data_classes.includes("health_data")) {
        flags.push({ id: "health_privacy", severity: "info", label: "Health Data Confidentiality", detail: "Strict access controls and confidentiality requirements will be generated." });
    }
    if (intake.operations.availability === "24x7") {
        flags.push({ id: "ha", severity: "info", label: "HA / Failover Required", detail: "24×7 availability requires high availability architecture, failover, and monitoring stories." });
    }
    if (intake.quality_risk.risk_tolerance === "low") {
        flags.push({ id: "strict", severity: "info", label: "Strict Acceptance Criteria", detail: "Low risk tolerance means stricter INVEST/ISO thresholds and fewer default assumptions." });
    }
    if (intake.quality_risk.assumption_policy === "ask_when_unclear") {
        flags.push({ id: "clarify", severity: "tip", label: "Clarification Mode On", detail: "Ambiguous requirements will trigger clarification questions rather than assumptions." });
    }
    if (intake.quality_risk.business_criticality === "mission_critical") {
        flags.push({ id: "critical", severity: "warning", label: "Mission-Critical System", detail: "Downtime or data loss is unacceptable — reliability and recovery stories will be prioritized." });
    }
    if (intake.operations.offline_mode) {
        flags.push({ id: "offline", severity: "info", label: "Offline + Sync Required", detail: "Offline mode requires conflict resolution and sync-on-reconnect stories." });
    }
    if (intake.operations.multi_region) {
        flags.push({ id: "multiregion", severity: "info", label: "Multi-Region Deployment", detail: "Data residency controls and cross-region consistency stories will be generated." });
    }
    if ((intake.operations.languages ?? []).length > 1) {
        flags.push({ id: "i18n", severity: "info", label: "Localization Required", detail: "Multi-language support requires locale-aware formatting and translation stories." });
    }
    if (intake.data_compliance.audit_logging) {
        flags.push({ id: "audit_log", severity: "info", label: "Audit Logging Stories", detail: "Audit trail requirements will produce dedicated NFR and logging user stories." });
    }
    if (intake.quality_risk.top_quality_attributes.includes("security")) {
        flags.push({ id: "security", severity: "info", label: "Security NFRs Prioritized", detail: "Security is a top attribute — authentication, authorization, and threat model stories will be generated." });
    }

    // Suggested stakeholders — tip when compliance data is selected but no external stakeholders
    const hasComplianceData =
        intake.data_compliance.data_classes.includes("health_data") ||
        intake.data_compliance.data_classes.includes("financial_info") ||
        intake.data_compliance.data_classes.includes("pii");
    const hasExternalActors = (intake.actors.external_stakeholders ?? []).length > 0;
    if (hasComplianceData && !hasExternalActors) {
        flags.push({ id: "suggest_reg", severity: "tip", label: "Suggested Stakeholders", detail: "Compliance data selected — consider adding Regulator or Auditor to Step 2. Missing roles = missing journeys." });
    }

    // Clarification needed — when unknowns textarea has content
    const hasUnknowns = (intake.data_compliance.unknowns ?? "").trim().length > 10;
    if (hasUnknowns) {
        flags.push({ id: "clarify_needed", severity: "tip", label: "Clarification Questions Enabled", detail: "Unknowns you entered will produce structured clarification questions instead of assumptions." });
    }

    return flags;
}

/** Cross-field warnings — inconsistencies the user should address */
export function computeWarnings(intake: RequirementsIntake): CrossFieldWarning[] {
    const warnings: CrossFieldWarning[] = [];
    const modules = Object.keys(intake.capabilities.selected_modules ?? {});

    if (
        intake.data_compliance.data_classes.includes("transaction_data") &&
        !modules.includes("transactions")
    ) {
        warnings.push({ id: "tx_cap", message: "Transaction data selected but no Transactions capability — stories won't be generated for it." });
    }
    if (
        intake.data_compliance.data_classes.includes("health_data") &&
        !modules.includes("records_management")
    ) {
        warnings.push({ id: "health_rec", message: "Health data selected but no Records Management — patient record stories may be missing." });
    }
    if (
        intake.operations.availability === "24x7" &&
        !intake.quality_risk.top_quality_attributes.includes("reliability")
    ) {
        warnings.push({ id: "ha_rel", message: "24×7 availability selected but Reliability is not a top quality attribute." });
    }
    if (
        (intake.data_compliance.data_classes.includes("financial_info") || intake.data_compliance.data_classes.includes("transaction_data")) &&
        !intake.actors.external_stakeholders.some(s => s.toLowerCase().includes("regulator") || s.toLowerCase().includes("payment"))
    ) {
        warnings.push({ id: "fin_reg", message: "Financial data selected but no regulator or payment provider stakeholder." });
    }
    if (
        (intake.custom_needs.raw_notes ?? "").trim().length > 20 &&
        (intake.custom_needs.selected_chips ?? []).length === 0 &&
        intake.custom_needs.intents.length === 0
    ) {
        warnings.push({ id: "free_text", message: "Custom notes entered but no chips or intents selected — free text alone may produce generic constraints." });
    }
    return warnings;
}
