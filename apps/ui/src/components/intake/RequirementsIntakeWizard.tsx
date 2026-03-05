"use client";
// RequirementsIntakeWizard V2 — Domain-Reactive Builder
// Guided mode (7-step wizard) + Expert mode (split-view editor)
// All decisions are deterministic — no LLM calls during form fill.

import { useState, useEffect, useCallback, useRef } from "react";
import { useRouter } from "next/navigation";
import { motion, AnimatePresence } from "framer-motion";
import { ChevronLeft, ChevronRight, Save, Trash2, Sparkles, CheckCircle2, AlertCircle } from "lucide-react";

// ── New V2 steps ──────────────────────────────────────────────────────────────
import { StepNorthStar }          from "./stepsV2/StepNorthStar";
import { StepDomain }             from "./stepsV2/StepDomain";
import { StepRoles }              from "./stepsV2/StepRoles";
import { StepCapabilities }       from "./stepsV2/StepCapabilities";
import { StepQualityConstraints } from "./stepsV2/StepQualityConstraints";
import { StepOutputMode }         from "./stepsV2/StepOutputMode";
import { StepReviewGenerate }     from "./stepsV2/StepReviewGenerate";

import { ArchitecturalConsequences } from "./ArchitecturalConsequences";
import { ExpertModeEditor }          from "./ExpertModeEditor";
import { ModeToggle }                from "./ModeToggle";
import { DraftResumeBanner }         from "./DraftResumeBanner";

import {
  DEFAULT_INTAKE_V2,
  IntakeV2Schema,
  DRAFT_KEY_V2,
  DRAFT_TS_KEY_V2,
  computeStepStatusesV2,
  type IntakeV2,
  type StepStatusV2,
} from "@/lib/contracts/intakeSchemaV2";
import type { DomainId } from "@/lib/domainConfig";
import { DOMAIN_CONFIGS } from "@/lib/domainConfig";
import { compileRichBrief } from "@/lib/intake/compilerV2";
import { startMafRun }       from "@aimares/client";
import type { RichBrief }    from "@aimares/contracts";

// ── Draft helpers ─────────────────────────────────────────────────────────────
function saveDraft(intake: IntakeV2) {
  try { localStorage.setItem(DRAFT_KEY_V2, JSON.stringify(intake)); localStorage.setItem(DRAFT_TS_KEY_V2, Date.now().toString()); } catch { }
}
function loadDraft(): { data: IntakeV2; savedAt: number } | null {
  try {
    const r = localStorage.getItem(DRAFT_KEY_V2);
    const t = localStorage.getItem(DRAFT_TS_KEY_V2);
    if (!r) return null;
    const parsed = IntakeV2Schema.safeParse(JSON.parse(r));
    return parsed.success ? { data: parsed.data, savedAt: t ? parseInt(t) : 0 } : null;
  } catch { return null; }
}
function clearDraft() { try { localStorage.removeItem(DRAFT_KEY_V2); localStorage.removeItem(DRAFT_TS_KEY_V2); } catch { } }
function formatAge(savedAt: number): string {
  const m = Math.floor((Date.now() - savedAt) / 60000);
  if (m < 1) return "just now"; if (m < 60) return `${m}m ago`;
  const h = Math.floor(m / 60); return h < 24 ? `${h}h ago` : `${Math.floor(h / 24)}d ago`;
}

// ── Step config ───────────────────────────────────────────────────────────────
const STEPS = [
  { label: "North Star",  short: "Objective", emoji: "⭐" },
  { label: "Domain",      short: "Domain",    emoji: "🎯" },
  { label: "Users & Roles", short: "Roles",   emoji: "👥" },
  { label: "Capabilities", short: "Modules",  emoji: "🧩" },
  { label: "Quality",     short: "Quality",   emoji: "🔍" },
  { label: "Output Mode", short: "Output",    emoji: "📦" },
  { label: "Review",      short: "Review",    emoji: "✅" },
];

// ── StepBadge ─────────────────────────────────────────────────────────────────
function StepBadge({ status, idx, isActive }: { status: StepStatusV2; idx: number; isActive: boolean }) {
  if (isActive) return (
    <span className="flex h-5 w-5 items-center justify-center rounded-full text-[10px] font-bold text-white"
      style={{ backgroundColor: "var(--accent-solid)", boxShadow: "0 0 10px var(--btn-glow)" }}>
      {idx + 1}
    </span>
  );
  if (status === "done")  return <CheckCircle2 className="h-4 w-4 shrink-0" style={{ color: "var(--success)" }} />;
  if (status === "warn")  return <AlertCircle  className="h-4 w-4 shrink-0" style={{ color: "var(--warning)" }} />;
  return (
    <span className="flex h-5 w-5 items-center justify-center rounded-full text-[10px] font-bold border"
      style={{ borderColor: "var(--border)", color: "var(--text-5)", backgroundColor: "var(--chip)" }}>
      {idx + 1}
    </span>
  );
}

// ── Step transition ───────────────────────────────────────────────────────────
const stepVariants = {
  enter:  { opacity: 0, x: 14  },
  center: { opacity: 1, x: 0   },
  exit:   { opacity: 0, x: -10 },
};

// ── Main wizard ───────────────────────────────────────────────────────────────
export function RequirementsIntakeWizard() {
  const router      = useRouter();
  const mainRef     = useRef<HTMLDivElement>(null);

  const [intake,       setIntake]       = useState<IntakeV2>(DEFAULT_INTAKE_V2);
  const [step,         setStep]         = useState(0);
  const [direction,    setDirection]    = useState(1);
  const [draft,        setDraft]        = useState<{ data: IntakeV2; savedAt: number } | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Load draft on mount
  useEffect(() => { const d = loadDraft(); if (d) setDraft(d); }, []);

  // Autosave on change
  useEffect(() => { saveDraft(intake); }, [intake]);

  const statuses    = computeStepStatusesV2(intake);
  const isFirst     = step === 0;
  const isLast      = step === STEPS.length - 1;
  const domain      = intake.domain as DomainId | undefined;
  const domainCfg   = domain ? DOMAIN_CONFIGS[domain] : null;
  const completionPct = Math.round((statuses.filter(s => s === "done").length / STEPS.length) * 100);

  function updateIntake(patch: Partial<IntakeV2>) {
    setIntake(prev => IntakeV2Schema.parse({ ...prev, ...patch }));
  }

  function goToStep(target: number) {
    setDirection(target > step ? 1 : -1);
    setStep(Math.max(0, Math.min(STEPS.length - 1, target)));
    mainRef.current?.scrollTo({ top: 0, behavior: "smooth" });
  }

  const handleResumeDraft = useCallback(() => {
    if (draft) { setIntake(draft.data); setDraft(null); }
  }, [draft]);

  const handleDiscardDraft = useCallback(() => {
    clearDraft(); setDraft(null);
  }, []);

  const handleClearAll = useCallback(() => {
    if (confirm("Discard all progress and start fresh?")) {
      clearDraft();
      setIntake(DEFAULT_INTAKE_V2);
      setStep(0);
    }
  }, []);

  const handleSave = useCallback(() => { saveDraft(intake); }, [intake]);

  const handleGenerate = useCallback(async () => {
    setIsSubmitting(true);
    try {
      const rich  = compileRichBrief(intake) as unknown as RichBrief;
      console.log("[AIMARES] RichBrief v2:", rich);
      const result = await startMafRun(rich);
      clearDraft();
      router.push(`/run/${result.run_id}`);
    } catch (err) {
      console.error(err);
      alert(`Generation failed: ${err instanceof Error ? err.message : String(err)}`);
    } finally {
      setIsSubmitting(false);
    }
  }, [intake, router]);

  // Keyboard: Cmd+Enter advances
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if ((e.metaKey || e.ctrlKey) && e.key === "Enter" && !isLast) {
        e.preventDefault();
        goToStep(step + 1);
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [step, isLast]);

  const isGuidedMode = intake.mode === "guided";

  return (
    <div className="min-h-screen flex flex-col" style={{ backgroundColor: "var(--page)" }}>

      {/* ── Sticky Header ──────────────────────────────────────────── */}
      <header className="sticky top-12 z-20 border-b transition-colors"
        style={{ backgroundColor: "var(--nav)", borderColor: "var(--border)" }}>
        <div className="max-w-[1440px] mx-auto px-5 py-3 flex items-center gap-4">

          {/* Branding */}
          <div className="flex items-center gap-2.5 min-w-0 flex-1">
            <div className="h-7 w-7 rounded-lg flex items-center justify-center shrink-0"
              style={{ backgroundColor: "var(--accent-bg)", border: "1px solid var(--accent)" }}>
              <Sparkles className="h-3.5 w-3.5" style={{ color: "var(--accent)" }} />
            </div>
            <div className="min-w-0">
              <p className="text-sm font-semibold truncate" style={{ color: "var(--text-1)" }}>
                {intake.north_star.project_name.trim() || "New Requirements"}
              </p>
              <p className="text-[11px]" style={{ color: "var(--text-5)" }}>
                {isGuidedMode ? `Step ${step + 1} of ${STEPS.length} — ${STEPS[step].label}` : "Expert Mode"}
              </p>
            </div>
          </div>

          {/* Domain sticky badge */}
          {domainCfg && (
            <div
              className="hidden md:flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium border shrink-0"
              style={{ backgroundColor: "var(--accent-bg)", borderColor: "var(--accent)", color: "var(--accent)" }}
            >
              <span>{domainCfg.emoji}</span>
              <span>{domainCfg.label}</span>
            </div>
          )}

          {/* Progress bar (guided only) */}
          {isGuidedMode && (
            <div className="hidden md:flex items-center gap-2 shrink-0">
              <div className="relative w-28 h-1.5 rounded-full overflow-hidden" style={{ backgroundColor: "var(--bar-track)" }}>
                <motion.div
                  className="h-full rounded-full"
                  animate={{ width: `${completionPct}%` }}
                  transition={{ duration: 0.4, ease: "easeOut" }}
                  style={{ backgroundColor: "var(--accent)", boxShadow: completionPct > 0 ? "0 0 6px var(--btn-glow)" : "none" }}
                />
              </div>
              <span className="text-xs font-mono w-8 text-right tabular-nums" style={{ color: "var(--text-3)" }}>
                {completionPct}%
              </span>
            </div>
          )}

          {/* Mode toggle — reset to step 0 when switching to guided */}
          <ModeToggle
            mode={intake.mode}
            onChange={m => {
              updateIntake({ mode: m });
              if (m === "guided") setStep(0);
            }}
          />

          {/* Actions */}
          <div className="flex items-center gap-1.5 shrink-0">
            <button type="button" onClick={handleSave}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border transition-all hover:opacity-80"
              style={{ backgroundColor: "var(--chip)", borderColor: "var(--border)", color: "var(--text-3)" }}>
              <Save className="w-3.5 h-3.5" /> Save
            </button>
            <button type="button" onClick={handleClearAll}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border transition-all hover:opacity-80"
              style={{ backgroundColor: "var(--chip)", borderColor: "var(--border)", color: "var(--text-3)" }}>
              <Trash2 className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      </header>

      {/* Draft resume banner */}
      {draft && (
        <DraftResumeBanner
          draftAge={formatAge(draft.savedAt)}
          onResume={handleResumeDraft}
          onDismiss={handleDiscardDraft}
        />
      )}

      {/* ── Stepper bar (guided mode only) ─────────────────────────── */}
      {isGuidedMode && (
        <div className="sticky top-[105px] z-10 border-b overflow-hidden"
          style={{ backgroundColor: "var(--nav)", borderColor: "var(--border)" }}>
          <div className="max-w-[1440px] mx-auto">
            <div className="flex items-stretch overflow-x-auto scrollbar-none">
              {STEPS.map((s, i) => {
                const isActive = i === step;
                const status   = statuses[i];
                return (
                  <button
                    key={i}
                    type="button"
                    onClick={() => goToStep(i)}
                    className="relative flex items-center gap-1.5 px-4 py-3 text-sm whitespace-nowrap border-b-2 transition-all shrink-0 group"
                    style={{
                      borderBottomColor: isActive ? "var(--accent)" : status === "done" ? "var(--success)" : status === "warn" ? "var(--warning)" : "transparent",
                      color:  isActive ? "var(--text-1)" : status === "done" ? "var(--success)" : status === "warn" ? "var(--warning)" : "var(--text-5)",
                      fontWeight: isActive ? 600 : 400,
                    }}
                  >
                    <StepBadge status={status} idx={i} isActive={isActive} />
                    <span className="hidden sm:inline text-sm">{s.short}</span>
                    {!isActive && (
                      <span className="absolute inset-0 opacity-0 group-hover:opacity-100 transition-opacity"
                        style={{ backgroundColor: "var(--card-hover)" }} />
                    )}
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      )}

      {/* ── Main content ───────────────────────────────────────────── */}
      <main ref={mainRef} className="flex-1 max-w-[1440px] w-full mx-auto px-5 py-6 overflow-x-hidden">

        {/* Expert Mode */}
        {!isGuidedMode ? (
          <div className="flex flex-col xl:flex-row gap-6 items-start">
            <div className="flex-1 min-w-0">
              <ExpertModeEditor
                intake={intake}
                onChange={patch => updateIntake(patch as Partial<IntakeV2>)}
                isSubmitting={isSubmitting}
                onGenerate={handleGenerate}
              />
            </div>
            <div className="w-full xl:w-[300px] shrink-0 xl:sticky xl:top-[153px]">
              <ArchitecturalConsequences intake={intake} />
            </div>
          </div>
        ) : (
          /* Guided Mode */
          <div className="flex flex-col xl:flex-row gap-6 items-start">

            {/* Left: step form */}
            <div className="flex-1 min-w-0">
              <AnimatePresence mode="wait" initial={false}>
                <motion.div
                  key={step}
                  variants={stepVariants}
                  initial="enter"
                  animate="center"
                  exit="exit"
                  custom={direction}
                  transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
                >
                  {step === 0 && (
                    <StepNorthStar
                      data={intake.north_star}
                      onChange={north_star => updateIntake({ north_star: { ...intake.north_star, ...north_star } })}
                    />
                  )}
                  {step === 1 && (
                    <StepDomain
                      value={intake.domain as DomainId | undefined}
                      onChange={d => updateIntake({ domain: d, capabilities: [], roles: { selected: [], custom: [] } })}
                    />
                  )}
                  {step === 2 && (
                    <StepRoles
                      data={intake.roles}
                      domain={domain}
                      onChange={roles => updateIntake({ roles })}
                    />
                  )}
                  {step === 3 && (
                    <StepCapabilities
                      data={intake.capabilities}
                      domain={domain}
                      onChange={capabilities => updateIntake({ capabilities })}
                    />
                  )}
                  {step === 4 && (
                    <StepQualityConstraints
                      data={intake.quality}
                      domain={domain}
                      onChange={quality => updateIntake({ quality })}
                    />
                  )}
                  {step === 5 && (
                    <StepOutputMode
                      data={intake.output}
                      onChange={output => updateIntake({ output })}
                    />
                  )}
                  {step === 6 && (
                    <StepReviewGenerate
                      intake={intake}
                      isSubmitting={isSubmitting}
                      onGenerate={handleGenerate}
                    />
                  )}
                </motion.div>
              </AnimatePresence>

              {/* Bottom navigation */}
              <div className="flex items-center justify-between mt-6 pt-4 border-t" style={{ borderColor: "var(--border)" }}>
                <button
                  type="button"
                  onClick={() => goToStep(step - 1)}
                  disabled={isFirst}
                  className="flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium border transition-all disabled:opacity-30 hover:opacity-80"
                  style={{ backgroundColor: "var(--chip)", borderColor: "var(--border)", color: "var(--text-2)" }}
                >
                  <ChevronLeft className="w-4 h-4" /> Back
                </button>

                {/* Mini step dots */}
                <div className="hidden sm:flex items-center gap-1">
                  {STEPS.map((_, i) => {
                    const s = statuses[i];
                    return (
                      <button key={i} onClick={() => goToStep(i)} type="button"
                        className="transition-all rounded-full"
                        style={{
                          width:  i === step ? 18 : 6,
                          height: 6,
                          backgroundColor: i === step ? "var(--accent)" : s === "done" ? "var(--success)" : s === "warn" ? "var(--warning)" : "var(--bar-track)",
                        }}
                      />
                    );
                  })}
                  {step < STEPS.length - 2 && (
                    <span className="text-[10px] ml-2 hidden lg:inline" style={{ color: "var(--text-5)" }}>⌘↵ to advance</span>
                  )}
                </div>

                {/* Next button (not on review step) */}
                {!isLast && (
                  <motion.button
                    type="button"
                    onClick={() => goToStep(step + 1)}
                    whileHover={{ scale: 1.02 }}
                    whileTap={{ scale: 0.98 }}
                    className="flex items-center gap-1.5 px-5 py-2 rounded-lg text-sm text-white font-semibold transition-all"
                    style={{ backgroundColor: "var(--accent-solid)", boxShadow: "0 0 14px var(--btn-glow)" }}
                  >
                    {STEPS[step + 1].label}
                    <ChevronRight className="w-4 h-4" />
                  </motion.button>
                )}
              </div>
            </div>

            {/* Right: Architectural Consequences (sticky) */}
            <div className="w-full xl:w-[300px] shrink-0 xl:sticky xl:top-[153px]">
              <ArchitecturalConsequences intake={intake} />
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
