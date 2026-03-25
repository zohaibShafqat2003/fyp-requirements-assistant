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
  const [expanded, setExpanded] = useState(false);

  const allAC = [
    ...(screen.ui_acceptance_criteria ?? []),
    ...(globalUiAc ?? []),
  ];
  const stateEntries = Object.entries(screen.states ?? {});
  const derivedIds = screen.derived_from_story_ids ?? [];
  const permissions = screen.permissions_required ?? [];

  return (
    <div className="rounded-xl border border-white/5 bg-zinc-900/40 overflow-hidden shadow-sm transition-colors hover:border-zinc-700/60">

      {/* ── Card header — always visible ── */}
      <button
        onClick={() => setExpanded((v) => !v)}
        className="w-full text-left group"
      >
        <div className="flex items-start gap-4 px-6 py-5 hover:bg-zinc-800/30 transition-colors">
          {/* Screen icon */}
          <div className="shrink-0 w-10 h-10 rounded-xl bg-blue-500/10 border border-blue-500/20 shadow-[inset_0_1px_0_rgba(255,255,255,0.05),0_0_12px_rgba(59,130,246,0.2)] flex items-center justify-center mt-0.5">
            <Monitor className="h-4.5 w-4.5 text-blue-400 drop-shadow-[0_0_8px_rgba(59,130,246,0.5)]" />
          </div>

          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-3 flex-wrap">
              <h4 className="text-[15px] font-bold text-zinc-100 tracking-tight">
                {formatScreenName(screen.name)}
              </h4>
              {screen.journey && (
                <span className={`text-[9px] uppercase tracking-[0.1em] px-2 py-0.5 rounded-md border font-black ${journeyColor(screen.journey)}`}>
                  {screen.journey.replace(/_/g, " ")}
                </span>
              )}
              {permissions.length > 0 && (
                <span className="flex items-center gap-1.5 text-[10px] uppercase font-bold text-zinc-500">
                  <Lock className="h-3 w-3" />
                  {permissions.join(", ")}
                </span>
              )}
            </div>
            <p className="text-[13px] font-medium text-zinc-400 mt-1 leading-snug">{screen.purpose}</p>

            {/* Derived story IDs */}
            {derivedIds.length > 0 && (
              <div className="flex items-center gap-2 mt-3 flex-wrap">
                <span className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-widest text-zinc-500 shrink-0">
                  <Link className="h-3 w-3" />
                  Derived Trace:
                </span>
                {derivedIds.map((sid) => (
                  <Badge
                    key={sid}
                    variant="outline"
                    className="text-[10px] font-mono px-2 py-0.5 border-blue-500/20 text-blue-400 bg-blue-500/10 whitespace-nowrap shadow-[inset_0_1px_0_rgba(255,255,255,0.05)] rounded-md"
                  >
                    {sid}
                  </Badge>
                ))}
              </div>
            )}
          </div>

          {/* Component count + expand arrow */}
          <div className="shrink-0 flex items-center gap-3">
            <span className="text-[10px] font-black tracking-wider uppercase text-zinc-500 bg-zinc-800/80 border border-zinc-700/50 px-2.5 py-1 rounded-md shadow-sm">
              {screen.components?.length ?? 0} components
            </span>
            <div className="w-6 h-6 rounded-full bg-zinc-800/40 flex items-center justify-center border border-zinc-700/50 group-hover:bg-zinc-700/60 transition-colors">
              {expanded ? (
                <ChevronDown className="h-4 w-4 text-zinc-400" />
              ) : (
                <ChevronRight className="h-4 w-4 text-zinc-400" />
              )}
            </div>
          </div>
        </div>
      </button>


      {/* Expanded detail */}
      {expanded && (
        <div className="border-t border-white/5 bg-zinc-950/40 px-6 py-6 space-y-7">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">

            {/* Wireframe diagram */}
            <div>
              <p className="text-[10px] font-black uppercase tracking-[0.2em] text-zinc-500 mb-3.5">
                Component Layout
              </p>
              <WireframeBlock
                components={screen.components ?? []}
                screenName={screen.name}
              />
            </div>

            {/* UI Acceptance Criteria */}
            {allAC.length > 0 && (
              <div>
                <p className="text-[10px] font-black uppercase tracking-[0.2em] text-zinc-500 mb-3.5 flex items-center gap-2">
                  <CheckSquare className="h-3.5 w-3.5 text-blue-400" />
                  Acceptance Criteria ({allAC.length})
                </p>
                <div className="space-y-2.5">
                  {allAC.map((ac, i) => (
                    <div key={i} className="flex gap-3 text-[13px] font-medium text-zinc-300 leading-snug p-3 rounded-lg border border-white/5 bg-zinc-900/40 shadow-[inset_1px_1px_2px_rgba(255,255,255,0.02)] transition-colors hover:border-blue-500/20">
                      <span className="shrink-0 w-5 h-5 rounded-full bg-blue-500/10 text-blue-400 flex items-center justify-center text-[10px] border border-blue-500/20 mt-0.5 font-bold shadow-sm">
                        ✓
                      </span>
                      <span className="pt-0.5">{ac}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* UI States */}
          {stateEntries.length > 0 && (
            <div>
              <p className="text-[10px] font-black uppercase tracking-[0.2em] text-zinc-500 mb-3 flex items-center gap-2">
                <BookOpen className="h-3.5 w-3.5 text-blue-400" />
                UI States
              </p>
              <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
                {stateEntries.map(([state, description]) => (
                  <div
                    key={state}
                    className="rounded-xl border border-white/5 bg-zinc-900/50 hover:bg-zinc-800/40 transition-colors px-4 py-3 shadow-[inset_1px_1px_2px_rgba(255,255,255,0.02)]"
                  >
                    <p className="text-[10px] font-black uppercase tracking-widest text-zinc-400 mb-1.5">
                      {state}
                    </p>
                    <p className="text-[12px] font-medium text-zinc-300 leading-snug">{description}</p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
