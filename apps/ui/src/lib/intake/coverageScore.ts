// apps/ui/src/lib/intake/coverageScore.ts
// ─────────────────────────────────────────────────────────────────────────────
// DEDUCTIVE COVERAGE SCORING (Fix: was additive 0→100, now deductive 100→0)
//
// Model:
//   • Start at 100.
//   • Deduct for missing required fields.
//   • Deduct extra for cross-field inconsistencies (makes coverage "real").
//
// Design principle: the score should drop noticeably when the user has made
// contradictory selections so they know to revisit — not just when they've
// skipped fields.
// ─────────────────────────────────────────────────────────────────────────────

import type { RequirementsIntake } from "@/lib/contracts/requirementsIntake.schema";

export interface SectionScore {
    label: string;
    /** Points deducted from 100 for this section (0 = perfect). */
    deducted: number;
    /** Max possible deduction for this section. */
    maxDeduction: number;
    /** 0–100 completeness for this section. */
    pct: number;
}

export interface CoverageResult {
    sections: SectionScore[];
    /** Overall score 0–100. */
    total: number;
    /** Human-readable list of missing or inconsistent items. */
    missing: string[];
    /** Specific cross-field warnings as separate list. */
    inconsistencies: string[];
}

// ── Helper: clamp ─────────────────────────────────────────────────────────────
const clamp = (n: number, min: number, max: number) => Math.max(min, Math.min(max, n));

// ── Deductive coverage ────────────────────────────────────────────────────────
export function computeCoverage(intake: RequirementsIntake): CoverageResult {
    let total = 100;
    const sections: SectionScore[] = [];
    const missing: string[] = [];
    const inconsistencies: string[] = [];

    function section(
        label: string,
        maxDeduction: number,
        deducted: number,
        missingItems: string[]
    ) {
        const d = clamp(deducted, 0, maxDeduction);
        total -= d;
        for (const m of missingItems) missing.push(m);
        sections.push({
            label,
            deducted: d,
            maxDeduction,
            pct: Math.round(((maxDeduction - d) / maxDeduction) * 100),
        });
    }

    // ── 1. Context (20 pts max) ──────────────────────────────────────────────
    {
        let d = 0;
        const miss: string[] = [];
        if (!intake.context.project_name?.trim()) { d += 8; miss.push("Project name"); }
        if (!intake.context.region) { d += 4; miss.push("Region"); }
        if (!intake.context.org_type) { d += 4; miss.push("Organisation type"); }
        if (!intake.context.system_scale) { d += 4; miss.push("System scale"); }
        section("Context", 20, d, miss);
    }

    // ── 2. Actors (15 pts max) ───────────────────────────────────────────────
    {
        let d = 0;
        const miss: string[] = [];
        if ((intake.actors.primary_users ?? []).length === 0) { d += 7; miss.push("Primary users"); }
        if ((intake.actors.operator_roles ?? []).length === 0) { d += 4; miss.push("Operator roles"); }
        if ((intake.actors.external_stakeholders ?? []).length === 0) { d += 4; miss.push("External stakeholders"); }
        section("Actors", 15, d, miss);
    }

    // ── 3. Capabilities (20 pts max) ────────────────────────────────────────
    {
        const moduleCount = Object.keys(intake.capabilities.selected_modules ?? {}).length;
        let d = 0;
        const miss: string[] = [];
        if (moduleCount === 0) { d = 20; miss.push("Capabilities"); }
        else { d = Math.max(0, 20 - moduleCount * 4); }
        section("Capabilities", 20, d, miss);
    }

    // ── 4. Operations (15 pts max) ──────────────────────────────────────────
    {
        let d = 0;
        const miss: string[] = [];
        if (!intake.operations.availability) { d += 8; miss.push("Availability target"); }
        if (!intake.operations.peak_concurrent_users) { d += 7; miss.push("Peak concurrent users"); }
        section("Operations", 15, d, miss);
    }

    // ── 5. Data & Compliance (15 pts max) ───────────────────────────────────
    {
        let d = 0;
        const miss: string[] = [];
        if ((intake.data_compliance.data_classes ?? []).length === 0) { d += 8; miss.push("Data classification"); }
        if (!intake.data_compliance.regulatory_awareness) { d += 4; miss.push("Regulatory awareness"); }
        if (!intake.data_compliance.retention_years) { d += 3; miss.push("Retention period"); }
        section("Data & Compliance", 15, d, miss);
    }

    // ── 6. Quality & Risk (10 pts max) ──────────────────────────────────────
    {
        let d = 0;
        const miss: string[] = [];
        if ((intake.quality_risk.top_quality_attributes ?? []).length === 0) { d += 5; miss.push("Quality attributes"); }
        if (!intake.quality_risk.risk_tolerance) { d += 3; miss.push("Risk tolerance"); }
        if (!intake.quality_risk.assumption_policy) { d += 2; miss.push("Assumption policy"); }
        section("Quality & Risk", 10, d, miss);
    }

    // ── 7. Custom Needs (5 pts max) ─────────────────────────────────────────
    {
        const hasNotes = (intake.custom_needs.raw_notes ?? "").trim().length > 10;
        const hasChips = (intake.custom_needs.selected_chips ?? []).length > 0;
        const d = hasNotes || hasChips ? 0 : 5;
        section("Custom Needs", 5, d, []);
    }

    // ── Cross-field inconsistency deductions ─────────────────────────────────
    const modules = Object.keys(intake.capabilities.selected_modules ?? {});
    const dataClasses = intake.data_compliance.data_classes ?? [];

    // Transactions without financial data
    if (modules.includes("transactions") && !dataClasses.includes("transaction_data") && !dataClasses.includes("financial_info")) {
        total -= 10;
        inconsistencies.push("Transactions capability selected but no financial/transaction data class chosen.");
    }

    // Health data without records management
    if (dataClasses.includes("health_data") && !modules.includes("records_management")) {
        total -= 10;
        inconsistencies.push("Health data selected but no Records Management capability — patient record stories may be missing.");
    }

    // Health data without audit logging
    if (dataClasses.includes("health_data") && !intake.data_compliance.audit_logging) {
        total -= 15;
        inconsistencies.push("Health data selected without audit logging — this is a high-risk compliance gap.");
    }

    // High business criticality but not 24x7 availability
    if (
        intake.quality_risk.business_criticality === "mission_critical" &&
        intake.operations.availability !== "24x7"
    ) {
        total -= 10;
        inconsistencies.push("Mission-critical system without 24×7 availability — availability SLA may be insufficient.");
    }

    // Offline mode but cloud-only deployment
    if (intake.operations.offline_mode && intake.context.deployment_model === "public_cloud") {
        total -= 5;
        inconsistencies.push("Offline mode selected with cloud-only deployment — conflict in connectivity assumptions.");
    }

    // Financial data without audit logging
    if (
        (dataClasses.includes("financial_info") || dataClasses.includes("transaction_data")) &&
        !intake.data_compliance.audit_logging
    ) {
        total -= 10;
        inconsistencies.push("Financial/transaction data without audit logging — consider enabling audit trails.");
    }

    // Reliability quality without HA availability
    if (
        (intake.quality_risk.top_quality_attributes ?? []).includes("reliability") &&
        intake.operations.availability === "business_hours"
    ) {
        total -= 5;
        inconsistencies.push("Reliability selected as top attribute but availability is limited to business hours.");
    }

    // Performance quality without peak users
    if (
        (intake.quality_risk.top_quality_attributes ?? []).includes("performance") &&
        !intake.operations.peak_concurrent_users
    ) {
        total -= 5;
        inconsistencies.push("Performance selected as top attribute but no peak concurrent users specified.");
    }

    return {
        sections,
        total: clamp(total, 0, 100),
        missing,
        inconsistencies,
    };
}
