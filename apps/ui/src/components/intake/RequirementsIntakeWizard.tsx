"use client";
// RequirementsIntakeWizard V4 — Wave 3 improvements
// • Scroll-to-top + auto-focus on step change
// • Live step subtitles in rail
// • 100% progress shimmer
// • Step completion micro-toast
// • ⌘K command palette

import { useState, useEffect, useCallback, useRef, useMemo } from "react";
import { useRouter } from "next/navigation";
import { motion, AnimatePresence } from "framer-motion";
import {
  ChevronLeft, ChevronRight, Trash2, Sparkles,
  CheckCircle2, AlertCircle, Keyboard, X, Search, Command, Sun, Moon,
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
import { useTheme }                  from "@/components/ThemeProvider";

import {
  DEFAULT_INTAKE_V2, IntakeV2Schema,
  DRAFT_KEY_V2, DRAFT_TS_KEY_V2,
  computeStepStatusesV2,
  allRoles,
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

// ── Smart domain defaults ──────────────────────────────────────────────────────
function applyDomainDefaults(intake: IntakeV2, domain: DomainId): Partial<IntakeV2> {
  if (domain === "healthcare") {
    return { quality: { ...intake.quality, security: { ...intake.quality.security, rbac: true, mfa: true, audit_logs: true }, compliance: { ...intake.quality.compliance, level: "strict" } } };
  }
  if (domain === "finance") {
    return { quality: { ...intake.quality, security: { ...intake.quality.security, rbac: true, rate_limits: true, audit_logs: true }, compliance: { ...intake.quality.compliance, level: "strict" }, integrations: { ...intake.quality.integrations, payment_provider: true } } };
  }
  if (domain === "ecommerce") {
    return { quality: { ...intake.quality, performance: { ...intake.quality.performance, caching: true }, integrations: { ...intake.quality.integrations, payment_provider: true, sms_email: true } } };
  }
  return {};
}

// ── Step config ────────────────────────────────────────────────────────────────
const STEPS = [
  { label: "North Star",    short: "Objective", desc: "Define your project goal",       why: "A clear objective anchors every requirement that follows."          },
  { label: "Domain",        short: "Domain",    desc: "Select your industry",           why: "Domain unlocks smart defaults for roles, modules, and compliance."  },
  { label: "Users & Roles", short: "Roles",     desc: "Who will use the system",        why: "User roles define access control, flows, and permission models."    },
  { label: "Capabilities",  short: "Modules",   desc: "Core feature modules",           why: "Capabilities become the functional scope your team builds to."     },
  { label: "Quality",       short: "Quality",   desc: "Security & performance targets", why: "Quality constraints set the bar for architectural decisions."       },
  { label: "Output Mode",   short: "Output",    desc: "Choose artifact format",         why: "Output mode controls the depth and style of generated requirements." },
  { label: "Review",        short: "Review",    desc: "Confirm and generate",           why: "A final check before AIMARES processes your brief."                },
];

// ── Live rail subtitles ────────────────────────────────────────────────────────
function getLiveDesc(idx: number, intake: IntakeV2, status: StepStatusV2): string {
  if (status === "empty") return STEPS[idx].desc;
  const roles = allRoles(intake.roles);
  switch (idx) {
    case 0: return intake.north_star.project_name.trim() ? intake.north_star.project_name.slice(0, 22) : STEPS[0].desc;
    case 1: return intake.domain ? `${DOMAIN_CONFIGS[intake.domain as DomainId].emoji} ${DOMAIN_CONFIGS[intake.domain as DomainId].label}` : STEPS[1].desc;
    case 2: return roles.length > 0 ? `${roles.length} role${roles.length !== 1 ? "s" : ""} selected` : STEPS[2].desc;
    case 3: {
      const total = intake.domain ? DOMAIN_CONFIGS[intake.domain as DomainId].modules.length : 0;
      return intake.capabilities.length > 0 ? `${intake.capabilities.length}${total ? ` of ${total}` : ""} modules` : STEPS[3].desc;
    }
    case 4: {
      const q = intake.quality;
      const flags = [q.security.rbac, q.security.mfa, q.security.audit_logs, q.security.rate_limits, q.reliability.backups, q.reliability.dr, q.reliability.monitoring].filter(Boolean).length;
      return flags > 0 ? `${flags} flag${flags !== 1 ? "s" : ""} enabled` : STEPS[4].desc;
    }
    case 5: return `${intake.output.pack} · ${intake.output.depth}`;
    case 6: return "Ready to review";
    default: return STEPS[idx].desc;
  }
}

// ── Step hover summary ─────────────────────────────────────────────────────────
function buildStepSummary(idx: number, intake: IntakeV2, status: StepStatusV2): string {
  if (status === "empty") return "Not started yet";
  const roles = allRoles(intake.roles);
  const summaries = [
    intake.north_star.project_name ? `${intake.north_star.project_name.slice(0, 28)}` : "Name set",
    intake.domain ? `${DOMAIN_CONFIGS[intake.domain as DomainId].emoji} ${DOMAIN_CONFIGS[intake.domain as DomainId].label}` : "",
    `${roles.length} roles selected`,
    `${intake.capabilities.length} modules · ${intake.capabilities.filter(c => c.selected_flows.length > 0).length} with flows`,
    intake.quality.security.rbac || intake.quality.security.mfa ? "RBAC/MFA enabled" : `${intake.quality.reliability.availability}`,
    `${intake.output.pack} · ${intake.output.depth} · ${intake.output.max_stories} stories`,
    "Ready to generate",
  ];
  return summaries[idx] || "";
}

// ── Toast ──────────────────────────────────────────────────────────────────────
interface Toast { id: string; message: string; }

function ToastStack({ toasts, onRemove }: { toasts: Toast[]; onRemove: (id: string) => void }) {
  return (
    <div className="fixed bottom-6 left-1/2 -translate-x-1/2 z-50 flex flex-col gap-2 items-center pointer-events-none">
      <AnimatePresence mode="popLayout">
        {toasts.map(t => (
          <motion.div key={t.id}
            initial={{ opacity: 0, y: 16, scale: 0.9 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -8, scale: 0.95 }}
            transition={{ type: "spring", stiffness: 400, damping: 28 }}
            className="flex items-center gap-2 px-4 py-2 rounded-full text-[12px] font-semibold text-white shadow-xl pointer-events-auto"
            style={{ background: "var(--accent-solid)", boxShadow: "0 0 20px var(--btn-glow)" }}
          >
            <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />
            {t.message}
          </motion.div>
        ))}
      </AnimatePresence>
    </div>
  );
}

// ── Command Palette ────────────────────────────────────────────────────────────
interface PaletteCmd { id: string; label: string; sub?: string; action: () => void; }

function CommandPalette({ commands, onClose }: { commands: PaletteCmd[]; onClose: () => void }) {
  const [query, setQuery] = useState("");
  const [sel, setSel] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => { inputRef.current?.focus(); }, []);

  const filtered = commands.filter(c =>
    c.label.toLowerCase().includes(query.toLowerCase()) ||
    (c.sub?.toLowerCase().includes(query.toLowerCase()) ?? false)
  );

  useEffect(() => { setSel(0); }, [query]);

  function execute(cmd: PaletteCmd) { cmd.action(); onClose(); }

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-start justify-center pt-[20vh] bg-page/80 backdrop-blur-sm"
      onClick={onClose}
    >
      <motion.div
        initial={{ scale: 0.94, opacity: 0, y: -12 }}
        animate={{ scale: 1, opacity: 1, y: 0 }}
        exit={{ scale: 0.94, opacity: 0 }}
        transition={{ type: "spring", stiffness: 420, damping: 30 }}
        className="w-full max-w-md bg-card border border-border-default/60 rounded-2xl shadow-xl overflow-hidden"
        onClick={e => e.stopPropagation()}
        onKeyDown={e => {
          if (e.key === "ArrowDown") { e.preventDefault(); setSel(s => Math.min(s + 1, filtered.length - 1)); }
          if (e.key === "ArrowUp")   { e.preventDefault(); setSel(s => Math.max(s - 1, 0)); }
          if (e.key === "Enter" && filtered[sel]) execute(filtered[sel]);
          if (e.key === "Escape") onClose();
        }}
      >
        {/* Search bar */}
        <div className="flex items-center gap-3 px-4 py-3 border-b border-border-default/40">
          <Search className="w-4 h-4 text-text-4 shrink-0" />
          <input
            ref={inputRef}
            value={query}
            onChange={e => setQuery(e.target.value)}
            placeholder="Type a command…"
            className="flex-1 bg-transparent text-sm text-text-1 placeholder:text-text-5 outline-none"
          />
          <kbd className="text-[10px] px-1.5 py-0.5 rounded border border-border-default/50 bg-chip text-text-4 font-mono">esc</kbd>
        </div>

        {/* Results */}
        <div className="max-h-72 overflow-y-auto py-1.5">
          {filtered.length === 0 ? (
            <p className="text-center text-[12px] text-text-5 py-6">No commands found</p>
          ) : filtered.map((cmd, i) => (
            <button key={cmd.id} type="button"
              onClick={() => execute(cmd)}
              onMouseEnter={() => setSel(i)}
              className={`w-full flex items-center gap-3 px-4 py-2.5 text-left transition-colors cursor-pointer ${i === sel ? "bg-accent-bg/60" : ""}`}
            >
              <Command className={`w-3.5 h-3.5 shrink-0 ${i === sel ? "text-accent" : "text-text-4"}`} />
              <div>
                <p className={`text-[13px] font-medium ${i === sel ? "text-accent" : "text-text-2"}`}>{cmd.label}</p>
                {cmd.sub && <p className="text-[11px] text-text-5">{cmd.sub}</p>}
              </div>
            </button>
          ))}
        </div>

        <div className="border-t border-border-default/30 px-4 py-2 flex items-center gap-3 text-[10px] text-text-5">
          <span>↑↓ navigate</span><span>↵ execute</span><span>esc close</span>
        </div>
      </motion.div>
    </motion.div>
  );
}

// ── Rail step item ─────────────────────────────────────────────────────────────
function RailStep({ idx, label, status, isActive, onClick, summary, liveDesc, blocker }: {
  idx: number; label: string; status: StepStatusV2;
  isActive: boolean; onClick: () => void; summary: string; liveDesc: string; blocker?: string;
}) {
  const [showTip, setShowTip] = useState(false);

  return (
    <div className="relative"
      onMouseEnter={() => !isActive && setShowTip(true)}
      onMouseLeave={() => setShowTip(false)}
    >
      <button type="button" onClick={onClick}
        className={[
          "group relative w-full flex items-start gap-3 px-3 py-2.5 rounded-lg text-left transition-all duration-150 cursor-pointer",
          isActive
            ? "bg-accent-bg/60 border-l-2 border-l-accent"
            : "border-l-2 border-l-transparent hover:bg-white/[0.03] hover:border-l-border-default/40",
        ].join(" ")}
      >
        <div className="mt-0.5 shrink-0">
          <AnimatePresence mode="wait" initial={false}>
            {isActive ? (
              <motion.div key="active" layoutId="rail-dot"
                className="w-5 h-5 rounded-full flex items-center justify-center bg-accent-solid text-white text-[10px] font-bold"
                style={{ boxShadow: "0 0 10px var(--btn-glow)" }}
                transition={{ type: "spring", stiffness: 420, damping: 30 }}
              >{idx + 1}</motion.div>
            ) : status === "done" ? (
              <motion.div key="done"
                initial={{ scale: 0.5, opacity: 0 }} animate={{ scale: 1, opacity: 1 }}
                transition={{ type: "spring", stiffness: 500, damping: 28 }}
                className="w-5 h-5 rounded-full flex items-center justify-center bg-success/10"
              ><CheckCircle2 className="w-3 h-3 text-success" /></motion.div>
            ) : status === "warn" ? (
              <motion.div key="warn"
                initial={{ scale: 0.5, opacity: 0 }} animate={{ scale: 1, opacity: 1 }}
                transition={{ type: "spring", stiffness: 500, damping: 28 }}
                className="w-5 h-5 rounded-full flex items-center justify-center bg-warning/10"
              ><AlertCircle className="w-3 h-3 text-warning" /></motion.div>
            ) : (
              <motion.div key="empty"
                initial={{ scale: 0.5, opacity: 0 }} animate={{ scale: 1, opacity: 1 }}
                className="relative w-5 h-5"
              >
                {/* Pulse ring for not-yet-started steps */}
                <motion.span
                  className="absolute inset-0 rounded-full border border-border-default/30"
                  animate={{ scale: [1, 1.35, 1], opacity: [0.4, 0, 0.4] }}
                  transition={{ duration: 2.5, repeat: Infinity, ease: "easeInOut" }}
                />
                <span className="absolute inset-0 rounded-full flex items-center justify-center border border-border-default/40 text-text-5 text-[9px] font-semibold">{idx + 1}</span>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
        <div className="flex-1 min-w-0">
          <p className={`text-[11px] font-semibold truncate ${isActive ? "text-accent" : "text-text-3 group-hover:text-text-2"}`}>{label}</p>
          <p className={`text-[10px] truncate mt-0.5 ${isActive ? "text-text-4" : "text-text-5"}`}>{liveDesc}</p>
        </div>
      </button>

      {/* Hover tooltip */}
      <AnimatePresence>
        {showTip && !isActive && (
          <motion.div
            initial={{ opacity: 0, x: -6 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -4 }}
            transition={{ duration: 0.13 }}
            className="absolute left-[calc(100%+8px)] top-1/2 -translate-y-1/2 z-50 whitespace-nowrap"
          >
            <div className="bg-card border border-border-default/60 rounded-xl px-3 py-2.5 shadow-xl min-w-[160px] max-w-[240px] whitespace-normal">
              <p className="text-[10px] font-semibold text-text-3 mb-1">{label}</p>
              {blocker ? (
                <p className="text-[11px] text-warning leading-snug">⚠ Complete {blocker} first</p>
              ) : (
                <p className="text-[11px] text-text-2 leading-snug">{summary}</p>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

// ── Launch overlay ─────────────────────────────────────────────────────────────
function LaunchOverlay({ phase, intake }: { phase: "compiling" | "sending"; intake: IntakeV2 }) {
  const particleCount = phase === "compiling" ? 24 : 40;

  const streamItems = useMemo(() => {
    const roles = allRoles(intake.roles);
    const securityFlags = [
      intake.quality.security.rbac && "RBAC",
      intake.quality.security.mfa && "MFA",
      intake.quality.security.audit_logs && "Audit Logs",
      intake.quality.security.rate_limits && "Rate Limits",
    ].filter(Boolean) as string[];

    return [
      intake.north_star.project_name.trim() ? `Project: ${intake.north_star.project_name.trim().slice(0, 26)}` : "Project Name",
      intake.north_star.primary_objective.trim() ? `Goal: ${intake.north_star.primary_objective.trim().slice(0, 34)}` : "Primary Objective",
      intake.domain ? `Domain: ${DOMAIN_CONFIGS[intake.domain as DomainId].label}` : "Domain",
      intake.north_star.region ? `Region: ${intake.north_star.region}` : "Region",
      `Roles: ${roles.length}`,
      `Modules: ${intake.capabilities.length}`,
      securityFlags.length > 0 ? `Security: ${securityFlags.slice(0, 2).join(" + ")}` : "Security Profile",
      `Output: ${intake.output.pack} · ${intake.output.depth}`,
    ];
  }, [intake]);

  const particles = useMemo(
    () =>
      Array.from({ length: particleCount }, (_, i) => {
        const angle = (i / particleCount) * Math.PI * 2;
        const ring = i % 2 === 0 ? 250 : 370;
        const jitter = 20 + ((i * 13) % 80);
        const x = Math.cos(angle) * ring + Math.sin(i * 0.85) * jitter;
        const y = Math.sin(angle) * ring + Math.cos(i * 0.68) * (jitter * 0.8);
        const z = -420 + ((i * 67) % 360);
        const delay = (i % 12) * 0.07;
        return { x, y, z, delay };
      }),
    [particleCount],
  );

  const title = phase === "compiling" ? "Compiling brief..." : "Sending to pipeline...";

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 overflow-hidden"
      style={{ perspective: 1200 }}
    >
      <div
        className="absolute inset-0"
        style={{
          background:
            "radial-gradient(circle at 50% 45%, rgba(37,99,235,0.16), transparent 52%), radial-gradient(circle at 18% 22%, rgba(14,165,233,0.10), transparent 44%), radial-gradient(circle at 82% 78%, rgba(16,185,129,0.08), transparent 46%), rgba(5,8,14,0.86)",
        }}
      />

      {particles.map((p, idx) => (
        <motion.span
          key={`particle-${idx}`}
          className="absolute left-1/2 top-1/2 h-1.5 w-1.5 rounded-full"
          style={{
            background: idx % 3 === 0 ? "#38bdf8" : idx % 3 === 1 ? "#60a5fa" : "#22d3ee",
            boxShadow: "0 0 14px rgba(56,189,248,0.85)",
          }}
          initial={{ x: p.x, y: p.y, z: p.z, opacity: 0, scale: 0.2 }}
          animate={{ x: [p.x, 0, 0], y: [p.y, 0, 0], z: [p.z, 0, 80], opacity: [0, 0.95, 0], scale: [0.2, 1, 0.1] }}
          transition={{ duration: phase === "compiling" ? 2.8 : 1.9, repeat: Infinity, ease: "easeInOut", delay: p.delay }}
        />
      ))}

      {streamItems.map((item, i) => {
        const angle = (i / streamItems.length) * Math.PI * 2;
        const lane = 300 + (i % 3) * 52;
        const startX = Math.cos(angle) * lane;
        const startY = Math.sin(angle) * lane * 0.62;
        const delay = i * 0.22;

        return (
          <motion.div
            key={`stream-${item}-${i}`}
            className="absolute left-1/2 top-1/2"
            initial={{ x: startX, y: startY, opacity: 0, scale: 0.72, rotateX: -16, z: -180 }}
            animate={{
              x: [startX, startX * 0.45, 0],
              y: [startY, startY * 0.35, 0],
              opacity: [0, 0.98, 0],
              scale: [0.72, 1, 0.24],
              rotateX: [-16, 0, 14],
              z: [-180, 28, 180],
            }}
            transition={{ duration: phase === "compiling" ? 3.2 : 2.3, repeat: Infinity, ease: "easeInOut", delay }}
          >
            <div className="relative -translate-x-1/2 -translate-y-1/2 rounded-full border border-sky-300/40 bg-sky-400/12 px-3 py-1 text-[11px] font-medium text-sky-100 backdrop-blur-sm">
              <span className="absolute -left-2 top-1/2 h-1.5 w-1.5 -translate-y-1/2 rounded-full bg-cyan-300 shadow-[0_0_10px_rgba(34,211,238,0.9)]" />
              {item}
            </div>
          </motion.div>
        );
      })}

      <motion.div
        className="absolute left-1/2 top-1/2 h-[35rem] w-[35rem] -translate-x-1/2 -translate-y-1/2 rounded-full"
        style={{ border: "1px solid rgba(148,163,184,0.2)" }}
        animate={{ rotate: phase === "compiling" ? 360 : -360, scale: [0.92, 1.03, 0.92] }}
        transition={{ rotate: { duration: 20, repeat: Infinity, ease: "linear" }, scale: { duration: 3.4, repeat: Infinity, ease: "easeInOut" } }}
      />

      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <motion.div
          animate={{ scale: [1, 1.12, 1], opacity: [0.72, 1, 0.72] }}
          transition={{ duration: phase === "compiling" ? 1.9 : 1.25, repeat: Infinity, ease: "easeInOut" }}
          className="w-20 h-20 rounded-3xl flex items-center justify-center mb-6"
          style={{
            background: "linear-gradient(135deg, rgba(37,99,235,0.28), rgba(14,165,233,0.24))",
            border: "1px solid rgba(125,211,252,0.45)",
            boxShadow: "0 0 58px var(--btn-glow)",
          }}
        >
          <Sparkles className="w-9 h-9 text-accent" />
        </motion.div>

        <motion.p key={phase} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="text-2xl font-bold text-text-1 mb-2">
          {title}
        </motion.p>
        <p className="text-sm text-text-4">Prompt signals are converging into the orchestration pipeline</p>

        <div className="flex gap-2 mt-5">
          {[0, 1, 2].map(i => (
            <motion.div
              key={i}
              animate={{ opacity: [0.3, 1, 0.3], scale: [0.75, 1.2, 0.75], y: [0, -3, 0] }}
              transition={{ duration: 1.1, repeat: Infinity, delay: i * 0.16 }}
              className="w-2 h-2 rounded-full bg-accent"
            />
          ))}
        </div>
      </div>
    </motion.div>
  );
}

// ── Shortcuts overlay ─────────────────────────────────────────────────────────
function ShortcutsOverlay({ onClose }: { onClose: () => void }) {
  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-page/80 backdrop-blur-sm"
      onClick={onClose}>
      <motion.div initial={{ scale: 0.95 }} animate={{ scale: 1 }} exit={{ scale: 0.95 }}
        transition={{ type: "spring", stiffness: 400, damping: 30 }}
        className="bg-card border border-border-default/50 rounded-2xl p-6 w-80 shadow-xl"
        onClick={e => e.stopPropagation()}>
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2"><Keyboard className="w-4 h-4 text-accent" /><p className="text-sm font-bold text-text-1">Keyboard Shortcuts</p></div>
          <button onClick={onClose} className="text-text-4 hover:text-text-1 cursor-pointer"><X className="w-4 h-4" /></button>
        </div>
        <div className="space-y-2">
          {[["⌘K", "Open command palette"], ["⌘ ↵", "Advance to next step"], ["1 – 7", "Jump to step N"], ["⌘ ⌫", "Go back one step"], ["?", "Toggle shortcuts"]].map(([key, desc]) => (
            <div key={key} className="flex items-center justify-between">
              <span className="text-[11px] text-text-3">{desc}</span>
              <kbd className="px-2 py-0.5 rounded text-[10px] font-mono border border-border-default/50 bg-chip text-text-2">{key}</kbd>
            </div>
          ))}
        </div>
      </motion.div>
    </motion.div>
  );
}

// ── Step transitions ───────────────────────────────────────────────────────────
const stepVariants = {
  enter:  { opacity: 0, scale: 0.985, filter: "blur(5px)" },
  center: { opacity: 1, scale: 1,     filter: "blur(0px)" },
  exit:   { opacity: 0, scale: 0.99,  filter: "blur(3px)" },
};

const RAIL_TOP    = "top-0";
const RAIL_HEIGHT = "h-screen";

// ── Wizard ─────────────────────────────────────────────────────────────────────
export function RequirementsIntakeWizard() {
  const router  = useRouter();
  const mainRef = useRef<HTMLElement>(null);
  const { theme, toggle } = useTheme();

  const [intake,        setIntake]        = useState<IntakeV2>(DEFAULT_INTAKE_V2);
  const [step,          setStep]          = useState(0);
  const [direction,     setDirection]     = useState(1);
  const [draft,         setDraft]         = useState<{ data: IntakeV2; savedAt: number } | null>(null);
  const [launchPhase,   setLaunchPhase]   = useState<"idle" | "compiling" | "sending">("idle");
  const [showShortcuts, setShowShortcuts] = useState(false);
  const [showPalette,   setShowPalette]   = useState(false);
  const [domainBanner,  setDomainBanner]  = useState<DomainId | null>(null);
  const [saveState,     setSaveState]     = useState<"idle" | "saving" | "saved">("idle");
  const [toasts,        setToasts]        = useState<Toast[]>([]);
  const [isRailClosed,  setIsRailClosed]  = useState(false);
  const saveTimer   = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const prevStatuses = useRef<StepStatusV2[]>([]);

  useEffect(() => { const d = loadDraft(); if (d) setDraft(d); }, []);
  useEffect(() => {
    setSaveState("saving");
    clearTimeout(saveTimer.current);
    saveTimer.current = setTimeout(() => {
      saveDraft(intake);
      setSaveState("saved");
      setTimeout(() => setSaveState("idle"), 2000);
    }, 600);
    return () => clearTimeout(saveTimer.current);
  }, [intake]);

  const statuses = computeStepStatusesV2(intake);

  // Step completion toast
  useEffect(() => {
    const prev = prevStatuses.current;
    if (prev.length > 0) {
      statuses.forEach((s, i) => {
        if ((prev[i] === "empty" || prev[i] === "warn") && s === "done") {
          const id = `toast-${Date.now()}-${i}`;
          setToasts(t => [...t, { id, message: `${STEPS[i].label} ✓` }]);
          setTimeout(() => setToasts(t => t.filter(x => x.id !== id)), 2500);
        }
      });
    }
    prevStatuses.current = statuses;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [JSON.stringify(statuses)]);

  const doneCount     = statuses.filter(s => s === "done").length;
  const warnCount     = statuses.filter(s => s === "warn").length;
  const leftCount     = statuses.filter(s => s === "empty").length;
  const completionPct = Math.round((doneCount / STEPS.length) * 100);
  const isComplete    = completionPct === 100;
  const isFirst       = step === 0;
  const isLast        = step === STEPS.length - 1;
  const domain        = intake.domain as DomainId | undefined;
  const isGuidedMode  = intake.mode === "guided";
  const showReviewDiagnostics = isGuidedMode && step === STEPS.length - 1;
  const projectName   = intake.north_star.project_name.trim();

  function updateIntake(patch: Partial<IntakeV2>) {
    setIntake(prev => IntakeV2Schema.parse({ ...prev, ...patch }));
  }

  function goToStep(target: number) {
    setDirection(target > step ? 1 : -1);
    setStep(Math.max(0, Math.min(STEPS.length - 1, target)));
    // Scroll to top + auto-focus
    setTimeout(() => {
      mainRef.current?.scrollTo({ top: 0, behavior: "smooth" });
      setTimeout(() => {
        const el = mainRef.current?.querySelector<HTMLElement>("input, textarea, select");
        el?.focus();
      }, 280);
    }, 50);
  }

  const handleResumeDraft  = useCallback(() => { if (draft) { setIntake(draft.data); setDraft(null); } }, [draft]);
  const handleDiscardDraft = useCallback(() => { clearDraft(); setDraft(null); }, []);
  const handleClearAll     = useCallback(() => {
    if (confirm("Discard all progress and start fresh?")) { clearDraft(); setIntake(DEFAULT_INTAKE_V2); setStep(0); }
  }, []);

  const handleDomainChange = useCallback((d: DomainId) => {
    const defaults = applyDomainDefaults(intake, d);
    updateIntake({ domain: d, capabilities: [], roles: { selected: [], custom: [] }, ...defaults });
    setDomainBanner(d);
    setTimeout(() => setDomainBanner(null), 5000);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [intake]);

  const handleGenerate = useCallback(async () => {
    setLaunchPhase("compiling");
    await new Promise(r => setTimeout(r, 900));
    setLaunchPhase("sending");
    try {
      const rich = compileRichBrief(intake) as unknown as RichBrief;
      const result = await startMafRun(rich);
      clearDraft(); router.push(`/run/${result.run_id}`);
    } catch (err) {
      setLaunchPhase("idle");
      alert(`Generation failed: ${err instanceof Error ? err.message : String(err)}`);
    }
  }, [intake, router]);

  // ⌘K command palette commands
  const paletteCommands: PaletteCmd[] = [
    ...STEPS.map((s, i) => ({
      id: `step-${i}`,
      label: `Go to ${s.label}`,
      sub: `Step ${i + 1}`,
      action: () => goToStep(i),
    })),
    {
      id: "mode-expert",
      label: intake.mode === "guided" ? "Switch to Expert Mode" : "Switch to Guided Mode",
      action: () => { updateIntake({ mode: intake.mode === "guided" ? "expert" : "guided" }); if (intake.mode === "expert") goToStep(0); },
    },
    { id: "clear", label: "Clear Draft", sub: "Start fresh", action: handleClearAll },
    {
      id: "copy-brief",
      label: "Copy Brief JSON",
      sub: "Copies compiled payload to clipboard",
      action: () => {
        try {
          const brief = compileRichBrief(intake);
          navigator.clipboard.writeText(JSON.stringify(brief, null, 2));
          const id = `toast-copy-${Date.now()}`;
          setToasts(t => [...t, { id, message: "Brief copied to clipboard ✓" }]);
          setTimeout(() => setToasts(t => t.filter(x => x.id !== id)), 2500);
        } catch {}
      },
    },
    { id: "shortcuts", label: "Show Keyboard Shortcuts", action: () => setShowShortcuts(true) },
  ];

  // Keyboard shortcuts
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      const inInput = e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement;
      if ((e.metaKey || e.ctrlKey) && e.key === "k") { e.preventDefault(); setShowPalette(s => !s); return; }
      if (inInput) return;
      if (e.key === "?") { setShowShortcuts(s => !s); return; }
      if (e.key === "Escape") { setShowShortcuts(false); setShowPalette(false); return; }
      if ((e.metaKey || e.ctrlKey) && e.key === "Enter" && !isLast) { e.preventDefault(); goToStep(step + 1); return; }
      if ((e.metaKey || e.ctrlKey) && e.key === "Backspace") { e.preventDefault(); goToStep(step - 1); return; }
      const num = parseInt(e.key);
      if (num >= 1 && num <= 7 && !e.metaKey && !e.ctrlKey) goToStep(num - 1);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [step, isLast, intake]);

  return (
    <div className="min-h-screen bg-page">
      <ToastStack toasts={toasts} onRemove={id => setToasts(t => t.filter(x => x.id !== id))} />

      {/* Overlays */}
      <AnimatePresence>
        {launchPhase !== "idle" && <LaunchOverlay phase={launchPhase} intake={intake} />}
        {showShortcuts && <ShortcutsOverlay onClose={() => setShowShortcuts(false)} />}
        {showPalette && <CommandPalette commands={paletteCommands} onClose={() => setShowPalette(false)} />}
      </AnimatePresence>

      {/* Draft banner */}
      {draft && (
        <div className="sticky top-0 z-30">
          <DraftResumeBanner draftAge={formatAge(draft.savedAt)} onResume={handleResumeDraft} onDismiss={handleDiscardDraft} />
        </div>
      )}

      {/* Domain defaults banner */}
      <AnimatePresence>
        {domainBanner && (
          <motion.div
            initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }}
            className="sticky top-0 z-20 px-4 py-2 text-[12px] flex items-center gap-2 bg-accent-bg/80 border-b border-accent/20 text-accent backdrop-blur-sm"
          >
            <Sparkles className="w-3.5 h-3.5 shrink-0" />
            <span>Smart defaults applied for <strong>{DOMAIN_CONFIGS[domainBanner].label}</strong> — quality toggles pre-filled in Step 5.</span>
            <button onClick={() => setDomainBanner(null)} className="ml-auto text-accent/60 hover:text-accent cursor-pointer"><X className="w-3.5 h-3.5" /></button>
          </motion.div>
        )}
      </AnimatePresence>

      <div className="flex">
        {/* LEFT RAIL */}
        {isGuidedMode && (
          <aside className={[
            "hidden lg:flex flex-col shrink-0 sticky",
            RAIL_TOP,
            RAIL_HEIGHT,
            "bg-nav overflow-y-auto transition-all duration-300",
            isRailClosed ? "w-0 opacity-0 pointer-events-none border-r-0" : "w-60 opacity-100 border-r border-border-default/25",
          ].join(" ")}>
            <div className="px-4 pt-4 pb-4 border-b border-border-default/25 shrink-0 space-y-3">
              <div className="flex items-center gap-2.5">
                <div className="w-7 h-7 rounded-lg flex items-center justify-center bg-accent-bg border border-accent/30 shrink-0" style={{ boxShadow: "0 0 10px var(--btn-glow)" }}>
                  <Sparkles className="w-3.5 h-3.5 text-accent" />
                </div>
                  <p className="text-[11px] font-bold uppercase tracking-[0.18em] text-text-4 leading-tight">AIMARES</p>
              </div>

              <div className="px-0.5">
                <p className="text-[10px] font-bold uppercase tracking-widest text-text-4">Project</p>
                <p className="mt-1 text-[14px] font-semibold text-text-1 truncate leading-tight">{projectName}</p>
                <div className="mt-2.5 h-px bg-gradient-to-r from-accent/40 via-border-default/40 to-transparent" />
              </div>
            </div>

            <nav className="flex-1 px-2 pt-4 pb-2 space-y-0.5 overflow-y-auto overflow-x-visible">
              <p className="text-[10px] font-bold uppercase tracking-widest text-text-4 px-3 pb-2">Steps</p>
              {STEPS.map((s, i) => {
                // A step is "blocked" if the previous step is still empty
                const prevStep = i > 0 ? STEPS[i - 1] : null;
                const prevStatus = i > 0 ? statuses[i - 1] : "done";
                const blocker = (prevStep && prevStatus === "empty") ? prevStep.label : undefined;
                return (
                  <RailStep key={i} idx={i} label={s.label}
                    status={statuses[i]} isActive={i === step}
                    onClick={() => goToStep(i)}
                    summary={buildStepSummary(i, intake, statuses[i])}
                    liveDesc={getLiveDesc(i, intake, statuses[i])}
                    blocker={blocker}
                  />
                );
              })}
            </nav>

            <div className="px-3 pb-4 pt-3 border-t border-border-default/25 space-y-3 shrink-0 bg-nav/70">
              <div className="grid grid-cols-3 gap-1.5 text-[10px] font-mono">
                <span className="flex items-center justify-center gap-1 rounded-md border border-success/20 bg-success/5 text-success h-6">
                  <CheckCircle2 className="w-3 h-3" /> {doneCount}
                </span>
                <span className="flex items-center justify-center gap-1 rounded-md border border-warning/20 bg-warning/5 text-warning h-6">
                  <AlertCircle className="w-3 h-3" /> {warnCount}
                </span>
                <span className="flex items-center justify-center rounded-md border border-border-default/30 bg-chip text-text-5 h-6">
                  {leftCount} left
                </span>
              </div>

              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <p className="text-[10px] uppercase tracking-widest text-text-4 font-bold">Progress</p>
                  <span className={`text-[12px] font-mono tabular-nums font-bold ${isComplete ? "text-success" : "text-blue-500"}`}>{completionPct}%</span>
                </div>
                <div className="h-2 rounded-full overflow-hidden bg-white/[0.08]">
                  <motion.div
                    className={`h-full rounded-full ${isComplete ? "animate-shimmer-sweep" : ""}`}
                    animate={{ width: `${completionPct}%` }}
                    transition={{ duration: 0.5, ease: [0.22, 1, 0.36, 1] }}
                    style={{
                      backgroundImage: isComplete
                        ? "linear-gradient(90deg, var(--success), #3b82f6, var(--success))"
                        : "none",
                      backgroundColor: isComplete ? "transparent" : "#2563eb",
                      backgroundSize: "200% 100%",
                      boxShadow: completionPct > 0 ? (isComplete ? "0 0 10px rgba(16,185,129,0.3)" : "0 0 10px rgba(37,99,235,0.3)") : "none",
                    }}
                  />
                </div>
              </div>

              <ModeToggle mode={intake.mode} onChange={m => { updateIntake({ mode: m }); if (m === "guided") setStep(0); }} />

              <a
                href="/"
                className="w-full h-8 rounded-lg flex items-center justify-center gap-1.5 text-[11px] font-semibold text-white bg-accent-solid hover:opacity-90 transition-opacity"
                style={{ boxShadow: "0 0 12px var(--btn-glow)" }}
              >
                <Sparkles className="w-3.5 h-3.5" />
                New Run
              </a>

              <div className="grid grid-cols-4 gap-1.5">
                <button type="button" onClick={handleClearAll}
                  className="h-7 flex items-center justify-center rounded-md border border-border-default/40 bg-chip text-text-4 hover:bg-danger-bg hover:text-danger hover:border-danger/30 transition-all cursor-pointer" title="Clear all">
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
                <button type="button" onClick={() => setShowPalette(true)}
                  className="h-7 flex items-center justify-center rounded-md border border-border-default/40 bg-chip text-text-4 hover:text-text-1 transition-all cursor-pointer" title="⌘K — Commands">
                  <Search className="w-3.5 h-3.5" />
                </button>
                <button
                  type="button"
                  onClick={toggle}
                  aria-label="Toggle theme"
                  className="h-7 flex items-center justify-center rounded-md border border-border-default/40 bg-chip text-text-4 hover:text-text-1 transition-all cursor-pointer"
                  title={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
                >
                  {theme === "dark" ? <Sun className="w-3.5 h-3.5" /> : <Moon className="w-3.5 h-3.5" />}
                </button>
                <button type="button" onClick={() => setShowShortcuts(true)}
                  className="h-7 flex items-center justify-center rounded-md border border-border-default/40 bg-chip text-text-4 hover:text-text-1 transition-all cursor-pointer" title="? — Shortcuts">
                  <Keyboard className="w-3.5 h-3.5" />
                </button>
              </div>

              <AnimatePresence mode="wait">
                {saveState !== "idle" ? (
                  <motion.p
                    key={saveState}
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    exit={{ opacity: 0 }}
                    className={`text-[10px] text-center ${saveState === "saving" ? "text-text-5" : "text-success"}`}
                  >
                    {saveState === "saving" ? "Saving draft..." : "Draft saved"}
                  </motion.p>
                ) : (
                  <p className="text-[10px] text-center text-text-5">Tips: use Command palette and shortcuts</p>
                )}
              </AnimatePresence>
            </div>
          </aside>
        )}

        {/* CENTER */}
        <main 
          ref={mainRef}
          className={`relative flex-1 overflow-y-auto overflow-x-hidden ${RAIL_HEIGHT} sticky ${RAIL_TOP} min-w-0 bg-page border-x border-border-default/20`}
        >
          {isGuidedMode && (
            <button
              type="button"
              onClick={() => setIsRailClosed((v) => !v)}
              className={[
                "hidden lg:flex absolute top-3 z-30 h-8 w-8 items-center justify-center rounded-full",
                "border border-border-default/40 bg-nav/85 text-text-4 backdrop-blur-sm",
                "hover:text-text-1 hover:border-accent/40 hover:bg-card transition-all duration-200 cursor-pointer",
                isRailClosed ? "left-3" : "left-2",
              ].join(" ")}
              title={isRailClosed ? "Open navigation" : "Close navigation"}
              aria-label={isRailClosed ? "Open navigation" : "Close navigation"}
              style={{ boxShadow: "0 6px 18px rgba(0, 0, 0, 0.25)" }}
            >
              {isRailClosed ? <ChevronRight className="w-3.5 h-3.5" /> : <ChevronLeft className="w-3.5 h-3.5" />}
            </button>
          )}
          
          {/* Premium Ambient grid only */}
          <div className="absolute inset-0 pointer-events-none" style={{ 
            backgroundImage: "radial-gradient(rgba(255, 255, 255, 0.08) 1px, transparent 1px)", 
            backgroundSize: "32px 32px",
            maskImage: "linear-gradient(to bottom, rgba(0,0,0,1) 0%, rgba(0,0,0,0.1) 100%)",
            WebkitMaskImage: "linear-gradient(to bottom, rgba(0,0,0,1) 0%, rgba(0,0,0,0.1) 100%)"
          }} />

          {/* Interactive Content Canvas */}
          <div className={`relative ${showReviewDiagnostics ? "max-w-[860px]" : "max-w-[980px]"} mx-auto px-6 lg:px-10 py-10 pb-24 z-10 min-h-full`}>

            {!isGuidedMode && (
              <div className="flex items-center justify-between mb-8 pb-6 border-b border-border-default/25">
                <div>
                  <p className="text-[10px] font-bold uppercase tracking-widest text-text-5">Expert Mode</p>
                  <p className="text-lg font-bold text-text-1 mt-1">Full Intake Payload</p>
                </div>
                <div className="flex items-center gap-2">
                  <ModeToggle mode={intake.mode} onChange={m => { updateIntake({ mode: m }); if (m === "guided") setStep(0); }} />
                  <button type="button" onClick={handleClearAll} className="w-7 h-7 flex items-center justify-center rounded-md border border-border-default/40 bg-chip text-text-4 hover:bg-danger-bg hover:text-danger transition-all cursor-pointer">
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            )}

            {isGuidedMode && (
              <div className="lg:hidden flex items-center justify-between mb-8">
                <div>
                  <p className="text-[10px] font-bold uppercase tracking-widest text-text-5">Step {step + 1} of {STEPS.length}</p>
                  <p className="text-lg font-bold text-text-1 mt-0.5">{STEPS[step].label}</p>
                </div>
                <ModeToggle mode={intake.mode} onChange={m => { updateIntake({ mode: m }); if (m === "guided") setStep(0); }} />
              </div>
            )}

            {!isGuidedMode ? (
              <ExpertModeEditor intake={intake} onChange={patch => updateIntake(patch as Partial<IntakeV2>)} isSubmitting={launchPhase !== "idle"} onGenerate={handleGenerate} />
            ) : (
              <AnimatePresence mode="wait" initial={false}>
                <motion.div key={step}
                  variants={stepVariants} initial="enter" animate="center" exit="exit"
                  transition={{ duration: 0.25, ease: [0.22, 1, 0.36, 1] }}
                  style={{ willChange: "transform, opacity, filter" }}
                >
                  {/* Step hero */}
                  <div className="relative mb-8 overflow-hidden">
                    <span aria-hidden="true"
                      className="pointer-events-none select-none absolute -top-6 -left-3 text-[9rem] font-black leading-none text-accent"
                      style={{ opacity: 0.04 }}>
                      {String(step + 1).padStart(2, "0")}
                    </span>
                    <div className="relative z-10">
                      <p className="text-[10px] font-bold uppercase tracking-widest text-accent/60 mb-1.5">Step {step + 1} of {STEPS.length}</p>
                      <h1 className="text-2xl font-bold text-text-1 tracking-tight leading-snug">{STEPS[step].label}</h1>
                      <p className="text-sm text-text-4 mt-2 leading-relaxed max-w-md">{STEPS[step].why}</p>
                    </div>
                    <div className="mt-6 h-px bg-border-default/25 relative">
                      <motion.div className="absolute inset-y-0 left-0 rounded-full"
                        animate={{ width: `${((step + 1) / STEPS.length) * 100}%` }}
                        transition={{ duration: 0.5, ease: [0.22, 1, 0.36, 1] }}
                        style={{ backgroundColor: "var(--accent-solid)", height: 2, top: -0.5, boxShadow: "0 0 10px var(--btn-glow)" }}
                      />
                    </div>
                  </div>

                  {step === 0 && <StepNorthStar data={intake.north_star} onChange={ns => updateIntake({ north_star: { ...intake.north_star, ...ns } })} />}
                  {step === 1 && <StepDomain value={domain} onChange={handleDomainChange} />}
                  {step === 2 && <StepRoles data={intake.roles} domain={domain} onChange={roles => updateIntake({ roles })} />}
                  {step === 3 && <StepCapabilities data={intake.capabilities} domain={domain} onChange={capabilities => updateIntake({ capabilities })} />}
                  {step === 4 && <StepQualityConstraints data={intake.quality} domain={domain} onChange={quality => updateIntake({ quality })} />}
                  {step === 5 && <StepOutputMode data={intake.output} onChange={output => updateIntake({ output })} />}
                  {step === 6 && <StepReviewGenerate intake={intake} isSubmitting={launchPhase !== "idle"} onGenerate={handleGenerate} onJumpToStep={goToStep} />}
                </motion.div>
              </AnimatePresence>
            )}

            {isGuidedMode && (
              <div className="flex items-center justify-between mt-10 pt-5 border-t border-border-default/25">
                <button type="button" onClick={() => goToStep(step - 1)} disabled={isFirst}
                  className="flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium border border-border-default/40 bg-chip text-text-3 hover:bg-card hover:text-text-1 transition-all disabled:opacity-20 disabled:pointer-events-none cursor-pointer">
                  <ChevronLeft className="w-4 h-4" /> Back
                </button>
                <span className="hidden md:flex items-center gap-1.5 px-2.5 py-1 rounded-lg border border-white/[0.07] bg-white/[0.03] text-[10px] text-text-5 select-none">
                  <span className="text-[9px] font-mono text-text-5 border border-white/10 rounded px-1 py-px">⌘K</span>
                  Commands
                </span>
                {!isLast && (
                  <motion.button type="button" onClick={() => goToStep(step + 1)}
                    whileHover={{ scale: 1.02 }} whileTap={{ scale: 0.97 }}
                    className="flex items-center gap-1.5 px-5 py-2 rounded-lg text-sm font-semibold text-white bg-accent-solid cursor-pointer"
                    style={{ boxShadow: "0 0 20px var(--btn-glow)" }}>
                    {STEPS[step + 1].label} <ChevronRight className="w-4 h-4" />
                  </motion.button>
                )}
              </div>
            )}
          </div>
        </main>

        {/* RIGHT RAIL */}
        {showReviewDiagnostics && (
          <aside className={`hidden xl:flex flex-col w-64 shrink-0 sticky ${RAIL_TOP} ${RAIL_HEIGHT} bg-nav border-l border-border-default/25 overflow-y-auto`}>
            <ArchitecturalConsequences intake={intake} />
          </aside>
        )}
      </div>
    </div>
  );
}
