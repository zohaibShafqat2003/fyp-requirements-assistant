"use client";
// Step 3 — Users & Roles (domain-reactive)

import { useEffect, useMemo, useState } from "react";
import { Plus, X, AlertTriangle, CheckCircle2 } from "lucide-react";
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
  const [rolesIdle, setRolesIdle] = useState(false);

  const suggestedRoles = domain ? DOMAIN_CONFIGS[domain].suggested_roles : [];
  const totalSelected  = data.selected.length + data.custom.length;
  const selectedAll = [...data.selected, ...data.custom].map((r) => r.toLowerCase());

  useEffect(() => {
    setRolesIdle(false);
    const timer = setTimeout(() => setRolesIdle(true), 700);
    return () => clearTimeout(timer);
  }, [totalSelected, data.selected.join("|"), data.custom.join("|")]);

  const domainAdvisories: Partial<Record<DomainId, string>> = {
    healthcare: "Consider adding a Data Protection Officer or Privacy Officer role for HIPAA compliance.",
    finance:    "KYC/AML systems often require a Compliance Officer role for regulatory workflows.",
  };
  const advisory = domain ? domainAdvisories[domain] : undefined;

  const inlineRoleHints = useMemo(() => {
    const hints: string[] = [];
    if (totalSelected === 0) {
      hints.push("No actors selected yet. Start with primary users to improve story quality.");
      return hints;
    }
    if (totalSelected === 1) {
      hints.push("Role set is narrow. Add at least one more actor to reduce blind spots.");
    }
    if (domain === "healthcare" && !selectedAll.some((r) => /patient|doctor|nurse|staff|clerk/.test(r))) {
      hints.push("Healthcare projects usually require patient/care delivery actors.");
    }
    if (domain === "finance" && !selectedAll.some((r) => /customer|compliance|auditor|analyst/.test(r))) {
      hints.push("Finance projects often need customer-facing and compliance actors.");
    }
    if (domain === "ecommerce" && !selectedAll.some((r) => /customer|seller|support|admin/.test(r))) {
      hints.push("E-commerce flows usually need customer + seller/support roles.");
    }
    return hints;
  }, [domain, totalSelected, selectedAll]);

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
      <StepCard accent title="Users & Roles" hint="Who will use this system? These become system personas for user stories.">

        {!domain && (
          <div className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm bg-warning-bg border border-warning/20">
            <AlertTriangle className="w-3.5 h-3.5 text-warning shrink-0" />
            <span className="text-warning">Select a domain first — role suggestions will load automatically.</span>
          </div>
        )}

        {advisory && (
          <div className="flex items-start gap-2 rounded-lg px-3 py-2.5 bg-accent-bg/50 border border-accent/20">
            <AlertTriangle className="w-3.5 h-3.5 text-accent shrink-0 mt-0.5" />
            <p className="text-[11px] text-accent/90 leading-relaxed">{advisory}</p>
          </div>
        )}

        {domain && suggestedRoles.length > 0 && (
          <FieldGroup label="Domain-Suggested Roles" hint="Click to select. You can select multiple.">
            <div className="flex flex-wrap gap-2">
              {suggestedRoles.map(role => {
                const sel = data.selected.includes(role);
                return (
                  <button key={role} type="button"
                    onClick={() => onChange({ ...data, selected: toggleArr(data.selected, role) })}
                    className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium border transition-all cursor-pointer ${
                      sel
                        ? "bg-accent-solid border-accent text-white"
                        : "bg-card border-border-default/50 text-text-3 hover:border-accent/40 hover:text-text-2 hover:bg-card-hover"
                    }`}
                    style={sel ? { boxShadow: "0 0 12px var(--btn-glow)" } : undefined}
                  >
                    {sel && <CheckCircle2 className="w-3 h-3" />}
                    {role}
                  </button>
                );
              })}
            </div>
          </FieldGroup>
        )}

        <FieldGroup label="Add Custom Role" hint="Roles specific to your project not in the list above.">
          <div className="flex gap-2">
            <input type="text" value={customInput} onChange={e => setCustomInput(e.target.value)}
              placeholder="e.g. Billing Coordinator, Field Agent..."
              className="flex-1 rounded-lg px-4 py-2.5 text-sm bg-card border border-white/10 hover:border-white/20 placeholder:text-text-5 text-text-1 focus:outline-none focus:border-blue-500/50 focus:ring-2 focus:ring-blue-500/20 transition-all shadow-inner"
              onKeyDown={e => { if (e.key === "Enter" || e.key === ",") { e.preventDefault(); addCustom(customInput); } }}
            />
            <button type="button" onClick={() => addCustom(customInput)} disabled={!customInput.trim()}
              className="flex items-center gap-1.5 px-4 py-2.5 rounded-lg text-sm font-semibold border transition-all disabled:opacity-40 disabled:bg-chip disabled:border-border-default disabled:text-text-4 bg-accent-solid border-accent text-white hover:brightness-110 cursor-pointer"
              style={customInput.trim() ? { boxShadow: "0 0 16px var(--btn-glow)" } : undefined}
            >
              <Plus className="w-4 h-4" /> Add
            </button>
          </div>
          {data.custom.length > 0 && (
            <div className="flex flex-wrap gap-1.5 mt-2">
              {data.custom.map(r => (
                <span key={r} className="flex items-center gap-1 pl-2.5 pr-1 py-0.5 rounded-full text-[11px] font-medium border bg-accent-bg border-accent/40 text-accent">
                  {r}
                  <button type="button" onClick={() => removeCustom(r)} className="ml-0.5 rounded-full w-4 h-4 flex items-center justify-center hover:bg-danger/20 hover:text-danger transition-colors cursor-pointer">
                    <X className="w-2.5 h-2.5" />
                  </button>
                </span>
              ))}
            </div>
          )}
        </FieldGroup>

        {/* Summary */}
        <div className="flex items-center gap-2 pt-1 border-t border-border-default/40">
          {totalSelected >= 2
            ? <CheckCircle2 className="w-3.5 h-3.5 text-success shrink-0" />
            : <AlertTriangle className="w-3.5 h-3.5 text-warning shrink-0" />
          }
          <span className={`text-xs ${totalSelected >= 2 ? "text-text-4" : "text-warning"}`}>
            {totalSelected === 0 && "No roles selected yet"}
            {totalSelected === 1 && "1 role selected — consider adding more for richer stories"}
            {totalSelected >= 2 && `${totalSelected} roles selected`}
          </span>
        </div>

        {rolesIdle && inlineRoleHints.length > 0 && (
          <div className="rounded-lg border border-warning/25 bg-warning-bg/20 px-3 py-2 space-y-1">
            {inlineRoleHints.map((hint) => (
              <p key={hint} className="text-[11px] leading-relaxed text-warning">{hint}</p>
            ))}
          </div>
        )}
      </StepCard>
    </div>
  );
}
