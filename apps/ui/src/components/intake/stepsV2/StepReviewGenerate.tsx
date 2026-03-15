"use client";
// Step 7 — Review & Generate

import { useMemo } from "react";
import { AlertCircle, CheckCircle2, Sparkles } from "lucide-react";
import { motion } from "framer-motion";
import type { IntakeV2 } from "@/lib/contracts/intakeSchemaV2";
import { canSubmit, allRoles } from "@/lib/contracts/intakeSchemaV2";
import { compileRichBrief } from "@/lib/intake/compilerV2";
import { DOMAIN_CONFIGS } from "@/lib/domainConfig";
import { StepCard } from "../ui/StepCard";

interface Props {
  intake: IntakeV2;
  isSubmitting: boolean;
  onGenerate: () => void;
}

function Field({ label, value }: { label: string; value: string | number }) {
  return (
    <div>
      <p className="text-[10px] font-semibold uppercase tracking-wider mb-0.5 text-text-5">{label}</p>
      <p className="text-sm text-text-1">{value || "—"}</p>
    </div>
  );
}

function Tag({ v }: { v: string }) {
  return (
    <span className="px-2 py-0.5 rounded-full text-[11px] border bg-chip border-border-default text-text-2">{v}</span>
  );
}

export function StepReviewGenerate({ intake, isSubmitting, onGenerate }: Props) {
  const brief = useMemo(() => compileRichBrief(intake), [intake]);
  const ready = canSubmit(intake);
  const roles = allRoles(intake.roles);
  const domain = intake.domain ? DOMAIN_CONFIGS[intake.domain] : null;
  const qf = brief.quality_flags;

  const enabledToggles: string[] = [];
  if (qf.rbac) enabledToggles.push("RBAC");
  if (qf.mfa) enabledToggles.push("MFA");
  if (qf.audit_logs) enabledToggles.push("Audit Logs");
  if (qf.rate_limits) enabledToggles.push("Rate Limits");
  if (qf.backups) enabledToggles.push("Backups");
  if (qf.dr) enabledToggles.push("DR Plan");
  if (qf.monitoring) enabledToggles.push("Monitoring");
  if (qf.payment_provider) enabledToggles.push("Payment Integration");
  if (qf.sms_email) enabledToggles.push("SMS/Email");
  if (qf.external_api) enabledToggles.push("External APIs");

  // Per-field readiness breakdown
  const checks = [
    { ok: intake.north_star.project_name.trim().length >= 2, label: "Project name (≥ 2 chars)", step: "Step 1 — North Star" },
    { ok: intake.north_star.primary_objective.trim().length >= 10, label: "Primary objective (≥ 10 chars)", step: "Step 1 — North Star" },
    { ok: !!intake.domain, label: "Domain selected", step: "Step 2 — Domain" },
    { ok: intake.capabilities.length > 0, label: "At least one capability", step: "Step 4 — Capabilities" },
  ];

  return (
    <div className="space-y-5">
      {/* Readiness checklist */}
      <div className="rounded-xl border border-border-default/40 overflow-hidden">
        <div className="px-4 py-2.5 border-b border-border-default/30 bg-card/30">
          <p className="text-[10px] font-bold uppercase tracking-widest text-text-4">Readiness Check</p>
        </div>
        <div className="divide-y divide-border-default/20">
          {checks.map(({ ok, label, step }) => (
            <div key={label} className="flex items-center gap-3 px-4 py-2.5">
              {ok ? <CheckCircle2 className="w-4 h-4 shrink-0 text-success" /> : <AlertCircle className="w-4 h-4 shrink-0 text-danger" />}
              <div className="flex-1 min-w-0">
                <p className={`text-[12px] font-medium ${ok ? "text-text-2" : "text-danger"}`}>{label}</p>
                {!ok && <p className="text-[10px] text-text-5 mt-0.5">Go to {step}</p>}
              </div>
              {ok && <span className="text-[10px] text-success font-semibold shrink-0">✓</span>}
            </div>
          ))}
        </div>
      </div>

      {/* Old compat block — hidden but keeps the `ready`/`domain` vars used below */}
      <div
        className={`flex items-center gap-3 p-3 rounded-xl border ${ready ? "border-success/50 bg-success-bg" : "border-warning/50 bg-warning-bg"
          }`}
      >
        {ready
          ? <CheckCircle2 className="w-5 h-5 shrink-0 text-success" />
          : <AlertCircle className="w-5 h-5 shrink-0 text-warning" />}
        <div>
          <p className={`text-sm font-semibold ${ready ? "text-success" : "text-warning"}`}>
            {ready ? "Ready to generate" : "Incomplete — some required fields are missing"}
          </p>
          {!ready && (
            <p className="text-[11px] mt-0.5 text-text-4">
              Go back and fill in: project name, primary objective, domain selection, and at least one capability.
            </p>
          )}
        </div>
      </div>

      {/* Summary card */}
      <StepCard accent title="Payload Summary" hint="This is what will be sent to the generation pipeline.">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
          <div className="space-y-3">
            <Field label="Project" value={brief.title} />
            <Field label="Primary Objective" value={brief.primary_objective || "—"} />
            {brief.region && <Field label="Region" value={brief.region} />}
            <Field label="Domain" value={domain ? `${domain.emoji} ${domain.label}` : "—"} />
          </div>
          <div className="space-y-3">
            <Field label="Output Pack" value={brief.output_pack.toUpperCase()} />
            <Field label="Depth" value={brief.depth} />
            <Field label="Max Stories" value={brief.max_stories} />
            <Field label="Schema Ver." value={brief.schema_version} />
          </div>
        </div>

        {roles.length > 0 && (
          <div className="pt-3 border-t border-border-default">
            <p className="text-[10px] font-semibold uppercase tracking-wider mb-1.5 text-text-5">Roles ({roles.length})</p>
            <div className="flex flex-wrap gap-1.5">{roles.map(r => <Tag key={r} v={r} />)}</div>
          </div>
        )}

        {brief.capabilities.length > 0 && (
          <div className="pt-3 border-t border-border-default">
            <p className="text-[10px] font-semibold uppercase tracking-wider mb-1.5 text-text-5">Capabilities ({brief.capabilities.length})</p>
            <div className="flex flex-wrap gap-1.5">
              {brief.capabilities.map(c => (
                <span key={c.module_id} className="flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] border bg-chip border-border-default text-text-2">
                  {c.label}
                  {(c.selected_flows.length + c.custom_flows.length) > 0 && (
                    <span className="text-success">✓</span>
                  )}
                </span>
              ))}
            </div>
          </div>
        )}

        {enabledToggles.length > 0 && (
          <div className="pt-3 border-t border-border-default">
            <p className="text-[10px] font-semibold uppercase tracking-wider mb-1.5 text-text-5">Quality Flags</p>
            <div className="flex flex-wrap gap-1.5">{enabledToggles.map(t => <Tag key={t} v={t} />)}</div>
          </div>
        )}

        {brief.constraints.length > 0 && (
          <div className="pt-3 border-t border-border-default">
            <p className="text-[10px] font-semibold uppercase tracking-wider mb-1.5 text-text-5">
              Derived Constraints ({brief.constraints.length})
            </p>
            <ul className="space-y-1">
              {brief.constraints.slice(0, 4).map((c, i) => (
                <li key={i} className="text-[11px] flex gap-1.5 text-text-4">
                  <span className="text-text-5">›</span> {c}
                </li>
              ))}
              {brief.constraints.length > 4 && (
                <li className="text-[11px] text-text-5">
                  +{brief.constraints.length - 4} more…
                </li>
              )}
            </ul>
          </div>
        )}
      </StepCard>

      {/* JSON preview (collapsible) */}
      <details className="group">
        <summary className="cursor-pointer text-xs font-medium px-3 py-2 rounded-lg border select-none border-border-default bg-chip text-text-3">
          View raw payload JSON
        </summary>
        <pre className="mt-2 p-3 rounded-xl text-[11px] leading-relaxed overflow-auto max-h-64 font-mono bg-sidebar border border-border-default text-text-3">
          {JSON.stringify(brief, null, 2)}
        </pre>
      </details>

      {/* Generate button */}
      <motion.button
        type="button"
        disabled={!ready || isSubmitting}
        onClick={onGenerate}
        whileHover={ready ? { scale: 1.01 } : {}}
        whileTap={ready ? { scale: 0.98 } : {}}
        className={`w-full flex items-center justify-center gap-2.5 py-4 rounded-xl text-base font-bold text-white transition-all disabled:opacity-50 disabled:cursor-not-allowed ${ready ? "bg-accent-solid" : "bg-chip border border-border-default shadow-none"
          }`}
        style={{ boxShadow: ready ? "0 0 24px var(--btn-glow)" : "none" }}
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
          </>
        )}
      </motion.button>
    </div>
  );
}
