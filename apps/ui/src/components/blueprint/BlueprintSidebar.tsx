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
    <aside className="flex h-full w-56 shrink-0 flex-col" style={{ borderRight: "1px solid var(--border)", backgroundColor: "var(--nav)" }}>
      {/* Module list */}
      <nav className="flex-1 px-2 py-3 space-y-0.5 overflow-y-auto">
        <p className="px-3 pb-2 pt-1 text-[10px] font-semibold uppercase tracking-widest text-text-5">
          Blueprint Modules
        </p>

        {MODULES.map((mod) => (
          <button
            key={mod.id}
            onClick={() => onSelect(mod.id)}
            className={cn(
              "w-full flex items-center gap-2.5 rounded-md px-3 py-2 text-sm transition-colors text-left cursor-pointer",
              active === mod.id
                ? "border border-accent/30 text-accent"
                : "text-text-4 hover:text-text-1 border border-transparent"
            )}
            style={active === mod.id ? { backgroundColor: "var(--accent-bg)" } : undefined}
          >
            <span className={cn("shrink-0", active === mod.id ? "text-accent" : "text-text-5")}>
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
        <div className="border-t px-4 py-3 space-y-1.5" style={{ borderColor: "var(--border)" }}>
          <p className="text-[10px] font-semibold uppercase tracking-widest text-text-5 mb-2">
            Build Stats
          </p>
          {storyCount > 0 && (
            <div className="flex justify-between text-[11px]">
              <span className="text-text-4">Stories</span>
              <span className="font-medium tabular-nums text-accent">{storyCount}</span>
            </div>
          )}
          {screenCount > 0 && (
            <div className="flex justify-between text-[11px]">
              <span className="text-text-4">Screens</span>
              <span className="font-medium tabular-nums text-pink-400">{screenCount}</span>
            </div>
          )}
          {apiCount > 0 && (
            <div className="flex justify-between text-[11px]">
              <span className="text-text-4">API Endpoints</span>
              <span className="font-medium tabular-nums text-emerald-400">{apiCount}</span>
            </div>
          )}
          {artifactCount > 0 && (
            <div className="flex justify-between text-[11px]">
              <span className="text-text-4">Artifacts</span>
              <span className="text-text-3 font-medium tabular-nums">{artifactCount}</span>
            </div>
          )}
          {totalSpecs > 0 && (
            <div className="flex justify-between text-[11px] pt-1 border-t mt-1" style={{ borderColor: "var(--border)" }}>
              <span className="text-text-3 font-medium">Total Specs</span>
              <span className="text-accent font-bold tabular-nums">{totalSpecs.toLocaleString()}</span>
            </div>
          )}
        </div>
      )}
    </aside>
  );
}
