// apps/ui/src/components/blueprint/BlueprintSidebar.tsx
"use client";

import { useState, useEffect } from "react";
import Image from "next/image";
import type { ModuleId, BlueprintData, ViewMode } from "@/types/blueprint";
import { cn } from "@/lib/utils";
import { motion, AnimatePresence } from "framer-motion";
import { useTheme } from "@/components/ThemeProvider";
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
  Sparkles,
  Hexagon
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
      { id: "overview",  label: "Dashboard",      description: "",                     icon: PieChart },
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
    groupLabel: "VISUALIZATION LAYER",
    items: [
      { id: "board",        label: "Story Board",     description: "Kanban View",   icon: ClipboardList, isViewMode: true },
      { id: "traceability", label: "Trace Canvas",    description: "Node Graph",    icon: Network,       isViewMode: true },
      { id: "heatmap",      label: "Quality Map",     description: "",              icon: PieChart,      isViewMode: true },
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
  const { theme } = useTheme();
  const isLight = theme === "light";

  useEffect(() => {
    if (typeof window !== "undefined" && window.innerWidth < 768) {
      setIsCollapsed(true);
    }
  }, []);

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
      animate={{ width: isCollapsed ? 90 : 280 }}
      transition={{ type: "spring", stiffness: 300, damping: 38 }}
      className="blueprint-sidebar flex h-full shrink-0 flex-col bg-gradient-to-b from-zinc-900 via-zinc-950 to-black border-r border-white/5 backdrop-blur-2xl relative z-40 transition-colors"
    >
      {/* Branding Header */}
      <div className={cn(
        "h-20 flex items-center border-b border-white/5 px-5 shrink-0 relative overflow-hidden",
        isCollapsed ? "justify-center px-0" : ""
      )}>
        <div className="absolute inset-0 bg-blue-500/5 animate-pulse pointer-events-none" />
        <div className="flex items-center gap-3 relative z-10">
          <div className="w-10 h-10 rounded-xl bg-blue-600/20 flex items-center justify-center shadow-[0_0_20px_rgba(37,99,235,0.45)] ring-1 ring-white/20 overflow-hidden">
            <Hexagon className="w-5 h-5 text-blue-500" fill="currentColor" />
          </div>
          {!isCollapsed && (
            <div className="min-w-0">
              <h1 className="text-[10px] font-black text-white tracking-[0.14em] leading-none">
                AIMARES
              </h1>
            </div>
          )}
        </div>
      </div>

      {/* Collapse Toggle */}
      <button 
        onClick={() => setIsCollapsed(!isCollapsed)}
        className="blueprint-sidebar-toggle absolute -right-3 top-[96px] w-7 h-7 rounded-lg bg-zinc-900 border border-white/10 flex items-center justify-center text-zinc-500 hover:text-white hover:bg-zinc-800 transition-all z-50 shadow-2xl focus:outline-none ring-1 ring-white/5"
      >
        {isCollapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
      </button>

      {/* Module list */}
      <nav className="flex-1 px-3.5 py-6 overflow-y-auto overflow-x-hidden scrollbar-none space-y-4">
        {MODULE_GROUPS.map((group, idx) => (
          <div key={group.groupLabel} className="space-y-2">
            {!isCollapsed && idx > 0 && (
              <motion.div 
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                className="flex items-center gap-3 px-3 mb-3 mt-0.5 opacity-90 group/divider"
              >
                <div className="w-1.5 h-1.5 rounded-full bg-blue-500 shadow-[0_0_12px_rgba(59,130,246,0.8)] border border-white/5 ring-1 ring-blue-500/20" />
                <div className="h-px flex-1 bg-gradient-to-r from-blue-500/30 via-blue-500/5 to-transparent shadow-[0_1px_2px_rgba(0,0,0,0.2)]" />
              </motion.div>
            )}
            
            <div className="space-y-1">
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
                      isCollapsed ? "justify-center p-3" : "gap-2.5 px-2.5 py-2.5",
                      isActive
                        ? (isLight
                            ? "bg-blue-100/90 border-blue-300/60 shadow-[0_4px_18px_rgba(59,130,246,0.12)] text-slate-900"
                            : "bg-zinc-800/80 border-white/10 shadow-[0_4px_20px_rgba(0,0,0,0.4)] text-zinc-100")
                        : (isLight
                            ? "border-transparent text-slate-600 hover:text-slate-900 hover:bg-white/70"
                            : "border-transparent text-zinc-500 hover:text-zinc-200 hover:bg-zinc-800/40")
                    )}
                  >
                    {isActive && (
                      <div className="absolute left-0 top-1/2 -translate-y-1/2 w-[4px] h-10 bg-blue-500 rounded-r-full shadow-[0_0_15px_rgba(59,130,246,1)] z-20" />
                    )}
                    {isActive && (
                      <div className="absolute inset-0 bg-blue-500/5 backdrop-blur-3xl pointer-events-none" />
                    )}

                    <span className={cn(
                      "shrink-0 flex items-center justify-center rounded-lg transition-all duration-300 relative z-10",
                      isCollapsed ? "w-11 h-11" : "w-8 h-8",
                      isActive 
                        ? (isLight
                            ? "bg-blue-500/15 text-blue-700 shadow-[0_0_15px_rgba(59,130,246,0.15)] ring-1 ring-blue-300/60"
                            : "bg-blue-600/20 text-blue-400 shadow-[0_0_15px_rgba(59,130,246,0.3)] ring-1 ring-blue-500/50")
                        : (isLight
                            ? "bg-white/80 text-slate-500 group-hover/item:bg-slate-100 group-hover/item:text-slate-700 ring-1 ring-slate-200 shadow-inner"
                            : "bg-zinc-800/80 text-zinc-500 group-hover/item:bg-zinc-700 group-hover/item:text-zinc-300 ring-1 ring-white/5 shadow-inner")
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
                      <span className="flex-1 min-w-0 relative z-10 ml-0">
                        <span className={cn("block text-[10px] font-bold leading-snug tracking-tight truncate transition-colors", isActive ? (isLight ? "text-slate-900" : "text-white") : (isLight ? "text-slate-700 group-hover/item:text-slate-900" : "text-zinc-400 group-hover/item:text-zinc-200"))}
                          >{mod.label}
                        </span>
                        <span className={cn("block text-[7px] font-medium tracking-[0.02em] truncate mt-0.5", isLight ? "text-slate-500/80" : "text-zinc-500/70")}>
                          {mod.description}
                        </span>
                      </span>
                    )}

                    {!isCollapsed && count !== undefined && count > 0 && (
                      <span className={cn(
                        "text-[8px] font-bold tabular-nums px-1.5 py-0.5 rounded-md min-w-[22px] text-center shrink-0 relative z-10 transition-all uppercase tracking-tighter",
                        isActive 
                          ? (isLight
                              ? "bg-blue-500/15 text-blue-700 border border-blue-300/60 shadow-[0_0_10px_rgba(59,130,246,0.12)]"
                              : "bg-blue-500/20 text-blue-400 border border-blue-500/30 shadow-[0_0_10px_rgba(59,130,246,0.2)]")
                          : (isLight
                              ? "bg-white/80 text-slate-500 group-hover/item:text-slate-700 border border-slate-200"
                              : "bg-zinc-900 text-zinc-600 group-hover/item:text-zinc-400 border border-white/5")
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

      {/* Build stats panel removed per request */}
    </motion.aside>
  );
}
