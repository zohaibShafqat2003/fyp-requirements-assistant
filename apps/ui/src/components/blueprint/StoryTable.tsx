// apps/ui/src/components/blueprint/StoryTable.tsx
"use client";

import { useState, useMemo } from "react";
import { ClipboardList, ChevronDown, ChevronRight, Layers } from "lucide-react";
import { StoryFilter } from "./StoryFilter";
import { StoryRow } from "./StoryRow";
import type { Story, DevPlan } from "@/types/blueprint";

interface StoryTableProps {
  stories: Story[];
  devPlan: DevPlan | null;
}

// Format a snake_case journey key into a readable heading
function formatJourney(key: string): string {
  return key.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

export function StoryTable({ stories, devPlan }: StoryTableProps) {
  const [filter, setFilter] = useState("");
  const [collapsedJourneys, setCollapsedJourneys] = useState<Set<string>>(
    new Set()
  );

  // ── Filter ──────────────────────────────────────────────────────────
  const q = filter.toLowerCase().trim();

  const filteredStories = useMemo(() => {
    if (!q) return stories;
    return stories.filter(
      (s) =>
        s.id.toLowerCase().includes(q) ||
        s.persona.toLowerCase().includes(q) ||
        s.journey.toLowerCase().includes(q) ||
        s.story.toLowerCase().includes(q) ||
        (s.title?.toLowerCase().includes(q) ?? false) ||
        s.tags.some((t) => t.toLowerCase().includes(q))
    );
  }, [stories, q]);

  // ── Group by journey ────────────────────────────────────────────────
  const journeyGroups = useMemo(() => {
    const map = new Map<string, Story[]>();
    for (const story of filteredStories) {
      const key = story.journey || "uncategorised";
      if (!map.has(key)) map.set(key, []);
      map.get(key)!.push(story);
    }
    return Array.from(map.entries()).sort(([a], [b]) => a.localeCompare(b));
  }, [filteredStories]);

  const toggleJourney = (journey: string) => {
    setCollapsedJourneys((prev) => {
      const next = new Set(prev);
      if (next.has(journey)) next.delete(journey);
      else next.add(journey);
      return next;
    });
  };

  return (
    <div className="h-full flex flex-col overflow-hidden">

      {/* ── Header bar ───────────────────────────────────────────────── */}
      <div className="shrink-0 px-6 py-5 border-b border-slate-700/50 bg-slate-900/30">
        <div className="flex items-center justify-between gap-6">
          <div className="flex items-center gap-3">
            <div className="flex items-center justify-center w-9 h-9 rounded-lg bg-blue-500/15 border border-blue-500/20">
              <ClipboardList className="h-4.5 w-4.5 text-blue-400" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-slate-50">User Stories</h2>
              <p className="text-xs text-slate-500 mt-0.5">
                {journeyGroups.length} journey{journeyGroups.length !== 1 ? "s" : ""} &middot; grouped by user flow
              </p>
            </div>
          </div>
          <StoryFilter
            value={filter}
            onChange={setFilter}
            totalCount={stories.length}
            filteredCount={filteredStories.length}
          />
        </div>
      </div>

      {/* ── Scrollable journey groups ─────────────────────────────────── */}
      <div className="flex-1 overflow-y-auto px-4 py-4 space-y-4">
        {journeyGroups.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-56 text-slate-500 gap-3">
            <ClipboardList className="h-10 w-10 opacity-20" />
            <p className="text-sm">No stories match &ldquo;{filter}&rdquo;</p>
          </div>
        ) : (
          journeyGroups.map(([journey, journeyStories]) => {
            const isCollapsed = collapsedJourneys.has(journey);
            return (
              <div
                key={journey}
                className="rounded-xl border border-slate-700/40 bg-slate-900/40 overflow-hidden"
              >
                {/* Journey heading */}
                <button
                  onClick={() => toggleJourney(journey)}
                  className="w-full flex items-center gap-3 px-5 py-3.5 bg-slate-800/40 hover:bg-slate-800/60 transition-colors text-left border-b border-slate-700/30"
                >
                  <div className="flex items-center justify-center w-6 h-6 rounded-md bg-indigo-500/10">
                    {isCollapsed ? (
                      <ChevronRight className="h-3.5 w-3.5 text-indigo-400 shrink-0" />
                    ) : (
                      <ChevronDown className="h-3.5 w-3.5 text-indigo-400 shrink-0" />
                    )}
                  </div>
                  <Layers className="h-3.5 w-3.5 text-slate-500" />
                  <span className="text-sm font-semibold tracking-wide text-slate-200">
                    {formatJourney(journey)}
                  </span>
                  <span className="ml-auto text-xs font-medium text-slate-500 bg-slate-800/60 px-2.5 py-0.5 rounded-full">
                    {journeyStories.length}{" "}
                    stor{journeyStories.length !== 1 ? "ies" : "y"}
                  </span>
                </button>

                {/* Column headers row inside each journey group */}
                {!isCollapsed && (
                  <>
                    <div className="px-5 py-2 border-b border-slate-700/20 grid grid-cols-[90px_1fr_64px_28px] gap-4">
                      {(["ID", "STORY", "PRIORITY", ""] as const).map((h) => (
                        <span
                          key={h}
                          className="text-[11px] font-semibold tracking-wider text-slate-500 uppercase"
                        >
                          {h}
                        </span>
                      ))}
                    </div>

                    {/* Story rows */}
                    <div className="divide-y divide-slate-700/20">
                      {journeyStories.map((story) => (
                        <StoryRow
                          key={story.id}
                          story={story}
                          devPlan={devPlan}
                        />
                      ))}
                    </div>
                  </>
                )}
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
