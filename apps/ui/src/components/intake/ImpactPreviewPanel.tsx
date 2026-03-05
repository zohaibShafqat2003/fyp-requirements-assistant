"use client";

import { CoverageMeter } from "./CoverageMeter";
import { computeCoverage } from "@/lib/intake/coverageScore";
import { computeImpacts, computeWarnings } from "@/lib/intake/impactRules";
import type { RequirementsIntake } from "@/lib/contracts/requirementsIntake.schema";

const DELIVERY_LABELS: Record<string, string> = { lean_mvp: "Lean MVP", balanced: "Balanced", full_spec: "Full Spec" };
const SEVERITY_ICONS: Record<string, string> = { info: "✅", warning: "⚠️", tip: "💡" };

function severityStyle(s: string): React.CSSProperties {
    if (s === "info") return { backgroundColor: "var(--accent-bg)", borderColor: "var(--accent)", color: "var(--accent)" };
    if (s === "warning") return { backgroundColor: "var(--warning-bg)", borderColor: "var(--warning)", color: "var(--warning-text)" };
    return { backgroundColor: "var(--tip-bg)", borderColor: "var(--tip)", color: "var(--tip-text)" };
}

const cardStyle: React.CSSProperties = { backgroundColor: "var(--card)", border: "1px solid var(--border)" };

interface Props { intake: RequirementsIntake; }

export function ImpactPreviewPanel({ intake }: Props) {
    const coverage = computeCoverage(intake);
    const impacts = computeImpacts(intake);
    const warnings = computeWarnings(intake);
    const delivery = intake.quality_risk.delivery_preference;

    return (
        <div className="space-y-3">
            {/* Coverage */}
            <div className="rounded-xl p-4" style={cardStyle}>
                <CoverageMeter score={coverage.total} sections={coverage.sections} />
                {coverage.missing.length > 0 && (
                    <div className="mt-3 pt-3" style={{ borderTop: "1px solid var(--bar-track)" }}>
                        <p className="text-[10px] uppercase font-semibold mb-1.5 tracking-wide" style={{ color: "var(--text-3)" }}>Missing</p>
                        <div className="flex flex-wrap gap-1">
                            {coverage.missing.slice(0, 5).map(m => (
                                <span key={m} className="px-2 py-0.5 rounded-md text-[10px] border"
                                    style={{ backgroundColor: "var(--chip)", borderColor: "var(--border)", color: "var(--text-3)" }}>{m}</span>
                            ))}
                            {coverage.missing.length > 5 && (
                                <span className="px-2 py-0.5 rounded-md text-[10px] border"
                                    style={{ backgroundColor: "var(--chip)", borderColor: "var(--border)", color: "var(--text-3)" }}>
                                    +{coverage.missing.length - 5} more
                                </span>
                            )}
                        </div>
                    </div>
                )}
                {coverage.inconsistencies.length > 0 && (
                    <div className="mt-3 pt-3" style={{ borderTop: "1px solid var(--warning)", borderTopWidth: "1px", opacity: 0.4 }}>
                        <p className="text-[10px] uppercase font-semibold mb-1.5 tracking-wide" style={{ color: "var(--warning)" }}>⚠ Score Deductions</p>
                        <div className="space-y-1">
                            {coverage.inconsistencies.map((msg, i) => (
                                <p key={i} className="text-[10px] leading-relaxed" style={{ color: "var(--warning-text)" }}>— {msg}</p>
                            ))}
                        </div>
                    </div>
                )}
            </div>

            {/* Impact flags */}
            {impacts.length > 0 && (
                <div className="rounded-xl p-4" style={cardStyle}>
                    <p className="text-[10px] font-semibold uppercase tracking-wide mb-2.5" style={{ color: "var(--text-3)" }}>Impact Preview</p>
                    <div className="space-y-2">
                        {impacts.map(flag => (
                            <div key={flag.id} className="rounded-lg border p-2.5 text-xs" style={severityStyle(flag.severity)}>
                                <p className="font-semibold flex items-center gap-1.5">
                                    <span>{SEVERITY_ICONS[flag.severity]}</span> {flag.label}
                                </p>
                                <p className="mt-1 leading-relaxed opacity-80" style={{ color: "var(--text-2)" }}>{flag.detail}</p>
                            </div>
                        ))}
                    </div>
                </div>
            )}

            {/* Cross-field warnings */}
            {warnings.length > 0 && (
                <div className="rounded-xl border p-4" style={{ backgroundColor: "var(--warning-bg)", borderColor: "var(--warning)" }}>
                    <p className="text-[10px] font-semibold uppercase tracking-wide mb-2" style={{ color: "var(--warning)" }}>Cross-field Warnings</p>
                    <div className="space-y-1.5">
                        {warnings.map(w => (
                            <p key={w.id} className="text-[11px] leading-relaxed" style={{ color: "var(--warning-text)" }}>⚠️ {w.message}</p>
                        ))}
                    </div>
                </div>
            )}

            {/* Output mode */}
            <div className="rounded-xl p-4" style={cardStyle}>
                <p className="text-[10px] font-semibold uppercase tracking-wide mb-2.5" style={{ color: "var(--text-3)" }}>Output Mode</p>
                <div className="flex gap-1.5">
                    {(["lean_mvp", "balanced", "full_spec"] as const).map(mode => (
                        <div key={mode}
                            className="flex-1 text-center py-1.5 rounded-lg text-[10px] font-semibold border transition-all"
                            style={delivery === mode
                                ? { backgroundColor: "var(--accent-solid)", borderColor: "var(--chip-active-bd)", color: "#fff", boxShadow: `0 0 12px var(--btn-glow)` }
                                : { backgroundColor: "var(--chip)", borderColor: "var(--border)", color: "var(--text-3)" }
                            }
                        >
                            {DELIVERY_LABELS[mode]}
                        </div>
                    ))}
                </div>
            </div>
        </div>
    );
}
