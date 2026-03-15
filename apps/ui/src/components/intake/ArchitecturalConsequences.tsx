"use client";
// apps/ui/src/components/intake/ArchitecturalConsequences.tsx
// Deterministic rule-based consequence panel — replaces ImpactPreviewPanel.
// No LLM calls. All content is derived from IntakeV2 by the consequence engine.

import { useMemo } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Shield, Zap, Activity, AlertTriangle, Lightbulb, Database, FileCheck } from "lucide-react";
import type { IntakeV2 } from "@/lib/contracts/intakeSchemaV2";
import { computeConsequences, computeCompleteness } from "@/lib/intake/consequenceEngine";
import { CompletenessMeter } from "@/components/common/CompletenessMeter";

interface Props {
  intake: IntakeV2;
}

const CATEGORY_META: Record<string, { icon: React.ElementType; label: string; color: string }> = {
  security: { icon: Shield, label: "Security", color: "var(--accent)" },
  performance: { icon: Zap, label: "Performance", color: "#f59e0b" },
  reliability: { icon: Activity, label: "Reliability", color: "#06b6d4" },
  compliance: { icon: FileCheck, label: "Compliance", color: "#8b5cf6" },
  entity: { icon: Database, label: "Entities", color: "#10b981" },
  suggestion: { icon: Lightbulb, label: "Suggestion", color: "#f97316" },
  missing: { icon: AlertTriangle, label: "Missing", color: "var(--danger)" },
};

function ConsequenceCard({
  category,
  text,
}: { category: string; text: string }) {
  const meta = CATEGORY_META[category] ?? CATEGORY_META.suggestion;
  const Icon = meta.icon;
  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -4 }}
      transition={{ duration: 0.2 }}
      className="flex gap-2.5 text-[12px] leading-relaxed"
    >
      <Icon className="w-3.5 h-3.5 mt-0.5 shrink-0" style={{ color: meta.color }} />
      <span className="text-text-3">{text}</span>
    </motion.div>
  );
}

function Section({ title, color, children }: { title: string; color: string; children: React.ReactNode }) {
  return (
    <div>
      <p className="text-[10px] font-semibold uppercase tracking-wider mb-2" style={{ color }}>{title}</p>
      <div className="space-y-2">{children}</div>
    </div>
  );
}

export function ArchitecturalConsequences({ intake }: Props) {
  const result = useMemo(() => computeConsequences(intake), [intake]);
  const { score, sections } = useMemo(() => computeCompleteness(intake), [intake]);

  const secItems = result.consequences.filter(c => c.category === "security");
  const perfItems = result.consequences.filter(c => c.category === "performance" || c.category === "reliability");
  const compItems = result.consequences.filter(c => c.category === "compliance");
  const sugItems = result.consequences.filter(c => c.category === "suggestion");

  const hasAny = secItems.length + perfItems.length + compItems.length + sugItems.length + result.entities.length + result.missing.length > 0;

  return (
    <div className="flex flex-col h-full">

      {/* ── Score hero ─────────────────────────────────────── */}
      <div className="px-5 py-5 border-b border-border-default/25" style={{ borderTopColor: "var(--accent-solid)", borderTopWidth: "2px" }}>
        <p className="text-[9px] font-bold uppercase tracking-widest text-text-5 mb-3">Architectural Impact</p>
        {/* Big score */}
        <div className="flex items-end gap-2">
          <motion.span
            key={score}
            initial={{ opacity: 0, y: 4 }}
            animate={{ opacity: 1, y: 0 }}
            className="text-5xl font-bold tracking-tight text-text-1 tabular-nums leading-none"
          >
            {score}
          </motion.span>
          <span className="text-xl text-text-4 mb-1">/100</span>
        </div>
        {/* Bar */}
        <div className="mt-3 h-1.5 rounded-full bg-bar-track overflow-hidden">
          <motion.div
            className="h-full rounded-full"
            animate={{ width: `${score}%` }}
            transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }}
            style={{
              background: score >= 70 ? "var(--success)" : score >= 40 ? "var(--warning)" : "var(--danger)",
              boxShadow: `0 0 8px ${score >= 70 ? "var(--success)" : score >= 40 ? "var(--warning)" : "var(--danger)"}40`,
            }}
          />
        </div>
        <p className="text-[10px] text-text-5 mt-1.5">
          {score >= 70 ? "Strong coverage" : score >= 40 ? "Needs more detail" : "Keep filling in steps"}
        </p>
      </div>

      {/* Completeness sections */}
      <div className="px-5 py-3 border-b border-border-default/25">
        <CompletenessMeter score={score} sections={sections} />
      </div>

      {/* Consequences — scrollable */}
      <div className="flex-1 overflow-y-auto px-5 py-4 space-y-5">
        {!hasAny && (
          <div className="space-y-3 py-2">
            {[
              { Icon: Shield,        label: "Security rules",      sub: "Based on roles & domain"     },
              { Icon: Zap,           label: "Performance targets", sub: "From quality constraints"    },
              { Icon: Activity,      label: "Reliability checks",  sub: "SLA and uptime requirements" },
              { Icon: Lightbulb,     label: "Suggestions",         sub: "Gaps and best practices"     },
            ].map(({ Icon, label, sub }, i) => (
              <motion.div
                key={label}
                initial={{ opacity: 0 }}
                animate={{ opacity: [0.3, 0.5, 0.3] }}
                transition={{ duration: 2.5, repeat: Infinity, delay: i * 0.3, ease: "easeInOut" }}
                className="flex items-center gap-3 px-3 py-2.5 rounded-lg border border-border-default/20 bg-card/20"
              >
                <Icon className="w-3.5 h-3.5 shrink-0 text-text-5" />
                <div>
                  <p className="text-[11px] font-medium text-text-5">{label}</p>
                  <p className="text-[10px] text-text-5/60 mt-0.5">{sub}</p>
                </div>
              </motion.div>
            ))}
            <p className="text-[10px] text-center text-text-5/50 pt-2">Fill in steps to see impact</p>
          </div>
        )}

        {/* Missing items (highest priority) */}
        <AnimatePresence mode="popLayout">
          {result.missing.length > 0 && (
            <Section title="⚠ Missing / Required" color="var(--danger)">
              {result.missing.slice(0, 5).map(m => (
                <ConsequenceCard key={m.id} category="missing" text={m.message} />
              ))}
              {result.missing.length > 5 && (
                <p className="text-[11px] text-text-5">+{result.missing.length - 5} more…</p>
              )}
            </Section>
          )}
        </AnimatePresence>

        {/* Derived entities */}
        <AnimatePresence mode="popLayout">
          {result.entities.length > 0 && (
            <Section title="📦 Derived Entities" color="#10b981">
              {result.entities.map(e => (
                <motion.div
                  key={e.module_id}
                  layout
                  initial={{ opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  className="space-y-1"
                >
                  <p className="text-[11px] font-medium text-text-2">{e.label}</p>
                  <div className="flex flex-wrap gap-1">
                    {e.entities.map(ent => (
                      <span key={ent} className="px-2 py-0.5 rounded text-[10px] border bg-chip border-border-default text-text-3">
                        {ent}
                      </span>
                    ))}
                  </div>
                </motion.div>
              ))}
            </Section>
          )}
        </AnimatePresence>

        {/* Security */}
        <AnimatePresence mode="popLayout">
          {secItems.length > 0 && (
            <Section title="🔐 Security Implications" color="var(--accent)">
              {secItems.map(c => <ConsequenceCard key={c.id} category="security" text={c.consequence} />)}
            </Section>
          )}
        </AnimatePresence>

        {/* Performance & Reliability */}
        <AnimatePresence mode="popLayout">
          {perfItems.length > 0 && (
            <Section title="📊 Performance & Reliability" color="#06b6d4">
              {perfItems.map(c => <ConsequenceCard key={c.id} category={c.category} text={c.consequence} />)}
            </Section>
          )}
        </AnimatePresence>

        {/* Compliance */}
        <AnimatePresence mode="popLayout">
          {compItems.length > 0 && (
            <Section title="📜 Compliance Reminders" color="#8b5cf6">
              {compItems.map(c => <ConsequenceCard key={c.id} category="compliance" text={c.consequence} />)}
            </Section>
          )}
        </AnimatePresence>

        {/* Suggestions */}
        <AnimatePresence mode="popLayout">
          {sugItems.length > 0 && (
            <Section title="💡 Suggestions" color="#f97316">
              {sugItems.map(c => <ConsequenceCard key={c.id} category="suggestion" text={c.consequence} />)}
            </Section>
          )}
        </AnimatePresence>
      </div>

      {/* Footer */}
      <div className="px-4 py-2 border-t border-border-default/30">
        <p className="text-[10px] text-text-5">
          {result.consequences.length} rule{result.consequences.length !== 1 ? "s" : ""} fired · {result.entities.length} entity group{result.entities.length !== 1 ? "s" : ""} derived
        </p>
      </div>
    </div>
  );
}
