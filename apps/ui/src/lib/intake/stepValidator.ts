// apps/ui/src/lib/intake/stepValidator.ts
// Per-step completion status — drives the stepper badge (done | warn | empty).
// "done"  = all required fields filled, no inconsistency
// "warn"  = some optional fields missing, or cross-field issue
// "empty" = untouched step

import type { RequirementsIntake } from "@/lib/contracts/requirementsIntake.schema";

export type StepStatus = "done" | "warn" | "empty";

/** Returns status for each step index 0–7 */
export function computeStepStatuses(intake: RequirementsIntake): StepStatus[] {
    // Step 0 — Context
    const ctx = (() => {
        if (!intake.context.project_name?.trim()) return "empty";
        const missingOptional = !intake.context.region || !intake.context.org_type || !intake.context.system_scale;
        return missingOptional ? "warn" : "done";
    })();

    // Step 1 — Actors
    const actors = (() => {
        const hasPrimary = (intake.actors.primary_users ?? []).length > 0;
        if (!hasPrimary) return "empty";
        const hasExt = (intake.actors.external_stakeholders ?? []).length > 0;
        return hasExt ? "done" : "warn";
    })();

    // Step 2 — Capabilities
    const caps = (() => {
        const count = Object.keys(intake.capabilities.selected_modules ?? {}).length;
        if (count === 0) return "empty";
        return count >= 2 ? "done" : "warn";
    })();

    // Step 3 — Operations
    const ops = (() => {
        if (!intake.operations.availability) return "empty";
        return intake.operations.peak_concurrent_users ? "done" : "warn";
    })();

    // Step 4 — Data & Compliance
    const data = (() => {
        const hasClasses = (intake.data_compliance.data_classes ?? []).length > 0;
        if (!hasClasses) return "empty";
        const hasReg = !!intake.data_compliance.regulatory_awareness;
        return hasReg ? "done" : "warn";
    })();

    // Step 5 — Quality & Risk
    const qual = (() => {
        const hasAttrs = (intake.quality_risk.top_quality_attributes ?? []).length > 0;
        if (!hasAttrs) return "empty";
        const hasRisk = !!intake.quality_risk.risk_tolerance && !!intake.quality_risk.assumption_policy;
        return hasRisk ? "done" : "warn";
    })();

    // Step 6 — Custom Needs (always optional)
    const custom = (() => {
        const hasText = (intake.custom_needs.raw_notes ?? "").trim().length > 5;
        const hasChips = (intake.custom_needs.selected_chips ?? []).length > 0;
        if (!hasText && !hasChips) return "empty";
        return "done";
    })();

    // Step 7 — Review (done if project name present + ≥1 constraint will be generated)
    const review = (() => {
        const hasTitle = !!intake.context.project_name?.trim();
        const hasCaps = Object.keys(intake.capabilities.selected_modules ?? {}).length > 0;
        if (!hasTitle) return "empty";
        return hasCaps ? "done" : "warn";
    })();

    return [ctx, actors, caps, ops, data, qual, custom, review];
}
