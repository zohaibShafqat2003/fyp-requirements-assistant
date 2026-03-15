"use client";
// Step 3 — Users & Roles (domain-reactive chip selection)

import { useState } from "react";
import { Plus, X } from "lucide-react";
import type { IntakeRoles } from "@/lib/contracts/intakeSchemaV2";
import { DOMAIN_CONFIGS, type DomainId } from "@/lib/domainConfig";
import { StepCard, FieldGroup } from "../ui/StepCard";

interface Props {
  data:     IntakeRoles;
  domain:   DomainId | undefined;
  onChange: (patch: IntakeRoles) => void;
}

function toggleArr(arr: string[], val: string): string[] {
  return arr.includes(val) ? arr.filter(x => x !== val) : [...arr, val];
}

export function StepRoles({ data, domain, onChange }: Props) {
  const [customInput, setCustomInput] = useState("");

  const suggestedRoles = domain ? DOMAIN_CONFIGS[domain].suggested_roles : [];
  const totalSelected  = data.selected.length + data.custom.length;

  function addCustom(raw: string) {
    const val = raw.trim();
    if (!val) return;
    if (!data.custom.includes(val) && !data.selected.includes(val)) {
      onChange({ ...data, custom: [...data.custom, val] });
    }
    setCustomInput("");
  }

  function removeCustom(val: string) {
    onChange({ ...data, custom: data.custom.filter(c => c !== val) });
  }

  return (
    <div className="space-y-5">
      <StepCard
        accent
        title="Users & Roles"
        hint="Who will use this system? These become system personas for user stories."
      >
        {!domain && (
          <div className="rounded-lg px-3 py-2 text-sm" style={{ backgroundColor: "var(--warning-bg, #42300a)", color: "var(--warning)" }}>
            ⚠ Select a domain first — role suggestions will load automatically.
          </div>
        )}

        {domain && suggestedRoles.length > 0 && (
          <FieldGroup
            label="Domain-Suggested Roles"
            hint="Click to select. You can select multiple."
          >
            <div className="flex flex-wrap gap-2">
              {suggestedRoles.map(role => {
                const sel = data.selected.includes(role);
                return (
                  <button
                    key={role}
                    type="button"
                    onClick={() => onChange({ ...data, selected: toggleArr(data.selected, role) })}
                    className="flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium border transition-all"
                    style={{
                      backgroundColor: sel ? "var(--accent-bg)"  : "var(--chip)",
                      borderColor:     sel ? "var(--accent)"     : "var(--border)",
                      color:           sel ? "var(--accent)"     : "var(--text-3)",
                    }}
                  >
                    {sel && <span style={{ color: "var(--accent)" }}>✓</span>}
                    {role}
                  </button>
                );
              })}
            </div>
          </FieldGroup>
        )}

        <FieldGroup label="Add Custom Role" hint="Roles specific to your project not in the list above.">
          <div className="flex gap-2">
            <input
              type="text"
              value={customInput}
              onChange={e => setCustomInput(e.target.value)}
              placeholder="e.g. Billing Coordinator, Field Agent..."
              className="flex-1 rounded-lg border px-3 py-2 text-sm transition-colors"
              onKeyDown={e => {
                if (e.key === "Enter" || e.key === ",") { e.preventDefault(); addCustom(customInput); }
              }}
            />
            <button
              type="button"
              onClick={() => addCustom(customInput)}
              disabled={!customInput.trim()}
              className="flex items-center gap-1 px-3 py-2 rounded-lg text-sm font-medium border transition-all disabled:opacity-40"
              style={{ backgroundColor: "var(--chip)", borderColor: "var(--border)", color: "var(--text-2)" }}
            >
              <Plus className="w-3.5 h-3.5" /> Add
            </button>
          </div>
          {data.custom.length > 0 && (
            <div className="flex flex-wrap gap-1.5 mt-2">
              {data.custom.map(r => (
                <span
                  key={r}
                  className="flex items-center gap-1 pl-2.5 pr-1 py-0.5 rounded-full text-[11px] font-medium border"
                  style={{ backgroundColor: "var(--accent-bg)", borderColor: "var(--accent)", color: "var(--accent)" }}
                >
                  {r}
                  <button type="button" onClick={() => removeCustom(r)} className="ml-0.5 rounded-full w-4 h-4 flex items-center justify-center">
                    <X className="w-2.5 h-2.5" />
                  </button>
                </span>
              ))}
            </div>
          )}
        </FieldGroup>

        {/* Summary */}
        <div className="flex items-center gap-2 pt-1 border-t" style={{ borderColor: "var(--border)" }}>
          <span className="text-xs" style={{ color: "var(--text-4)" }}>
            {totalSelected === 0 && "No roles selected yet"}
            {totalSelected === 1 && "1 role selected — consider adding more for richer stories"}
            {totalSelected >= 2 && `${totalSelected} roles selected`}
          </span>
          {totalSelected >= 2 && <span style={{ color: "var(--success)" }}>✓</span>}
        </div>
      </StepCard>
    </div>
  );
}
