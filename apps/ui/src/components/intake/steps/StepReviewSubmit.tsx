"use client";
// StepReviewSubmit — Theme-aware (CSS variables)

import { useState } from "react";
import { Copy, Check, Zap } from "lucide-react";
import { compileBriefInput } from "@/lib/intake/compiler";
import { computeStepStatuses } from "@/lib/intake/stepValidator";
import type { RequirementsIntake } from "@/lib/contracts/requirementsIntake.schema";

const MODULE_LABELS: Record<string, string> = {
    identity_access: "Identity & Access", records_management: "Core Records", transactions: "Transactions",
    search: "Search & Filters", notifications: "Notifications", reporting: "Reporting", integrations: "Integrations",
};

interface Props {
    intake: RequirementsIntake;
    onSubmit?: () => void;
    isSubmitting?: boolean;
    submitError?: string | null;
}

export function StepReviewSubmit({ intake, onSubmit, isSubmitting, submitError }: Props) {
    const [copied, setCopied] = useState(false);
    const brief = compileBriefInput(intake);
    const json = JSON.stringify(brief, null, 2);
    const scopeWords = brief.scope.trim().split(/\s+/).length;
    const selectedModules = Object.keys(intake.capabilities.selected_modules ?? {});
    const statuses = computeStepStatuses(intake);
    const warnSteps = statuses.map((s, i) => ({ s, i })).filter(({ s }) => s === "warn");
    const stepLabels = ["Context", "Actors", "Capabilities", "Operations", "Compliance", "Quality", "Custom Needs"];
    const canSubmit = !!brief.title && selectedModules.length > 0;

    const copy = async () => { await navigator.clipboard.writeText(json); setCopied(true); setTimeout(() => setCopied(false), 2000); };

    const cardStyle: React.CSSProperties = { backgroundColor: "var(--card)", border: "1px solid var(--border)" };

    return (
        <div className="space-y-5">
            {/* Stats strip */}
            <div className="grid grid-cols-4 gap-3">
                {[
                    { label: "Constraints", value: brief.constraints.length, hasValue: brief.constraints.length > 0 },
                    { label: "Scope words", value: scopeWords, hasValue: true },
                    { label: "Modules", value: selectedModules.length, hasValue: selectedModules.length > 0 },
                    { label: "Domain", value: brief.domain_hint || "Auto", hasValue: true },
                ].map(stat => (
                    <div key={stat.label} className="rounded-xl p-3 text-center" style={cardStyle}>
                        <p className="text-xl font-bold" style={{ color: stat.hasValue ? "var(--accent)" : "var(--text-4)" }}>{stat.value}</p>
                        <p className="text-[10px] uppercase mt-0.5" style={{ color: "var(--text-4)" }}>{stat.label}</p>
                    </div>
                ))}
            </div>

            {/* Project + Modules */}
            <div className="grid grid-cols-2 gap-3">
                <div className="rounded-xl p-4" style={cardStyle}>
                    <p className="text-xs uppercase mb-1 font-semibold" style={{ color: "var(--text-4)" }}>Project</p>
                    <p className="text-sm font-bold" style={{ color: brief.title ? "var(--text-1)" : "var(--text-4)" }}>
                        {brief.title || <em>No title yet</em>}
                    </p>
                </div>
                <div className="rounded-xl p-4" style={cardStyle}>
                    <p className="text-xs uppercase mb-1 font-semibold" style={{ color: "var(--text-4)" }}>Selected Modules</p>
                    {selectedModules.length === 0 ? (
                        <p className="text-xs italic" style={{ color: "var(--text-4)" }}>None selected</p>
                    ) : (
                        <div className="flex flex-wrap gap-1">
                            {selectedModules.map(m => (
                                <span key={m} className="px-1.5 py-0.5 rounded text-[10px] border"
                                    style={{ backgroundColor: "var(--accent-bg)", borderColor: "var(--accent)", color: "var(--accent)" }}>
                                    {MODULE_LABELS[m] ?? m}
                                </span>
                            ))}
                        </div>
                    )}
                </div>
            </div>

            {/* Scope */}
            <div className="rounded-xl p-4" style={cardStyle}>
                <div className="flex items-center justify-between mb-1">
                    <p className="text-xs uppercase font-semibold" style={{ color: "var(--text-4)" }}>Compiled Scope</p>
                    <span className="text-[10px]" style={{ color: "var(--text-5)" }}>{scopeWords} words</span>
                </div>
                <p className="text-sm leading-relaxed" style={{ color: "var(--text-2)" }}>{brief.scope}</p>
            </div>

            {/* Constraints */}
            <div className="rounded-xl p-4" style={cardStyle}>
                <div className="flex items-center gap-2 mb-2">
                    <p className="text-xs uppercase font-semibold" style={{ color: "var(--text-4)" }}>Generated Constraints</p>
                    <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold border"
                        style={brief.constraints.length > 0
                            ? { backgroundColor: "var(--success-bg)", borderColor: "var(--success)", color: "var(--success)" }
                            : { backgroundColor: "var(--chip)", borderColor: "var(--border)", color: "var(--text-4)" }
                        }>{brief.constraints.length} total</span>
                </div>
                {brief.constraints.length === 0 ? (
                    <p className="text-xs italic" style={{ color: "var(--text-4)" }}>No constraints derived — fill in operations, compliance, and quality sections.</p>
                ) : (
                    <ul className="space-y-1.5">
                        {brief.constraints.map((c, i) => (
                            <li key={i} className="flex items-start gap-2 text-xs leading-relaxed" style={{ color: "var(--text-2)" }}>
                                <span className="mt-0.5 shrink-0" style={{ color: "var(--accent)" }}>•</span>{c}
                            </li>
                        ))}
                    </ul>
                )}
            </div>

            {/* JSON preview */}
            <div className="rounded-xl overflow-hidden border" style={{ borderColor: "var(--border)" }}>
                <div className="flex items-center justify-between px-4 py-2.5 border-b"
                    style={{ backgroundColor: "var(--card)", borderColor: "var(--border)" }}>
                    <div>
                        <p className="text-xs font-semibold font-mono" style={{ color: "var(--text-2)" }}>BriefInput — POST /maf/hello payload</p>
                        <p className="text-[10px] mt-0.5" style={{ color: "var(--text-4)" }}>Exactly what the backend receives · deterministic</p>
                    </div>
                    <button type="button" onClick={copy}
                        className="flex items-center gap-1.5 text-xs px-2 py-1.5 rounded transition-colors"
                        style={{ color: "var(--text-3)" }}>
                        {copied ? <Check className="w-3.5 h-3.5" style={{ color: "var(--success)" }} /> : <Copy className="w-3.5 h-3.5" />}
                        {copied ? "Copied!" : "Copy"}
                    </button>
                </div>
                <pre className="p-4 text-xs font-mono overflow-auto max-h-56 leading-relaxed"
                    style={{ backgroundColor: "var(--code-bg)", color: "var(--success)" }}>{json}</pre>
            </div>

            {/* Warnings */}
            {warnSteps.length > 0 && (
                <div className="rounded-xl border p-4" style={{ backgroundColor: "var(--warning-bg)", borderColor: "var(--warning)" }}>
                    <p className="text-xs font-semibold mb-2" style={{ color: "var(--warning)" }}>⚠ Steps with incomplete fields (optional)</p>
                    <div className="flex flex-wrap gap-1.5">
                        {warnSteps.map(({ i }) => (
                            <span key={i} className="px-2 py-0.5 rounded text-xs border"
                                style={{ backgroundColor: "var(--warning-bg)", borderColor: "var(--warning)", color: "var(--warning-text)" }}>
                                {stepLabels[i]}
                            </span>
                        ))}
                    </div>
                </div>
            )}
            {!brief.title && (
                <div className="rounded-lg border px-4 py-3" style={{ backgroundColor: "var(--warning-bg)", borderColor: "var(--warning)" }}>
                    <p className="text-xs" style={{ color: "var(--warning-text)" }}>⚠️ <strong>Project name is required</strong> — go to Step 1.</p>
                </div>
            )}
            {selectedModules.length === 0 && (
                <div className="rounded-lg border px-4 py-3" style={{ backgroundColor: "var(--warning-bg)", borderColor: "var(--warning)" }}>
                    <p className="text-xs" style={{ color: "var(--warning-text)" }}>⚠️ <strong>No capability modules selected</strong> — go to Step 3.</p>
                </div>
            )}
            {submitError && (
                <div className="rounded-lg border px-4 py-3" style={{ backgroundColor: "var(--danger-bg)", borderColor: "var(--danger)" }}>
                    <p className="text-xs" style={{ color: "var(--danger)" }}>❌ {submitError}</p>
                </div>
            )}

            {/* Submit */}
            {onSubmit && (
                <button type="button" onClick={onSubmit} disabled={isSubmitting || !canSubmit}
                    className="w-full h-12 rounded-xl text-white font-semibold text-sm transition-all flex items-center justify-center gap-2 disabled:opacity-40"
                    style={{ backgroundColor: "var(--accent-solid)", boxShadow: `0 4px 14px var(--btn-glow)` }}>
                    {isSubmitting ? (
                        <>
                            <svg className="w-4 h-4 animate-spin" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                            </svg>
                            Generating…
                        </>
                    ) : (
                        <><Zap className="w-4 h-4" /> Generate Structured Requirements</>
                    )}
                </button>
            )}
            <p className="text-center text-xs" style={{ color: "var(--text-5)" }}>
                {brief.constraints.length} constraint{brief.constraints.length !== 1 ? "s" : ""} · {scopeWords}-word scope · Deterministic output
            </p>
        </div>
    );
}
