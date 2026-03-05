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
    <aside className="flex h-full w-52 shrink-0 flex-col border-r border-slate-700/60 bg-slate-900/50">
      {/* Module list */}
      <nav className="flex-1 px-2 py-3 space-y-0.5 overflow-y-auto">
        <p className="px-3 pb-2 pt-1 text-[10px] font-semibold uppercase tracking-widest text-slate-500">
          Blueprint Modules
        </p>

        {MODULES.map((mod) => (
          <button
            key={mod.id}
            onClick={() => onSelect(mod.id)}
            className={cn(
              "w-full flex items-center gap-2.5 rounded-md px-3 py-2 text-sm transition-colors text-left",
              active === mod.id
                ? "bg-indigo-500/20 text-indigo-300 border border-indigo-500/30"
                : "text-slate-400 hover:bg-slate-800 hover:text-slate-200 border border-transparent"
            )}
          >
            <span className={cn("shrink-0", active === mod.id ? "text-indigo-400" : "text-slate-500")}>
              {mod.icon}
            </span>
            <span className="flex-1 min-w-0">
              <span className="block text-xs font-medium leading-4 truncate">
                {mod.label}
              </span>
              <span className="block text-[10px] leading-3 text-slate-600 truncate">
                {mod.description}
              </span>
            </span>
            <span className="text-[10px] text-slate-600 font-mono shrink-0">
              {mod.section}
            </span>
          </button>
        ))}
      </nav>

      {/* Build stats panel */}
      {data && (
        <div className="border-t border-slate-700/60 px-4 py-3 space-y-1">
          <p className="text-[10px] font-semibold uppercase tracking-widest text-slate-500 mb-2">
            Build Stats
          </p>
          {storyCount > 0 && (
            <div className="flex justify-between text-[11px]">
              <span className="text-slate-500">Stories</span>
              <span className="text-slate-300 font-medium tabular-nums">{storyCount}</span>
            </div>
          )}
          {screenCount > 0 && (
            <div className="flex justify-between text-[11px]">
              <span className="text-slate-500">Screens</span>
              <span className="text-slate-300 font-medium tabular-nums">{screenCount}</span>
            </div>
          )}
          {apiCount > 0 && (
            <div className="flex justify-between text-[11px]">
              <span className="text-slate-500">API Endpoints</span>
              <span className="text-slate-300 font-medium tabular-nums">{apiCount}</span>
            </div>
          )}
          {artifactCount > 0 && (
            <div className="flex justify-between text-[11px]">
              <span className="text-slate-500">Artifacts</span>
              <span className="text-slate-300 font-medium tabular-nums">{artifactCount}</span>
            </div>
          )}
          {totalSpecs > 0 && (
            <div className="flex justify-between text-[11px] pt-1 border-t border-slate-700/40 mt-1">
              <span className="text-slate-400 font-medium">Total Specs</span>
              <span className="text-indigo-400 font-bold tabular-nums">{totalSpecs.toLocaleString()}</span>
            </div>
          )}
        </div>
      )}
    </aside>
  );
}
