"use client";
// apps/ui/src/components/intake/steps/StepProjectContext.tsx

import { StepCard, FieldGroup } from "@/components/intake/ui/StepCard";
import { MultiSelectChips } from "@/components/intake/ui/MultiSelectChips";
import type { StepContext } from "@/lib/contracts/requirementsIntake.schema";

const DOMAIN_OPTIONS = [
    { value: "", label: "🤖 Auto detect" },
    { value: "healthcare", label: "🏥 Healthcare" },
    { value: "finance", label: "💰 Finance" },
    { value: "ecommerce", label: "🛒 E-commerce" },
];

const REGION_OPTIONS = [
    { value: "pakistan", label: "Pakistan" },
    { value: "usa", label: "United States" },
    { value: "uk_eu", label: "UK / EU" },
    { value: "middle_east", label: "Middle East" },
    { value: "other", label: "Other" },
];

const SCALE_OPTIONS = [
    { value: "small", label: "Small (<50 users)" },
    { value: "medium", label: "Medium (50–500 users)" },
    { value: "large", label: "Large (500–5k users)" },
    { value: "enterprise", label: "Enterprise (5k+ users)" },
];

const DEPLOYMENT_OPTIONS = [
    { value: "public_cloud", label: "☁️ Cloud" },
    { value: "on_prem", label: "🏢 On-prem" },
    { value: "hybrid", label: "🔀 Hybrid" },
    { value: "unknown", label: "🤔 Not sure" },
];

const ORG_TYPES = [
    { value: "public", label: "Public" },
    { value: "private", label: "Private" },
    { value: "ngo", label: "NGO / Non-profit" },
];

const selectClass = "w-full rounded-lg px-3 py-2.5 text-sm transition-colors focus:outline-none";
const inputClass = "w-full rounded-lg px-3 py-2.5 text-sm transition-colors focus:outline-none";

interface Props {
    data: StepContext;
    onChange: (next: StepContext) => void;
}

export function StepProjectContext({ data, onChange }: Props) {
    const set = <K extends keyof StepContext>(k: K, v: StepContext[K]) =>
        onChange({ ...data, [k]: v });

    return (
        <div className="space-y-5">
            <StepCard title="Project Context" hint="Domain selection only affects suggestions shown — it never changes the form structure.">
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <FieldGroup label="Project Name">
                        <input
                            className={inputClass}
                            value={data.project_name}
                            onChange={e => set("project_name", e.target.value)}
                            placeholder="e.g. Hospital Management System"
                        />
                    </FieldGroup>

                    <FieldGroup label="Domain" hint={data.domain === "" ? "We'll infer from your selections + text." : undefined}>
                        <select className={selectClass} value={data.domain} onChange={e => {
                            set("domain", e.target.value as StepContext["domain"]);
                            set("domain_override", e.target.value !== "");
                        }}>
                            {DOMAIN_OPTIONS.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
                        </select>
                    </FieldGroup>

                    <FieldGroup label="Region" hint="Region affects compliance and data retention assumptions.">
                        <select className={selectClass} value={data.region ?? ""} onChange={e =>
                            set("region", (e.target.value || undefined) as StepContext["region"])}>
                            <option value="">Select region</option>
                            {REGION_OPTIONS.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
                        </select>
                    </FieldGroup>

                    <FieldGroup label="System Scale">
                        <select className={selectClass} value={data.system_scale ?? ""} onChange={e =>
                            set("system_scale", (e.target.value || undefined) as StepContext["system_scale"])}>
                            <option value="">Select scale</option>
                            {SCALE_OPTIONS.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
                        </select>
                    </FieldGroup>
                </div>

                <FieldGroup label="Organization Type">
                    <div className="flex gap-2">
                        {ORG_TYPES.map(o => (
                            <button key={o.value} type="button"
                                className="flex-1 py-2 rounded-lg text-sm font-medium border transition-all"
                                style={data.org_type === o.value
                                    ? { backgroundColor: "var(--accent-solid)", borderColor: "var(--chip-active-bd)", color: "#fff" }
                                    : { backgroundColor: "var(--chip)", borderColor: "var(--border)", color: "var(--text-2)" }}
                                onClick={() => set("org_type", o.value as StepContext["org_type"])}>
                                {o.label}
                            </button>
                        ))}
                    </div>
                </FieldGroup>

                <FieldGroup label="Deployment Preference">
                    <MultiSelectChips
                        options={DEPLOYMENT_OPTIONS}
                        selected={data.deployment_model ? [data.deployment_model] : []}
                        onChange={vals => set("deployment_model", (vals[vals.length - 1] || undefined) as StepContext["deployment_model"])}
                    />
                </FieldGroup>
            </StepCard>
        </div>
    );
}
