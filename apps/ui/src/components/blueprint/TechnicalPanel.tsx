// apps/ui/src/components/blueprint/TechnicalPanel.tsx
"use client";

import { useState } from "react";
import type { ReactNode } from "react";
import {
  Code2,
  Database,
  Monitor,
  ShieldCheck,
  ClipboardList,
  Rocket,
  ChevronDown,
  Info,
} from "lucide-react";
import { motion } from "framer-motion";
import type { DevPlan } from "@/types/blueprint";
import { ApiEndpointCard } from "./ApiEndpointCard";
import { DataModelCard } from "./DataModelCard";
import { UIContractCard } from "./UIContractCard";
import { NfrControlList } from "./NfrControlList";

interface Props {
  devPlan: DevPlan;
}

function SectionHeader({
  icon,
  title,
  count,
  open,
  onToggle,
}: {
  icon: ReactNode;
  title: string;
  count?: number;
  open: boolean;
  onToggle: () => void;
}) {
  return (
    <button
      onClick={onToggle}
      className={`w-full flex items-center justify-between py-3.5 px-5 rounded-xl transition-all shadow-sm ${
        open
          ? "bg-zinc-900/60 border border-white/10 text-zinc-200"
          : "bg-zinc-900/30 border border-white/5 hover:bg-zinc-800/40 hover:border-zinc-700/50 text-zinc-400"
      }`}
    >
      <div className="flex items-center gap-3.5">
        <span className={open ? "text-blue-400 drop-shadow-[0_0_8px_rgba(59,130,246,0.6)]" : "text-zinc-500"}>
          {icon}
        </span>
        <span className="font-black text-[11px] uppercase tracking-[0.2em]">{title}</span>
        {count !== undefined && (
          <span className={`text-[10px] font-black tracking-widest px-2.5 py-0.5 rounded-md ${
            open ? "bg-blue-500/20 text-blue-300 border border-blue-500/20" : "bg-zinc-800 border border-zinc-700/50 text-zinc-400"
          }`}>
            {count}
          </span>
        )}
      </div>
      <motion.div
        animate={{ rotate: open ? 180 : 0 }}
        transition={{ duration: 0.2 }}
      >
        <ChevronDown className={`w-4 h-4 ${open ? "text-blue-400" : "text-zinc-500"}`} />
      </motion.div>
    </button>
  );
}

export function TechnicalPanel({ devPlan }: Props) {
  const [openSections, setOpenSections] = useState<Record<string, boolean>>({
    api:       true,
    models:    true,
    contracts: false,
    nfr:       true,
    tasks:     false,
    deploy:    false,
  });

  const toggle = (key: string) =>
    setOpenSections((prev) => ({ ...prev, [key]: !prev[key] }));

  const endpoints   = devPlan.api_endpoints ?? [];
  const models      = devPlan.data_models ?? [];
  const contracts   = devPlan.ui_contracts ?? [];
  const nfrs        = devPlan.nfr_controls ?? [];
  const tasks       = devPlan.tasks ?? [];
  const archNotes   = devPlan.architecture_notes ?? [];
  const deployNotes = devPlan.deployment_notes ?? [];

  return (
    <div className="h-full flex flex-col overflow-hidden bg-zinc-950">
      {/* ── Panel header ── */}
      <div className="shrink-0 px-8 py-7 border-b border-white/5 shadow-md bg-zinc-900/40 backdrop-blur-xl relative z-10 transition-all">
        <div className="flex items-center gap-5">
          <div className="flex items-center justify-center w-14 h-14 rounded-2xl bg-blue-500/10 border border-blue-500/20 shadow-[0_0_20px_rgba(59,130,246,0.2),inset_0_1px_0_rgba(255,255,255,0.1)] relative group-hover:scale-105 transition-transform">
            <Code2 className="h-7 w-7 text-blue-400 drop-shadow-[0_0_8px_rgba(59,130,246,0.6)]" />
          </div>
          <div className="flex flex-col gap-0.5">
            <h2 className="text-[20px] font-black text-transparent bg-clip-text bg-gradient-to-r from-zinc-100 to-zinc-400 tracking-tight drop-shadow-sm">
              Engineering Specs
            </h2>
            <p className="text-[10px] font-bold uppercase tracking-[0.2em] text-zinc-500">
              {endpoints.length} Endpoints · {models.length} Models · {contracts.length} Contracts
            </p>
          </div>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto px-6 py-6 scrollbar-none">
        <div className="grid grid-cols-1 xl:grid-cols-[1fr_380px] gap-8 items-start">
          
          {/* ── LEFT COLUMN: Endpoints, Models, Tasks ── */}
          <div className="space-y-6">
            {/* API Endpoints */}
            <div>
              <SectionHeader
                icon={<Code2 className="h-4 w-4" />}
                title="API Endpoints"
                count={endpoints.length}
                open={openSections.api}
                onToggle={() => toggle("api")}
              />
              {openSections.api && (
                <div className="mt-3 space-y-3">
                  {endpoints.length === 0 ? (
                    <p className="text-[12px] font-medium text-zinc-600 py-3 uppercase tracking-widest text-center border-2 border-dashed border-white/5 rounded-xl bg-zinc-900/20">No endpoints defined.</p>
                  ) : (
                    endpoints.map((ep, i) => (
                      <ApiEndpointCard key={i} endpoint={ep} />
                    ))
                  )}
                </div>
              )}
            </div>

            {/* Data Models */}
            <div>
              <SectionHeader
                icon={<Database className="h-4 w-4" />}
                title="Data Models"
                count={models.length}
                open={openSections.models}
                onToggle={() => toggle("models")}
              />
              {openSections.models && (
                <div className="mt-3 space-y-3">
                  {models.length === 0 ? (
                    <p className="text-[12px] font-medium text-zinc-600 py-3 uppercase tracking-widest text-center border-2 border-dashed border-white/5 rounded-xl bg-zinc-900/20">No data models defined.</p>
                  ) : (
                    models.map((m, i) => (
                      <DataModelCard key={i} model={m} />
                    ))
                  )}
                </div>
              )}
            </div>

            {/* Dev Tasks */}
            <div>
              <SectionHeader
                icon={<ClipboardList className="h-4 w-4" />}
                title="Implementation Tasks"
                count={tasks.length}
                open={openSections.tasks}
                onToggle={() => toggle("tasks")}
              />
              {openSections.tasks && (
                <div className="mt-3">
                  {tasks.length === 0 ? (
                    <p className="text-[12px] font-medium text-zinc-600 py-3 uppercase tracking-widest text-center border-2 border-dashed border-white/5 rounded-xl bg-zinc-900/20">No tasks defined.</p>
                  ) : (
                    <div className="rounded-xl border border-white/5 bg-zinc-900/30 overflow-hidden shadow-sm">
                      <table className="w-full text-left">
                        <thead>
                          <tr className="border-b border-white/5 bg-zinc-900/60">
                            <th className="px-4 py-3 text-[10px] font-black uppercase tracking-widest text-zinc-500">ID</th>
                            <th className="px-4 py-3 text-[10px] font-black uppercase tracking-widest text-zinc-500">Title</th>
                            <th className="px-4 py-3 text-[10px] font-black uppercase tracking-widest text-zinc-500">Category</th>
                            <th className="px-4 py-3 text-[10px] font-black uppercase tracking-widest text-zinc-500">Stories</th>
                          </tr>
                        </thead>
                        <tbody>
                          {tasks.map((task) => (
                            <tr
                              key={task.id}
                              className="border-b border-white/5 last:border-0 hover:bg-zinc-800/40 transition-colors"
                            >
                              <td className="px-4 py-3 font-mono text-[11px] font-bold text-blue-400">
                                {task.id}
                              </td>
                              <td className="px-4 py-3 text-[12px] font-bold text-zinc-200">
                                {task.title}
                              </td>
                              <td className="px-4 py-3">
                                <span className="rounded-md bg-zinc-800/80 px-2 py-0.5 text-[10px] font-black tracking-widest text-zinc-400 uppercase border border-white/5">
                                  {task.category}
                                </span>
                              </td>
                              <td className="px-4 py-3 font-mono text-[10px] text-zinc-500">
                                {(task.story_ids ?? []).join(", ") || "—"}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* Deployment Notes */}
            <div>
              <SectionHeader
                icon={<Rocket className="h-4 w-4" />}
                title="Deployment Notes"
                count={deployNotes.length}
                open={openSections.deploy}
                onToggle={() => toggle("deploy")}
              />
              {openSections.deploy && (
                <div className="mt-3 bg-zinc-900/40 rounded-xl border border-white/5 p-4 shadow-sm space-y-2">
                  {deployNotes.length === 0 ? (
                    <p className="text-[12px] font-medium text-zinc-600 italic">No deployment notes.</p>
                  ) : (
                    deployNotes.map((note: string, i: number) => (
                      <div key={i} className="text-[12px] text-zinc-300 font-medium flex gap-2.5 leading-relaxed">
                        <Rocket className="h-3.5 w-3.5 mt-0.5 shrink-0 text-amber-500 opacity-80" />
                        <span>{note}</span>
                      </div>
                    ))
                  )}
                </div>
              )}
            </div>
          </div>

          {/* ── RIGHT COLUMN: Architecture, Contracts & Constraints ── */}
          <div className="space-y-6 lg:sticky lg:top-0">
            {/* Architecture Notes Briefing Widget */}
            {archNotes.length > 0 && (
              <div className="rounded-xl border border-blue-500/20 bg-blue-500/5 px-5 py-5 space-y-4 shadow-[inset_1px_1px_2px_rgba(255,255,255,0.02)]">
                <div className="flex items-center gap-2.5 text-blue-400">
                  <div className="p-1 rounded bg-blue-500/10 shadow-[0_0_8px_rgba(59,130,246,0.3)]">
                    <Info className="h-4 w-4" />
                  </div>
                  <span className="text-[11px] font-black uppercase tracking-[0.2em]">
                    Briefing Notes
                  </span>
                </div>
                <div className="space-y-2.5">
                  {archNotes.map((note: string, i: number) => (
                    <div key={i} className="flex gap-2.5 text-[12px] font-medium text-blue-200/80 leading-snug bg-zinc-900/60 p-3 rounded-lg border border-blue-500/10 shadow-inner">
                      <span className="shrink-0 text-blue-500 font-bold">•</span>
                      <span>{note}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* NFR Controls */}
            <div>
              <SectionHeader
                icon={<ShieldCheck className="h-4 w-4" />}
                title="NFR Controls"
                count={nfrs.length}
                open={openSections.nfr}
                onToggle={() => toggle("nfr")}
              />
              {openSections.nfr && (
                <div className="mt-3">
                  {nfrs.length === 0 ? (
                    <p className="text-[12px] font-medium text-zinc-600 py-3 uppercase tracking-widest text-center border-2 border-dashed border-white/5 rounded-xl bg-zinc-900/20">No constraints defined.</p>
                  ) : (
                    <NfrControlList controls={nfrs} />
                  )}
                </div>
              )}
            </div>

            {/* UI Contracts */}
            <div>
              <SectionHeader
                icon={<Monitor className="h-4 w-4" />}
                title="UI Contracts"
                count={contracts.length}
                open={openSections.contracts}
                onToggle={() => toggle("contracts")}
              />
              {openSections.contracts && (
                <div className="mt-3 space-y-3">
                  {contracts.length === 0 ? (
                    <p className="text-[12px] font-medium text-zinc-600 py-3 uppercase tracking-widest text-center border-2 border-dashed border-white/5 rounded-xl bg-zinc-900/20">No UI contracts defined.</p>
                  ) : (
                    contracts.map((c, i) => (
                      <UIContractCard key={i} contract={c} />
                    ))
                  )}
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
