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
function heatClasses(ratio: number | null): string {
  if (ratio === null) return "bg-zinc-900/40 border-white/5";
  if (ratio >= 0.85) return "bg-emerald-500/10 border-emerald-500/20 shadow-[inset_0_1px_0_rgba(52,211,153,0.2)]";
  if (ratio >= 0.70) return "bg-emerald-400/5 border-emerald-400/10";
  if (ratio >= 0.55) return "bg-amber-500/10 border-amber-500/20";
  if (ratio >= 0.40) return "bg-orange-500/10 border-orange-500/20";
  return "bg-rose-500/10 border-rose-500/20";
}

function heatDot(ratio: number | null): string {
  if (ratio === null) return "bg-zinc-600";
  if (ratio >= 0.85) return "bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.5)]";
  if (ratio >= 0.70) return "bg-emerald-500";
  if (ratio >= 0.55) return "bg-amber-400 shadow-[0_0_8px_rgba(251,191,36,0.5)]";
  if (ratio >= 0.40) return "bg-orange-500";
  return "bg-rose-500 shadow-[0_0_8px_rgba(244,63,94,0.5)]";
}

function heatText(ratio: number | null): string {
  if (ratio === null) return "text-zinc-500";
  if (ratio >= 0.85) return "text-emerald-400";
  if (ratio >= 0.70) return "text-emerald-500";
  if (ratio >= 0.55) return "text-amber-400";
  if (ratio >= 0.40) return "text-orange-400";
  return "text-rose-400";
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
      <div className="flex flex-col items-center justify-center h-full text-zinc-500 bg-zinc-950">
        <p className="text-[12px] font-black uppercase tracking-widest text-zinc-600">No stories mapped to board</p>
      </div>
    );
  }

  return (
    <div className="h-full overflow-y-auto p-8 bg-zinc-950">
      {/* Header & Legend */}
      <div className="mb-8 flex flex-col gap-4">
        <h2 className="text-[13px] font-black uppercase tracking-[0.1em] text-transparent bg-clip-text bg-gradient-to-r from-zinc-100 to-zinc-400">
          Quality Control Heatmap
        </h2>
        <div className="flex items-center gap-3 flex-wrap bg-zinc-900/30 border border-white/5 px-4 py-2.5 rounded-xl w-fit backdrop-blur-xl">
          <span className="text-[10px] font-black uppercase tracking-widest text-zinc-500 border-r border-zinc-800 pr-3 mr-1">Tolerances</span>
          {[
            { label: "Excellent (≥85%)", ratio: 0.9 },
            { label: "Good (≥70%)",      ratio: 0.75 },
            { label: "Fair (≥55%)",      ratio: 0.6 },
            { label: "Weak (≥40%)",      ratio: 0.45 },
            { label: "Poor (<40%)",      ratio: 0.2 },
            { label: "No data",          ratio: null },
          ].map(({ label, ratio }) => (
            <span key={label} className="inline-flex items-center gap-1.5 text-[10px] font-bold text-zinc-400 uppercase tracking-wider">
              <span className={`inline-block h-2 w-2 rounded-full ${heatDot(ratio)}`} />
              {label}
            </span>
          ))}
        </div>
      </div>

      {/* Grid */}
      <div className="grid gap-4" style={{ gridTemplateColumns: "repeat(auto-fill, minmax(200px, 1fr))" }}>
        {stories.map((story) => {
          const ratio = scoreMap.has(story.id) ? scoreMap.get(story.id)! : null;
          const pct   = ratio !== null ? Math.round(ratio * 100) : null;

          return (
            <div
              key={story.id}
              title={`${story.id}${story.title ? " — " + story.title : ""}\n${story.journey}\nScore: ${pct !== null ? pct + "%" : "N/A"} (${heatLabel(ratio)})`}
              className={[
                "group relative rounded-xl p-4 border border-white/5 cursor-default transition-all duration-300 hover:scale-105 hover:z-10",
                heatClasses(ratio),
              ].join(" ")}
            >
              <div className="flex items-center justify-between mb-2">
                {/* ID badge */}
                <p className="font-mono text-[10px] font-black tracking-widest uppercase bg-zinc-950/40 px-2 py-0.5 rounded-md border border-white/5 text-zinc-300 group-hover:text-white transition-colors">
                  {story.id}
                </p>
                {/* Indicator dot */}
                <div className={`w-1.5 h-1.5 rounded-full ${heatDot(ratio)}`} />
              </div>

              {/* Title or story snippet */}
              <p className="text-[12px] font-bold text-zinc-400 leading-snug line-clamp-2 group-hover:text-zinc-200 transition-colors">
                {story.title ?? story.story}
              </p>

              {/* Score pill & Journey */}
              <div className="mt-3 flex items-center justify-between border-t border-white/5 pt-3">
                {pct !== null ? (
                  <span className={`text-[11px] font-black uppercase tracking-wider ${heatText(ratio)}`}>
                    {pct}% MATCH
                  </span>
                ) : (
                  <span className="text-[10px] font-bold uppercase tracking-wider text-zinc-600">—</span>
                )}
                <p className="text-[9px] font-bold uppercase tracking-widest text-zinc-500 truncate max-w-[80px]" title={story.journey}>
                  {story.journey?.replace(/_/g, " ")}
                </p>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
