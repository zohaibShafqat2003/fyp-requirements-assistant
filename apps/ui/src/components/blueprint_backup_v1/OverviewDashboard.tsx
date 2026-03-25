// apps/ui/src/components/blueprint/OverviewDashboard.tsx
"use client";

import { motion, Variants } from "framer-motion";
import { ClipboardList, Monitor, Code2, ShieldCheck, Activity } from "lucide-react";
import type { BlueprintData } from "@/types/blueprint";
import { QualityGauge } from "./QualityGauge";

interface Props {
  data: BlueprintData;
}

const containerVars: Variants = {
  hidden: { opacity: 0 },
  show: {
    opacity: 1,
    transition: { staggerChildren: 0.1 },
  },
};

const itemVars: Variants = {
  hidden: { opacity: 0, scale: 0.95, y: 10 },
  show: { opacity: 1, scale: 1, y: 0, transition: { type: "spring", stiffness: 200, damping: 20 } },
};

export function OverviewDashboard({ data }: Props) {
  const storyCount = data.stories.length;
  const screenCount = data.uiuxPack?.screens?.length ?? 0;
  const apiCount = data.devPlan?.api_endpoints?.length ?? 0;
  const qScore = data.qualityScore ?? 0;

  return (
    <motion.div
      variants={containerVars}
      initial="hidden"
      animate="show"
      className="h-full overflow-y-auto bg-slate-950 p-8 space-y-8"
    >
      {/* Header */}
      <motion.div variants={itemVars}>
        <h2 className="text-2xl font-bold text-slate-100 tracking-tight">Command Center</h2>
        <p className="text-sm text-slate-400 mt-1">High-level overview of the generated blueprint.</p>
      </motion.div>

      {/* Top metrics row */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          { label: "User Stories", value: storyCount, icon: ClipboardList, color: "text-indigo-400", bg: "bg-indigo-500/10", border: "border-indigo-500/20" },
          { label: "Screens", value: screenCount, icon: Monitor, color: "text-violet-400", bg: "bg-violet-500/10", border: "border-violet-500/20" },
          { label: "API Endpoints", value: apiCount, icon: Code2, color: "text-teal-400", bg: "bg-teal-500/10", border: "border-teal-500/20" },
          { label: "Artifacts Built", value: data.artifacts.length, icon: ShieldCheck, color: "text-amber-400", bg: "bg-amber-500/10", border: "border-amber-500/20" },
        ].map((m, i) => (
          <motion.div
            key={i}
            variants={itemVars}
            className={`rounded-2xl border ${m.border} ${m.bg} p-5 flex flex-col justify-between h-32 relative overflow-hidden group`}
          >
            <div className="flex justify-between items-start">
              <span className="text-sm font-semibold text-slate-400">{m.label}</span>
              <m.icon className={`w-5 h-5 ${m.color} opacity-80 group-hover:opacity-100 transition-opacity`} />
            </div>
            <div className="text-3xl font-bold text-slate-100 tracking-tight">
              {m.value}
            </div>
          </motion.div>
        ))}
      </div>

      {/* Center panel: Quality & Health */}
      <motion.div variants={itemVars} className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-1 rounded-2xl border border-slate-800 bg-slate-900/50 p-6 flex flex-col items-center justify-center text-center">
          <QualityGauge score={qScore} size={140} />
          <h3 className="mt-4 text-base font-semibold text-slate-200">System Health</h3>
          <p className="text-xs text-slate-500 mt-1 max-w-[200px]">
            Overall alignment and quality across UI, APIs, and business rules.
          </p>
        </div>

        <div className="lg:col-span-2 rounded-2xl border border-slate-800 bg-slate-900/50 p-6 flex flex-col">
          <div className="flex items-center gap-2 mb-4">
            <Activity className="w-5 h-5 text-indigo-400" />
            <h3 className="text-base font-semibold text-slate-200">Pipeline Execution</h3>
          </div>
          <p className="text-xs text-slate-400 leading-relaxed mb-6 max-w-lg">
            The Blueprint engine generated this specification in {data.iterNo} iteration{data.iterNo !== 1 ? "s" : ""}.
            A multi-agent swarm analyzed the input brief, synthesized user journeys, generated the data model, and evaluated quality criteria before assembling the final outputs.
          </p>
          <div className="mt-auto grid grid-cols-3 gap-3">
            <div className="rounded-lg bg-slate-950/50 border border-slate-800/80 p-3">
              <span className="block text-[10px] uppercase tracking-widest text-slate-500 font-bold mb-1">Status</span>
              <span className="text-sm font-semibold text-emerald-400 flex items-center gap-1.5"><span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" /> Complete</span>
            </div>
            <div className="rounded-lg bg-slate-950/50 border border-slate-800/80 p-3">
              <span className="block text-[10px] uppercase tracking-widest text-slate-500 font-bold mb-1">Domain</span>
              <span className="text-sm font-medium text-slate-300 truncate max-w-full block">{data.meta.domain || "Generic"}</span>
            </div>
            <div className="rounded-lg bg-slate-950/50 border border-slate-800/80 p-3">
              <span className="block text-[10px] uppercase tracking-widest text-slate-500 font-bold mb-1">Total Artifacts</span>
              <span className="text-sm font-semibold text-slate-300">{data.artifacts.length} Files</span>
            </div>
          </div>
        </div>
      </motion.div>
    </motion.div>
  );
}
