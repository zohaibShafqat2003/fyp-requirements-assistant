"use client";
// Step 5 — Quality & Constraints (domain-aware toggles)

import type { IntakeQuality } from "@/lib/contracts/intakeSchemaV2";
import type { DomainId } from "@/lib/domainConfig";
import { StepCard, FieldGroup } from "../ui/StepCard";

interface Props {
  data:     IntakeQuality;
  domain:   DomainId | undefined;
  onChange: (patch: IntakeQuality) => void;
}

function ToggleRow({
  label, hint, checked, onChange,
}: { label: string; hint?: string; checked: boolean; onChange: (v: boolean) => void }) {
  return (
    <label className="flex items-start gap-3 cursor-pointer group">
      <div className="relative shrink-0 mt-0.5">
        <input
          type="checkbox"
          checked={checked}
          onChange={e => onChange(e.target.checked)}
          className="sr-only"
        />
        <div
          onClick={() => onChange(!checked)}
          className="w-9 h-5 rounded-full transition-all cursor-pointer border"
          style={{
            backgroundColor: checked ? "var(--accent-solid)" : "var(--bar-track)",
            borderColor:     checked ? "var(--accent)"       : "var(--border)",
          }}
        >
          <div
            className="absolute top-0.5 left-0.5 w-4 h-4 rounded-full transition-all"
            style={{
              backgroundColor: checked ? "#fff" : "var(--text-5)",
              transform:       checked ? "translateX(16px)" : "translateX(0)",
            }}
          />
        </div>
      </div>
      <div className="flex-1">
        <p className="text-sm font-medium" style={{ color: "var(--text-1)" }}>{label}</p>
        {hint && <p className="text-[11px] mt-0.5" style={{ color: "var(--text-4)" }}>{hint}</p>}
      </div>
    </label>
  );
}

const AVAILABILITY_OPTIONS = [
  { value: "business_hours", label: "Business Hours",  hint: "Mon–Fri 9–6 with planned downtime windows" },
  { value: "extended",       label: "Extended Hours",  hint: "Up to 18hrs/day with defined maintenance window" },
  { value: "24x7",           label: "24×7 / Always On", hint: "Full HA required — triggers RPO/RTO requirements" },
];

const COMPLIANCE_LEVELS = [
  { value: "none",   label: "None",   hint: "Internal/prototype — no formal audit required" },
  { value: "basic",  label: "Basic",  hint: "Standard industry practices applied" },
  { value: "strict", label: "Strict", hint: "Formal compliance required (HIPAA/PCI/AML etc.)" },
];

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
      {/* Security */}
      <StepCard accent title="🔐 Security" hint="Enable the protections your system requires.">
        <div className="space-y-4">
          <ToggleRow
            label="Role-Based Access Control (RBAC)"
            hint="Different user types see different features and data"
            checked={sec.rbac}
            onChange={v => onChange({ ...data, security: { ...sec, rbac: v } })}
          />
          <ToggleRow
            label="Multi-Factor Authentication (MFA)"
            hint="Require a second verification step for privileged actions"
            checked={sec.mfa}
            onChange={v => onChange({ ...data, security: { ...sec, mfa: v } })}
          />
          <ToggleRow
            label="Audit Logging"
            hint={isDomainHealthcare || isDomainFinance ? "Required for your domain — enables tamper-evident access logs" : "Record who did what and when for compliance and debugging"}
            checked={sec.audit_logs}
            onChange={v => onChange({ ...data, security: { ...sec, audit_logs: v } })}
          />
          <ToggleRow
            label="Rate Limiting"
            hint="Protect APIs from brute-force and abuse"
            checked={sec.rate_limits}
            onChange={v => onChange({ ...data, security: { ...sec, rate_limits: v } })}
          />
          {(isDomainHealthcare || isDomainFinance) && !sec.audit_logs && (
            <p className="text-[11px] px-3 py-2 rounded-lg" style={{ backgroundColor: "var(--warning-bg, #42300a)", color: "var(--warning)" }}>
              ⚠ Audit logging is strongly recommended for {isDomainHealthcare ? "healthcare" : "finance"} systems.
            </p>
          )}
        </div>
      </StepCard>

      {/* Performance */}
      <StepCard title="📊 Performance" hint="Define your performance targets.">
        <div className="space-y-4">
          <FieldGroup label="Target Latency (ms)" hint="P95 response time for key API endpoints. Leave blank if no specific target.">
            <input
              type="number"
              min={0}
              placeholder="e.g. 300"
              value={perf.latency_ms ?? ""}
              onChange={e => onChange({ ...data, performance: { ...perf, latency_ms: e.target.value ? parseInt(e.target.value) : undefined } })}
              className="w-48 rounded-lg border px-3 py-2.5 text-sm transition-colors"
            />
          </FieldGroup>
          <FieldGroup label="Expected Concurrent Users" hint="Peak simultaneous active users. Drives caching and scaling requirements.">
            <input
              type="number"
              min={1}
              placeholder="e.g. 500"
              value={perf.concurrent_users ?? ""}
              onChange={e => onChange({ ...data, performance: { ...perf, concurrent_users: e.target.value ? parseInt(e.target.value) : undefined } })}
              className="w-48 rounded-lg border px-3 py-2.5 text-sm transition-colors"
            />
          </FieldGroup>
          <ToggleRow
            label="Caching Strategy Required"
            hint="API response caching, Redis, or CDN for static assets"
            checked={perf.caching}
            onChange={v => onChange({ ...data, performance: { ...perf, caching: v } })}
          />
        </div>
      </StepCard>

      {/* Reliability */}
      <StepCard title="🧱 Reliability" hint="Availability level and recovery requirements.">
        <div className="space-y-4">
          <FieldGroup label="Availability Level">
            <div className="space-y-2">
              {AVAILABILITY_OPTIONS.map(opt => (
                <label key={opt.value} className="flex items-start gap-3 cursor-pointer">
                  <input
                    type="radio"
                    name="availability"
                    value={opt.value}
                    checked={rel.availability === opt.value}
                    onChange={() => onChange({ ...data, reliability: { ...rel, availability: opt.value as typeof rel.availability } })}
                    className="mt-1"
                  />
                  <div>
                    <p className="text-sm font-medium" style={{ color: "var(--text-1)" }}>{opt.label}</p>
                    <p className="text-[11px]" style={{ color: "var(--text-4)" }}>{opt.hint}</p>
                  </div>
                </label>
              ))}
            </div>
          </FieldGroup>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-1 border-t" style={{ borderColor: "var(--border)" }}>
            <ToggleRow
              label="Automated Backups"
              hint="Regular verified backups"
              checked={rel.backups}
              onChange={v => onChange({ ...data, reliability: { ...rel, backups: v } })}
            />
            <ToggleRow
              label="Disaster Recovery"
              hint="Tested DR plan with RPO/RTO"
              checked={rel.dr}
              onChange={v => onChange({ ...data, reliability: { ...rel, dr: v } })}
            />
            <ToggleRow
              label="Monitoring & Alerts"
              hint="Real-time alerting on incidents"
              checked={rel.monitoring}
              onChange={v => onChange({ ...data, reliability: { ...rel, monitoring: v } })}
            />
          </div>
        </div>
      </StepCard>

      {/* Compliance */}
      <StepCard
        title="📜 Compliance"
        hint={isDomainHealthcare ? "HIPAA compliance likely required — enable Strict level" : isDomainFinance ? "AML/KYC and PCI likely required — enable Strict level" : "Set your compliance requirements."}
      >
        <div className="space-y-4">
          <FieldGroup label="Compliance Level">
            <div className="flex flex-wrap gap-2">
              {COMPLIANCE_LEVELS.map(opt => {
                const active = comp.level === opt.value;
                return (
                  <button
                    key={opt.value}
                    type="button"
                    onClick={() => onChange({ ...data, compliance: { ...comp, level: opt.value as typeof comp.level } })}
                    className="flex-1 min-w-[120px] flex flex-col items-start p-3 rounded-lg border transition-all"
                    style={{
                      backgroundColor: active ? "var(--accent-bg)"  : "var(--card)",
                      borderColor:     active ? "var(--accent)"     : "var(--border)",
                      color:           active ? "var(--accent)"     : "var(--text-2)",
                    }}
                  >
                    <span className="text-xs font-semibold">{opt.label}</span>
                    <span className="text-[10px] mt-0.5" style={{ color: active ? "var(--accent)" : "var(--text-4)" }}>{opt.hint}</span>
                  </button>
                );
              })}
            </div>
          </FieldGroup>
        </div>
      </StepCard>

      {/* Integrations */}
      <StepCard title="🔌 Integrations">
        <div className="space-y-4">
          <ToggleRow
            label="Payment Provider (Stripe, PayPal, etc.)"
            hint="Triggers PCI DSS scope — card data must be tokenised via gateway"
            checked={ints.payment_provider}
            onChange={v => onChange({ ...data, integrations: { ...ints, payment_provider: v } })}
          />
          <ToggleRow
            label="SMS / Email Notifications"
            hint="OTP delivery, alerts, receipts — requires Twilio / SendGrid or equivalent"
            checked={ints.sms_email}
            onChange={v => onChange({ ...data, integrations: { ...ints, sms_email: v } })}
          />
          <ToggleRow
            label="External API Dependencies"
            hint="Third-party REST/GraphQL services this system calls"
            checked={ints.external_api}
            onChange={v => onChange({ ...data, integrations: { ...ints, external_api: v } })}
          />
          <FieldGroup label="Additional Notes" hint="Specific providers, version requirements, or known constraints.">
            <textarea
              value={ints.notes ?? ""}
              onChange={e => onChange({ ...data, integrations: { ...ints, notes: e.target.value } })}
              placeholder="e.g. Must use Stripe as payment provider; currently using Mailgun for email"
              className="w-full rounded-lg border px-3 py-2.5 text-sm resize-none min-h-[60px] transition-colors"
            />
          </FieldGroup>
        </div>
      </StepCard>
    </div>
  );
}
