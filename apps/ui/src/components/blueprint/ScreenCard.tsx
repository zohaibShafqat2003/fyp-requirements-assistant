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
  if (!journey) return "bg-slate-700/30 text-slate-400 border-slate-600/30";
  const colors = [
    "bg-blue-500/10 text-blue-300 border-blue-500/20",
    "bg-violet-500/10 text-violet-300 border-violet-500/20",
    "bg-emerald-500/10 text-emerald-300 border-emerald-500/20",
    "bg-orange-500/10 text-orange-300 border-orange-500/20",
    "bg-pink-500/10 text-pink-300 border-pink-500/20",
    "bg-cyan-500/10 text-cyan-300 border-cyan-500/20",
  ];
  let hash = 0;
  for (let i = 0; i < journey.length; i++) hash = journey.charCodeAt(i) + ((hash << 5) - hash);
  return colors[Math.abs(hash) % colors.length];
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
    <div className="rounded-xl border border-slate-700/40 bg-slate-900/40 overflow-hidden">

      {/* ── Card header — always visible ─────────────────────────── */}
      <button
        onClick={() => setExpanded((v) => !v)}
        className="w-full text-left group"
      >
        <div className="flex items-start gap-4 px-5 py-4 hover:bg-slate-800/30 transition-colors">
          {/* Screen icon */}
          <div className="shrink-0 w-8 h-8 rounded-lg bg-green-500/10 border border-green-500/20 flex items-center justify-center mt-0.5">
            <Monitor className="h-4 w-4 text-green-400" />
          </div>

          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-3 flex-wrap">
              <h4 className="text-base font-semibold text-slate-100">
                {formatScreenName(screen.name)}
              </h4>
              {screen.journey && (
                <span className={`text-xs px-2 py-0.5 rounded-md border font-medium ${journeyColor(screen.journey)}`}>
                  {screen.journey.replace(/_/g, " ")}
                </span>
              )}
              {permissions.length > 0 && (
                <span className="flex items-center gap-1 text-xs text-slate-500">
                  <Lock className="h-3 w-3" />
                  {permissions.join(", ")}
                </span>
              )}
            </div>
            <p className="text-sm text-slate-400 mt-1 leading-snug">{screen.purpose}</p>

            {/* Derived story IDs — full ID, always visible */}
            {derivedIds.length > 0 && (
              <div className="flex items-center gap-2 mt-2.5 flex-wrap">
                <span className="flex items-center gap-1 text-xs text-slate-500 shrink-0">
                  <Link className="h-3 w-3" />
                  Derived from:
                </span>
                {derivedIds.map((sid) => (
                  <Badge
                    key={sid}
                    variant="outline"
                    className="text-xs font-mono font-semibold px-2 py-0.5 border-indigo-500/30 text-indigo-300 bg-indigo-500/10 whitespace-nowrap"
                  >
                    {sid}
                  </Badge>
                ))}
              </div>
            )}
          </div>

          {/* Component count + expand arrow */}
          <div className="shrink-0 flex items-center gap-2">
            <span className="text-xs text-slate-500 bg-slate-800/60 px-2 py-0.5 rounded-full">
              {screen.components?.length ?? 0} components
            </span>
            {expanded ? (
              <ChevronDown className="h-4 w-4 text-slate-500 group-hover:text-slate-300 transition-colors" />
            ) : (
              <ChevronRight className="h-4 w-4 text-slate-500 group-hover:text-slate-300 transition-colors" />
            )}
          </div>
        </div>
      </button>

      {/* ── Expanded detail ───────────────────────────────────────── */}
      {expanded && (
        <div className="border-t border-slate-700/30 px-5 py-5 space-y-5">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">

            {/* Wireframe diagram */}
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-3">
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
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-3 flex items-center gap-1.5">
                  <CheckSquare className="h-3.5 w-3.5 text-emerald-400" />
                  UI Acceptance Criteria ({allAC.length})
                </p>
                <ul className="space-y-2">
                  {allAC.map((ac, i) => (
                    <li key={i} className="flex gap-2.5 text-sm text-slate-200 leading-snug">
                      <span className="shrink-0 w-5 h-5 rounded-full bg-emerald-500/12 text-emerald-400 flex items-center justify-center text-xs border border-emerald-500/20 mt-0.5">
                        ✓
                      </span>
                      {ac}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>

          {/* UI States */}
          {stateEntries.length > 0 && (
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-3 flex items-center gap-1.5">
                <BookOpen className="h-3.5 w-3.5 text-blue-400" />
                UI States
              </p>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
                {stateEntries.map(([state, description]) => (
                  <div
                    key={state}
                    className="rounded-lg border border-slate-700/30 bg-slate-800/30 px-3 py-2.5"
                  >
                    <p className="text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-1">
                      {state}
                    </p>
                    <p className="text-xs text-slate-300 leading-snug">{description}</p>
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
