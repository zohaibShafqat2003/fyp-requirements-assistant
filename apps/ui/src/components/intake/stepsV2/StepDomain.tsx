"use client";
// Step 2 — Domain Selection (sticky once chosen)

import { DOMAIN_CONFIGS, type DomainId } from "@/lib/domainConfig";
import { StepCard } from "../ui/StepCard";

interface Props {
  value:    DomainId | undefined;
  onChange: (domain: DomainId) => void;
}

const DOMAIN_ORDER: DomainId[] = ["healthcare", "finance", "ecommerce"];

const DOMAIN_DETAIL: Record<DomainId, { tagline: string; examples: string }> = {
  healthcare: {
    tagline:  "Patient-first systems with strict privacy requirements",
    examples: "Hospital management, clinic portals, telehealth, lab systems",
  },
  finance: {
    tagline:  "High-integrity systems with regulatory compliance",
    examples: "Banking, lending, payments, KYC platforms, accounting",
  },
  ecommerce: {
    tagline:  "Customer-facing commerce platforms with performance demands",
    examples: "Online stores, marketplaces, inventory systems, seller portals",
  },
};

export function StepDomain({ value, onChange }: Props) {
  return (
    <div className="space-y-5">
      <StepCard
        accent
        title="Domain Selection"
        hint="Select exactly one domain. This controls suggested roles, modules, and compliance defaults. ⚠ No auto-detection — you choose."
      >
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {DOMAIN_ORDER.map(domainId => {
            const cfg    = DOMAIN_CONFIGS[domainId];
            const detail = DOMAIN_DETAIL[domainId];
            const active = value === domainId;

            return (
              <button
                key={domainId}
                type="button"
                onClick={() => onChange(domainId)}
                className="relative flex flex-col items-start gap-2 rounded-xl p-4 text-left transition-all border-2"
                style={{
                  backgroundColor: active ? "var(--accent-bg)"   : "var(--card)",
                  borderColor:     active ? "var(--accent)"      : "var(--border)",
                  boxShadow:       active ? "0 0 0 1px var(--accent)" : undefined,
                }}
              >
                {active && (
                  <span
                    className="absolute top-2 right-2 rounded-full px-2 py-0.5 text-[10px] font-bold"
                    style={{ backgroundColor: "var(--accent-solid)", color: "#fff" }}
                  >
                    Selected
                  </span>
                )}
                <span className="text-2xl">{cfg.emoji}</span>
                <span className="text-sm font-semibold" style={{ color: active ? "var(--accent)" : "var(--text-1)" }}>
                  {cfg.label}
                </span>
                <span className="text-[11px] leading-relaxed" style={{ color: "var(--text-4)" }}>
                  {detail.tagline}
                </span>
                <span className="text-[10px] leading-relaxed mt-1" style={{ color: "var(--text-5)" }}>
                  {detail.examples}
                </span>
              </button>
            );
          })}
        </div>

        {!value && (
          <p className="text-xs flex items-center gap-1.5" style={{ color: "var(--warning)" }}>
            <span>⚠</span> Domain is required — the form will not change structure, but suggestions will update.
          </p>
        )}
      </StepCard>

      {value && (
        <StepCard title={`${DOMAIN_CONFIGS[value].emoji} ${DOMAIN_CONFIGS[value].label} — What unlocks`}
          hint="Once domain is selected, these capabilities and roles will be suggested in the next steps.">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <p className="text-[11px] font-semibold mb-2" style={{ color: "var(--text-3)" }}>SUGGESTED ROLES</p>
              <div className="flex flex-wrap gap-1.5">
                {DOMAIN_CONFIGS[value].suggested_roles.map(r => (
                  <span key={r} className="px-2 py-0.5 rounded-full text-[11px] border"
                    style={{ backgroundColor: "var(--chip)", borderColor: "var(--border)", color: "var(--text-2)" }}>
                    {r}
                  </span>
                ))}
              </div>
            </div>
            <div>
              <p className="text-[11px] font-semibold mb-2" style={{ color: "var(--text-3)" }}>SUGGESTED MODULES</p>
              <div className="flex flex-wrap gap-1.5">
                {DOMAIN_CONFIGS[value].modules.map(m => (
                  <span key={m.module_id} className="px-2 py-0.5 rounded-full text-[11px] border"
                    style={{ backgroundColor: "var(--chip)", borderColor: "var(--border)", color: "var(--text-2)" }}>
                    {m.label}
                  </span>
                ))}
              </div>
            </div>
          </div>
          <p className="text-[11px]" style={{ color: "var(--text-5)" }}>
            Domain is now locked unless you explicitly return to this step to change it.
          </p>
        </StepCard>
      )}
    </div>
  );
}
