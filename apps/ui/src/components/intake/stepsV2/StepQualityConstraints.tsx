"use client";
// Step 5 — Quality & Constraints — V2: Lucide icons, styled cards, spring toggle, compound inputs, domain advisories

import { Shield, BarChart2, Server, ScrollText, Plug2, AlertTriangle, Info } from "lucide-react";
import { motion } from "framer-motion";
import type { IntakeQuality } from "@/lib/contracts/intakeSchemaV2";
import type { DomainId } from "@/lib/domainConfig";
import { StepCard, FieldGroup } from "../ui/StepCard";

interface Props {
  data:     IntakeQuality;
  domain:   DomainId | undefined;
  onChange: (patch: IntakeQuality) => void;
}

// ── Animated spring toggle ─────────────────────────────────────────────────────
function ToggleRow({ label, hint, checked, onChange, recommended }: {
  label: string; hint?: string; checked: boolean;
  onChange: (v: boolean) => void; recommended?: boolean;
}) {
  return (
    <label className="flex items-start gap-3 cursor-pointer group">
      <div
        role="switch"
        aria-checked={checked}
        onClick={() => onChange(!checked)}
        className={`relative shrink-0 mt-0.5 w-9 h-5 rounded-full cursor-pointer border transition-colors duration-200 ${
          checked ? "bg-accent-solid border-accent-solid" : "bg-bar-track border-border-default/50"
        }`}
      >
        <motion.div
          animate={{ x: checked ? 16 : 2 }}
          transition={{ type: "spring", stiffness: 500, damping: 32 }}
          className={`absolute top-0.5 w-4 h-4 rounded-full shadow-sm ${checked ? "bg-white" : "bg-text-5"}`}
        />
      </div>
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-1.5">
          <p className="text-sm font-medium text-text-1">{label}</p>
          {recommended && (
            <span className="text-[9px] font-bold uppercase tracking-wider px-1.5 py-0.5 rounded bg-warning-bg text-warning border border-warning/20">
              Recommended
            </span>
          )}
        </div>
        {hint && <p className="text-[11px] mt-0.5 text-text-4">{hint}</p>}
      </div>
    </label>
  );
}

// ── Availability styled button cards ─────────────────────────────────────────
const AVAILABILITY_OPTIONS = [
  { value: "business_hours", label: "Business Hours",   sub: "Mon–Fri 9–6, planned downtime ok" },
  { value: "extended",       label: "Extended Hours",   sub: "Up to 18 hrs/day, defined maintenance" },
  { value: "24x7",           label: "24×7 Always On",   sub: "Full HA — triggers RPO/RTO requirements" },
] as const;

const COMPLIANCE_LEVELS = [
  { value: "none",   label: "None",   sub: "Internal / prototype — no audit required" },
  { value: "basic",  label: "Basic",  sub: "Standard industry practices" },
  { value: "strict", label: "Strict", sub: "Formal compliance (HIPAA / PCI / AML etc.)" },
] as const;

// ── Domain advisory ────────────────────────────────────────────────────────────
function DomainAdvisory({ domain }: { domain: DomainId }) {
  const msgs: Partial<Record<DomainId, string>> = {
    healthcare: "HIPAA scope detected — audit logging, MFA, and Strict compliance have been pre-filled.",
    finance:    "PCI / AML scope detected — rate limits, audit logging, and Strict compliance pre-filled.",
    ecommerce:  "E-commerce detected — caching and payment provider integration pre-filled.",
  };
  const msg = msgs[domain];
  if (!msg) return null;
  return (
    <div className="flex items-start gap-2.5 px-3 py-2.5 rounded-lg bg-accent-bg/60 border border-accent/25 mb-1">
      <Info className="w-3.5 h-3.5 text-accent shrink-0 mt-0.5" />
      <p className="text-[11px] text-accent/90 leading-relaxed">{msg}</p>
    </div>
  );
}

export function StepQualityConstraints({ data, domain, onChange }: Props) {
  const sec  = data.security;
  const perf = data.performance;
  const rel  = data.reliability;
  const comp = data.compliance;
  const ints = data.integrations;

  const isDomainHealthcare = domain === "healthcare";
  const isDomainFinance    = domain === "finance";

  return (
    <div className="space-y-5">
      {domain && <DomainAdvisory domain={domain} />}

      {/* Security */}
      <StepCard accent title="Security" hint="Enable the protections your system requires."
        icon={<Shield className="w-4 h-4 text-accent" />}>
        <div className="space-y-4">
          <ToggleRow label="Role-Based Access Control (RBAC)" hint="Different user types see different features and data" checked={sec.rbac} onChange={v => onChange({ ...data, security: { ...sec, rbac: v } })} />
          <ToggleRow label="Multi-Factor Authentication (MFA)"  hint="Require a second verification step for privileged actions" checked={sec.mfa}  onChange={v => onChange({ ...data, security: { ...sec, mfa:  v } })} />
          <ToggleRow
            label="Audit Logging"
            hint={isDomainHealthcare || isDomainFinance ? "Required for your domain — tamper-evident access logs" : "Record who did what and when for compliance and debugging"}
            checked={sec.audit_logs}
            onChange={v => onChange({ ...data, security: { ...sec, audit_logs: v } })}
            recommended={isDomainHealthcare || isDomainFinance}
          />
          <ToggleRow label="Rate Limiting" hint="Protect APIs from brute-force and abuse" checked={sec.rate_limits} onChange={v => onChange({ ...data, security: { ...sec, rate_limits: v } })} />

          {(isDomainHealthcare || isDomainFinance) && !sec.audit_logs && (
            <div className="flex items-center gap-2 px-3 py-2 rounded-lg bg-warning-bg border border-warning/20">
              <AlertTriangle className="w-3.5 h-3.5 text-warning shrink-0" />
              <p className="text-[11px] text-warning">Audit logging is strongly recommended for {isDomainHealthcare ? "healthcare" : "finance"} systems.</p>
            </div>
          )}
        </div>
      </StepCard>

      {/* Performance */}
      <StepCard title="Performance" hint="Define your performance targets."
        icon={<BarChart2 className="w-4 h-4 text-text-3" />}>
        <div className="space-y-4">
          <FieldGroup label="Target Latency" hint="P95 response time for key API endpoints.">
            <div className="relative">
              <input type="number" min={0} placeholder="e.g. 300"
                value={perf.latency_ms ?? ""}
                onChange={e => onChange({ ...data, performance: { ...perf, latency_ms: e.target.value ? parseInt(e.target.value) : undefined } })}
                className="w-full rounded-lg px-4 py-2.5 text-sm pr-12 bg-card border border-white/10 hover:border-white/20 placeholder:text-text-5 text-text-1 focus:outline-none focus:border-blue-500/50 focus:ring-2 focus:ring-blue-500/20 transition-all shadow-inner"
              />
              <span className="absolute right-3 top-1/2 -translate-y-1/2 text-[11px] text-text-4 font-mono pointer-events-none">ms</span>
            </div>
          </FieldGroup>
          <FieldGroup label="Expected Concurrent Users" hint="Peak simultaneous active users. Drives caching and scaling.">
            <div className="relative">
              <input type="number" min={1} placeholder="e.g. 500"
                value={perf.concurrent_users ?? ""}
                onChange={e => onChange({ ...data, performance: { ...perf, concurrent_users: e.target.value ? parseInt(e.target.value) : undefined } })}
                className="w-full rounded-lg px-4 py-2.5 text-sm pr-14 bg-card border border-white/10 hover:border-white/20 placeholder:text-text-5 text-text-1 focus:outline-none focus:border-blue-500/50 focus:ring-2 focus:ring-blue-500/20 transition-all shadow-inner"
              />
              <span className="absolute right-3 top-1/2 -translate-y-1/2 text-[11px] text-text-4 font-mono pointer-events-none">users</span>
            </div>
          </FieldGroup>
          <ToggleRow label="Caching Required" hint="API response caching, Redis, or CDN" checked={perf.caching} onChange={v => onChange({ ...data, performance: { ...perf, caching: v } })} />
        </div>
      </StepCard>

      {/* Reliability */}
      <StepCard title="Reliability" hint="Availability level and recovery requirements."
        icon={<Server className="w-4 h-4 text-text-3" />}>
        <div className="space-y-4">
          <FieldGroup label="Availability SLA">
            <div className="space-y-2">
              {AVAILABILITY_OPTIONS.map(opt => {
                const active = rel.availability === opt.value;
                return (
                  <button key={opt.value} type="button"
                    onClick={() => onChange({ ...data, reliability: { ...rel, availability: opt.value } })}
                    className={`w-full flex items-start gap-3 p-3 rounded-xl border text-left transition-all cursor-pointer ${
                      active ? "bg-accent-bg border-accent/50 ring-1 ring-accent/15" : "bg-card border-border-default/40 hover:border-accent/25 hover:bg-card-hover"
                    }`}
                    style={active ? { boxShadow: "0 0 12px var(--btn-glow)" } : undefined}
                  >
                    <div className={`w-3.5 h-3.5 rounded-full shrink-0 mt-0.5 border-2 transition-all ${active ? "border-accent-solid bg-accent-solid" : "border-border-strong bg-transparent"}`} />
                    <div>
                      <p className={`text-sm font-medium ${active ? "text-accent" : "text-text-1"}`}>{opt.label}</p>
                      <p className="text-[11px] text-text-4 mt-0.5">{opt.sub}</p>
                    </div>
                  </button>
                );
              })}
            </div>
          </FieldGroup>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-1 border-t border-border-default/30">
            <ToggleRow label="Automated Backups"    hint="Regular verified backups"      checked={rel.backups}    onChange={v => onChange({ ...data, reliability: { ...rel, backups:    v } })} />
            <ToggleRow label="Disaster Recovery"    hint="Tested DR plan with RPO/RTO"  checked={rel.dr}         onChange={v => onChange({ ...data, reliability: { ...rel, dr:         v } })} />
            <ToggleRow label="Monitoring & Alerts"  hint="Real-time alerting"            checked={rel.monitoring} onChange={v => onChange({ ...data, reliability: { ...rel, monitoring: v } })} />
          </div>
        </div>
      </StepCard>

      {/* Compliance */}
      <StepCard
        title="Compliance"
        hint={isDomainHealthcare ? "HIPAA scope — Strict level recommended" : isDomainFinance ? "AML/KYC + PCI — Strict level recommended" : "Set your compliance requirements."}
        icon={<ScrollText className="w-4 h-4 text-text-3" />}
      >
        <FieldGroup label="Compliance Level">
          <div className="flex flex-col gap-2">
            {COMPLIANCE_LEVELS.map(opt => {
              const active = comp.level === opt.value;
              return (
                <button key={opt.value} type="button"
                  onClick={() => onChange({ ...data, compliance: { ...comp, level: opt.value } })}
                  className={`flex items-start gap-3 p-3 rounded-xl border text-left transition-all cursor-pointer ${
                    active ? "bg-accent-bg border-accent/50" : "bg-card border-border-default/40 hover:border-accent/25 hover:bg-card-hover"
                  }`}
                  style={active ? { boxShadow: "0 0 12px var(--btn-glow)" } : undefined}
                >
                  <div className={`w-3.5 h-3.5 rounded-full shrink-0 mt-0.5 border-2 transition-all ${active ? "border-accent-solid bg-accent-solid" : "border-border-strong"}`} />
                  <div>
                    <p className={`text-sm font-semibold ${active ? "text-accent" : "text-text-1"}`}>{opt.label}</p>
                    <p className="text-[11px] text-text-4 mt-0.5">{opt.sub}</p>
                  </div>
                </button>
              );
            })}
          </div>
        </FieldGroup>
      </StepCard>

      {/* Integrations */}
      <StepCard title="Integrations" icon={<Plug2 className="w-4 h-4 text-text-3" />}>
        <div className="space-y-4">
          <ToggleRow label="Payment Provider"       hint="Stripe/PayPal — triggers PCI DSS scope"              checked={ints.payment_provider} onChange={v => onChange({ ...data, integrations: { ...ints, payment_provider: v } })} />
          <ToggleRow label="SMS / Email"            hint="OTP, alerts, receipts — Twilio/SendGrid"             checked={ints.sms_email}        onChange={v => onChange({ ...data, integrations: { ...ints, sms_email:        v } })} />
          <ToggleRow label="External API Dependencies" hint="Third-party REST/GraphQL services this system calls" checked={ints.external_api}     onChange={v => onChange({ ...data, integrations: { ...ints, external_api:     v } })} />
          <FieldGroup label="Additional Notes" hint="Specific providers, versions, or constraints.">
            <textarea value={ints.notes ?? ""} onChange={e => onChange({ ...data, integrations: { ...ints, notes: e.target.value } })}
              placeholder="e.g. Must use Stripe; currently using Mailgun for email" className="w-full rounded-lg px-4 py-2.5 text-sm resize-none min-h-[60px] bg-card border border-white/10 hover:border-white/20 placeholder:text-text-5 text-text-1 focus:outline-none focus:border-blue-500/50 focus:ring-2 focus:ring-blue-500/20 transition-all shadow-inner" />
          </FieldGroup>
        </div>
      </StepCard>
    </div>
  );
}
