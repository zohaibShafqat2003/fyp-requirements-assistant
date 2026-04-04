// apps/ui/src/components/blueprint/BlueprintSidebar.tsx
"use client";

import { useState } from "react";
import type { ModuleId, BlueprintData, ViewMode } from "@/types/blueprint";
import { cn } from "@/lib/utils";
import { motion, AnimatePresence } from "framer-motion";
import {
  ClipboardList,
  Monitor,
  Code2,
  ShieldCheck,
  Package,
  PieChart,
  ChevronRight,
  ChevronLeft,
  Network,
  Sparkles
} from "lucide-react";

interface Module {
  id: string;
  label: string;
  description: string;
  icon: React.ComponentType<{ className?: string }>;
  isViewMode?: boolean;
}

interface ModuleGroup {
  groupLabel: string;
  items: Module[];
}

const MODULE_GROUPS: ModuleGroup[] = [
  {
    groupLabel: "ENGINEER LAYER",
    items: [
      { id: "overview",  label: "Overview",        description: "Command Center",       icon: PieChart },
      { id: "stories",   label: "User Stories",    description: "Requirements Layer",   icon: ClipboardList },
    ]
  },
  {
    groupLabel: "DEVELOPMENT LAYER",
    items: [
      { id: "uiux",      label: "UI/UX Specs",     description: "Interface Layer",      icon: Monitor },
      { id: "technical", label: "API & Technical", description: "Implementation Layer", icon: Code2 },
    ]
  },
  {
    groupLabel: "DELIVERY LAYER",
    items: [
      { id: "quality",   label: "Quality Report",  description: "Validation Layer",     icon: ShieldCheck },
      { id: "artifacts", label: "Artifacts",       description: "Output Layer",         icon: Package },
    ]
  },
  {
    groupLabel: "PROTOTYPE LAYER",
    items: [
      { id: "native_prototype", label: "View Prototype", description: "Stitch HTML Viewer", icon: Sparkles },
      { id: "prototype", label: "Prototype (v0)", description: "Pro Platform Embed", icon: Sparkles },
    ]
  },
  {
    groupLabel: "VISUALIZATION LAYER",
    items: [
      { id: "board",        label: "Story Board",     description: "Kanban View",   icon: ClipboardList, isViewMode: true },
      { id: "traceability", label: "Trace Canvas",    description: "Node Graph",    icon: Network,       isViewMode: true },
      { id: "heatmap",      label: "Quality Map",     description: "Matrix View",   icon: PieChart,      isViewMode: true },
    ]
  }
];

interface BlueprintSidebarProps {
  active: ModuleId;
  onSelect: (id: ModuleId) => void;
  data: BlueprintData | null;
  viewMode: ViewMode;
  onViewChange: (mode: ViewMode) => void;
}

export function BlueprintSidebar({ active, onSelect, data, viewMode, onViewChange }: BlueprintSidebarProps) {
  const [isCollapsed, setIsCollapsed] = useState(false);

  const storyCount = data?.stories?.length ?? 0;
  const screenCount = data?.uiuxPack?.screens?.length ?? 0;
  const apiCount = data?.devPlan?.api_endpoints?.length ?? 0;
  const artifactCount = data?.artifacts?.length ?? 0;
  const totalSpecs = storyCount + screenCount + apiCount;

  const counts: Partial<Record<ModuleId, number>> = {
    stories: storyCount,
    uiux: screenCount,
    technical: apiCount,
    artifacts: artifactCount,
  };

  return (
    <motion.aside 
      initial={false}
      animate={{ width: isCollapsed ? 80 : 260 }}
      transition={{ type: "spring", stiffness: 300, damping: 32 }}
      className="flex h-full shrink-0 flex-col bg-gradient-to-b from-zinc-900 via-zinc-950 to-black border-r border-white/5 backdrop-blur-2xl relative z-40 transition-colors"
    >
      {/* Branding Header */}
      <div className={cn(
        "h-20 flex items-center border-b border-white/5 px-6 shrink-0 relative overflow-hidden",
        isCollapsed ? "justify-center px-0" : ""
      )}>
        <div className="absolute inset-0 bg-blue-500/5 animate-pulse pointer-events-none" />
        <div className="flex items-center gap-3 relative z-10">
          <div className="w-10 h-10 rounded-xl bg-blue-600 flex items-center justify-center shadow-[0_0_20px_rgba(59,130,246,0.5)] ring-1 ring-white/20">
            <Network className="w-6 h-6 text-white" />
          </div>
          {!isCollapsed && (
            <div className="min-w-0">
              <h1 className="text-sm font-black text-white tracking-[0.2em] uppercase leading-none">
                Blueprint
              </h1>
              <p className="text-[9px] font-black text-blue-400/80 uppercase tracking-widest mt-1">
                Command OS v2.0
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Collapse Toggle */}
      <button 
        onClick={() => setIsCollapsed(!isCollapsed)}
        className="absolute -right-3 top-[88px] w-6 h-6 rounded-lg bg-zinc-900 border border-white/10 flex items-center justify-center text-zinc-500 hover:text-white hover:bg-zinc-800 transition-all z-50 shadow-2xl focus:outline-none ring-1 ring-white/5"
      >
        {isCollapsed ? <ChevronRight className="w-3.5 h-3.5" /> : <ChevronLeft className="w-3.5 h-3.5" />}
      </button>

      {/* Module list */}
      <nav className="flex-1 px-4 py-8 overflow-y-auto overflow-x-hidden scrollbar-none space-y-6">
        {MODULE_GROUPS.map((group, idx) => (
          <div key={group.groupLabel} className="space-y-3">
            {!isCollapsed && idx > 0 && (
              <motion.div 
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                className="flex items-center gap-3 px-3 mb-5 mt-1 opacity-90 group/divider"
              >
                <div className="w-1.5 h-1.5 rounded-full bg-blue-500 shadow-[0_0_12px_rgba(59,130,246,0.8)] border border-white/5 ring-1 ring-blue-500/20" />
                <div className="h-px flex-1 bg-gradient-to-r from-blue-500/30 via-blue-500/5 to-transparent shadow-[0_1px_2px_rgba(0,0,0,0.2)]" />
              </motion.div>
            )}
            
            <div className="space-y-1.5">
              {group.items.map((mod) => {
                const isNavView = mod.isViewMode;
                const isActive = (isNavView && viewMode === mod.id) || (!isNavView && viewMode === "blueprint" && active === mod.id);
                const Icon = mod.icon;
                const count = isNavView ? undefined : counts[mod.id as ModuleId];

                return (
                  <motion.button
                    key={mod.id}
                    whileHover={{ x: isCollapsed ? 0 : 4 }}
                    whileTap={{ scale: 0.97 }}
                    onClick={() => {
                      if (isNavView) {
                        onViewChange(mod.id as ViewMode);
                      } else {
                        onViewChange("blueprint");
                        onSelect(mod.id as ModuleId);
                      }
                    }}
                    className={cn(
                      "w-full flex items-center rounded-xl transition-all text-left cursor-pointer border relative overflow-hidden group/item",
                      isCollapsed ? "justify-center p-3" : "gap-3 px-3 py-2.5",
                      isActive
                        ? "bg-zinc-800/80 border-white/10 shadow-[0_4px_20px_rgba(0,0,0,0.4)] text-zinc-100"
                        : "border-transparent text-zinc-500 hover:text-zinc-200 hover:bg-zinc-800/40"
                    )}
                  >
                    {isActive && (
                      <div className="absolute left-0 top-1/2 -translate-y-1/2 w-[4px] h-10 bg-blue-500 rounded-r-full shadow-[0_0_15px_rgba(59,130,246,1)] z-20" />
                    )}
                    {isActive && (
                      <div className="absolute inset-0 bg-blue-500/5 backdrop-blur-3xl pointer-events-none" />
                    )}

                    <span className={cn(
                      "shrink-0 flex items-center justify-center rounded-xl transition-all duration-300 relative z-10",
                      isCollapsed ? "w-11 h-11" : "w-9 h-9",
                      isActive 
                        ? "bg-blue-600/20 text-blue-400 shadow-[0_0_15px_rgba(59,130,246,0.3)] ring-1 ring-blue-500/50" 
                        : "bg-zinc-800/80 text-zinc-500 group-hover/item:bg-zinc-700 group-hover/item:text-zinc-300 ring-1 ring-white/5 shadow-inner"
                    )}>
                      <Icon className={cn(
                        isActive ? "drop-shadow-[0_0_8px_rgba(59,130,246,0.6)]" : "",
                        isCollapsed ? "w-5 h-5" : "w-4.5 h-4.5"
                      )} />
                      
                      {/* Condensed Notification Badge in Nano Mode */}
                      {isCollapsed && count !== undefined && count > 0 && (
                        <div className="absolute -top-1 -right-1 w-4.5 h-4.5 rounded-full bg-blue-600 border-2 border-zinc-950 flex items-center justify-center shadow-[0_0_10px_rgba(59,130,246,0.5)]">
                           <div className="w-1.5 h-1.5 bg-white rounded-full animate-pulse shadow-[0_0_4px_white]" />
                        </div>
                      )}
                    </span>

                    {!isCollapsed && (
                      <span className="flex-1 min-w-0 relative z-10 ml-0.5">
                        <span className={cn("block text-[13px] font-black leading-tight tracking-tight truncate transition-colors uppercase", isActive ? "text-white" : "text-zinc-400 group-hover/item:text-zinc-200")}>
                          {mod.label}
                        </span>
                        <span className="block text-[9px] font-bold uppercase tracking-[0.1em] text-zinc-500/80 truncate mt-1">
                          {mod.description}
                        </span>
                      </span>
                    )}

                    {!isCollapsed && count !== undefined && count > 0 && (
                      <span className={cn(
                        "text-[10px] font-black tabular-nums px-2 py-0.5 rounded-md min-w-[24px] text-center shrink-0 relative z-10 transition-all uppercase tracking-tighter",
                        isActive 
                          ? "bg-blue-500/20 text-blue-400 border border-blue-500/30 shadow-[0_0_10px_rgba(59,130,246,0.2)]" 
                          : "bg-zinc-900 text-zinc-600 group-hover/item:text-zinc-400 border border-white/5"
                      )}>
                        {count}
                      </span>
                    )}
                  </motion.button>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      {/* Build stats panel */}
      {data && (
        <div className={cn(
          "bg-zinc-950/80 shadow-[inset_0_1px_1px_rgba(59,130,246,0.05)] transition-all overflow-hidden relative",
          isCollapsed ? "px-3 py-5" : "px-6 py-5"
        )}>
          <div className="absolute top-0 left-0 right-0 h-px bg-gradient-to-r from-blue-500/10 via-blue-500/5 to-transparent" />
          {!isCollapsed && (
            <p className="text-[10px] font-black uppercase tracking-[0.2em] text-zinc-600 mb-4">
              Build Distribution
            </p>
          )}
          <div className={cn("space-y-3", isCollapsed ? "flex flex-col items-center gap-1.5 space-y-0" : "")}>
            {(() => {
              const maxVal = Math.max(storyCount, screenCount, apiCount, artifactCount, 1);
              return [
                { id: "stories",   label: "Stories",   val: storyCount },
                { id: "uiux",      label: "Screens",   val: screenCount },
                { id: "technical", label: "APIs",      val: apiCount },
                { id: "artifacts", label: "Artifacts", val: artifactCount },
              ].map(s => {
                const isItemActive = active === s.id;
                const pct = Math.round((s.val / maxVal) * 100);

                if (isCollapsed) {
                  return (
                    <div 
                      key={s.label} 
                      title={`${s.label}: ${s.val}`}
                      className={cn(
                        "w-full h-1.5 rounded-full shadow-inner transition-all",
                        isItemActive ? "bg-blue-500 shadow-[0_0_8px_rgba(59,130,246,0.5)]" : "bg-zinc-800"
                      )}
                    />
                  );
                }

                return (
                  <div key={s.label}>
                    <div className="flex items-center justify-between mb-1.5 px-0.5">
                      <span className={cn("text-[10px] font-black uppercase tracking-wider transition-colors", isItemActive ? "text-blue-400" : "text-zinc-500")}>{s.label}</span>
                      <span className={cn("text-[10px] font-black tabular-nums transition-colors", isItemActive ? "text-blue-300" : "text-zinc-600")}>{s.val}</span>
                    </div>
                    <div className="h-1.5 rounded-full bg-zinc-950 ring-1 ring-white/5 shadow-inner overflow-hidden relative">
                      <motion.div
                        className={cn("absolute top-0 bottom-0 left-0 rounded-full shadow-[0_0_12px_rgba(59,130,246,0.6)]", isItemActive ? "bg-blue-500" : "bg-zinc-700")}
                        initial={{ width: 0 }}
                        animate={{ width: `${Math.max(pct, 3)}%` }}
                        transition={{ duration: 1, ease: "easeOut" }}
                      />
                      {isItemActive && (
                        <motion.div 
                          className="absolute h-2.5 w-1 bg-white shadow-[0_0_15px_white] rounded-full top-1/2 -translate-y-1/2 z-10"
                          initial={{ left: 0 }}
                          animate={{ left: `${Math.max(pct, 3)}%` }}
                          style={{ marginLeft: '-2px' }}
                          transition={{ duration: 1, ease: "easeOut" }}
                        />
                      )}
                    </div>
                  </div>
                );
              });
            })()}
          </div>
          {!isCollapsed && totalSpecs > 0 && (
            <div className="mt-6 pt-5 relative group/total">
              <div className="absolute top-0 left-0 right-0 h-px bg-gradient-to-r from-blue-500/20 via-blue-500/5 to-transparent" />
              <div className="flex items-center justify-between">
              <span className="text-[10px] text-zinc-600 font-black uppercase tracking-widest">Global Density</span>
              <span className="font-black tabular-nums text-[12px] text-blue-300 bg-blue-500/10 border border-blue-500/20 rounded-lg px-2 py-0.5 shadow-[0_0_15px_rgba(59,130,246,0.2)]">
                {totalSpecs.toLocaleString()}
              </span>
            </div>
          </div>
        )}
        </div>
      )}
    </motion.aside>
  );
}
