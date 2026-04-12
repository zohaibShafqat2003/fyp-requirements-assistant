// apps/ui/src/components/blueprint/ScreenCard.tsx
"use client";

import { useState } from "react";
import {
  Monitor, ChevronDown, ChevronRight, BookOpen,
  CheckSquare, Lock, Link,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { WireframeBlock } from "./WireframeBlock";
import type { ScreenSpec } from "@/types/blueprint";

interface ScreenCardProps {
  screen: ScreenSpec;
  globalUiAc?: string[]; // from uiux_pack.ui_acceptance_criteria[screen.name]
  index: number;
}

function formatScreenName(name: string): string {
  return name.replace(/[_-]/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

function journeyColor(journey: string | null): string {
  if (!journey) return "bg-zinc-800/30 text-zinc-500 border-zinc-700/50";
  return "bg-zinc-900/80 text-zinc-400 border-white/5 shadow-sm";
}

export function ScreenCard({ screen, globalUiAc, index }: ScreenCardProps) {
  const allAC = [
    ...(screen.ui_acceptance_criteria ?? []),
    ...(globalUiAc ?? []),
  ];
  const stateEntries = Object.entries(screen.states ?? {});
  const derivedIds = screen.derived_from_story_ids ?? [];
  const permissions = screen.permissions_required ?? [];

  return (
    <div className="space-y-10">
      {/* ── Screen Hero Section ── */}
      <div className="space-y-6">
        <div className="flex flex-wrap gap-3 items-center">
          <span className="text-[10px] font-black font-mono bg-zinc-900 border border-white/5 text-zinc-500 px-2.5 py-1 rounded-md shadow-inner select-all uppercase tracking-widest">
            {screen.name}
          </span>
          {screen.journey && (
            <span className="text-[9px] font-black uppercase tracking-[0.25em] bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 px-3 py-1 rounded-full shadow-[inset_0_1px_0_rgba(255,255,255,0.05)] ring-1 ring-emerald-500/20">
              {screen.journey.replace(/_/g, " ")}
            </span>
          )}
          {permissions.length > 0 && (
            <span className="flex items-center gap-2 text-[10px] uppercase font-black tracking-widest text-zinc-500 bg-zinc-900/50 px-2.5 py-1 rounded-md border border-white/5">
              <Lock className="h-3 w-3 text-amber-500/60" />
              {permissions.join(" | ")}
            </span>
          )}
        </div>
        
        <h1 className="text-[36px] font-black text-white tracking-tight leading-[1.1] drop-shadow-2xl uppercase">
          {formatScreenName(screen.name)}
        </h1>
        
        <div className="flex items-center gap-3 pt-2">
          <div className="flex items-center justify-center w-8 h-8 rounded-xl bg-emerald-500/10 border border-emerald-500/20 shadow-sm ring-1 ring-emerald-500/10">
            <Monitor className="w-3.5 h-3.5 text-emerald-400" />
          </div>
          <span className="font-black text-[14px] text-zinc-400 uppercase tracking-widest">{screen.purpose}</span>
        </div>
      </div>

      {/* ── Specification Glass Panel ── */}
      <div className="p-8 md:p-10 rounded-3xl border border-white/10 bg-zinc-900/40 backdrop-blur-2xl relative overflow-hidden shadow-[0_20px_50px_rgba(0,0,0,0.5),inset_0_1px_0_rgba(255,255,255,0.05)] ring-1 ring-white/5 group/panel">
        <div className="absolute inset-0 bg-gradient-to-br from-emerald-500/5 via-transparent to-transparent opacity-0 group-hover/panel:opacity-100 transition-opacity duration-700 pointer-events-none" />
        
        <div className="relative z-10 space-y-8">
          {/* Header */}
          <div className="flex items-center justify-between">
            <span className="inline-flex items-center gap-2 bg-emerald-500/10 border border-emerald-500/30 px-3 py-1.5 rounded-lg text-[10px] font-black uppercase tracking-[0.3em] text-emerald-400 shadow-lg ring-1 ring-emerald-500/20">
              <div className="w-1.5 h-1.5 rounded-full bg-emerald-400 shadow-[0_0_8px_rgba(16,185,129,1)] animate-pulse" />
              Interface Specification
            </span>
            <div className="flex items-center gap-3">
              <span className="text-[10px] font-black text-zinc-500 uppercase tracking-widest">
                {screen.components?.length ?? 0} Master Components
              </span>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-12">
            {/* Component Layout / Wireframe */}
            <div className="space-y-6">
              <div className="flex items-center gap-3">
                <div className="h-px flex-1 bg-white/5" />
                <p className="text-[10px] font-black uppercase tracking-[0.2em] text-zinc-600">Spatial Mapping</p>
              </div>
              <div className="bg-black/20 rounded-2xl border border-white/5 p-2 backdrop-blur-sm">
                <WireframeBlock
                  components={screen.components ?? []}
                  screenName={screen.name}
                />
              </div>
            </div>

            {/* Acceptance Criteria */}
            <div className="space-y-6">
              <div className="flex items-center gap-3">
                <p className="text-[10px] font-black uppercase tracking-[0.2em] text-zinc-600">Interaction Logic</p>
                <div className="h-px flex-1 bg-white/5" />
              </div>
              <div className="space-y-3">
                {allAC.map((ac, i) => (
                  <div key={i} className="flex gap-5 group p-4 rounded-xl border border-white/5 bg-zinc-950/40 hover:bg-zinc-900/60 hover:border-emerald-500/30 transition-all duration-500 shadow-xl ring-1 ring-white/5">
                    <span className="shrink-0 w-7 h-7 rounded-lg bg-emerald-500/10 border border-emerald-500/20 shadow-[0_0_15px_rgba(16,185,129,0.1)] flex items-center justify-center text-[11px] font-black text-emerald-400 group-hover:scale-110 group-hover:bg-emerald-500/20 group-hover:text-white transition-all duration-300">
                      {i + 1}
                    </span>
                    <span className="pt-0.5 text-[14px] font-bold text-zinc-400 leading-relaxed group-hover:text-zinc-200 transition-colors uppercase tracking-tight">
                      {ac}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Derived Stories */}
          {derivedIds.length > 0 && (
            <div className="pt-6 border-t border-white/5 flex flex-wrap items-center gap-4">
               <span className="text-[10px] font-black uppercase tracking-[0.2em] text-zinc-600 flex items-center gap-2">
                <Link className="h-3 w-3" />
                Requirement Canvas Trace:
              </span>
              <div className="flex flex-wrap gap-2">
                {derivedIds.map(sid => (
                  <span key={sid} className="text-[10px] font-black font-mono bg-emerald-500/5 border border-emerald-500/20 text-emerald-500/70 px-2 py-1 rounded-md uppercase tracking-wider">
                    {sid}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* ── UI States Bento ── */}
      {stateEntries.length > 0 && (
        <div className="space-y-6">
          <div className="flex items-center justify-between px-1">
            <h3 className="text-[11px] font-black uppercase tracking-[0.3em] text-zinc-500 flex items-center gap-3">
              <BookOpen className="w-4 h-4 text-emerald-500 drop-shadow-[0_0_8px_rgba(16,185,129,0.3)]" />
              Interface Behavioral States
            </h3>
            <div className="h-px flex-1 bg-white/5 ml-6" />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {stateEntries.map(([state, description]) => (
              <div
                key={state}
                className="group rounded-2xl border border-white/5 bg-zinc-900/40 hover:bg-zinc-900/60 hover:border-emerald-500/30 transition-all duration-500 p-5 shadow-xl ring-1 ring-white/5"
              >
                <p className="text-[10px] font-black uppercase tracking-[0.25em] text-emerald-400 mb-3 group-hover:translate-x-1 transition-transform">
                  {state}
                </p>
                <p className="text-[13px] font-bold text-zinc-400 group-hover:text-zinc-200 transition-colors leading-relaxed uppercase tracking-tight">
                  {description}
                </p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
