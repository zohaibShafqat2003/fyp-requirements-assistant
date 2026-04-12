"use client";
// Step 2 — Domain Selection (sticky once chosen)

import { AlertTriangle, HeartPulse, Landmark, ShoppingCart, type LucideIcon } from "lucide-react";
import { DOMAIN_CONFIGS, type DomainId } from "@/lib/domainConfig";
import { StepCard } from "../ui/StepCard";

interface Props {
  value:    DomainId | undefined;
  onChange: (domain: DomainId) => void;
}

const DOMAIN_ORDER: DomainId[] = ["healthcare", "finance", "ecommerce"];

const DOMAIN_META: Record<DomainId, { Icon: LucideIcon; tagline: string; examples: string }> = {
  healthcare: {
    Icon:     HeartPulse,
    tagline:  "Patient-first systems with strict privacy requirements",
    examples: "Hospital management, clinic portals, telehealth, lab systems",
  },
  finance: {
    Icon:     Landmark,
    tagline:  "High-integrity systems with regulatory compliance",
    examples: "Banking, lending, payments, KYC platforms, accounting",
  },
  ecommerce: {
    Icon:     ShoppingCart,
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
        hint="Select exactly one domain. This controls suggested roles, modules, and compliance defaults."
      >
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {DOMAIN_ORDER.map(domainId => {
            const cfg    = DOMAIN_CONFIGS[domainId];
            const meta   = DOMAIN_META[domainId];
            const active = value === domainId;
            const { Icon } = meta;

            return (
              <button
                key={domainId}
                type="button"
                onClick={() => onChange(domainId)}
                className={`relative flex flex-col items-start gap-3 rounded-xl p-4 text-left transition-all duration-200 border cursor-pointer overflow-hidden ${
                  active
                    ? "bg-accent-bg border-blue-500/50 ring-1 ring-blue-500/20 -translate-y-0.5"
                    : "bg-card border-border-default/40 hover:border-blue-500/30 hover:-translate-y-0.5 hover:bg-card-hover hover:shadow-lg hover:shadow-black/20"
                }`}
                style={active ? { boxShadow: "0 4px 24px rgba(59,130,246,0.10), inset 3px 0 0 var(--accent-solid)" } : undefined}
              >
                {active && (
                  <span className="absolute top-2 right-2 rounded-full px-2 py-0.5 text-[10px] font-semibold bg-blue-500/15 text-blue-400 border border-blue-500/20">
                    Selected
                  </span>
                )}
                {/* Icon box */}
                <div className={`w-9 h-9 rounded-lg flex items-center justify-center transition-colors ${
                  active ? "bg-blue-500/15 text-blue-400" : "bg-white/[0.05] text-text-3"
                }`}>
                  <Icon className="w-5 h-5" strokeWidth={1.75} />
                </div>
                <span className={`text-sm font-semibold ${active ? "text-blue-400" : "text-text-1"}`}>
                  {cfg.label}
                </span>
                <span className="text-[11px] leading-relaxed text-text-4">
                  {meta.tagline}
                </span>
                <span className="text-[10px] leading-relaxed text-text-5">
                  {meta.examples}
                </span>
              </button>
            );
          })}
        </div>

        {!value && (
          <p className="text-xs flex items-center gap-1.5 text-text-4">
            <AlertTriangle className="w-3.5 h-3.5 shrink-0 text-text-5" />
            Select a domain above — it unlocks role suggestions, modules, and compliance defaults.
          </p>
        )}
      </StepCard>

      {value && (
        <StepCard
          title={`${DOMAIN_CONFIGS[value].label} — What unlocks`}
          hint="Once domain is selected, these capabilities and roles will be suggested in the next steps."
        >
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <p className="text-[11px] font-semibold mb-2 text-text-3">SUGGESTED ROLES</p>
              <div className="flex flex-wrap gap-1.5">
                {DOMAIN_CONFIGS[value].suggested_roles.map(r => (
                  <span key={r} className="px-2 py-0.5 rounded-full text-[11px] border bg-chip border-border-default text-text-2">
                    {r}
                  </span>
                ))}
              </div>
            </div>
            <div>
              <p className="text-[11px] font-semibold mb-2 text-text-3">SUGGESTED MODULES</p>
              <div className="flex flex-wrap gap-1.5">
                {DOMAIN_CONFIGS[value].modules.map(m => (
                  <span key={m.module_id} className="px-2 py-0.5 rounded-full text-[11px] border bg-chip border-border-default text-text-2">
                    {m.label}
                  </span>
                ))}
              </div>
            </div>
          </div>
          <p className="text-[11px] text-text-5">
            Domain is locked unless you return here to change it.
          </p>
        </StepCard>
      )}
    </div>
  );
}
