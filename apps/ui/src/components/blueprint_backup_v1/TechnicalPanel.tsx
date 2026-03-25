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
  ChevronRight,
  Info,
} from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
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
      className={`w-full flex items-center justify-between py-3 px-4 rounded-xl transition-all ${
        open
          ? "bg-indigo-500/10 border border-indigo-500/20 text-indigo-300"
          : "bg-slate-900/40 border border-slate-800/80 hover:bg-slate-800/60 hover:border-slate-700 text-slate-400"
      }`}
    >
      <div className="flex items-center gap-3">
        <span className={open ? "text-indigo-400" : "text-slate-500"}>
          {icon}
        </span>
        <span className="font-bold text-sm uppercase tracking-widest">{title}</span>
        {count !== undefined && (
          <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
            open ? "bg-indigo-500/20 text-indigo-300" : "bg-slate-800 text-slate-400"
          }`}>
            {count}
          </span>
        )}
      </div>
      <motion.div
        animate={{ rotate: open ? 180 : 0 }}
        transition={{ duration: 0.2 }}
      >
        <ChevronDown className={`w-4 h-4 ${open ? "text-indigo-400" : "text-slate-500"}`} />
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

  const endpoints  = devPlan.api_endpoints ?? [];
  const models     = devPlan.data_models ?? [];
  const contracts  = devPlan.ui_contracts ?? [];
  const nfrs       = devPlan.nfr_controls ?? [];
  const tasks      = devPlan.tasks ?? [];
  const archNotes  = devPlan.architecture_notes ?? [];
  const deployNotes = devPlan.deployment_notes ?? [];

  return (
    <div className="h-full overflow-y-auto px-6 py-5 space-y-6">
      {/* Panel header */}
      <div className="flex items-center gap-3">
        <Code2 className="h-5 w-5 text-violet-400 shrink-0" />
        <div>
          <h2 className="text-base font-bold text-slate-100">
            Technical Specifications
          </h2>
          <p className="text-xs text-slate-500">
            {endpoints.length} endpoints · {models.length} models · {tasks.length} tasks
          </p>
        </div>
      </div>

      {/* Architecture Notes */}
      {archNotes.length > 0 && (
        <div className="rounded-lg border border-sky-500/20 bg-sky-500/5 px-4 py-3 space-y-1.5">
          <div className="flex items-center gap-2 text-sky-400">
            <Info className="h-4 w-4" />
            <span className="text-xs font-semibold uppercase tracking-wide">
              Architecture Notes
            </span>
          </div>
          <ul className="space-y-1">
            {archNotes.map((note: string, i: number) => (
              <li key={i} className="text-xs text-sky-300/80 leading-relaxed">
                • {note}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* ── API Endpoints ── */}
      <div>
        <SectionHeader
          icon={<Code2 className="h-4 w-4" />}
          title="API Endpoints"
          count={endpoints.length}
          open={openSections.api}
          onToggle={() => toggle("api")}
        />
        {openSections.api && (
          <div className="mt-2 space-y-2">
            {endpoints.length === 0 ? (
              <p className="text-xs text-slate-500 py-2">No endpoints defined.</p>
            ) : (
              endpoints.map((ep, i) => (
                <ApiEndpointCard key={i} endpoint={ep} />
              ))
            )}
          </div>
        )}
      </div>

      <div className="border-t border-slate-800" />

      {/* ── Data Models ── */}
      <div>
        <SectionHeader
          icon={<Database className="h-4 w-4" />}
          title="Data Models"
          count={models.length}
          open={openSections.models}
          onToggle={() => toggle("models")}
        />
        {openSections.models && (
          <div className="mt-2 space-y-2">
            {models.length === 0 ? (
              <p className="text-xs text-slate-500 py-2">No data models defined.</p>
            ) : (
              models.map((m, i) => (
                <DataModelCard key={i} model={m} />
              ))
            )}
          </div>
        )}
      </div>

      <div className="border-t border-slate-800" />

      {/* ── UI Contracts ── */}
      <div>
        <SectionHeader
          icon={<Monitor className="h-4 w-4" />}
          title="UI Contracts"
          count={contracts.length}
          open={openSections.contracts}
          onToggle={() => toggle("contracts")}
        />
        {openSections.contracts && (
          <div className="mt-2 space-y-2">
            {contracts.length === 0 ? (
              <p className="text-xs text-slate-500 py-2">No UI contracts defined.</p>
            ) : (
              contracts.map((c, i) => (
                <UIContractCard key={i} contract={c} />
              ))
            )}
          </div>
        )}
      </div>

      <div className="border-t border-slate-800" />

      {/* ── NFR Controls ── */}
      <div>
        <SectionHeader
          icon={<ShieldCheck className="h-4 w-4" />}
          title="NFR Controls"
          count={nfrs.length}
          open={openSections.nfr}
          onToggle={() => toggle("nfr")}
        />
        {openSections.nfr && (
          <div className="mt-2">
            {nfrs.length === 0 ? (
              <p className="text-xs text-slate-500 py-2">No NFR controls defined.</p>
            ) : (
              <NfrControlList controls={nfrs} />
            )}
          </div>
        )}
      </div>

      <div className="border-t border-slate-800" />

      {/* ── Dev Tasks ── */}
      <div>
        <SectionHeader
          icon={<ClipboardList className="h-4 w-4" />}
          title="Dev Tasks"
          count={tasks.length}
          open={openSections.tasks}
          onToggle={() => toggle("tasks")}
        />
        {openSections.tasks && (
          <div className="mt-2">
            {tasks.length === 0 ? (
              <p className="text-xs text-slate-500 py-2">No tasks defined.</p>
            ) : (
              <div className="rounded-lg border border-slate-700/50 bg-slate-800/30 overflow-hidden">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="border-b border-slate-700/50 bg-slate-800/60">
                      <th className="px-3 py-2 text-left text-slate-500 font-medium">ID</th>
                      <th className="px-3 py-2 text-left text-slate-500 font-medium">Title</th>
                      <th className="px-3 py-2 text-left text-slate-500 font-medium">Category</th>
                      <th className="px-3 py-2 text-left text-slate-500 font-medium">Stories</th>
                      <th className="px-3 py-2 text-left text-slate-500 font-medium">Deps</th>
                    </tr>
                  </thead>
                  <tbody>
                    {tasks.map((task) => (
                      <tr
                        key={task.id}
                        className="border-b border-slate-800/60 last:border-0 hover:bg-slate-800/60 transition-colors"
                      >
                        <td className="px-3 py-2 font-mono text-[10px] text-violet-400 font-bold tracking-wider">
                          {task.id}
                        </td>
                        <td className="px-3 py-2 text-slate-300 text-xs font-medium">{task.title}</td>
                        <td className="px-3 py-2">
                          <span className="rounded bg-slate-800/80 px-2 py-1 text-[10px] font-bold tracking-widest text-slate-400 uppercase">
                            {task.category}
                          </span>
                        </td>
                        <td className="px-3 py-2 text-slate-500 font-mono text-[10px]">
                          {(task.story_ids ?? []).join(", ") || "—"}
                        </td>
                        <td className="px-3 py-2 text-slate-500 font-mono text-[10px]">
                          {(task.depends_on ?? []).join(", ") || "—"}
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

      {/* ── Deployment Notes ── */}
      {deployNotes.length > 0 && (
        <>
          <div className="border-t border-slate-800" />
          <div>
            <SectionHeader
              icon={<Rocket className="h-4 w-4" />}
              title="Deployment Notes"
              count={deployNotes.length}
              open={openSections.deploy}
              onToggle={() => toggle("deploy")}
            />
            {openSections.deploy && (
              <ul className="mt-2 space-y-1">
                {deployNotes.map((note: string, i: number) => (
                  <li key={i} className="text-xs text-slate-400 flex gap-1.5">
                    <Rocket className="h-3 w-3 mt-0.5 shrink-0 text-slate-600" />
                    {note}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </>
      )}

      {/* Bottom padding */}
      <div className="h-8" />
    </div>
  );
}
