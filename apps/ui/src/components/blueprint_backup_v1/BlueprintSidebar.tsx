// apps/ui/src/components/blueprint/BlueprintSidebar.tsx
"use client";

import type { ModuleId, BlueprintData } from "@/types/blueprint";
import { cn } from "@/lib/utils";
import {
  ClipboardList,
  Monitor,
  Code2,
  ShieldCheck,
  Package,
  Network,
  PieChart,
} from "lucide-react";

interface Module {
  id: ModuleId;
  label: string;
  description: string;
  icon: React.ReactNode;
  section: string;
}

const MODULES: Module[] = [
  {
    id: "overview",
    label: "Overview",
    description: "Command Center",
    icon: <PieChart className="w-4 h-4" />,
    section: " ",
  },
  {
    id: "stories",
    label: "User Stories",
    description: "Requirements Layer",
    icon: <ClipboardList className="w-4 h-4" />,
    section: "A",
  },
  {
    id: "uiux",
    label: "UI/UX Specs",
    description: "Interface Layer",
    icon: <Monitor className="w-4 h-4" />,
    section: "B",
  },
  {
    id: "technical",
    label: "API & Technical",
    description: "Implementation Layer",
    icon: <Code2 className="w-4 h-4" />,
    section: "C",
  },
  {
    id: "quality",
    label: "Quality Report",
    description: "Validation Layer",
    icon: <ShieldCheck className="w-4 h-4" />,
    section: "D",
  },
  {
    id: "artifacts",
    label: "Artifacts",
    description: "Output Layer",
    icon: <Package className="w-4 h-4" />,
    section: "E",
  },
  {
    id: "traceability",
    label: "Traceability",
    description: "Link Graph",
    icon: <Network className="w-4 h-4" />,
    section: "G",
  },
];

interface BlueprintSidebarProps {
  active: ModuleId;
  onSelect: (id: ModuleId) => void;
  data: BlueprintData | null;
}

export function BlueprintSidebar({
  active,
  onSelect,
  data,
}: BlueprintSidebarProps) {
  const storyCount = data?.stories?.length ?? 0;
  const screenCount = data?.uiuxPack?.screens?.length ?? 0;
  const apiCount = data?.devPlan?.api_endpoints?.length ?? 0;
  const artifactCount = data?.artifacts?.length ?? 0;
  const totalSpecs = storyCount + screenCount + apiCount;

  return (
    <aside className="flex h-full w-64 shrink-0 flex-col bg-slate-900 border-r border-slate-800/40">
      {/* Module list */}
      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        <p className="px-3 pb-2 pt-1 text-[10px] font-semibold uppercase tracking-widest text-text-5">
          Blueprint Modules
        </p>

        {MODULES.map((mod) => (
          <button
            key={mod.id}
            onClick={() => onSelect(mod.id)}
            className={cn(
              "w-full flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm transition-all text-left cursor-pointer",
              active === mod.id
                ? "bg-indigo-500/10 text-indigo-400 font-medium"
                : "text-slate-400 hover:text-slate-200 hover:bg-slate-800/50"
            )}
          >
            <span className={cn("shrink-0", active === mod.id ? "text-indigo-400" : "text-slate-500")}>
              {mod.icon}
            </span>
            <span className="flex-1 min-w-0">
              <span className="block text-xs font-medium leading-4 truncate">
                {mod.label}
              </span>
              <span className="block text-[10px] leading-3 text-text-5 truncate">
                {mod.description}
              </span>
            </span>
            <span className="text-[10px] text-text-5 font-mono shrink-0">
              {mod.section}
            </span>
          </button>
        ))}
      </nav>

      {/* Build stats panel */}
      {data && (
        <div className="border-t border-slate-800/60 bg-slate-900/40 px-5 py-4 space-y-1.5">
          <p className="text-[10px] font-bold uppercase tracking-widest text-slate-500 mb-3">
            Build Stats
          </p>
          {storyCount > 0 && (
            <div className="flex justify-between text-xs">
              <span className="text-slate-400">Stories</span>
              <span className="font-semibold tabular-nums text-indigo-400">{storyCount}</span>
            </div>
          )}
          {screenCount > 0 && (
            <div className="flex justify-between text-xs">
              <span className="text-slate-400">Screens</span>
              <span className="font-semibold tabular-nums text-violet-400">{screenCount}</span>
            </div>
          )}
          {apiCount > 0 && (
            <div className="flex justify-between text-xs">
              <span className="text-slate-400">API Endpoints</span>
              <span className="font-semibold tabular-nums text-teal-400">{apiCount}</span>
            </div>
          )}
          {artifactCount > 0 && (
            <div className="flex justify-between text-xs">
              <span className="text-slate-400">Artifacts</span>
              <span className="font-semibold tabular-nums text-slate-300">{artifactCount}</span>
            </div>
          )}
          {totalSpecs > 0 && (
            <div className="flex justify-between items-center text-xs pt-3 border-t border-slate-800/60 mt-2">
              <span className="text-slate-300 font-semibold">Total Specs</span>
              <span className="font-bold tabular-nums bg-indigo-500/20 text-indigo-300 rounded-md px-2 py-0.5 text-[10px]">{totalSpecs.toLocaleString()}</span>
            </div>
          )}
        </div>
      )}
    </aside>
  );
}
