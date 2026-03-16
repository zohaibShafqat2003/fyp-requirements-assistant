"use client";
// ExpertModeEditor — split-view markdown/JSON editor with domain selector.
// Left: free-text textarea (PRD / notes / Jira epics)
// Right: structured preview extracted by deterministic keyword parser
// Rule: normalize extracts suggestions; user confirms them.

import { useState, useCallback } from "react";
import { Wand2, Sparkles, Info, AlertTriangle } from "lucide-react";
import { motion } from "framer-motion";
import type { IntakeV2 } from "@/lib/contracts/intakeSchemaV2";
import { DOMAIN_CONFIGS, type DomainId } from "@/lib/domainConfig";
import { canSubmit, allRoles } from "@/lib/contracts/intakeSchemaV2";
import { StepCard } from "./ui/StepCard";

interface Props {
  intake:       IntakeV2;
  onChange:     (patch: Partial<IntakeV2>) => void;
  isSubmitting: boolean;
  onGenerate:   () => void;
}

// ── Deterministic keyword parser (rule-based, no LLM) ─────────────────────────

interface ParsedPreview {
  title?:      string;
  roles:       string[];
  modules:     string[];
  quality_hints: string[];
}

const QUALITY_KEYWORDS: Array<{ pattern: RegExp; flag: string }> = [
  { pattern: /\b(rbac|role.based.access|permissions|roles)\b/i,      flag: "RBAC" },
  { pattern: /\b(mfa|two.factor|2fa|multi.factor)\b/i,               flag: "MFA" },
  { pattern: /\b(audit.log|audit trail|event log)\b/i,               flag: "Audit Logging" },
  { pattern: /\b(rate.limit|throttl|brute.force.protect)\b/i,        flag: "Rate Limiting" },
  { pattern: /\b(24.7|always.on|high.avail|ha.deploy)\b/i,           flag: "24×7 Availability" },
  { pattern: /\b(disaster.recov|dr.plan|failover|rpo|rto)\b/i,       flag: "Disaster Recovery" },
  { pattern: /\b(monitor|alerting|uptime|observ)\b/i,                flag: "Monitoring" },
  { pattern: /\b(cach(e|ing)|redis|cdn)\b/i,                         flag: "Caching" },
  { pattern: /\b(payment|stripe|paypal|braintree|pci)\b/i,           flag: "Payment Integration" },
  { pattern: /\b(sms|otp|email.notif|twilio|sendgrid|mailgun)\b/i,   flag: "SMS/Email" },
];

function parsePreview(text: string, domain: DomainId | undefined): ParsedPreview {
  if (!text.trim()) return { roles: [], modules: [], quality_hints: [] };

  // Title: first non-empty line
  const firstLine = text.trim().split("\n")[0]?.replace(/^[#\s*-]+/, "").trim();
  const title = firstLine && firstLine.length < 80 ? firstLine : undefined;

  // Roles: match against domain suggested roles + generic role words
  const allDomainRoles = domain ? DOMAIN_CONFIGS[domain].suggested_roles : [];
  const genericRoles   = ["admin", "user", "customer", "manager", "guest", "staff", "operator"];
  const allRoleWords   = [...new Set([...allDomainRoles.map(r => r.toLowerCase()), ...genericRoles])];
  const foundRoles     = allRoleWords.filter(r => new RegExp(`\\b${r}\\b`, "i").test(text));
  const uniqueRoles    = [...new Set(foundRoles.map(r => {
    const domainMatch = allDomainRoles.find(dr => dr.toLowerCase() === r);
    return domainMatch ?? (r.charAt(0).toUpperCase() + r.slice(1));
  }))];

  // Modules: match domain module labels
  const allModules = domain ? DOMAIN_CONFIGS[domain].modules : [];
  const foundMods  = allModules
    .filter(m => {
      const keywords = [m.label, ...m.suggested_flows].map(w => w.toLowerCase().replace(/_/g, " "));
      return keywords.some(kw => text.toLowerCase().includes(kw.slice(0, 6)));
    })
    .map(m => m.label);

  // Quality flags
  const quality_hints = QUALITY_KEYWORDS
    .filter(q => q.pattern.test(text))
    .map(q => q.flag);

  return { title, roles: uniqueRoles.slice(0, 8), modules: foundMods, quality_hints };
}

export function ExpertModeEditor({ intake, onChange, isSubmitting, onGenerate }: Props) {
  const [preview, setPreview] = useState<ParsedPreview | null>(null);
  const [normalized, setNormalized] = useState(false);

  const domain = intake.domain;

  const handleNormalize = useCallback(() => {
    const raw = intake.expert_raw ?? "";
    const parsed = parsePreview(raw, domain);
    setPreview(parsed);
    setNormalized(true);
  }, [intake.expert_raw, domain]);

  function applyNormalized() {
    if (!preview) return;
    const patch: Partial<IntakeV2> = {};
    if (preview.title) {
      patch.north_star = { ...intake.north_star, project_name: preview.title };
    }
    if (preview.roles.length > 0) {
      patch.roles = { ...intake.roles, selected: [...new Set([...intake.roles.selected, ...preview.roles])] };
    }
    if (preview.modules.length > 0 && domain) {
      const existing = new Set(intake.capabilities.map(c => c.module_id));
      const toAdd = DOMAIN_CONFIGS[domain].modules
        .filter(m => preview.modules.includes(m.label) && !existing.has(m.module_id))
        .map(m => ({
          module_id: m.module_id,
          label: m.label,
          selected_flows: [],
          custom_flows: [],
          integrations: m.integration_hints ?? [],
          edge_cases: "",
        }));
      patch.capabilities = [...intake.capabilities, ...toAdd];
    }
    onChange(patch);
    setNormalized(false);
    setPreview(null);
  }

  const roles    = allRoles(intake.roles);
  const ready    = canSubmit(intake);

  return (
    <div className="space-y-4">
      {/* Domain selector (always required) */}
      <StepCard accent title="Domain (Required)" hint="Expert Mode still requires a domain to map vocabulary and compliance defaults.">
        <div className="flex flex-wrap gap-2">
          {(["healthcare", "finance", "ecommerce"] as DomainId[]).map(d => {
            const cfg    = DOMAIN_CONFIGS[d];
            const active = domain === d;
            return (
              <button
                key={d}
                type="button"
                onClick={() => onChange({ domain: d })}
                className="flex items-center gap-2 px-4 py-2 rounded-xl border text-sm font-medium transition-all"
                style={{
                  backgroundColor: active ? "var(--accent-bg)"  : "var(--chip)",
                  borderColor:     active ? "var(--accent)"     : "var(--border)",
                  color:           active ? "var(--accent)"     : "var(--text-2)",
                }}
              >
                <span>{cfg.emoji}</span>
                <span>{cfg.label}</span>
                {active && <span style={{ color: "var(--success)" }}>✓</span>}
              </button>
            );
          })}
        </div>
        {!domain && (
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-3.5 h-3.5 text-warning shrink-0" />
            <p className="text-[11px] text-warning">Domain required before generating</p>
          </div>
        )}
      </StepCard>

      {/* Project name */}
      <StepCard title="Project Name">
        <input
          type="text"
          value={intake.north_star.project_name}
          onChange={e => onChange({ north_star: { ...intake.north_star, project_name: e.target.value } })}
          placeholder="e.g. HMIS — Hospital Management System"
          className="w-full rounded-lg border px-3 py-2.5 text-sm transition-colors"
        />
      </StepCard>

      {/* Editor + Preview panes */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        {/* Left: editor */}
        <div className="space-y-2">
          <p className="text-xs font-semibold" style={{ color: "var(--text-2)" }}>
            Paste PRD / Notes / Jira Epics
          </p>
          <textarea
            value={intake.expert_raw ?? ""}
            onChange={e => { onChange({ expert_raw: e.target.value }); setNormalized(false); setPreview(null); }}
            placeholder="Paste your product requirements document, notes, or Jira epics here...

Example:
# Hospital Management System
This system enables doctors and patients to manage appointments, prescriptions, and billing.
Roles: Patient, Doctor, Admin
Requirements:
- 24/7 availability required
- RBAC with role-specific dashboards
- Stripe payment integration for billing
- Audit logging for all clinical actions"
            className="w-full rounded-xl border px-4 py-3 text-sm font-mono resize-none min-h-[360px] transition-colors"
          />

          <div className="flex gap-2">
            <button
              type="button"
              onClick={handleNormalize}
              disabled={!intake.expert_raw?.trim() || !domain}
              className="flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium border transition-all disabled:opacity-40 cursor-pointer hover:bg-card-hover"
              style={{ backgroundColor: "var(--chip)", borderColor: "var(--border)", color: "var(--text-2)" }}
            >
              <Wand2 className="w-4 h-4" />
              Normalize into structured brief
            </button>
          </div>

          {/* Disclaimer */}
          <div className="flex gap-2 items-start text-[11px] px-3 py-2 rounded-lg" style={{ backgroundColor: "var(--chip)", color: "var(--text-4)" }}>
            <Info className="w-3.5 h-3.5 mt-0.5 shrink-0" />
            <span>Normalize extracts suggestions using keyword matching — you confirm them before they apply.</span>
          </div>
        </div>

        {/* Right: structured preview */}
        <div className="space-y-2">
          <p className="text-xs font-semibold" style={{ color: "var(--text-2)" }}>
            Structured Preview
          </p>
          <div
            className="rounded-xl min-h-[360px] p-4 space-y-4 border"
            style={{ backgroundColor: "var(--card)", borderColor: "var(--border)" }}
          >
            {!preview && !roles.length && !intake.capabilities.length && (
              <p className="text-[12px] text-center pt-12" style={{ color: "var(--text-5)" }}>
                Click "Normalize" to extract roles, modules, and quality flags from your text.
              </p>
            )}

            {/* Normalized suggestions */}
            {preview && normalized && (
              <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} className="space-y-3">
                <div className="flex items-center justify-between">
                  <p className="text-xs font-semibold" style={{ color: "var(--accent)" }}>Extracted Suggestions</p>
                  <button
                    type="button"
                    onClick={applyNormalized}
                    className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium text-white"
                    style={{ backgroundColor: "var(--accent-solid)" }}
                  >
                    Apply All →
                  </button>
                </div>

                {preview.title && (
                  <div>
                    <p className="text-[10px] uppercase font-semibold mb-1" style={{ color: "var(--text-5)" }}>Title</p>
                    <p className="text-sm" style={{ color: "var(--text-1)" }}>{preview.title}</p>
                  </div>
                )}

                {preview.roles.length > 0 && (
                  <div>
                    <p className="text-[10px] uppercase font-semibold mb-1" style={{ color: "var(--text-5)" }}>Roles ({preview.roles.length})</p>
                    <div className="flex flex-wrap gap-1.5">
                      {preview.roles.map(r => (
                        <span key={r} className="px-2 py-0.5 rounded-full text-[11px] border"
                          style={{ backgroundColor: "var(--accent-bg)", borderColor: "var(--accent)", color: "var(--accent)" }}>
                          {r}
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                {preview.modules.length > 0 && (
                  <div>
                    <p className="text-[10px] uppercase font-semibold mb-1" style={{ color: "var(--text-5)" }}>Modules ({preview.modules.length})</p>
                    <div className="flex flex-wrap gap-1.5">
                      {preview.modules.map(m => (
                        <span key={m} className="px-2 py-0.5 rounded-full text-[11px] border"
                          style={{ backgroundColor: "var(--chip)", borderColor: "var(--border)", color: "var(--text-2)" }}>
                          {m}
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                {preview.quality_hints.length > 0 && (
                  <div>
                    <p className="text-[10px] uppercase font-semibold mb-1" style={{ color: "var(--text-5)" }}>Quality Hints</p>
                    <div className="flex flex-wrap gap-1.5">
                      {preview.quality_hints.map(q => (
                        <span key={q} className="px-2 py-0.5 rounded-full text-[11px] border"
                          style={{ backgroundColor: "var(--chip)", borderColor: "var(--border)", color: "var(--text-2)" }}>
                          {q}
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                <p className="text-[11px]" style={{ color: "var(--text-5)" }}>
                  These are suggestions only. Go to Guided mode to refine individual steps.
                </p>
              </motion.div>
            )}

            {/* Current applied state */}
            {(roles.length > 0 || intake.capabilities.length > 0) && (
              <div className="space-y-3">
                {!normalized && <p className="text-[10px] font-semibold uppercase" style={{ color: "var(--text-5)" }}>Applied State</p>}
                {roles.length > 0 && (
                  <div>
                    <p className="text-[10px] uppercase font-semibold mb-1" style={{ color: "var(--text-5)" }}>Roles ({roles.length})</p>
                    <div className="flex flex-wrap gap-1.5">
                      {roles.map(r => <span key={r} className="px-2 py-0.5 rounded-full text-[11px] border"
                        style={{ backgroundColor: "var(--chip)", borderColor: "var(--border)", color: "var(--text-2)" }}>{r}</span>)}
                    </div>
                  </div>
                )}
                {intake.capabilities.length > 0 && (
                  <div>
                    <p className="text-[10px] uppercase font-semibold mb-1" style={{ color: "var(--text-5)" }}>Capabilities ({intake.capabilities.length})</p>
                    <div className="flex flex-wrap gap-1.5">
                      {intake.capabilities.map(c => <span key={c.module_id} className="px-2 py-0.5 rounded-full text-[11px] border"
                        style={{ backgroundColor: "var(--chip)", borderColor: "var(--border)", color: "var(--text-2)" }}>{c.label ?? c.module_id}</span>)}
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Generate button */}
      <motion.button
        type="button"
        disabled={!ready || isSubmitting}
        onClick={onGenerate}
        whileHover={ready ? { scale: 1.01 } : {}}
        whileTap={ready  ? { scale: 0.98 } : {}}
        className="w-full flex items-center justify-center gap-2.5 py-4 rounded-xl text-base font-bold text-white transition-all disabled:opacity-50 disabled:cursor-not-allowed"
        style={{
          backgroundColor: ready ? "var(--accent-solid)" : "var(--chip)",
          boxShadow:       ready ? "0 0 24px var(--btn-glow)" : "none",
        }}
      >
        {isSubmitting ? (
          <>
            <span className="h-4 w-4 rounded-full border-2 border-white/40 border-t-white animate-spin" />
            Sending to Pipeline…
          </>
        ) : (
          <>
            <Sparkles className="w-5 h-5" />
            Generate Requirements
            {!ready && " (complete required fields)"}
          </>
        )}
      </motion.button>
    </div>
  );
}
