"use client";
// RequirementsIntakeWizard V2 — Level-Up Layout
// • No separate header — project name + actions collapse into left rail top
// • Center column has subtle surface lift
// • Decorative chapter number behind step hero
// • Rail status summary row
// • Blur + scale step transition

import { useState, useEffect, useCallback } from "react";
import { useRouter } from "next/navigation";
import { motion, AnimatePresence } from "framer-motion";
import {
  ChevronLeft, ChevronRight, Save, Trash2, Sparkles,
  CheckCircle2, AlertCircle,
} from "lucide-react";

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
  DEFAULT_INTAKE_V2, IntakeV2Schema,
  DRAFT_KEY_V2, DRAFT_TS_KEY_V2,
  computeStepStatusesV2,
  type IntakeV2, type StepStatusV2,
} from "@/lib/contracts/intakeSchemaV2";
import type { DomainId } from "@/lib/domainConfig";
import { DOMAIN_CONFIGS }    from "@/lib/domainConfig";
import { compileRichBrief } from "@/lib/intake/compilerV2";
import { startMafRun }      from "@aimares/client";
import type { RichBrief }   from "@aimares/contracts";

// ── Draft helpers ──────────────────────────────────────────────────────────────
function saveDraft(i: IntakeV2) {
  try { localStorage.setItem(DRAFT_KEY_V2, JSON.stringify(i)); localStorage.setItem(DRAFT_TS_KEY_V2, Date.now().toString()); } catch {}
}
function loadDraft(): { data: IntakeV2; savedAt: number } | null {
  try {
    const r = localStorage.getItem(DRAFT_KEY_V2);
    const t = localStorage.getItem(DRAFT_TS_KEY_V2);
    if (!r) return null;
    const p = IntakeV2Schema.safeParse(JSON.parse(r));
    return p.success ? { data: p.data, savedAt: t ? parseInt(t) : 0 } : null;
  } catch { return null; }
}
function clearDraft() { try { localStorage.removeItem(DRAFT_KEY_V2); localStorage.removeItem(DRAFT_TS_KEY_V2); } catch {} }
function formatAge(s: number) {
  const m = Math.floor((Date.now() - s) / 60000);
  if (m < 1) return "just now"; if (m < 60) return `${m}m ago`;
  const h = Math.floor(m / 60); return h < 24 ? `${h}h ago` : `${Math.floor(h / 24)}d ago`;
}

// ── Step config ────────────────────────────────────────────────────────────────
const STEPS = [
  { label: "North Star",    short: "Objective", desc: "Define your project goal",        why: "A clear objective anchors every requirement that follows."         },
  { label: "Domain",        short: "Domain",    desc: "Select your industry",            why: "Domain unlocks smart defaults for roles, modules, and compliance." },
  { label: "Users & Roles", short: "Roles",     desc: "Who will use the system",         why: "User roles define access control, flows, and permission models."   },
  { label: "Capabilities",  short: "Modules",   desc: "Core feature modules",            why: "Capabilities become the functional scope your team builds to."    },
  { label: "Quality",       short: "Quality",   desc: "Security & performance targets",  why: "Quality constraints set the bar for architectural decisions."      },
  { label: "Output Mode",   short: "Output",    desc: "Choose artifact format",          why: "Output mode controls the depth and style of generated requirements."},
  { label: "Review",        short: "Review",    desc: "Confirm and generate",            why: "A final check before AIMARES processes your brief."               },
];

// ── Rail step item ─────────────────────────────────────────────────────────────
function RailStep({ idx, label, desc, status, isActive, onClick }: {
  idx: number; label: string; desc: string;
  status: StepStatusV2; isActive: boolean; onClick: () => void;
}) {
  return (
    <button
      type="button" onClick={onClick}
      className={[
        "group relative w-full flex items-start gap-3 px-3 py-2.5 rounded-lg text-left transition-all duration-150 cursor-pointer",
        isActive
          ? "bg-accent-bg/60 border-l-2 border-l-accent"
          : "border-l-2 border-l-transparent hover:bg-white/[0.03] hover:border-l-border-default/40",
      ].join(" ")}
    >
      <div className="mt-0.5 shrink-0">
        {isActive ? (
          <motion.div layoutId="rail-dot"
            className="w-5 h-5 rounded-full flex items-center justify-center bg-accent-solid text-white text-[10px] font-bold"
            style={{ boxShadow: "0 0 10px var(--btn-glow)" }}
            transition={{ type: "spring", stiffness: 420, damping: 30 }}
          >{idx + 1}</motion.div>
        ) : status === "done" ? (
          <div className="w-5 h-5 rounded-full flex items-center justify-center bg-success/10">
            <CheckCircle2 className="w-3 h-3 text-success" />
          </div>
        ) : status === "warn" ? (
          <div className="w-5 h-5 rounded-full flex items-center justify-center bg-warning/10">
            <AlertCircle className="w-3 h-3 text-warning" />
          </div>
        ) : (
          <div className="w-5 h-5 rounded-full flex items-center justify-center border border-border-default/40 text-text-5 text-[9px] font-semibold">
            {idx + 1}
          </div>
        )}
      </div>
      <div className="flex-1 min-w-0">
        <p className={`text-[11px] font-semibold truncate ${isActive ? "text-accent" : "text-text-3 group-hover:text-text-2"}`}>{label}</p>
        <p className={`text-[10px] truncate mt-0.5 ${isActive ? "text-text-4" : "text-text-5"}`}>{desc}</p>
      </div>
    </button>
  );
}

// ── Blur + scale step transition (premium dissolve feel) ───────────────────────
const stepVariants = {
  enter:  { opacity: 0, scale: 0.985, filter: "blur(5px)" },
  center: { opacity: 1, scale: 1,     filter: "blur(0px)" },
  exit:   { opacity: 0, scale: 0.99,  filter: "blur(3px)" },
};

// ── Rail height (offset = NavBar 48px only — no wizard header) ─────────────────
const RAIL_TOP    = "top-12";
const RAIL_HEIGHT = "h-[calc(100vh-48px)]";

// ── Wizard ─────────────────────────────────────────────────────────────────────
export function RequirementsIntakeWizard() {
  const router = useRouter();

  const [intake,       setIntake]       = useState<IntakeV2>(DEFAULT_INTAKE_V2);
  const [step,         setStep]         = useState(0);
  const [direction,    setDirection]    = useState(1);
  const [draft,        setDraft]        = useState<{ data: IntakeV2; savedAt: number } | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [saved,        setSaved]        = useState(false);

  useEffect(() => { const d = loadDraft(); if (d) setDraft(d); }, []);
  useEffect(() => { saveDraft(intake); }, [intake]);

  const statuses      = computeStepStatusesV2(intake);
  const doneCount     = statuses.filter(s => s === "done").length;
  const warnCount     = statuses.filter(s => s === "warn").length;
  const leftCount     = statuses.filter(s => s === "empty").length;
  const completionPct = Math.round((doneCount / STEPS.length) * 100);
  const isFirst       = step === 0;
  const isLast        = step === STEPS.length - 1;
  const domain        = intake.domain as DomainId | undefined;
  const domainCfg     = domain ? DOMAIN_CONFIGS[domain] : null;
  const isGuidedMode  = intake.mode === "guided";
  const projectName   = intake.north_star.project_name.trim() || "New Requirements";

  function updateIntake(patch: Partial<IntakeV2>) {
    setIntake(prev => IntakeV2Schema.parse({ ...prev, ...patch }));
  }
  function goToStep(target: number) {
    setDirection(target > step ? 1 : -1);
    setStep(Math.max(0, Math.min(STEPS.length - 1, target)));
  }

  const handleResumeDraft  = useCallback(() => { if (draft) { setIntake(draft.data); setDraft(null); } }, [draft]);
  const handleDiscardDraft = useCallback(() => { clearDraft(); setDraft(null); }, []);
  const handleClearAll     = useCallback(() => {
    if (confirm("Discard all progress and start fresh?")) { clearDraft(); setIntake(DEFAULT_INTAKE_V2); setStep(0); }
  }, []);
  const handleSave = useCallback(() => { saveDraft(intake); setSaved(true); setTimeout(() => setSaved(false), 2000); }, [intake]);
  const handleGenerate = useCallback(async () => {
    setIsSubmitting(true);
    try {
      const rich = compileRichBrief(intake) as unknown as RichBrief;
      const result = await startMafRun(rich);
      clearDraft(); router.push(`/run/${result.run_id}`);
    } catch (err) { alert(`Generation failed: ${err instanceof Error ? err.message : String(err)}`); }
    finally { setIsSubmitting(false); }
  }, [intake, router]);

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if ((e.metaKey || e.ctrlKey) && e.key === "Enter" && !isLast) { e.preventDefault(); goToStep(step + 1); }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [step, isLast]);

  return (
    <div className="min-h-screen bg-page">

      {/* Draft banner — sits at page top below NavBar */}
      {draft && (
        <div className="sticky top-12 z-30">
          <DraftResumeBanner draftAge={formatAge(draft.savedAt)} onResume={handleResumeDraft} onDismiss={handleDiscardDraft} />
        </div>
      )}

      {/* ── Full-bleed 3-column layout ────────────────────────────── */}
      <div className="flex">

        {/* ── LEFT RAIL ─────────────────────────────────────────────── */}
        {isGuidedMode && (
          <aside className={`hidden lg:flex flex-col w-52 shrink-0 sticky ${RAIL_TOP} ${RAIL_HEIGHT} bg-nav border-r border-border-default/25 overflow-y-auto`}>

            {/* Rail header — replaces the old wizard <header> */}
            <div className="px-4 pt-5 pb-4 border-b border-border-default/25">
              <div className="flex items-center gap-2.5">
                <div className="w-7 h-7 rounded-lg flex items-center justify-center bg-accent-bg border border-accent/30 shrink-0"
                  style={{ boxShadow: "0 0 10px var(--btn-glow)" }}>
                  <Sparkles className="w-3.5 h-3.5 text-accent" />
                </div>
                <div className="min-w-0">
                  <p className="text-xs font-semibold text-text-1 truncate leading-tight">{projectName}</p>
                  {domainCfg && (
                    <p className="text-[10px] text-accent/70 truncate">{domainCfg.emoji} {domainCfg.label}</p>
                  )}
                </div>
              </div>
            </div>

            {/* Step list */}
            <nav className="flex-1 px-2 pt-4 pb-2 space-y-0.5 overflow-y-auto">
              <p className="text-[9px] font-bold uppercase tracking-widest text-text-5 px-3 pb-2">
                Steps
              </p>
              {STEPS.map((s, i) => (
                <RailStep key={i} idx={i} label={s.label} desc={s.desc}
                  status={statuses[i]} isActive={i === step} onClick={() => goToStep(i)} />
              ))}
            </nav>

            {/* Status summary row */}
            <div className="px-4 py-2.5 border-t border-border-default/20">
              <div className="flex items-center justify-between text-[10px] font-mono">
                <span className="flex items-center gap-1 text-success">
                  <CheckCircle2 className="w-3 h-3" /> {doneCount}
                </span>
                {warnCount > 0 && (
                  <span className="flex items-center gap-1 text-warning">
                    <AlertCircle className="w-3 h-3" /> {warnCount}
                  </span>
                )}
                <span className="text-text-5">{leftCount} left</span>
              </div>
            </div>

            {/* Rail footer — progress + mode + actions */}
            <div className="px-4 pb-5 pt-3 border-t border-border-default/25 space-y-3">
              {/* Progress bar */}
              <div className="space-y-1.5">
                <div className="flex items-center justify-between">
                  <p className="text-[9px] uppercase tracking-widest text-text-5 font-bold">Progress</p>
                  <span className="text-[11px] font-mono text-accent tabular-nums">{completionPct}%</span>
                </div>
                <div className="h-1 rounded-full overflow-hidden bg-bar-track">
                  <motion.div
                    className="h-full rounded-full bg-accent-solid"
                    animate={{ width: `${completionPct}%` }}
                    transition={{ duration: 0.5, ease: [0.22, 1, 0.36, 1] }}
                    style={{ boxShadow: completionPct > 0 ? "0 0 8px var(--btn-glow)" : "none" }}
                  />
                </div>
              </div>

              {/* Mode + utility actions */}
              <div className="flex items-center gap-2">
                <ModeToggle mode={intake.mode} onChange={m => { updateIntake({ mode: m }); if (m === "guided") setStep(0); }} />
                <div className="flex items-center gap-1 ml-auto">
                  <button type="button" onClick={handleSave}
                    className="w-7 h-7 flex items-center justify-center rounded-md border border-border-default/40 bg-chip text-text-4 hover:text-text-1 hover:bg-card transition-all cursor-pointer"
                    title="Save draft">
                    <Save className="w-3.5 h-3.5" style={{ color: saved ? "var(--success)" : undefined }} />
                  </button>
                  <button type="button" onClick={handleClearAll}
                    className="w-7 h-7 flex items-center justify-center rounded-md border border-border-default/40 bg-chip text-text-4 hover:bg-danger-bg hover:text-danger hover:border-danger/30 transition-all cursor-pointer"
                    title="Clear all">
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            </div>
          </aside>
        )}

        {/* ── CENTER — scrollable workspace ──────────────────────────── */}
        <main className={`flex-1 overflow-y-auto ${RAIL_HEIGHT} sticky ${RAIL_TOP} min-w-0 bg-white/[0.012] border-x border-border-default/10`}>
          <div className="max-w-[720px] mx-auto px-6 lg:px-10 py-10">

            {/* Expert mode heading + controls */}
            {!isGuidedMode && (
              <div className="flex items-center justify-between mb-8 pb-6 border-b border-border-default/25">
                <div>
                  <p className="text-[10px] font-bold uppercase tracking-widest text-text-5">Expert Mode</p>
                  <p className="text-lg font-bold text-text-1 mt-1">Full Intake Payload</p>
                </div>
                <div className="flex items-center gap-2">
                  <ModeToggle mode={intake.mode} onChange={m => { updateIntake({ mode: m }); if (m === "guided") setStep(0); }} />
                  <button type="button" onClick={handleSave}
                    className="w-7 h-7 flex items-center justify-center rounded-md border border-border-default/40 bg-chip text-text-4 hover:text-text-1 transition-all cursor-pointer">
                    <Save className="w-3.5 h-3.5" style={{ color: saved ? "var(--success)" : undefined }} />
                  </button>
                  <button type="button" onClick={handleClearAll}
                    className="w-7 h-7 flex items-center justify-center rounded-md border border-border-default/40 bg-chip text-text-4 hover:bg-danger-bg hover:text-danger transition-all cursor-pointer">
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            )}

            {/* Mobile: step header + mode toggle (rail hidden on mobile) */}
            {isGuidedMode && (
              <div className="lg:hidden flex items-center justify-between mb-8">
                <div>
                  <p className="text-[10px] font-bold uppercase tracking-widest text-text-5">Step {step + 1} of {STEPS.length}</p>
                  <p className="text-lg font-bold text-text-1 mt-0.5">{STEPS[step].label}</p>
                </div>
                <div className="flex items-center gap-2">
                  <ModeToggle mode={intake.mode} onChange={m => { updateIntake({ mode: m }); if (m === "guided") setStep(0); }} />
                </div>
              </div>
            )}

            {/* ── Step content ─────────────────────────────────────── */}
            {!isGuidedMode ? (
              <ExpertModeEditor
                intake={intake}
                onChange={patch => updateIntake(patch as Partial<IntakeV2>)}
                isSubmitting={isSubmitting}
                onGenerate={handleGenerate}
              />
            ) : (
              <AnimatePresence mode="wait" initial={false}>
                <motion.div
                  key={step}
                  variants={stepVariants}
                  initial="enter"
                  animate="center"
                  exit="exit"
                  transition={{ duration: 0.25, ease: [0.22, 1, 0.36, 1] }}
                  style={{ willChange: "transform, opacity, filter" }}
                >
                  {/* ── Step hero with decorative chapter number ──── */}
                  <div className="relative mb-8 overflow-hidden">
                    {/* Decorative large chapter number */}
                    <span
                      aria-hidden="true"
                      className="pointer-events-none select-none absolute -top-6 -left-3 text-[9rem] font-black leading-none text-accent"
                      style={{ opacity: 0.04, userSelect: "none" }}
                    >
                      {String(step + 1).padStart(2, "0")}
                    </span>

                    {/* Hero text */}
                    <div className="relative z-10">
                      <p className="text-[10px] font-bold uppercase tracking-widest text-accent/60 mb-1.5">
                        Step {step + 1} of {STEPS.length}
                      </p>
                      <h1 className="text-2xl font-bold text-text-1 tracking-tight leading-snug">
                        {STEPS[step].label}
                      </h1>
                      <p className="text-sm text-text-4 mt-2 leading-relaxed max-w-md">
                        {STEPS[step].why}
                      </p>
                    </div>

                    {/* Animated progress hairline */}
                    <div className="mt-6 h-px bg-border-default/25 relative">
                      <motion.div
                        className="absolute inset-y-0 left-0 rounded-full bg-accent-solid"
                        animate={{ width: `${((step + 1) / STEPS.length) * 100}%` }}
                        transition={{ duration: 0.5, ease: [0.22, 1, 0.36, 1] }}
                        style={{ height: 2, top: -0.5, boxShadow: "0 0 10px var(--btn-glow)" }}
                      />
                    </div>
                  </div>

                  {/* Step form */}
                  {step === 0 && <StepNorthStar data={intake.north_star} onChange={ns => updateIntake({ north_star: { ...intake.north_star, ...ns } })} />}
                  {step === 1 && <StepDomain value={intake.domain as DomainId | undefined} onChange={d => updateIntake({ domain: d, capabilities: [], roles: { selected: [], custom: [] } })} />}
                  {step === 2 && <StepRoles data={intake.roles} domain={domain} onChange={roles => updateIntake({ roles })} />}
                  {step === 3 && <StepCapabilities data={intake.capabilities} domain={domain} onChange={capabilities => updateIntake({ capabilities })} />}
                  {step === 4 && <StepQualityConstraints data={intake.quality} domain={domain} onChange={quality => updateIntake({ quality })} />}
                  {step === 5 && <StepOutputMode data={intake.output} onChange={output => updateIntake({ output })} />}
                  {step === 6 && <StepReviewGenerate intake={intake} isSubmitting={isSubmitting} onGenerate={handleGenerate} />}
                </motion.div>
              </AnimatePresence>
            )}

            {/* ── Nav dock ─────────────────────────────────────────── */}
            {isGuidedMode && (
              <div className="flex items-center justify-between mt-10 pt-5 border-t border-border-default/25">
                <button
                  type="button" onClick={() => goToStep(step - 1)} disabled={isFirst}
                  className="flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium border border-border-default/40 bg-chip text-text-3 hover:bg-card hover:text-text-1 transition-all disabled:opacity-20 disabled:pointer-events-none cursor-pointer"
                >
                  <ChevronLeft className="w-4 h-4" /> Back
                </button>
                <span className="text-[10px] text-text-5 hidden md:block">⌘↵ to advance</span>
                {!isLast && (
                  <motion.button
                    type="button" onClick={() => goToStep(step + 1)}
                    whileHover={{ scale: 1.02 }} whileTap={{ scale: 0.97 }}
                    className="flex items-center gap-1.5 px-5 py-2 rounded-lg text-sm font-semibold text-white bg-accent-solid cursor-pointer"
                    style={{ boxShadow: "0 0 20px var(--btn-glow)" }}
                  >
                    {STEPS[step + 1].label} <ChevronRight className="w-4 h-4" />
                  </motion.button>
                )}
              </div>
            )}
          </div>
        </main>

        {/* ── RIGHT RAIL ────────────────────────────────────────────── */}
        <aside className={`hidden xl:flex flex-col w-64 shrink-0 sticky ${RAIL_TOP} ${RAIL_HEIGHT} bg-nav border-l border-border-default/25 overflow-y-auto`}>
          <ArchitecturalConsequences intake={intake} />
        </aside>
      </div>
    </div>
  );
}
