// apps/ui/src/components/blueprint/OverviewDashboard.tsx
"use client";

import { useState, useEffect, useRef } from "react";
import { motion, Variants, animate } from "framer-motion";
import { 
  ClipboardList, Monitor, Code2, GitBranch,
  Zap, Package, Activity, TrendingUp, Network,
  ShieldAlert, CheckCircle2, Server, Cpu,
  ChevronDown, ChevronUp, BarChart3, Layers,
  ArrowRight, FlaskConical, Sparkles, LayoutGrid, Copy
} from "lucide-react";
import type { BlueprintData } from "@/types/blueprint";
import { QualityGauge } from "./QualityGauge";
import { getDomainConfig } from "@/lib/domainConfig";
import type { ModuleId } from "@/types/blueprint";

interface Props { 
  data: BlueprintData; 
  onSelectModule?: (m: ModuleId) => void;
}

const containerVars: Variants = {
  hidden: { opacity: 0 },
  show: { opacity: 1, transition: { staggerChildren: 0.05, delayChildren: 0.1 } },
};
const itemVars: Variants = {
  hidden: { opacity: 0, y: 16 },
  show: { opacity: 1, y: 0, transition: { type: "spring", stiffness: 320, damping: 28 } },
};

// NFR risk color mapping
const NFR_COLOR: Record<string, { bg: string; text: string; border: string; dot: string }> = {
  security:        { bg: "bg-rose-500/10",    text: "text-rose-300",    border: "border-rose-500/25",    dot: "bg-rose-500" },
  performance:     { bg: "bg-amber-500/10",   text: "text-amber-300",   border: "border-amber-500/25",   dot: "bg-amber-500" },
  audit:           { bg: "bg-blue-500/10",    text: "text-blue-300",    border: "border-blue-500/25",    dot: "bg-blue-500" },
  error_handling:  { bg: "bg-orange-500/10",  text: "text-orange-300",  border: "border-orange-500/25",  dot: "bg-orange-500" },
  data_protection: { bg: "bg-emerald-400/10",  text: "text-violet-300",  border: "border-emerald-400/25",  dot: "bg-emerald-400" },
  concurrency:     { bg: "bg-teal-500/10",    text: "text-teal-300",    border: "border-teal-500/25",    dot: "bg-teal-500" },
  compliance:      { bg: "bg-emerald-500/10", text: "text-emerald-300", border: "border-emerald-500/25", dot: "bg-emerald-500" },
  secrets_management: { bg: "bg-purple-500/10", text: "text-purple-300", border: "border-purple-500/25", dot: "bg-purple-500" },
  default:         { bg: "bg-zinc-500/10",   text: "text-zinc-400",   border: "border-zinc-500/25",   dot: "bg-zinc-500" },
};

function getNfrColor(category: string) {
  return NFR_COLOR[category.toLowerCase().replace(/ /g, "_")] ?? NFR_COLOR.default;
}

const PERSONA_COLORS = [
  "from-blue-400 to-emerald-400",
  "from-teal-500 to-emerald-500",
  "from-amber-500 to-orange-500",
  "from-rose-500 to-pink-500",
  "from-blue-500 to-blue-500",
  "from-fuchsia-500 to-purple-500",
];

/** Normalize a quality score that might be 0-1 float OR 0-100 int */
function normalizeScore(raw: number): number {
  if (raw <= 1.0) return Math.round(raw * 100);
  return Math.round(raw);
}

function AnimatedNumber({ value }: { value: number }) {
  const nodeRef = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    const node = nodeRef.current;
    if (!node) return;
    const controls = animate(0, value, {
      duration: 1.2,
      type: "spring",
      stiffness: 70,
      damping: 15,
      onUpdate(v) { node.textContent = Math.round(v).toLocaleString(); }
    });
    return () => controls.stop();
  }, [value]);
  return <span ref={nodeRef}>{value.toLocaleString()}</span>;
}

function CopyableRunId({ runId }: { runId: string }) {
  const [expanded, setExpanded] = useState(false);
  const [copied, setCopied] = useState(false);

  return (
    <button
      onClick={() => {
        setExpanded(true);
        navigator.clipboard.writeText(runId);
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
      }}
      className="flex items-center gap-1.5 text-[11px] font-mono text-zinc-500 hover:text-zinc-300 transition-colors cursor-pointer bg-zinc-900/40 border border-zinc-800/60 px-2 py-1 rounded-md group"
      title="Click to copy full Run ID"
    >
      <span>Run</span>
      <motion.code 
        layout
        className="text-blue-400/90 group-hover:text-blue-300 transition-colors"
      >
        {expanded ? runId : `${runId.slice(0, 10)}â€¦`}
      </motion.code>
      {copied ? <CheckCircle2 className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3 opacity-0 group-hover:opacity-100 transition-opacity" />}
    </button>
  );
}

export function OverviewDashboard({ data, onSelectModule }: Props) {
  const storyCount    = data.stories.length;
  const screenCount   = data.uiuxPack?.screens?.length ?? 0;
  const apiCount      = data.devPlan?.api_endpoints?.length ?? 0;
  const taskCount     = data.devPlan?.tasks?.length ?? 0;
  const dmCount       = data.devPlan?.data_models?.length ?? 0;
  const artifactCount = data.artifacts.length;
  const rawScore      = data.qualityScore ?? 0;
  const qPct          = normalizeScore(rawScore);  // Always 0-100
  const domain        = data.meta.domain || "Generic";
  const domainConfig  = getDomainConfig(data.meta.domain || undefined);
  const domainLabel   = domainConfig ? `${domainConfig.emoji} ${domainConfig.label}` : domain.toUpperCase();
  const iters         = data.iterNo;
  
  const projectTitle = (data.brief?.title as string | undefined) ?? (data.meta.domain ? `${data.meta.domain} System` : "Blueprint Command Center");

  const journeys = Array.from(new Set(data.stories.map(s => s.journey).filter(Boolean)));
  const personas  = Array.from(new Set(data.stories.map(s => s.persona).filter(Boolean)));
  const nfrs      = data.devPlan?.nfr_controls ?? [];
  const totalNfrControls = nfrs.reduce((a, n) => a + (n.controls?.length ?? 0), 0);

  const [journeysExpanded, setJourneysExpanded] = useState(false);
  const visibleJourneys = journeysExpanded ? journeys : journeys.slice(0, 5);

  const healthStatus =
    qPct >= 80 ? { label: "Production Ready", color: "text-emerald-400", bg: "bg-emerald-500/10 border-emerald-500/30",  glowColor: "rgba(52,211,153,0.25)", barColors: "from-emerald-500 to-teal-400" } :
    qPct >= 60 ? { label: "Needs Review",      color: "text-amber-400",   bg: "bg-amber-500/10 border-amber-500/30",    glowColor: "rgba(245,158,11,0.25)", barColors: "from-amber-500 to-yellow-400" } :
                 { label: "Action Required",   color: "text-rose-400",    bg: "bg-rose-500/10 border-rose-500/30",      glowColor: "rgba(239,68,68,0.25)",  barColors: "from-rose-500 to-red-400" };  // Metric card definitions — Zinc/Blue premium palette (clickable)
  const metrics: Array<{ label: string, value: number, icon: any, leftBorder: string, iconColor: string, moduleId: ModuleId }> = [
    { label: "User Stories",  value: storyCount,    icon: ClipboardList, leftBorder: "border-l-blue-400",    iconColor: "text-blue-400/60", moduleId: "stories" },
    { label: "UI Screens",    value: screenCount,   icon: Monitor,       leftBorder: "border-l-blue-400",    iconColor: "text-blue-400/60", moduleId: "uiux" },
    { label: "API Endpoints", value: apiCount,      icon: Code2,         leftBorder: "border-l-emerald-400", iconColor: "text-emerald-400/60", moduleId: "technical" },
    { label: "Data Models",   value: dmCount,       icon: GitBranch,     leftBorder: "border-l-emerald-400", iconColor: "text-emerald-400/60", moduleId: "technical" },
    { label: "Dev Tasks",     value: taskCount,     icon: Zap,           leftBorder: "border-l-amber-400",   iconColor: "text-amber-400/60", moduleId: "technical" },
    { label: "Artifacts",     value: artifactCount, icon: Package,       leftBorder: "border-l-amber-400",   iconColor: "text-amber-400/60", moduleId: "artifacts" },
  ];

  return (
    <motion.div
      variants={containerVars}
      initial="hidden"
      animate="show"
      className="bg-zinc-950 relative"
    >
      {/* Ultra-subtle CSS Dot Grid */}
      <div className="absolute inset-0 pointer-events-none" style={{ 
        backgroundImage: "radial-gradient(circle, rgba(255,255,255,0.02) 1px, transparent 1px)", 
        backgroundSize: "24px 24px",
      }} />
      <div className="max-w-[1440px] mx-auto px-8 pt-8 pb-32 space-y-5">

        {/* â€” HERO HEADER â€” */}
        <motion.div variants={itemVars}>
          <div className="relative rounded-2xl overflow-hidden border border-zinc-800/50 bg-zinc-900/50 backdrop-blur-sm px-8 py-6 shadow-[0_1px_0_rgba(255,255,255,0.04)]">
            {/* Top gradient bar + Glow halo underneath */}
            <div className="absolute top-0 left-0 right-0 h-[2px] bg-gradient-to-r from-blue-400 via-blue-500 to-emerald-400 opacity-80" 
                 style={{ boxShadow: "0 1px 20px rgba(59,130,246,0.15)" }} />
            {/* Background shimmer */}
            <div className="absolute inset-0 bg-gradient-to-r from-blue-400/[0.03] via-transparent to-transparent pointer-events-none" />

            <div className="relative z-10 flex flex-col md:flex-row md:items-start justify-between gap-6">
              <div>
                <div className="flex items-center gap-2.5 mb-3.5">
                  <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-blue-500/10 border border-blue-500/20">
                    <span className="text-[9px] font-black uppercase tracking-[0.2em] text-blue-400">AIMARES</span>
                  </div>
                  <span className="text-zinc-700 font-black">&rsaquo;</span>
                  <span className="text-[10px] font-black uppercase tracking-[0.2em] text-zinc-400">{domainLabel}</span>
                </div>
                {/* Title */}
                <h2 className="text-[28px] font-black text-white tracking-tight leading-none drop-shadow-sm">
                  {projectTitle}
                </h2>
                <p className="text-[13px] text-zinc-500 mt-2 flex items-center gap-1.5">
                  <Sparkles className="w-3 h-3 text-blue-500" />
                  <span className="text-blue-400 font-bold">
                    {iters} iteration{iters !== 1 ? "s" : ""}
                  </span>{" "}
                  &middot; <AnimatedNumber value={storyCount + screenCount + apiCount} /> total specs
                </p>
              </div>

              {/* Right: status â€” generation badge only, no duplicate health label */}
              <div className="flex flex-col items-end gap-2 shrink-0">
                <div className="flex items-center gap-2 bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 text-[11px] font-bold px-3 py-1.5 rounded-full">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse shrink-0" />
                  Generation Complete
                </div>
                <div className="flex items-center justify-end">
                  <CopyableRunId runId={data.meta.run_id} />
                </div>
              </div>
            </div>
          </div>
        </motion.div>

        {/* —— METRIC CARDS (6 bento) —— */}
        <motion.div variants={itemVars} className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">
          {metrics.map((m) => {
            const Icon = m.icon;
            return (
              <motion.button
                key={m.label}
                onClick={() => onSelectModule?.(m.moduleId)}
                whileHover={{ y: -4, transition: { duration: 0.2 } }}
                className={`group relative flex flex-col justify-between h-[104px] px-5 py-4 rounded-xl bg-zinc-900/40 backdrop-blur-xl border border-white/5 border-l-2 shadow-lg hover:shadow-2xl hover:bg-zinc-800/60 hover:border-white/10 transition-all duration-300 ${m.leftBorder} text-left overflow-hidden ring-1 ring-inset ring-white/5 cursor-pointer`}
              >
                {/* Subtle inner gradient & glow */}
                <div className="absolute inset-0 bg-gradient-to-br from-white/[0.04] to-transparent pointer-events-none rounded-xl" />
                <div className="absolute -inset-1 opacity-0 group-hover:opacity-20 transition-opacity duration-300 pointer-events-none bg-gradient-to-r from-blue-500/0 via-white to-emerald-500/0 blur-xl" />
                
                {/* Top row */}
                <div className="flex items-start justify-between gap-1 relative z-10 w-full">
                  <span className="text-[10px] font-black uppercase tracking-[0.15em] text-zinc-400 leading-tight group-hover:text-zinc-200 transition-colors">{m.label}</span>
                  <div className="relative">
                     <Icon className={`w-4 h-4 shrink-0 transition-transform duration-300 group-hover:scale-110 drop-shadow-md ${m.iconColor}`} />
                  </div>
                </div>
                {/* Value - Animated CountUp */}
                <div className="relative z-10 text-[36px] font-black text-transparent bg-clip-text bg-gradient-to-b from-white to-zinc-400 tracking-tight tabular-nums leading-none">
                  <AnimatedNumber value={m.value} />
                </div>
              </motion.button>
            );
          })}
        </motion.div>

        {/* Ã¢â€â‚¬Ã¢â€â‚¬ MAIN CONTENT ROW Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬ */}
        <motion.div variants={itemVars} className="grid grid-cols-1 lg:grid-cols-5 gap-5">

          {/* Quality Card */}
          <div className="lg:col-span-2 rounded-2xl border border-zinc-800/50 bg-zinc-900/60 backdrop-blur-sm p-6 flex flex-col shadow-[inset_0_1px_0_rgba(255,255,255,0.04)]">
            {/* Header */}
            <div className="flex items-center justify-between mb-5">
              <div className="flex items-center gap-2">
                <div className="w-6 h-6 rounded-lg bg-zinc-800 border border-zinc-700/50 flex items-center justify-center">
                  <BarChart3 className="w-3.5 h-3.5 text-zinc-500" />
                </div>
                <span className="text-[10px] font-black uppercase tracking-[0.18em] text-zinc-500">Quality Score</span>
              </div>
              <span className={`text-[10px] font-black px-2 py-0.5 rounded-full border ${healthStatus.bg} ${healthStatus.color}`}>
                {healthStatus.label}
              </span>
            </div>

            {/* Ring Ã¢â‚¬â€ centered */}
            <div className="flex justify-center my-2">
              <div className="relative" style={{ filter: `drop-shadow(0 0 18px ${healthStatus.glowColor})` }}>
                <QualityGauge score={rawScore} size={164} />
              </div>
            </div>

            {/* Progress bar Ã¢â‚¬â€ simplified single-line benchmark */}
            <div className="mt-5 space-y-2">
              <div className="flex items-center justify-between text-[11px]">
                <span className="text-zinc-500">Specification Coherence</span>
                <span className={`font-black tabular-nums ${healthStatus.color}`}>
                  {qPct}% <span className="text-zinc-600 font-medium">/ 80% target</span>
                </span>
              </div>
              {/* Track with target marker at 80% */}
              <div className="relative h-2 rounded-full bg-zinc-800/80 overflow-hidden">
                {/* target reference line */}
                <div className="absolute top-0 bottom-0 w-[1.5px] bg-emerald-500/40" style={{ left: "80%" }} />
                <motion.div
                  initial={{ width: 0 }}
                  animate={{ width: `${qPct}%` }}
                  transition={{ duration: 1.4, ease: "easeOut", delay: 0.3 }}
                  className={`h-full rounded-full bg-gradient-to-r ${healthStatus.barColors}`}
                />
              </div>
              <div className="flex items-center justify-between text-[9px] text-zinc-700">
                <span className="font-mono">0%</span>
                <span className="font-mono text-emerald-600/60">Target 80%</span>
                <span className="font-mono">100%</span>
              </div>
            </div>
          </div>

          {/* Pipeline Panel - Slate-950 palette (unified) */}
          <div className="lg:col-span-3 rounded-2xl border border-zinc-800/50 bg-zinc-950 backdrop-blur-sm overflow-hidden flex flex-col shadow-[inset_0_1px_0_rgba(255,255,255,0.03)]">
            {/* Terminal titlebar */}
            <div className="flex items-center justify-between px-4 py-2.5 bg-zinc-900/80 border-b border-zinc-800/50">
              <div className="flex gap-1.5">
                <div className="w-2.5 h-2.5 rounded-full bg-rose-500/70" />
                <div className="w-2.5 h-2.5 rounded-full bg-amber-500/70" />
                <div className="w-2.5 h-2.5 rounded-full bg-emerald-500/70" />
              </div>
              <span className="text-[9px] font-mono text-zinc-600 uppercase tracking-[0.2em] font-bold">Pipeline Execution Log</span>
              <div className="w-12" />
            </div>

            {/* Terminal body */}
            <div className="flex-1 p-5 space-y-5">
              {/* Log lines */}
              <div className="font-mono text-[13px] leading-relaxed border-l-2 border-blue-400/25 pl-3 space-y-1">
                <div>
                  <span className="text-blue-400/80">&rsaquo;</span>
                  <span className="text-zinc-500"> Blueprint engine generated specification in </span>
                  <span className="text-blue-200 font-bold">{iters} iteration{iters !== 1 ? "s" : ""}</span>
                  <span className="text-zinc-500">.</span>
                </div>
                <div>
                  <span className="text-blue-400/80">&rsaquo;</span>
                  <span className="text-zinc-500"> Multi-agent swarm synthesized user journeys, built the data model, and validated quality before assembling output artifacts.</span>
                </div>
              </div>

              {/* Stats bento */}
              <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
                {[
                  { icon: CheckCircle2, label: "Status",     val: data.meta.status === "complete" ? "Completed" : (data.meta.status ? data.meta.status.charAt(0).toUpperCase() + data.meta.status.slice(1) : "Completed"), color: "text-emerald-400", pulse: true },
                  { icon: Server,       label: "Domain",     val: domain,              color: "text-zinc-200", pulse: false },
                  { icon: Layers,       label: "Artifacts",  val: `${artifactCount}`,  color: "text-amber-400", pulse: false },
                  { icon: Cpu,          label: "Iterations", val: `${iters}x`,         color: "text-blue-400", pulse: false },
                ].map(s => {
                  const Icon2 = s.icon;
                  return (
                    <div key={s.label} className="flex flex-col gap-2 bg-zinc-900/40 border border-white/5 rounded-xl p-3.5 hover:bg-zinc-800/60 transition-colors">
                      <div className="flex items-center gap-2">
                        <div className="p-1 rounded-md bg-white/5 border border-white/10">
                          <Icon2 className="w-3.5 h-3.5 text-zinc-400" />
                        </div>
                        <span className="text-[9px] font-black uppercase tracking-[0.15em] text-zinc-500">{s.label}</span>
                      </div>
                      <div className={`flex items-center gap-1.5 text-[15px] font-black tracking-tight ${s.color}`}>
                        {s.pulse && <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse shrink-0" />}
                        {s.val}
                      </div>
                    </div>
                  );
                })}
              </div>

              {/* Deliverable distribution bar */}
              <div className="space-y-2">
                <div className="flex items-center justify-between text-[9px]">
                  <span className="text-zinc-700 font-mono uppercase tracking-[0.2em]">Deliverable Index</span>
                  <span className="text-zinc-600 font-mono">{(storyCount + screenCount + apiCount).toLocaleString()} specs</span>
                </div>
                <div className="flex h-1.5 rounded-full overflow-hidden gap-[2px] bg-zinc-900">
                  {[
                    { count: storyCount,  color: "bg-blue-400" },
                    { count: screenCount, color: "bg-emerald-400" },
                    { count: apiCount,    color: "bg-teal-500" },
                  ].map((bar, i) => {
                    const total = (storyCount + screenCount + apiCount) || 1;
                    return (
                      <motion.div
                        key={i}
                        initial={{ width: 0 }}
                        animate={{ width: `${(bar.count / total) * 100}%` }}
                        transition={{ duration: 1, ease: "easeOut", delay: 0.4 + i * 0.12 }}
                        className={`h-full ${bar.color} first:rounded-l-full last:rounded-r-full`}
                      />
                    );
                  })}
                </div>
                <div className="flex items-center gap-4">
                  {[
                    { label: "Stories", count: storyCount,  color: "bg-blue-400" },
                    { label: "Screens", count: screenCount, color: "bg-emerald-400" },
                    { label: "APIs",    count: apiCount,    color: "bg-teal-500" },
                  ].map(l => (
                    <div key={l.label} className="flex items-center gap-1.5">
                      <span className={`w-1.5 h-1.5 rounded-full ${l.color}`} />
                      <span className="text-[9px] text-zinc-600 font-mono">{l.label} ({l.count})</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </motion.div>


        {/* —— SECTION DIVIDER —— */}
        <motion.div variants={itemVars} className="flex items-center gap-4 py-8 relative">
          <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
            <div className="w-1/3 h-12 bg-blue-500/10 blur-3xl rounded-full" />
          </div>
          <div className="flex-1 h-px bg-gradient-to-r from-transparent via-zinc-800/80 to-transparent" />
          <div className="relative z-10 bg-blue-500/10 border border-blue-500/20 text-blue-400 px-5 py-1.5 rounded-full text-[10px] tracking-[0.25em] font-black uppercase shadow-[0_0_15px_rgba(59,130,246,0.15)] ring-1 ring-blue-500/10">
            Detailed Breakdown
          </div>
          <div className="flex-1 h-px bg-gradient-to-r from-transparent via-zinc-800/80 to-transparent" />
        </motion.div>

        {/* —— BOTTOM ROW —— */}
        <motion.div variants={itemVars} className="grid grid-cols-1 md:grid-cols-2 gap-5">

          {/* User Journeys */}
          <div className="rounded-2xl border border-white/5 bg-zinc-900/40 backdrop-blur-xl p-5 shadow-[inset_0_1px_0_rgba(255,255,255,0.05),0_8px_32px_rgba(0,0,0,0.4)] transition-all duration-300 hover:bg-zinc-900/50">
            <div className="flex items-center gap-3 mb-6">
              <div className="w-8 h-8 rounded-xl bg-emerald-400/10 border border-emerald-400/20 flex items-center justify-center shadow-[inset_0_1px_0_rgba(52,211,153,0.2)]">
                <TrendingUp className="w-4 h-4 text-emerald-400" />
              </div>
              <h4 className="text-[12px] font-black text-zinc-100 uppercase tracking-[0.15em]">User Journeys</h4>
              <span className="ml-auto text-[10px] text-emerald-300 font-bold bg-emerald-400/10 border border-emerald-400/20 px-2 py-0.5 rounded-md shadow-sm">{journeys.length}</span>
            </div>

            <div className="space-y-2">
              {visibleJourneys.map(j => (
                <div key={j} className="flex items-center gap-3 px-4 py-3 rounded-xl bg-zinc-950/60 border border-white/5 hover:border-emerald-500/30 hover:bg-zinc-800/80 hover:translate-x-1 hover:shadow-lg transition-all duration-300 cursor-default group">
                  <div className="w-5 h-5 rounded-full bg-emerald-500/10 flex items-center justify-center group-hover:bg-emerald-500/20 transition-colors">
                    <ArrowRight className="w-3 h-3 text-emerald-500/50 group-hover:text-emerald-400 transition-colors shrink-0" />
                  </div>
                  <span className="text-[12px] text-zinc-400 group-hover:text-zinc-100 font-medium transition-colors capitalize truncate drop-shadow-sm">
                    {j?.replace(/_/g, " ")}
                  </span>
                </div>
              ))}
            </div>

            {journeys.length > 5 && (
              <button
                onClick={() => setJourneysExpanded(e => !e)}
                className="mt-4 w-full flex items-center justify-center gap-1.5 text-[11px] font-bold text-emerald-400/80 hover:text-emerald-300 transition-colors py-2 rounded-xl border border-dashed border-emerald-500/20 hover:border-emerald-500/40 hover:bg-emerald-400/5"
              >
                {journeysExpanded
                  ? <><ChevronUp className="w-3 h-3" /> Collapse</>
                  : <><ChevronDown className="w-3 h-3" /> Show {journeys.length - 5} more</>
                }
              </button>
            )}
          </div>

          {/* Personas */}
          <div className="rounded-2xl border border-white/5 bg-zinc-900/40 backdrop-blur-xl p-5 shadow-[inset_0_1px_0_rgba(255,255,255,0.05),0_8px_32px_rgba(0,0,0,0.4)] transition-all duration-300 hover:bg-zinc-900/50">
            <div className="flex items-center gap-3 mb-6">
              <div className="w-8 h-8 rounded-xl bg-teal-500/10 border border-teal-500/20 flex items-center justify-center shadow-[inset_0_1px_0_rgba(45,212,191,0.2)]">
                <Network className="w-4 h-4 text-teal-400" />
              </div>
              <h4 className="text-[12px] font-black text-zinc-100 uppercase tracking-[0.15em]">Personas</h4>
              <span className="ml-auto text-[10px] text-teal-400 font-bold bg-teal-500/10 border border-teal-500/20 px-2 py-0.5 rounded-md shadow-sm">{personas.length}</span>
            </div>

            <div className="flex flex-wrap gap-3">
              {personas.map((p, i) => {
                // Robust initials
                const words = p.split(/[\s_]+/).filter(Boolean);
                const initials = words.length >= 2
                  ? (words[0][0] + words[1][0]).toUpperCase()
                  : p.slice(0, 2).toUpperCase();
                const gradClass = PERSONA_COLORS[i % PERSONA_COLORS.length];
                return (
                  <div key={p} className="flex items-center gap-2.5 px-3 py-2 rounded-full bg-zinc-950/60 border border-white/5 hover:border-teal-500/30 hover:bg-zinc-800/80 transition-all shadow-sm cursor-default group">
                    <div className={`w-6 h-6 rounded-full bg-gradient-to-br ${gradClass} flex items-center justify-center shrink-0 ring-2 ring-zinc-900 group-hover:ring-teal-500/30 transition-all`}>
                      <span className="text-[9px] font-black text-white drop-shadow-md">{initials}</span>
                    </div>
                    <span className="text-[12px] font-medium text-zinc-300 group-hover:text-white transition-colors whitespace-nowrap pr-2">{p}</span>
                  </div>
                );
              })}
              {personas.length === 0 && <p className="text-[12px] text-zinc-500 italic">No personas extracted</p>}
            </div>
          </div>

        </motion.div>

      </div>
    </motion.div>
  );
}
