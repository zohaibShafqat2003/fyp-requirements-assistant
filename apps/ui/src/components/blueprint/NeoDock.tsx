"use client";

import { motion } from "framer-motion";
import { LayoutDashboard, Network, Layers, Target, Activity } from "lucide-react";
import type { ViewMode } from "@/types/blueprint";

interface Props {
  viewMode: ViewMode;
  onViewChange: (mode: ViewMode) => void;
}

export function NeoDock({ viewMode, onViewChange }: Props) {
  const tabs = [
    { id: "blueprint",    icon: LayoutDashboard, label: "Dashboard",  color: "text-blue-300",  glow: "shadow-[0_0_14px_rgba(99,102,241,0.6)]",  activeBg: "bg-blue-400/15 border-blue-400/30" },
    { id: "traceability", icon: Network,         label: "Canvas",     color: "text-violet-400",  glow: "shadow-[0_0_14px_rgba(139,92,246,0.6)]",  activeBg: "bg-violet-500/15 border-violet-500/30" },
    { id: "document",     icon: Layers,          label: "Playbook",   color: "text-teal-400",    glow: "shadow-[0_0_14px_rgba(20,184,166,0.6)]",  activeBg: "bg-teal-500/15 border-teal-500/30" },
    { id: "board",        icon: LayoutDashboard, label: "Board",      color: "text-fuchsia-400", glow: "shadow-[0_0_14px_rgba(217,70,239,0.6)]",  activeBg: "bg-fuchsia-500/15 border-fuchsia-500/30" },
    { id: "heatmap",      icon: Target,          label: "Quality",    color: "text-amber-400",   glow: "shadow-[0_0_14px_rgba(251,191,36,0.6)]",  activeBg: "bg-amber-500/15 border-amber-500/30" },
    { id: "pipeline",     icon: Activity,        label: "Terminal",   color: "text-emerald-400", glow: "shadow-[0_0_14px_rgba(52,211,153,0.6)]",  activeBg: "bg-emerald-500/15 border-emerald-500/30" },
  ] as const;

  return (
    <div className="fixed bottom-6 left-1/2 -tranzinc-x-1/2 z-50">
      <motion.div
        initial={{ y: 50, opacity: 0 }}
        animate={{ y: 0, opacity: 1 }}
        transition={{ type: "spring", damping: 20, stiffness: 300, delay: 0.2 }}
        className="flex items-center gap-1.5 px-2.5 py-2 bg-zinc-900/80 backdrop-blur-2xl border border-zinc-700/60 rounded-2xl shadow-[0_20px_60px_rgba(0,0,0,0.6)]"
      >
        {tabs.map((tab) => {
          const isActive = viewMode === tab.id;
          const Icon = tab.icon;

          return (
            <motion.button
              key={tab.id}
              whileHover={{ y: -2 }}
              whileTap={{ scale: 0.92 }}
              onClick={() => onViewChange(tab.id as ViewMode)}
              className={`relative group px-4 py-2.5 rounded-xl transition-all border ${
                isActive ? `${tab.activeBg} ${tab.glow}` : "border-transparent hover:bg-zinc-800/60"
              }`}
            >
              <div className={`flex flex-col items-center gap-1.5 transition-colors ${
                isActive ? tab.color : "text-zinc-400 group-hover:text-zinc-200"
              }`}>
                <Icon className="w-5 h-5" />
                <span className={`text-[10px] font-bold tracking-wider uppercase transition-all ${
                  isActive ? "opacity-100" : "opacity-0 group-hover:opacity-80"
                }`}>
                  {tab.label}
                </span>
              </div>

              {isActive && (
                <motion.div
                  layoutId="dock-indicator"
                  className={`absolute -bottom-0.5 left-1/2 -tranzinc-x-1/2 w-6 h-0.5 rounded-full ${tab.color.replace("text-", "bg-")}`}
                  transition={{ type: "spring", damping: 20, stiffness: 300 }}
                />
              )}
            </motion.button>
          );
        })}
      </motion.div>
    </div>
  );
}
