"use client";
// apps/ui/src/components/intake/steps/StepOperations.tsx

import { StepCard, FieldGroup } from "@/components/intake/ui/StepCard";
import { ToggleField } from "@/components/intake/ui/ToggleField";
import { TagInput } from "@/components/intake/ui/TagInput";
import type { StepOperations } from "@/lib/contracts/requirementsIntake.schema";

const AVAILABILITY_OPTIONS = [
    { value: "business_hours", label: "Business Hours (9–5)" },
    { value: "extended", label: "Extended Hours" },
    { value: "24x7", label: "24×7 (Always On)" },
];

const selectClass = "w-full rounded-lg px-3 py-2.5 text-sm transition-colors focus:outline-none";

interface Props {
    data: StepOperations;
    onChange: (next: StepOperations) => void;
}

export function StepOperations({ data, onChange }: Props) {
    const set = <K extends keyof StepOperations>(k: K, v: StepOperations[K]) =>
        onChange({ ...data, [k]: v });

    return (
        <div className="space-y-5">
            <StepCard title="Operational Characteristics">
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <FieldGroup label="Availability">
                        <select className={selectClass} value={data.availability ?? ""} onChange={e =>
                            set("availability", (e.target.value || undefined) as StepOperations["availability"])}>
                            <option value="">Select availability</option>
                            {AVAILABILITY_OPTIONS.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
                        </select>
                        {data.availability === "24x7" && (
                            <p className="text-xs text-amber-400 mt-1.5">💡 24×7 will add HA, failover, and monitoring requirements.</p>
                        )}
                    </FieldGroup>

                    <FieldGroup label="Peak Concurrent Users" hint="Helps size reliability and performance requirements">
                        <input
                            type="number"
                            min={1}
                            className={selectClass}
                            value={data.peak_concurrent_users ?? ""}
                            onChange={e => set("peak_concurrent_users", e.target.value ? parseInt(e.target.value) : undefined)}
                            placeholder="e.g. 200"
                        />
                    </FieldGroup>
                </div>

                <div className="space-y-3 mt-2">
                    <ToggleField
                        label="Offline Mode"
                        hint="System must work without internet connectivity"
                        checked={data.offline_mode}
                        onChange={v => set("offline_mode", v)}
                    />
                    <ToggleField
                        label="Multi-Region Deployment"
                        hint="System will be deployed across multiple geographic regions"
                        checked={data.multi_region}
                        onChange={v => set("multi_region", v)}
                    />
                </div>

                <FieldGroup label="Supported Languages" hint="English is always included. Add others to trigger localization requirements.">
                    <TagInput
                        tags={data.languages ?? ["English"]}
                        onChange={langs => set("languages", langs.length > 0 ? langs : ["English"])}
                        placeholder="Add a language (e.g. Urdu, Arabic)"
                    />
                </FieldGroup>
            </StepCard>
        </div>
    );
}
