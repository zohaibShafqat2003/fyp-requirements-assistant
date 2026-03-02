"use client";
// apps/ui/src/components/intake/steps/StepDataCompliance.tsx

import { StepCard, FieldGroup } from "@/components/intake/ui/StepCard";
import { ToggleField } from "@/components/intake/ui/ToggleField";
import { TagInput } from "@/components/intake/ui/TagInput";
import type { StepDataCompliance } from "@/lib/contracts/requirementsIntake.schema";

const DATA_CLASS_OPTIONS = [
    { value: "pii", label: "PII", desc: "Names, addresses, IDs" },
    { value: "sensitive_personal", label: "Sensitive Personal", desc: "Beliefs, biometrics" },
    { value: "financial_info", label: "Financial Data", desc: "Bank accounts, balances" },
    { value: "transaction_data", label: "Transaction Data", desc: "Payments, receipts" },
    { value: "health_data", label: "Health Data", desc: "Medical records" },
    { value: "public_data", label: "Public Data", desc: "Publicly accessible" },
];

const RETENTION_OPTIONS = [
    { value: "1", label: "1 year" },
    { value: "3", label: "3 years" },
    { value: "5", label: "5 years" },
    { value: "7", label: "7 years" },
    { value: "10", label: "10 years" },
];

const REGULATORY_OPTIONS = [
    { value: "none", label: "None" },
    { value: "basic", label: "Basic awareness" },
    { value: "strict", label: "Strict compliance required" },
];

const selectClass = "w-full rounded-lg px-3 py-2.5 text-sm transition-colors focus:outline-none";

interface Props {
    data: StepDataCompliance;
    onChange: (next: StepDataCompliance) => void;
}

export function StepDataCompliance({ data, onChange }: Props) {
    const set = <K extends keyof StepDataCompliance>(k: K, v: StepDataCompliance[K]) =>
        onChange({ ...data, [k]: v });

    const toggleClass = (val: string) => {
        const classes = data.data_classes ?? [];
        set("data_classes", classes.includes(val) ? classes.filter(c => c !== val) : [...classes, val]);
    };

    return (
        <div className="space-y-5">
            <StepCard title="Data Classification" hint="Select all data types your system will handle. This affects compliance and security requirements.">
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                    {DATA_CLASS_OPTIONS.map(opt => {
                        const active = (data.data_classes ?? []).includes(opt.value);
                        return (
                            <button
                                key={opt.value}
                                type="button"
                                onClick={() => toggleClass(opt.value)}
                                className="p-3 rounded-lg border text-left transition-all"
                                style={active
                                    ? { backgroundColor: "var(--accent-bg)", borderColor: "var(--accent)", color: "var(--text-1)" }
                                    : { backgroundColor: "var(--chip)", borderColor: "var(--border)", color: "var(--text-3)" }
                                }
                            >
                                <p className="text-sm font-medium" style={{ color: active ? "var(--accent)" : "var(--text-1)" }}>{opt.label}</p>
                                <p className="text-xs mt-0.5" style={{ color: "var(--text-4)" }}>{opt.desc}</p>
                            </button>
                        );
                    })}
                </div>
            </StepCard>

            <StepCard title="Compliance & Audit">
                <div className="space-y-3">
                    <ToggleField
                        label="Audit Logs Required"
                        hint="All critical operations must be logged with tamper-evident records"
                        checked={data.audit_logging}
                        onChange={v => set("audit_logging", v)}
                    />
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mt-2">
                    <FieldGroup label="Data Retention Period">
                        <select className={selectClass} value={data.retention_years ?? ""} onChange={e =>
                            set("retention_years", e.target.value ? parseInt(e.target.value) : undefined)}>
                            <option value="">Not specified</option>
                            {RETENTION_OPTIONS.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
                        </select>
                    </FieldGroup>

                    <FieldGroup label="Regulatory Awareness">
                        <select className={selectClass} value={data.regulatory_awareness ?? ""} onChange={e =>
                            set("regulatory_awareness", (e.target.value || undefined) as StepDataCompliance["regulatory_awareness"])}>
                            <option value="">Select level</option>
                            {REGULATORY_OPTIONS.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
                        </select>
                    </FieldGroup>
                </div>

                <FieldGroup label="Known Constraints">
                    <TagInput
                        tags={data.known_constraints ?? []}
                        onChange={v => set("known_constraints", v)}
                        placeholder="e.g. data localization, no cloud storage"
                    />
                </FieldGroup>

                <FieldGroup label="Unknowns / Undecided Areas" hint="Unknowns will produce clarification questions — not assumptions.">
                    <textarea
                        className="w-full rounded-lg px-3 py-2.5 text-sm min-h-[80px] resize-none transition-colors focus:outline-none"
                        value={data.unknowns ?? ""}
                        onChange={e => set("unknowns", e.target.value)}
                        placeholder="e.g. Hosting location not yet decided, compliance framework TBD"
                    />
                </FieldGroup>
            </StepCard>
        </div>
    );
}
