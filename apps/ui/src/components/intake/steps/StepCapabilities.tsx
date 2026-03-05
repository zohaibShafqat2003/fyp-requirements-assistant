"use client";

import { useState } from "react";
import { ChevronDown, ChevronRight } from "lucide-react";
import { StepCard } from "@/components/intake/ui/StepCard";
import type { StepCapabilities } from "@/lib/contracts/requirementsIntake.schema";

interface Module {
    id: string;
    icon: string;
    label: string;
    description: string;
    subOptions: { value: string; label: string }[];
}

const MODULES: Module[] = [
    {
        id: "identity_access", icon: "🔐", label: "Identity & Access", description: "User registration, login, and role-based permissions",
        subOptions: [{ value: "registration", label: "Registration" }, { value: "login", label: "Login / Auth" }, { value: "rbac", label: "Role-based Access (RBAC)" }, { value: "mfa", label: "Multi-factor Auth" }]
    },
    {
        id: "records_management", icon: "📁", label: "Core Records", description: "Create, view, update, and track records/entities",
        subOptions: [{ value: "create", label: "Create Records" }, { value: "update", label: "Update / Edit" }, { value: "history", label: "History / Audit Trail" }, { value: "archive", label: "Archive / Soft Delete" }]
    },
    {
        id: "transactions", icon: "💳", label: "Transactions", description: "Payments, billing, refunds, and financial operations",
        subOptions: [{ value: "payments", label: "Payments / Billing" }, { value: "refunds", label: "Refunds" }, { value: "ledger", label: "Ledger / History" }, { value: "approvals", label: "Approval Workflow" }]
    },
    {
        id: "search", icon: "🔍", label: "Search & Filters", description: "Search, filter, and sort content",
        subOptions: [{ value: "full_text", label: "Full-text Search" }, { value: "filters", label: "Advanced Filters" }, { value: "sort", label: "Sorting" }]
    },
    {
        id: "notifications", icon: "🔔", label: "Notifications", description: "Email, SMS, and in-app alerts",
        subOptions: [{ value: "email", label: "Email Notifications" }, { value: "sms", label: "SMS Alerts" }, { value: "in_app", label: "In-app Notifications" }, { value: "push", label: "Push Notifications" }]
    },
    {
        id: "reporting", icon: "📊", label: "Reporting", description: "Dashboards, reports, and data exports",
        subOptions: [{ value: "dashboards", label: "Dashboards" }, { value: "exports", label: "Data Exports (CSV/PDF)" }, { value: "scheduled", label: "Scheduled Reports" }]
    },
    {
        id: "integrations", icon: "🔗", label: "Integrations", description: "Third-party APIs and external system connections",
        subOptions: [{ value: "third_party_api", label: "Third-party API" }, { value: "webhooks", label: "Webhooks" }, { value: "payment_gateway", label: "Payment Gateway" }]
    },
];

interface Props {
    data: StepCapabilities;
    onChange: (next: StepCapabilities) => void;
}

export function StepCapabilities({ data, onChange }: Props) {
    const [expanded, setExpanded] = useState<Set<string>>(new Set());
    const modules = data.selected_modules ?? {};

    const toggleModule = (id: string) => {
        const next = { ...modules };
        if (next[id]) { delete next[id]; setExpanded(e => { const n = new Set(e); n.delete(id); return n; }); }
        else { next[id] = []; setExpanded(e => new Set([...e, id])); }
        onChange({ ...data, selected_modules: next });
    };

    const toggleSub = (moduleId: string, sub: string) => {
        const current = modules[moduleId] ?? [];
        const next = current.includes(sub) ? current.filter(s => s !== sub) : [...current, sub];
        onChange({ ...data, selected_modules: { ...modules, [moduleId]: next } });
    };

    const toggleExpand = (id: string) =>
        setExpanded(e => { const n = new Set(e); n.has(id) ? n.delete(id) : n.add(id); return n; });

    const selectedCount = Object.keys(modules).length;

    return (
        <StepCard title="Functional Capability Blocks" hint="Select only what you want generated. Unselected modules won't produce stories.">
            {selectedCount > 0 && (
                <p className="text-xs font-medium" style={{ color: "var(--accent)" }}>{selectedCount} module{selectedCount !== 1 ? "s" : ""} selected</p>
            )}
            <div className="space-y-2">
                {MODULES.map(mod => {
                    const isSelected = !!modules[mod.id];
                    const isExpanded = expanded.has(mod.id);
                    const subs = modules[mod.id] ?? [];

                    return (
                        <div key={mod.id} className="rounded-lg border transition-all"
                            style={isSelected
                                ? { borderColor: "var(--accent)", backgroundColor: "var(--accent-bg)" }
                                : { borderColor: "var(--border)", backgroundColor: "var(--chip)" }
                            }>
                            <div className="flex items-center gap-3 p-3">
                                <input type="checkbox" checked={isSelected} onChange={() => toggleModule(mod.id)}
                                    className="w-4 h-4 rounded cursor-pointer accent-[var(--accent-solid)]"
                                    style={{ accentColor: "var(--accent-solid)" }} />
                                <span className="text-lg">{mod.icon}</span>
                                <div className="flex-1 min-w-0">
                                    <p className="text-sm font-medium" style={{ color: isSelected ? "var(--accent)" : "var(--text-1)" }}>{mod.label}</p>
                                    <p className="text-xs truncate" style={{ color: "var(--text-3)" }}>{mod.description}</p>
                                </div>
                                {isSelected && (
                                    <button type="button" onClick={() => toggleExpand(mod.id)} className="p-1 transition-colors"
                                        style={{ color: "var(--text-4)" }}>
                                        {isExpanded ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
                                    </button>
                                )}
                            </div>
                            {isSelected && isExpanded && (
                                <div className="border-t px-4 pb-3 pt-2 grid grid-cols-2 gap-1.5"
                                    style={{ borderColor: "var(--border)" }}>
                                    {mod.subOptions.map(sub => (
                                        <label key={sub.value} className="flex items-center gap-2 cursor-pointer group">
                                            <input type="checkbox" checked={subs.includes(sub.value)}
                                                onChange={() => toggleSub(mod.id, sub.value)}
                                                className="w-3.5 h-3.5 rounded cursor-pointer"
                                                style={{ accentColor: "var(--accent-solid)" }} />
                                            <span className="text-xs" style={{ color: "var(--text-2)" }}>{sub.label}</span>
                                        </label>
                                    ))}
                                </div>
                            )}
                        </div>
                    );
                })}
            </div>
        </StepCard>
    );
}
