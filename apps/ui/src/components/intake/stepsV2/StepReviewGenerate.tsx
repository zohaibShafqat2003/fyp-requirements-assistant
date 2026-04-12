"use client";
// Step 7 — Review & Generate — V2: visual step summary cards + generate pulse

import { useMemo, useEffect, useRef, useState } from "react";
import {
  AlertCircle, CheckCircle2, Sparkles,
  Star, Globe, Users, Puzzle, Shield, BookOpen,
  ChevronRight, Copy, ClipboardCheck,
} from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import type { IntakeV2 } from "@/lib/contracts/intakeSchemaV2";
import { canSubmit, allRoles } from "@/lib/contracts/intakeSchemaV2";
import { compileRichBrief } from "@/lib/intake/compilerV2";
import { DOMAIN_CONFIGS } from "@/lib/domainConfig";

interface Props {
  intake:       IntakeV2;
  isSubmitting: boolean;
  onGenerate:   () => void;
  onJumpToStep: (step: number) => void;
}

// ── Step summary mini-cards ────────────────────────────────────────────────────
function StepSummaryCard({
  icon: Icon, color, title, value, sub, stepIdx, onJump, done,
}: {
  icon: React.ElementType; color: string; title: string;
  value: string; sub?: string; stepIdx: number;
  onJump: (s: number) => void; done: boolean;
}) {
  return (
    <motion.button
      type="button"
      onClick={() => onJump(stepIdx)}
      whileHover={{ scale: 1.02 }}
      whileTap={{ scale: 0.98 }}
      className={`relative w-full text-left p-4 rounded-xl border transition-all cursor-pointer ${
        done
          ? "bg-card border-border-default/40 hover:border-accent/25 hover:bg-card-hover"
          : "bg-warning-bg/30 border-warning/20 hover:border-warning/40"
      }`}
    >
      <div className="flex items-start gap-2.5">
        <div className="w-7 h-7 rounded-lg flex items-center justify-center shrink-0" style={{ background: `${color}18` }}>
          <Icon className="w-3.5 h-3.5" style={{ color }} />
        </div>
        <div className="flex-1 min-w-0">
          <p className="text-[10px] font-bold uppercase tracking-widest text-text-5 mb-0.5">{title}</p>
          <p className="text-sm font-semibold text-text-1 truncate leading-tight">{value}</p>
          {sub && <p className="text-[11px] text-text-4 mt-0.5 truncate">{sub}</p>}
        </div>
        <ChevronRight className="w-3.5 h-3.5 text-text-5 mt-0.5 shrink-0" />
      </div>
      {!done && (
        <div className="absolute top-2 right-2">
          <AlertCircle className="w-3 h-3 text-warning" />
        </div>
      )}
    </motion.button>
  );
}

export function StepReviewGenerate({ intake, isSubmitting, onGenerate, onJumpToStep }: Props) {
  const brief   = useMemo(() => compileRichBrief(intake), [intake]);
  const ready   = canSubmit(intake);
  const roles   = allRoles(intake.roles);
  const domain  = intake.domain ? DOMAIN_CONFIGS[intake.domain] : null;
  const prevReady = useRef(false);
  const [pulsed,  setPulsed]  = useState(false);
  const [copied,  setCopied]  = useState(false);

  function copyBrief() {
    try {
      navigator.clipboard.writeText(JSON.stringify(brief, null, 2));
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {}
  }

  // One-shot pulse when ready first becomes true
  useEffect(() => {
    if (ready && !prevReady.current && !pulsed) { setPulsed(true); }
    prevReady.current = ready;
  }, [ready, pulsed]);

  const qf = brief.quality_flags;
  const enabledToggles: string[] = [];
  if (qf.rbac)            enabledToggles.push("RBAC");
  if (qf.mfa)             enabledToggles.push("MFA");
  if (qf.audit_logs)      enabledToggles.push("Audit Logs");
  if (qf.rate_limits)     enabledToggles.push("Rate Limits");
  if (qf.backups)         enabledToggles.push("Backups");
  if (qf.dr)              enabledToggles.push("DR Plan");
  if (qf.monitoring)      enabledToggles.push("Monitoring");
  if (qf.payment_provider) enabledToggles.push("Payment");
  if (qf.sms_email)       enabledToggles.push("SMS/Email");

  const checks = [
    { ok: intake.north_star.project_name.trim().length >= 2,         label: "Project name",     step: 0 },
    { ok: intake.north_star.primary_objective.trim().length >= 10,   label: "Primary objective", step: 0 },
    { ok: !!intake.domain,                                           label: "Domain selected",  step: 1 },
    { ok: intake.capabilities.length > 0,                            label: "At least 1 capability", step: 3 },
  ];

  const reviewRisks = useMemo(() => {
    const risks: Array<{ id: string; text: string; step: number }> = [];
    const objective = intake.north_star.primary_objective.toLowerCase();

    const wantsFast = /(instant|real-time|realtime|ultra fast|fastest|sub-second|low latency)/.test(objective);
    const wantsHeavyControl = intake.quality.security.mfa || intake.quality.security.audit_logs || intake.quality.compliance.level === "strict";
    if (wantsFast && wantsHeavyControl) {
      risks.push({
        id: "conflicting-goals",
        text: "Potential conflicting goals: speed-first objective with strict controls may require explicit trade-offs.",
        step: 0,
      });
    }

    const lowerRoles = roles.map((r) => r.toLowerCase());
    const hasDomainKeyActor = (() => {
      if (intake.domain === "healthcare") return lowerRoles.some((r) => /patient|doctor|nurse|staff|clerk/.test(r));
      if (intake.domain === "finance") return lowerRoles.some((r) => /customer|compliance|auditor|analyst/.test(r));
      if (intake.domain === "ecommerce") return lowerRoles.some((r) => /customer|seller|support|admin/.test(r));
      return roles.length > 0;
    })();
    if (!hasDomainKeyActor) {
      risks.push({
        id: "missing-key-actor",
        text: "Missing key actor for selected domain. Add at least one primary actor to avoid shallow stories.",
        step: 2,
      });
    }

    const objectiveHasMetric = /(\d|%|ms|seconds?|minutes?|uptime|sla|kpi|target)/.test(objective);
    if (!objectiveHasMetric) {
      risks.push({
        id: "no-measurable-metric",
        text: "No measurable target detected. Add a KPI/target in the objective to improve output specificity.",
        step: 0,
      });
    }

    return risks;
  }, [intake, roles]);

  // Step summary card data
  const stepCards = [
    {
      icon: Star, color: "var(--accent)",
      title: "North Star", stepIdx: 0,
      value: intake.north_star.project_name.trim() || "Not set",
      sub: intake.north_star.primary_objective.slice(0, 50) || "No objective",
      done: intake.north_star.project_name.trim().length >= 2 && intake.north_star.primary_objective.trim().length >= 10,
    },
    {
      icon: Globe, color: "#06b6d4",
      title: "Domain", stepIdx: 1,
      value: domain ? `${domain.emoji} ${domain.label}` : "Not selected",
      sub: domain ? domain.suggested_roles.slice(0,3).join(", ") : undefined,
      done: !!intake.domain,
    },
    {
      icon: Users, color: "#10b981",
      title: "Roles", stepIdx: 2,
      value: roles.length > 0 ? `${roles.length} role${roles.length !== 1 ? "s" : ""}` : "None selected",
      sub: roles.slice(0, 3).join(", ") || undefined,
      done: roles.length > 0,
    },
    {
      icon: Puzzle, color: "#f97316",
      title: "Capabilities", stepIdx: 3,
      value: intake.capabilities.length > 0 ? `${intake.capabilities.length} module${intake.capabilities.length !== 1 ? "s" : ""}` : "None selected",
      sub: intake.capabilities.slice(0, 3).map(c => c.label).join(", ") || undefined,
      done: intake.capabilities.length > 0,
    },
    {
      icon: Shield, color: "#8b5cf6",
      title: "Quality", stepIdx: 4,
      value: enabledToggles.length > 0 ? `${enabledToggles.length} flag${enabledToggles.length !== 1 ? "s" : ""} enabled` : "No flags set",
      sub: enabledToggles.slice(0, 3).join(", ") || "All defaults",
      done: true,
    },
    {
      icon: BookOpen, color: "#f59e0b",
      title: "Output", stepIdx: 5,
      value: `${intake.output.pack.charAt(0).toUpperCase() + intake.output.pack.slice(1)} Pack`,
      sub: `${intake.output.depth} · ${intake.output.max_stories} stories max`,
      done: true,
    },
  ];

  return (
    <div className="space-y-5 min-w-0 max-w-full">

      {/* Visual step summary grid */}
      <div className="min-w-0 max-w-full">
        <p className="text-[9px] font-bold uppercase tracking-widest text-text-5 mb-3">Brief Summary — click any card to edit</p>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
          {stepCards.map(card => (
            <StepSummaryCard key={card.title} {...card} onJump={onJumpToStep} />
          ))}
        </div>
      </div>

      {/* Readiness checklist */}
      <div className="rounded-xl border border-border-default/40 overflow-hidden min-w-0 max-w-full">
        <div className="px-4 py-2.5 border-b border-border-default/30 bg-card/30">
          <p className="text-[10px] font-bold uppercase tracking-widest text-text-4">Readiness Check</p>
        </div>
        <div className="divide-y divide-border-default/20">
          {checks.map(({ ok, label, step }) => (
            <button key={label} type="button" onClick={() => !ok && onJumpToStep(step)}
              className={`w-full flex items-center gap-3 px-4 py-2.5 text-left transition-colors ${!ok ? "hover:bg-warning-bg/30 cursor-pointer" : ""}`}
            >
              {ok
                ? <CheckCircle2 className="w-4 h-4 shrink-0 text-success" />
                : <AlertCircle  className="w-4 h-4 shrink-0 text-danger"  />}
              <p className={`text-[12px] font-medium flex-1 ${ok ? "text-text-2" : "text-danger"}`}>{label}</p>
              {!ok && <ChevronRight className="w-3.5 h-3.5 text-warning shrink-0" />}
            </button>
          ))}
        </div>
      </div>

      {/* Status pill */}
      <div className={`flex items-start gap-3 p-3 rounded-xl border min-w-0 max-w-full ${ready ? "border-success/40 bg-success-bg/40" : "border-warning/40 bg-warning-bg/30"}`}>
        {ready ? <CheckCircle2 className="w-5 h-5 shrink-0 text-success" /> : <AlertCircle className="w-5 h-5 shrink-0 text-warning" />}
        <div className="min-w-0">
          <p className={`text-sm font-semibold ${ready ? "text-success" : "text-warning"}`}>
            {ready ? "All required fields complete — ready to generate" : "Complete the checklist above to enable generation"}
          </p>
        </div>
      </div>

      {/* Review-time quality risks */}
      {reviewRisks.length > 0 && (
        <div className="rounded-xl border border-warning/30 bg-warning-bg/20 overflow-hidden min-w-0 max-w-full">
          <div className="px-4 py-2.5 border-b border-warning/20">
            <p className="text-[10px] font-bold uppercase tracking-widest text-warning">Quality Risk Check</p>
          </div>
          <div className="divide-y divide-warning/15 max-h-60 overflow-y-auto">
            {reviewRisks.map((risk) => (
              <button
                key={risk.id}
                type="button"
                onClick={() => onJumpToStep(risk.step)}
                className="w-full flex items-start gap-2.5 px-4 py-3 text-left hover:bg-warning-bg/30 transition-colors cursor-pointer"
              >
                <AlertCircle className="w-4 h-4 mt-0.5 shrink-0 text-warning" />
                <span className="text-[12px] leading-relaxed text-text-3 break-words min-w-0 flex-1">{risk.text}</span>
                <ChevronRight className="w-3.5 h-3.5 shrink-0 text-warning/80 mt-0.5" />
              </button>
            ))}
          </div>
        </div>
      )}

      {/* JSON preview */}
      <div className="flex items-center gap-2 min-w-0 max-w-full">
        <details className="group flex-1 min-w-0 max-w-full">
          <summary className="cursor-pointer text-xs font-medium px-3 py-2 rounded-lg border select-none border-border-default bg-chip text-text-3">
            View raw payload JSON
          </summary>
          <pre className="mt-2 p-3 rounded-xl text-[11px] leading-relaxed overflow-auto max-h-72 max-w-full font-mono bg-card border border-border-default text-text-3">
            {JSON.stringify(brief, null, 2)}
          </pre>
        </details>
        <button type="button" onClick={copyBrief}
          className="flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium border transition-all shrink-0 border-border-default bg-chip text-text-3 hover:bg-card-hover hover:text-text-1 cursor-pointer"
          title="Copy brief JSON">
          {copied
            ? <><ClipboardCheck className="w-3.5 h-3.5 text-success" /><span className="text-success">Copied ✓</span></>
            : <><Copy className="w-3.5 h-3.5" />Copy</>}
        </button>
      </div>

      {/* Generate button with one-shot pulse on first ready */}
      <AnimatePresence>
        <motion.button
          type="button"
          disabled={!ready || isSubmitting}
          onClick={onGenerate}
          animate={pulsed && ready ? {
            scale:     [1, 1.03, 0.99, 1],
            boxShadow: [
              "0 0 0px var(--btn-glow)",
              "0 0 48px var(--btn-glow)",
              "0 0 28px var(--btn-glow)",
              "0 0 24px var(--btn-glow)",
            ],
          } : {}}
          transition={{ duration: 0.55, ease: [0.22, 1, 0.36, 1] }}
          whileHover={ready ? { scale: 1.01 } : {}}
          whileTap={ready ? { scale: 0.98 } : {}}
          className={`w-full flex items-center justify-center gap-2.5 py-4 rounded-xl text-base font-bold text-white transition-all disabled:opacity-50 disabled:cursor-not-allowed ${
            ready ? "bg-accent-solid" : "bg-chip border border-border-default"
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
      </AnimatePresence>
    </div>
  );
}
