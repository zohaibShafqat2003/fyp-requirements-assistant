// apps/ui/src/components/blueprint/HeatmapView.tsx
"use client";

import { useMemo } from "react";
import type { Story } from "@/types/blueprint";
import type { QualityReport } from "@/types/quality";

interface HeatmapViewProps {
  stories: Story[];
  qualityReport: QualityReport | null;
}

/** Returns a Tailwind bg class based on a 0-1 ratio */
function heatColor(ratio: number | null): string {
  if (ratio === null) return "bg-slate-700/40";
  if (ratio >= 0.85) return "bg-emerald-500/80";
  if (ratio >= 0.70) return "bg-emerald-600/70";
  if (ratio >= 0.55) return "bg-yellow-500/70";
  if (ratio >= 0.40) return "bg-orange-500/70";
  return "bg-red-500/70";
}

function heatLabel(ratio: number | null): string {
  if (ratio === null) return "No score";
  if (ratio >= 0.85) return "Excellent";
  if (ratio >= 0.70) return "Good";
  if (ratio >= 0.55) return "Fair";
  if (ratio >= 0.40) return "Weak";
  return "Poor";
}

export function HeatmapView({ stories, qualityReport }: HeatmapViewProps) {
  // Build a map: story_id → normalized ratio (0-1)
  const scoreMap = useMemo(() => {
    const map = new Map<string, number>();
    if (!qualityReport) return map;
    for (const sq of qualityReport.story_scores) {
      // Support both flat (AF) and nested (native) validator shapes
      const invest = sq.invest_score ?? sq.invest?.total_invest ?? 0;
      const iso    = sq.iso_score    ?? sq.iso?.total_iso        ?? 0;
      const ratio  = (invest + iso) / 11; // max = 6 (INVEST) + 5 (ISO)
      map.set(sq.story_id, Math.min(1, Math.max(0, ratio)));
    }
    return map;
  }, [qualityReport]);

  if (stories.length === 0) {
    return (
      <div className="flex items-center justify-center h-full text-slate-500 text-sm">
        No stories to display.
      </div>
    );
  }

  return (
    <div className="h-full overflow-y-auto p-6">
      {/* Legend */}
      <div className="mb-6 flex items-center gap-3 flex-wrap">
        <span className="text-xs text-slate-500 font-medium">Quality Score:</span>
        {[
          { label: "Excellent (≥85%)", color: "bg-emerald-500/80" },
          { label: "Good (≥70%)",      color: "bg-emerald-600/70" },
          { label: "Fair (≥55%)",      color: "bg-yellow-500/70" },
          { label: "Weak (≥40%)",      color: "bg-orange-500/70" },
          { label: "Poor (<40%)",      color: "bg-red-500/70" },
          { label: "No data",          color: "bg-slate-700/40" },
        ].map(({ label, color }) => (
          <span key={label} className="inline-flex items-center gap-1.5 text-[11px] text-slate-400">
            <span className={`inline-block h-3 w-3 rounded-sm ${color}`} />
            {label}
          </span>
        ))}
      </div>

      {/* Grid */}
      <div className="grid gap-2" style={{ gridTemplateColumns: "repeat(auto-fill, minmax(160px, 1fr))" }}>
        {stories.map((story) => {
          const ratio = scoreMap.has(story.id) ? scoreMap.get(story.id)! : null;
          const pct   = ratio !== null ? Math.round(ratio * 100) : null;

          return (
            <div
              key={story.id}
              title={`${story.id}${story.title ? " — " + story.title : ""}\n${story.journey}\nScore: ${pct !== null ? pct + "%" : "N/A"} (${heatLabel(ratio)})`}
              className={[
                "group relative rounded-lg p-3 border border-white/5 cursor-default transition-opacity hover:opacity-90",
                heatColor(ratio),
              ].join(" ")}
            >
              {/* ID badge */}
              <p className="font-mono text-[10px] font-semibold text-white/90 mb-1">
                {story.id}
              </p>

              {/* Title or story snippet */}
              <p className="text-[11px] text-white/80 leading-snug line-clamp-2">
                {story.title ?? story.story}
              </p>

              {/* Score pill */}
              <div className="mt-2">
                {pct !== null ? (
                  <span className="text-[10px] font-bold text-white/90 bg-black/20 rounded px-1.5 py-0.5">
                    {pct}%
                  </span>
                ) : (
                  <span className="text-[10px] text-white/50">—</span>
                )}
              </div>

              {/* Journey label on hover */}
              <p className="mt-1 text-[9px] text-white/50 truncate">{story.journey}</p>
            </div>
          );
        })}
      </div>
    </div>
  );
}
