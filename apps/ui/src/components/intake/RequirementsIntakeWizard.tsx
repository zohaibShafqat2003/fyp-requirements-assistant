"use client";
// RequirementsIntakeWizard — Theme-aware (CSS variables)

import { useState, useEffect, useCallback, useRef } from "react";
import { useRouter } from "next/navigation";
import { ChevronLeft, ChevronRight, Save, Trash2 } from "lucide-react";

import { StepProjectContext } from "./steps/StepProjectContext";
import { StepActors } from "./steps/StepActors";
import { StepCapabilities } from "./steps/StepCapabilities";
import { StepOperations } from "./steps/StepOperations";
import { StepDataCompliance } from "./steps/StepDataCompliance";
import { StepQualityRisk } from "./steps/StepQualityRisk";
import { StepCustomNeeds } from "./steps/StepCustomNeeds";
import { StepReviewSubmit } from "./steps/StepReviewSubmit";
import { ImpactPreviewPanel } from "./ImpactPreviewPanel";
import { DraftResumeBanner } from "./DraftResumeBanner";

import { DEFAULT_INTAKE } from "@/lib/contracts/requirementsIntake.schema";
import type { RequirementsIntake } from "@/lib/contracts/requirementsIntake.schema";
import { startMafRun } from "@aimares/client";
import { compileBriefInput } from "@/lib/intake/compiler";
import { computeStepStatuses, type StepStatus } from "@/lib/intake/stepValidator";

const DRAFT_KEY = "aimares_intake_draft_v2";
const DRAFT_TS_KEY = "aimares_intake_draft_ts";

function saveDraft(intake: RequirementsIntake) {
    try { localStorage.setItem(DRAFT_KEY, JSON.stringify(intake)); localStorage.setItem(DRAFT_TS_KEY, Date.now().toString()); } catch { }
}
function loadDraft(): { data: RequirementsIntake; savedAt: number } | null {
    try { const r = localStorage.getItem(DRAFT_KEY); const t = localStorage.getItem(DRAFT_TS_KEY); return r ? { data: JSON.parse(r), savedAt: t ? parseInt(t) : 0 } : null; } catch { return null; }
}
function clearDraft() { try { localStorage.removeItem(DRAFT_KEY); localStorage.removeItem(DRAFT_TS_KEY); } catch { } }
function formatAge(savedAt: number): string {
    const m = Math.floor((Date.now() - savedAt) / 60000);
    if (m < 1) return "just now"; if (m < 60) return `${m}m ago`;
    const h = Math.floor(m / 60); return h < 24 ? `${h}h ago` : `${Math.floor(h / 24)}d ago`;
}

const STEPS = [
    { label: "Context", icon: "🧩" },
    { label: "Actors", icon: "👥" },
    { label: "Capabilities", icon: "⚙️" },
    { label: "Operations", icon: "🛠" },
    { label: "Compliance", icon: "🔐" },
    { label: "Quality", icon: "🎯" },
    { label: "Custom Needs", icon: "✨" },
    { label: "Review", icon: "✅" },
];

// Badge circle colors via CSS vars
function badgeStyle(status: StepStatus, isActive: boolean): React.CSSProperties {
    if (isActive) return { backgroundColor: "var(--accent-solid)", borderColor: "var(--chip-active-bd)", color: "#fff", boxShadow: `0 0 8px var(--btn-glow)` };
    if (status === "done") return { backgroundColor: "var(--success-bg)", borderColor: "var(--success)", color: "var(--success)" };
    if (status === "warn") return { backgroundColor: "var(--warning-bg)", borderColor: "var(--warning)", color: "var(--warning)" };
    return { backgroundColor: "var(--chip)", borderColor: "var(--border)", color: "var(--text-4)" };
}

export function RequirementsIntakeWizard() {
    const router = useRouter();
    const mainRef = useRef<HTMLDivElement>(null);
    const [step, setStep] = useState(0);
    const [intake, setIntake] = useState<RequirementsIntake>(DEFAULT_INTAKE);
    const [draftBanner, setDraftBanner] = useState<{ savedAt: number } | null>(null);
    const [draftSaved, setDraftSaved] = useState(false);
    const [submitting, setSubmitting] = useState(false);
    const [submitError, setSubmitError] = useState<string | null>(null);
    const [showClearConfirm, setShowClearConfirm] = useState(false);

    useEffect(() => { const d = loadDraft(); if (d?.data.context?.project_name?.trim()) setDraftBanner({ savedAt: d.savedAt }); }, []);
    const resumeDraft = () => { const d = loadDraft(); if (d) setIntake(d.data); setDraftBanner(null); };
    const dismissDraft = () => { clearDraft(); setDraftBanner(null); };

    const isFirst = step === 0;
    const isLast = step === STEPS.length - 1;
    const statuses = computeStepStatuses(intake);
    const doneCount = statuses.filter(s => s === "done").length;
    const completionPct = Math.round((doneCount / STEPS.length) * 100);

    const updateIntake = useCallback((partial: Partial<RequirementsIntake>) => {
        setIntake(prev => { const next = { ...prev, ...partial }; saveDraft(next); return next; });
    }, []);

    const handleSaveDraft = () => { saveDraft(intake); setDraftSaved(true); setTimeout(() => setDraftSaved(false), 2000); };
    const handleClearForm = () => { setIntake(DEFAULT_INTAKE); clearDraft(); setStep(0); setShowClearConfirm(false); };
    const goToStep = (n: number) => { setStep(n); setTimeout(() => mainRef.current?.scrollTo({ top: 0, behavior: "smooth" }), 50); };

    const handleSubmit = async () => {
        setSubmitError(null); setSubmitting(true);
        try { const brief = compileBriefInput(intake); const { session_id } = await startMafRun(brief); clearDraft(); router.push(`/run/${session_id}`); }
        catch (err: unknown) { setSubmitError(err instanceof Error ? err.message : "Failed to start run"); }
        finally { setSubmitting(false); }
    };

    useEffect(() => {
        const handler = (e: KeyboardEvent) => { if ((e.ctrlKey || e.metaKey) && e.key === "Enter") { e.preventDefault(); if (!isLast) goToStep(Math.min(STEPS.length - 1, step + 1)); } };
        window.addEventListener("keydown", handler); return () => window.removeEventListener("keydown", handler);
    }, [step, isLast]);

    return (
        <div className="min-h-screen flex flex-col" style={{ backgroundColor: "var(--page)" }}>
            {/* Header */}
            <header className="border-b sticky top-[48px] z-20 transition-colors"
                style={{ backgroundColor: "var(--nav)", borderColor: "var(--border)" }}>
                <div className="max-w-[1400px] mx-auto px-6 py-3 flex items-center justify-between gap-4">
                    <div className="min-w-0">
                        <h1 className="text-base font-bold tracking-tight truncate" style={{ color: "var(--text-1)" }}>Requirements Intelligence Form</h1>
                        <p className="text-xs mt-0.5 hidden sm:block" style={{ color: "var(--text-3)" }}>Better inputs → more accurate requirements, less hallucination.</p>
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                        <div className="hidden md:flex items-center gap-2 mr-1">
                            <div className="w-24 h-1.5 rounded-full overflow-hidden" style={{ backgroundColor: "var(--bar-track)" }}>
                                <div className="h-full rounded-full transition-all duration-500"
                                    style={{ width: `${completionPct}%`, backgroundColor: "var(--accent)", boxShadow: completionPct > 0 ? `0 0 8px var(--btn-glow)` : "none" }} />
                            </div>
                            <span className="text-xs font-mono" style={{ color: "var(--text-3)" }}>{completionPct}%</span>
                        </div>
                        {!!intake.context.domain && (
                            <span className="px-2.5 py-1 rounded-full text-xs font-medium capitalize border"
                                style={{ backgroundColor: "var(--accent-bg)", borderColor: "var(--accent)", color: "var(--accent)" }}>
                                {intake.context.domain} 🏷️
                            </span>
                        )}
                        <span className="px-2.5 py-1 rounded-full text-xs font-mono hidden lg:inline-flex border"
                            style={{ backgroundColor: "var(--chip)", borderColor: "var(--border)", color: "var(--text-3)" }}>
                            Seed 42 · Temp 0.0 🔒
                        </span>
                        <button type="button" onClick={handleSaveDraft}
                            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs border transition-all"
                            style={{ backgroundColor: "var(--chip)", borderColor: "var(--border)", color: "var(--text-2)" }}>
                            <Save className="w-3.5 h-3.5" /> {draftSaved ? "Saved! ✓" : "Save"}
                        </button>
                        {!showClearConfirm ? (
                            <button type="button" onClick={() => setShowClearConfirm(true)} title="Clear form"
                                className="flex items-center px-2.5 py-1.5 rounded-lg text-xs border transition-all"
                                style={{ backgroundColor: "var(--chip)", borderColor: "var(--border)", color: "var(--text-4)" }}>
                                <Trash2 className="w-3.5 h-3.5" />
                            </button>
                        ) : (
                            <div className="flex items-center gap-1">
                                <span className="text-xs" style={{ color: "var(--text-3)" }}>Clear all?</span>
                                <button onClick={handleClearForm} className="text-xs px-2 py-1 rounded border"
                                    style={{ backgroundColor: "var(--danger-bg)", borderColor: "var(--danger)", color: "var(--danger)" }}>Yes</button>
                                <button onClick={() => setShowClearConfirm(false)} className="text-xs px-2 py-1 rounded border"
                                    style={{ backgroundColor: "var(--chip)", borderColor: "var(--border)", color: "var(--text-3)" }}>No</button>
                            </div>
                        )}
                    </div>
                </div>
            </header>

            {draftBanner && <DraftResumeBanner draftAge={formatAge(draftBanner.savedAt)} onResume={resumeDraft} onDismiss={dismissDraft} />}

            {/* Stepper */}
            <div className="border-b sticky top-[105px] z-10 transition-colors"
                style={{ backgroundColor: "var(--nav)", borderColor: "var(--border)" }}>
                <div className="max-w-[1400px] mx-auto px-4">
                    <div className="flex items-stretch overflow-x-auto scrollbar-none">
                        {STEPS.map((s, i) => {
                            const isActive = i === step;
                            const status = statuses[i];
                            return (
                                <button key={i} type="button" onClick={() => goToStep(i)}
                                    className="flex items-center gap-1.5 px-3 py-3.5 text-sm whitespace-nowrap border-b-2 transition-all shrink-0"
                                    style={{
                                        borderBottomColor: isActive ? "var(--accent)" : status === "done" ? "var(--success)" : status === "warn" ? "var(--warning)" : "transparent",
                                        color: isActive ? "var(--text-1)" : status === "done" ? "var(--success)" : status === "warn" ? "var(--warning)" : "var(--text-4)",
                                        fontWeight: isActive ? 600 : 400,
                                    }}>
                                    <span className="w-5 h-5 rounded-full flex items-center justify-center text-[10px] font-bold border shrink-0"
                                        style={badgeStyle(status, isActive)}>
                                        {status === "done" && !isActive ? "✓" : status === "warn" && !isActive ? "!" : i + 1}
                                    </span>
                                    <span className="hidden sm:inline">{s.icon}</span>
                                    <span>{s.label}</span>
                                </button>
                            );
                        })}
                    </div>
                </div>
            </div>

            {/* Main content */}
            <main ref={mainRef} className="flex-1 max-w-[1400px] w-full mx-auto px-6 py-6">
                <div className="flex flex-col xl:flex-row gap-6 items-start">
                    <div className="flex-1 min-w-0">
                        {step === 0 && <StepProjectContext data={intake.context} onChange={context => updateIntake({ context })} />}
                        {step === 1 && <StepActors data={intake.actors} onChange={actors => updateIntake({ actors })} domainHint={intake.context.domain} />}
                        {step === 2 && <StepCapabilities data={intake.capabilities} onChange={capabilities => updateIntake({ capabilities })} />}
                        {step === 3 && <StepOperations data={intake.operations} onChange={operations => updateIntake({ operations })} />}
                        {step === 4 && <StepDataCompliance data={intake.data_compliance} onChange={data_compliance => updateIntake({ data_compliance })} />}
                        {step === 5 && <StepQualityRisk data={intake.quality_risk} onChange={quality_risk => updateIntake({ quality_risk })} />}
                        {step === 6 && <StepCustomNeeds data={intake.custom_needs} onChange={custom_needs => updateIntake({ custom_needs })} />}
                        {step === 7 && <StepReviewSubmit intake={intake} onSubmit={handleSubmit} isSubmitting={submitting} submitError={submitError} />}

                        {/* Bottom nav */}
                        <div className="flex items-center justify-between mt-6 pt-4 border-t" style={{ borderColor: "var(--border)" }}>
                            <div className="flex items-center gap-2">
                                <button type="button" onClick={() => goToStep(Math.max(0, step - 1))} disabled={isFirst}
                                    className="flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm border transition-all disabled:opacity-30"
                                    style={{ backgroundColor: "var(--chip)", borderColor: "var(--border)", color: "var(--text-2)" }}>
                                    <ChevronLeft className="w-4 h-4" /> Back
                                </button>
                                {step < STEPS.length - 2 && (
                                    <span className="text-xs hidden sm:inline" style={{ color: "var(--text-5)" }}>Ctrl+Enter to advance</span>
                                )}
                            </div>
                            {!isLast && (
                                <button type="button" onClick={() => goToStep(Math.min(STEPS.length - 1, step + 1))}
                                    className="flex items-center gap-1.5 px-5 py-2 rounded-lg text-sm text-white font-semibold transition-all"
                                    style={{ backgroundColor: "var(--accent-solid)", boxShadow: `0 0 12px var(--btn-glow)` }}>
                                    Next <ChevronRight className="w-4 h-4" />
                                </button>
                            )}
                        </div>
                    </div>

                    <div className="w-full xl:w-[300px] shrink-0 xl:sticky xl:top-[149px]">
                        <ImpactPreviewPanel intake={intake} />
                    </div>
                </div>
            </main>
        </div>
    );
}
