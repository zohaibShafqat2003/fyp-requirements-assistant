"use client";
// apps/ui/src/components/intake/steps/StepQualityRisk.tsx

import { StepCard, FieldGroup } from "@/components/intake/ui/StepCard";
import { MultiSelectChips } from "@/components/intake/ui/MultiSelectChips";
import type { StepQualityRisk } from "@/lib/contracts/requirementsIntake.schema";

const QUALITY_OPTIONS = [
    { value: "security", label: "🔒 Security" },
    { value: "reliability", label: "⚡ Reliability" },
    { value: "performance", label: "🚀 Performance" },
    { value: "usability", label: "🎨 Usability" },
    { value: "scalability", label: "📈 Scalability" },
    { value: "maintainability", label: "🔧 Maintainability" },
];

const DELIVERY_OPTIONS = [
    { value: "lean_mvp", label: "Lean MVP" },
    { value: "balanced", label: "Balanced" },
    { value: "full_spec", label: "Full Spec" },
];

const RISK_OPTIONS = [
    { value: "low", label: "Low — strict criteria, minimal assumptions" },
    { value: "medium", label: "Medium — reasonable balance" },
    { value: "high", label: "High — faster delivery, more assumptions" },
];

const CRITICALITY_OPTIONS = [
    { value: "nice_to_have", label: "Nice to have" },
    { value: "important", label: "Important" },
    { value: "mission_critical", label: "Mission critical" },
];

const selectClass = "w-full rounded-lg px-3 py-2.5 text-sm transition-colors focus:outline-none";

interface Props {
    data: StepQualityRisk;
    onChange: (next: StepQualityRisk) => void;
}

export function StepQualityRisk({ data, onChange }: Props) {
    const set = <K extends keyof StepQualityRisk>(k: K, v: StepQualityRisk[K]) =>
        onChange({ ...data, [k]: v });

    const remaining = 3 - (data.top_quality_attributes?.length ?? 0);

    return (
        <div className="space-y-5">
            <StepCard title="Quality Priorities" hint="Pick up to 3 — these directly affect story acceptance criteria and NFR generation.">
                <div className="flex items-center justify-between mb-1">
                    <span className="text-xs" style={{ color: "var(--text-3)" }}>Select up to 3 quality attributes</span>
                    <span className="text-xs font-medium" style={{ color: remaining === 0 ? "var(--success)" : "var(--text-3)" }}>
                        {remaining === 0 ? "✓ Max selected" : `${remaining} remaining`}
                    </span>
                </div>
                <MultiSelectChips
                    options={QUALITY_OPTIONS}
                    selected={data.top_quality_attributes ?? []}
                    onChange={v => set("top_quality_attributes", v)}
                    max={3}
                />
            </StepCard>

            <StepCard title="Delivery & Risk">
                <FieldGroup label="Delivery Preference">
                    <div className="flex gap-2">
                        {DELIVERY_OPTIONS.map(o => (
                            <button key={o.value} type="button"
                                className="flex-1 py-2.5 rounded-lg text-sm font-medium border transition-all"
                                style={data.delivery_preference === o.value
                                    ? { backgroundColor: "var(--accent-solid)", borderColor: "var(--chip-active-bd)", color: "#fff" }
                                    : { backgroundColor: "var(--chip)", borderColor: "var(--border)", color: "var(--text-2)" }}
                                onClick={() => set("delivery_preference", o.value as StepQualityRisk["delivery_preference"])}>
                                {o.label}
                            </button>
                        ))}
                    </div>
                </FieldGroup>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <FieldGroup label="Risk Tolerance">
                        <select className={selectClass} value={data.risk_tolerance ?? ""} onChange={e =>
                            set("risk_tolerance", (e.target.value || undefined) as StepQualityRisk["risk_tolerance"])}>
                            <option value="">Select</option>
                            {RISK_OPTIONS.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
                        </select>
                    </FieldGroup>

                    <FieldGroup label="Business Criticality">
                        <select className={selectClass} value={data.business_criticality ?? ""} onChange={e =>
                            set("business_criticality", (e.target.value || undefined) as StepQualityRisk["business_criticality"])}>
                            <option value="">Select</option>
                            {CRITICALITY_OPTIONS.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
                        </select>
                    </FieldGroup>
                </div>

                <FieldGroup label="When Requirements Are Unclear">
                    <div className="space-y-2">
                        {([
                            { val: "ask_when_unclear", label: "Ask clarifying questions", desc: "Safer — produces targeted questions for review" },
                            { val: "assume_defaults", label: "Assume reasonable defaults", desc: "Faster — system fills gaps with sensible assumptions" },
                        ] as const).map(opt => (
                            <label key={opt.val} className="flex items-start gap-3 p-3 rounded-lg border cursor-pointer transition-all"
                                style={{ backgroundColor: "var(--chip)", borderColor: data.assumption_policy === opt.val ? "var(--accent)" : "var(--border)" }}>
                                <input
                                    type="radio"
                                    name="assumption_policy"
                                    checked={data.assumption_policy === opt.val}
                                    onChange={() => set("assumption_policy", opt.val)}
                                    className="mt-0.5"
                                    style={{ accentColor: "var(--accent-solid)" }}
                                />
                                <div>
                                    <p className="text-sm font-medium" style={{ color: "var(--text-1)" }}>{opt.label}</p>
                                    <p className="text-xs" style={{ color: "var(--text-4)" }}>{opt.desc}</p>
                                </div>
                            </label>
                        ))}
                    </div>
                </FieldGroup>
            </StepCard>
        </div>
    );
}
