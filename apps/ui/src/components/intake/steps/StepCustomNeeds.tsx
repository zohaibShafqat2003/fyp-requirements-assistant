"use client";
// apps/ui/src/components/intake/steps/StepCustomNeeds.tsx

import { useState } from "react";
import { StepCard, FieldGroup } from "@/components/intake/ui/StepCard";
import { MultiSelectChips } from "@/components/intake/ui/MultiSelectChips";
import { ToggleField } from "@/components/intake/ui/ToggleField";
import { Trash2 } from "lucide-react";
import type { StepCustomNeeds, IntentItem } from "@/lib/contracts/requirementsIntake.schema";
import { INTENT_TYPES } from "@/lib/contracts/requirementsIntake.schema";

const QUICK_CHIPS = [
    { value: "integration_required", label: "🔗 Integration required" },
    { value: "offline_mode", label: "📴 Offline mode" },
    { value: "multi_language", label: "🌍 Multi-language" },
    { value: "audit_logs", label: "📋 Audit logs" },
    { value: "data_export", label: "📤 Data export" },
    { value: "admin_dashboard", label: "🖥️ Admin dashboard" },
];

// Simple keyword extractor for auto_extract mode
function extractIntents(text: string): IntentItem[] {
    const lower = text.toLowerCase();
    const results: IntentItem[] = [];
    const patterns: Array<{ keywords: string[]; type: IntentItem["type"]; label: string }> = [
        { keywords: ["integrat", "api", "gateway", "connect"], type: "integration", label: "Integration requirement" },
        { keywords: ["urdu", "arabic", "language", "locale", "translat"], type: "localization", label: "Localization requirement" },
        { keywords: ["on-prem", "local server", "hosting", "cloud"], type: "hosting", label: "Hosting preference" },
        { keywords: ["audit", "log", "trace", "monitor"], type: "security", label: "Audit/monitoring requirement" },
        { keywords: ["report", "dashboard", "analytics", "export"], type: "reporting", label: "Reporting requirement" },
        { keywords: ["workflow", "approval", "process", "step"], type: "workflow", label: "Workflow requirement" },
        { keywords: ["must not", "constraint", "restrict", "limit"], type: "constraint", label: "Constraint" },
    ];

    for (const { keywords, type, label } of patterns) {
        if (keywords.some(kw => lower.includes(kw))) {
            if (!results.find(r => r.type === type)) {
                const sentence = text.split(/[.!?\n]/).find(s => keywords.some(kw => s.toLowerCase().includes(kw)));
                results.push({
                    type,
                    text: sentence?.trim() ?? label,
                    priority: "medium",
                    uncertainty: "low",
                });
            }
        }
    }
    return results;
}

interface Props {
    data: StepCustomNeeds;
    onChange: (next: StepCustomNeeds) => void;
}

export function StepCustomNeeds({ data, onChange }: Props) {
    const set = <K extends keyof StepCustomNeeds>(k: K, v: StepCustomNeeds[K]) =>
        onChange({ ...data, [k]: v });

    const [autoExtracted, setAutoExtracted] = useState<IntentItem[]>([]);

    const handleNotesChange = (text: string) => {
        set("raw_notes", text);
        if (data.intent_mode === "auto_extract") {
            const extracted = extractIntents(text);
            setAutoExtracted(extracted);
            set("intents", extracted);
        }
    };

    const handleModeToggle = (autoOn: boolean) => {
        const mode = autoOn ? "auto_extract" : "manual";
        set("intent_mode", mode);
        if (autoOn && data.raw_notes) {
            const extracted = extractIntents(data.raw_notes);
            setAutoExtracted(extracted);
            set("intents", extracted);
        } else if (!autoOn) {
            setAutoExtracted([]);
        }
    };

    const updateIntent = (idx: number, field: keyof IntentItem, val: string) => {
        const updated = [...data.intents];
        updated[idx] = { ...updated[idx], [field]: val };
        set("intents", updated);
    };

    const removeIntent = (idx: number) => {
        set("intents", data.intents.filter((_, i) => i !== idx));
    };

    const addManualIntent = () => {
        set("intents", [...data.intents, { type: "other", text: "", priority: "medium", uncertainty: "low" }]);
    };

    return (
        <div className="space-y-5">
            <StepCard title="Special Requests" hint="Anything that doesn't fit the structured sections above. The more specific, the better.">
                <FieldGroup label="Notes & Requirements">
                    <textarea
                        className="w-full rounded-lg border px-3 py-3 text-sm min-h-[120px] resize-none transition-colors"
                        value={data.raw_notes ?? ""}
                        onChange={e => handleNotesChange(e.target.value)}
                        placeholder={`Integrate with EasyPaisa\nNeed vendor portal\nPrefer on-prem hosting\nNeed audit trail for regulators`}
                    />
                </FieldGroup>

                <FieldGroup label="Quick Categories">
                    <MultiSelectChips
                        options={QUICK_CHIPS}
                        selected={data.selected_chips ?? []}
                        onChange={v => set("selected_chips", v)}
                    />
                </FieldGroup>
            </StepCard>

            <StepCard title="Structured Intents">
                <ToggleField
                    label="Auto-extract intents from notes"
                    hint="Converts your text into structured intent types"
                    checked={data.intent_mode === "auto_extract"}
                    onChange={handleModeToggle}
                />

                {(data.intents.length > 0 || data.intent_mode === "manual") && (
                    <div className="space-y-2 mt-3">
                        <div className="grid grid-cols-12 gap-2 text-xs px-1 mb-1" style={{ color: "var(--text-4)" }}>
                            <span className="col-span-3">Type</span>
                            <span className="col-span-5">Description</span>
                            <span className="col-span-2">Priority</span>
                            <span className="col-span-1">Uncertainty</span>
                            <span className="col-span-1"></span>
                        </div>
                        {data.intents.map((intent, idx) => (
                            <div key={idx} className="grid grid-cols-12 gap-2 items-center rounded-lg p-2 border"
                                style={{ backgroundColor: "var(--chip)", borderColor: "var(--border)" }}>
                                <select
                                    className="col-span-3 rounded border px-2 py-1.5 text-xs"
                                    value={intent.type}
                                    onChange={e => updateIntent(idx, "type", e.target.value)}
                                >
                                    {INTENT_TYPES.map(t => <option key={t} value={t}>{t}</option>)}
                                </select>
                                <input
                                    className="col-span-5 rounded border px-2 py-1.5 text-xs"
                                    value={intent.text}
                                    onChange={e => updateIntent(idx, "text", e.target.value)}
                                    placeholder="Describe the need"
                                />
                                <select
                                    className="col-span-2 rounded border px-2 py-1.5 text-xs"
                                    value={intent.priority}
                                    onChange={e => updateIntent(idx, "priority", e.target.value)}
                                >
                                    <option value="high">High</option>
                                    <option value="medium">Medium</option>
                                    <option value="low">Low</option>
                                </select>
                                <select
                                    className="col-span-1 rounded border px-1.5 py-1.5 text-xs"
                                    value={intent.uncertainty}
                                    onChange={e => updateIntent(idx, "uncertainty", e.target.value)}
                                >
                                    <option value="low">Low</option>
                                    <option value="medium">Med</option>
                                    <option value="high">High</option>
                                </select>
                                <button type="button" onClick={() => removeIntent(idx)} className="col-span-1 flex justify-center transition-colors"
                                    style={{ color: "var(--text-4)" }}>
                                    <Trash2 className="w-3.5 h-3.5" />
                                </button>
                            </div>
                        ))}
                        {data.intent_mode === "manual" && (
                            <button type="button" onClick={addManualIntent}
                                className="text-xs mt-1 transition-colors" style={{ color: "var(--accent)" }}>
                                + Add intent manually
                            </button>
                        )}
                    </div>
                )}
            </StepCard>
        </div>
    );
}
