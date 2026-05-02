"use client";
// ArchitecturalConsequences — deterministic rule-based consequence panel
// Each card is expandable showing the trigger source.

import { useState, useMemo } from "react";
import { motion, AnimatePresence } from "framer-motion";
import type { LucideIcon } from "lucide-react";
import {
  Shield, Zap, Activity, AlertTriangle, Lightbulb, Database, FileCheck,
  ChevronDown, ChevronUp,
} from "lucide-react";
import type { IntakeV2 } from "@/lib/contracts/intakeSchemaV2";
import { computeConsequences, computeCompleteness } from "@/lib/intake/consequenceEngine";
import { CompletenessMeter } from "@/components/common/CompletenessMeter";

interface Props { intake: IntakeV2; }

const CATEGORY_META: Record<string, { icon: LucideIcon; label: string; color: string }> = {
  security:    { icon: Shield,        label: "Security",     color: "var(--accent)"   },
  performance: { icon: Zap,           label: "Performance",  color: "#f59e0b"          },
  reliability: { icon: Activity,      label: "Reliability",  color: "#06b6d4"          },
  compliance:  { icon: FileCheck,     label: "Compliance",   color: "#8b5cf6"          },
  entity:      { icon: Database,      label: "Entities",     color: "#10b981"          },
  suggestion:  { icon: Lightbulb,     label: "Suggestion",   color: "#f97316"          },
  missing:     { icon: AlertTriangle, label: "To Unlock",      color: "var(--warning)"   },
};

// ── Expandable consequence card ────────────────────────────────────────────────
function ConsequenceCard({
  category, text, source,
}: { category: string; text: string; source?: string }) {
  const [expanded, setExpanded] = useState(false);
  const meta = CATEGORY_META[category] ?? CATEGORY_META.suggestion;
  const Icon = meta.icon;
  const hasTrigger = !!source;

  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -4 }}
      transition={{ duration: 0.2 }}
      className="rounded-lg border border-border-default/20 bg-white/[0.03] overflow-hidden"
    >
      <button
        type="button"
        onClick={() => hasTrigger && setExpanded(e => !e)}
        className={`w-full flex gap-2.5 text-[12px] leading-relaxed px-2 py-1.5 text-left transition-colors ${
          hasTrigger ? "cursor-pointer hover:bg-white/[0.025]" : "cursor-default"
        }`}
      >
        <Icon className="w-3.5 h-3.5 mt-0.5 shrink-0" style={{ color: meta.color }} />
        <span className="flex-1 text-text-3">{text}</span>
        {hasTrigger && (expanded
          ? <ChevronUp className="w-3 h-3 shrink-0 text-text-5 mt-0.5" />
          : <ChevronDown className="w-3 h-3 shrink-0 text-text-5 mt-0.5" />
        )}
      </button>
      <AnimatePresence initial={false}>
        {expanded && hasTrigger && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
            style={{ overflow: "hidden" }}
          >
            <div className="px-2 pb-2">
              <p className="text-[10px] text-text-5 pl-6 leading-relaxed">
                ↳ Triggered by: {source}
              </p>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
}

// ── Section (collapsible) ────────────────────────────────────────────────────
function Section({ title, Icon, color, children, defaultOpen = true }: {
  title: string; Icon?: LucideIcon; color: string; children: React.ReactNode; defaultOpen?: boolean;
}) {
  const [open, setOpen] = useState(defaultOpen);
  const count = Array.isArray(children) ? children.length : 1;

  return (
    <div>
      <button
        type="button"
        onClick={() => setOpen(o => !o)}
        className="w-full flex items-center gap-1.5 mb-2 group cursor-pointer"
      >
        {Icon && <Icon className="w-3 h-3 shrink-0" style={{ color }} />}
        <p className="text-[10px] font-semibold uppercase tracking-wider flex-1 text-left" style={{ color }}>{title}</p>
        {!open && (
          <span className="text-[9px] font-bold px-1.5 py-0.5 rounded-full bg-white/[0.06] text-text-4 tabular-nums">
            {count}
          </span>
        )}
        <motion.div animate={{ rotate: open ? 0 : -90 }} transition={{ duration: 0.18 }}>
          <ChevronDown className="w-3 h-3 text-text-5 group-hover:text-text-3 transition-colors" />
        </motion.div>
      </button>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.2, ease: [0.22, 1, 0.36, 1] }}
            style={{ overflow: "hidden" }}
          >
            <div className="space-y-1.5">{children}</div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

// ── Main ───────────────────────────────────────────────────────────────────────
export function ArchitecturalConsequences({ intake }: Props) {
  const [showDiagnostics, setShowDiagnostics] = useState(false);
  const result = useMemo(() => computeConsequences(intake), [intake]);
  const { score, sections } = useMemo(() => computeCompleteness(intake), [intake]);

  const secItems  = result.consequences.filter(c => c.category === "security");
  const perfItems = result.consequences.filter(c => c.category === "performance" || c.category === "reliability");
  const compItems = result.consequences.filter(c => c.category === "compliance");
  const sugItems  = result.consequences.filter(c => c.category === "suggestion");

  const hasAny = secItems.length + perfItems.length + compItems.length + sugItems.length + result.entities.length + result.missing.length > 0;
  const topBlockers = result.missing.slice(0, 2);
  const remainingBlockers = Math.max(0, result.missing.length - topBlockers.length);

  return (
    <div className="flex flex-col h-full">

      {/* Score hero (Sonic Radar) */}
      <div className="px-5 py-6 border-b border-border-default/25 relative overflow-hidden" style={{ borderTopColor: "var(--accent-solid)", borderTopWidth: "2px" }}>
        <div className="absolute top-0 right-0 w-32 h-32 bg-accent-bg blur-3xl opacity-30 rounded-full pointer-events-none" />
        <p className="text-[9px] font-bold uppercase tracking-widest text-text-5 w-full">Architectural Impact</p>
        
        <div className="flex items-center gap-5 mt-5">
          {/* Circular SVG Score */}
          <div className="relative w-16 h-16 shrink-0 flex items-center justify-center">
            <svg viewBox="0 0 36 36" className="w-full h-full rotate-[-90deg]">
              <circle cx="18" cy="18" r="16" fill="none" stroke="var(--bar-track)" strokeWidth="3" />
              <motion.circle cx="18" cy="18" r="16" fill="none" 
                strokeWidth="3" 
                strokeDasharray="100 100"
                initial={{ strokeDashoffset: 100 }}
                animate={{ strokeDashoffset: 100 - score }}
                transition={{ duration: 1.2, ease: [0.22, 1, 0.36, 1] }}
                strokeLinecap="round"
                style={{
                  stroke: score >= 70 ? "var(--success)" : score >= 40 ? "var(--warning)" : "var(--accent-solid)",
                  filter: `drop-shadow(0 0 4px ${score >= 70 ? "var(--success)" : score >= 40 ? "var(--warning)" : "var(--accent-solid)"})`
                }}
              />
            </svg>
            <motion.span key={score} initial={{ opacity: 0, scale: 0.8 }} animate={{ opacity: 1, scale: 1 }}
              transition={{ type: "spring", stiffness: 400, damping: 30 }}
              className="absolute text-lg font-bold tracking-tight text-text-1 tabular-nums"
            >{score}</motion.span>
          </div>
          
          <div className="flex-1">
            <p className="text-sm font-semibold text-text-2 mb-1">
              {score >= 70 ? "Ready for generation" : score >= 40 ? "Draft in progress" : "Getting started"}
            </p>
            <p className="text-[11px] text-text-5 leading-snug">
              {score >= 70 ? "You have provided sufficient context." : score >= 40 ? "Provide more constraints to unlock higher quality output." : "Follow the empty state steps to build the architecture."}
            </p>
          </div>
        </div>
      </div>

      {/* Compact guardrails (default) */}
      <div className="px-5 py-4 border-b border-border-default/25 space-y-3">
        <div className="flex items-center justify-between gap-3">
          <p className="text-[10px] font-semibold uppercase tracking-wider text-[var(--warning)]">To Unlock</p>
          <button
            type="button"
            onClick={() => setShowDiagnostics((v) => !v)}
            className="text-[10px] px-2.5 py-1 rounded-md border border-border-default/40 bg-card/30 text-text-3 hover:text-text-1 hover:border-border-default/70 transition-colors"
          >
            {showDiagnostics ? "Hide diagnostics" : "Show diagnostics"}
          </button>
        </div>

        {topBlockers.length > 0 ? (
          <div className="space-y-1.5">
            {topBlockers.map((m) => (
              <div key={m.id} className="flex items-start gap-2 rounded-md border border-warning/20 bg-warning-bg/20 px-2.5 py-2">
                <AlertTriangle className="w-3.5 h-3.5 mt-0.5 shrink-0" style={{ color: "var(--warning)" }} />
                <p className="text-[11px] leading-relaxed text-text-3">{m.message.replace(/is required/, "needs to be added")}</p>
              </div>
            ))}
            {remainingBlockers > 0 && (
              <p className="text-[10px] text-text-5 pl-1">+{remainingBlockers} more blocker{remainingBlockers !== 1 ? "s" : ""}</p>
            )}
          </div>
        ) : (
          <p className="text-[11px] text-text-5">No blockers right now. Expand diagnostics to review full impact.</p>
        )}
      </div>

      {/* Full diagnostics (expand on demand) */}
      {showDiagnostics && (
      <>
      {/* Completeness sections */}
      <div className="px-5 py-3 border-b border-border-default/25">
        <CompletenessMeter score={score} sections={sections} />
      </div>

      {/* Consequences - scrollable */}
      <div className="flex-1 overflow-y-auto px-5 py-4 space-y-5">
        {!hasAny && (
          <div className="space-y-3 py-2">
            {[
              { Icon: Shield,    label: "Security rules",      sub: "Based on roles & domain"     },
              { Icon: Zap,       label: "Performance targets", sub: "From quality constraints"    },
              { Icon: Activity,  label: "Reliability checks",  sub: "SLA and uptime requirements" },
              { Icon: Lightbulb, label: "Suggestions",         sub: "Gaps and best practices"     },
            ].map(({ Icon, label, sub }, i) => (
              <motion.div key={label}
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

        {/* Missing / To Unlock (highest priority) */}
        <AnimatePresence mode="popLayout">
          {result.missing.length > 0 && (
            <Section title="To Unlock" Icon={AlertTriangle} color="var(--warning)">
              {result.missing.slice(0, 5).map(m => (
                <ConsequenceCard key={m.id} category="missing" text={m.message.replace(/is required/, "needs to be added")} />
              ))}
              {result.missing.length > 5 && <p className="text-[11px] text-text-5">+{result.missing.length - 5} more steps needed…</p>}
            </Section>
          )}
        </AnimatePresence>

        {/* Entities */}
        <AnimatePresence mode="popLayout">
          {result.entities.length > 0 && (
            <Section title="Derived Entities" Icon={Database} color="#10b981">
              {result.entities.map(e => (
                <motion.div key={e.module_id} layout initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} className="space-y-1">
                  <p className="text-[11px] font-medium text-text-2">{e.label}</p>
                  <div className="flex flex-wrap gap-1.5 mt-1">
                    {e.entities.map(ent => (
                      <motion.span key={ent} 
                        initial={{ opacity: 0, scale: 0.9 }} animate={{ opacity: 1, scale: 1 }} 
                        whileHover={{ scale: 1.05, borderColor: "var(--success)" }}
                        className="px-2 py-[3px] rounded text-[10px] bg-success-bg/30 border border-success/20 shadow-[inset_0_0_8px_rgba(16,185,129,0.1)] transition-colors cursor-default"
                        style={{ color: "var(--success)" }}
                      >
                        {ent}
                      </motion.span>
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
            <Section title="Security Implications" Icon={Shield} color="var(--accent)">
              {secItems.map(c => <ConsequenceCard key={c.id} category="security" text={c.consequence} />)}
            </Section>
          )}
        </AnimatePresence>

        {/* Performance & Reliability */}
        <AnimatePresence mode="popLayout">
          {perfItems.length > 0 && (
            <Section title="Performance & Reliability" Icon={Zap} color="#06b6d4">
              {perfItems.map(c => <ConsequenceCard key={c.id} category={c.category} text={c.consequence} />)}
            </Section>
          )}
        </AnimatePresence>

        {/* Compliance */}
        <AnimatePresence mode="popLayout">
          {compItems.length > 0 && (
            <Section title="Compliance Reminders" Icon={FileCheck} color="#8b5cf6">
              {compItems.map(c => <ConsequenceCard key={c.id} category="compliance" text={c.consequence} />)}
            </Section>
          )}
        </AnimatePresence>

        {/* Suggestions */}
        <AnimatePresence mode="popLayout">
          {sugItems.length > 0 && (
            <Section title="Suggestions" Icon={Lightbulb} color="#f97316">
              {sugItems.map(c => <ConsequenceCard key={c.id} category="suggestion" text={c.consequence} />)}
            </Section>
          )}
        </AnimatePresence>
      </div>
      </>
      )}

      {/* footer */}
      <div className="px-4 py-2 border-t border-border-default/30">
        <p className="text-[10px] text-text-5">
          {result.consequences.length} rule{result.consequences.length !== 1 ? "s" : ""} fired · {result.entities.length} entity group{result.entities.length !== 1 ? "s" : ""} derived
        </p>
      </div>
    </div>
  );
}
