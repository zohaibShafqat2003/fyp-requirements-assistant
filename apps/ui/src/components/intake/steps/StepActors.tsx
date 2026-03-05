"use client";
// apps/ui/src/components/intake/steps/StepActors.tsx

import { StepCard, FieldGroup } from "@/components/intake/ui/StepCard";
import { MultiSelectChips } from "@/components/intake/ui/MultiSelectChips";
import { TagInput } from "@/components/intake/ui/TagInput";
import type { StepActors } from "@/lib/contracts/requirementsIntake.schema";

const PRIMARY_USER_OPTIONS = [
    { value: "End User", label: "End User" },
    { value: "Operator", label: "Operator" },
    { value: "Admin", label: "Admin" },
    { value: "Manager", label: "Manager" },
    { value: "Support", label: "Support" },
];

const STAKEHOLDER_OPTIONS = [
    { value: "Regulator", label: "Regulator" },
    { value: "Payment Provider", label: "Payment Provider" },
    { value: "Third Party Vendor", label: "Third Party Vendor" },
    { value: "Partner System", label: "Partner System" },
];

interface Props {
    data: StepActors;
    onChange: (next: StepActors) => void;
    domainHint?: string;
}

export function StepActors({ data, onChange, domainHint }: Props) {
    const set = <K extends keyof StepActors>(k: K, v: StepActors[K]) =>
        onChange({ ...data, [k]: v });

    const domainExamples: Record<string, string> = {
        healthcare: "Doctor, Nurse, Lab Technician, Patient",
        finance: "Teller, Loan Officer, Compliance Officer",
        ecommerce: "Seller, Delivery Agent, Returns Processor",
    };

    return (
        <div className="space-y-5">
            <StepCard title="Stakeholders & Roles" hint="Missing roles = missing journeys in the generated requirements.">
                <FieldGroup label="Primary Users">
                    <MultiSelectChips
                        options={PRIMARY_USER_OPTIONS}
                        selected={data.primary_users}
                        onChange={v => set("primary_users", v)}
                    />
                </FieldGroup>

                <FieldGroup label="Operator Roles">
                    <MultiSelectChips
                        options={[
                            { value: "Admin", label: "Admin" },
                            { value: "Support Staff", label: "Support Staff" },
                            { value: "Data Entry", label: "Data Entry" },
                            { value: "Supervisor", label: "Supervisor" },
                        ]}
                        selected={data.operator_roles}
                        onChange={v => set("operator_roles", v)}
                    />
                </FieldGroup>

                <FieldGroup label="External Stakeholders">
                    <MultiSelectChips
                        options={STAKEHOLDER_OPTIONS}
                        selected={data.external_stakeholders}
                        onChange={v => set("external_stakeholders", v)}
                    />
                </FieldGroup>

                <FieldGroup
                    label="Custom Roles"
                    hint={domainHint && domainExamples[domainHint]
                        ? `${domainHint.charAt(0).toUpperCase() + domainHint.slice(1)} examples: ${domainExamples[domainHint]}`
                        : "Add any domain-specific roles not above"}
                >
                    <TagInput
                        tags={data.custom_roles}
                        onChange={v => set("custom_roles", v)}
                        placeholder="Type a role and press Enter"
                    />
                </FieldGroup>
            </StepCard>
        </div>
    );
}
