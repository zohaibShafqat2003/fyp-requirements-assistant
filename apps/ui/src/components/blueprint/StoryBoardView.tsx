// apps/ui/src/components/blueprint/StoryBoardView.tsx
"use client";

import { useMemo } from "react";
import { User, Tag, Shield } from "lucide-react";
import type { Story } from "@/types/blueprint";

interface StoryBoardViewProps {
  stories: Story[];
}

interface StoryCardProps {
  story: Story;
}

function StoryCard({ story }: StoryCardProps) {
  return (
    <div className="rounded-lg border border-slate-700/60 bg-slate-800/70 p-3 space-y-2 hover:border-slate-600 transition-colors">
      {/* ID + title */}
      <div className="flex items-start justify-between gap-2">
        <span className="shrink-0 font-mono text-[10px] text-indigo-400 bg-indigo-900/40 px-1.5 py-0.5 rounded">
          {story.id}
        </span>
        {(story.linked_nfr_ids?.length ?? 0) > 0 && (
          <span
            className="inline-flex items-center gap-1 text-[10px] text-amber-400"
            title={`${story.linked_nfr_ids.length} NFR(s)`}
          >
            <Shield className="h-2.5 w-2.5" />
            {story.linked_nfr_ids.length}
          </span>
        )}
      </div>

      {story.title && (
        <p className="text-xs font-medium text-slate-200 leading-snug">
          {story.title}
        </p>
      )}

      <p className="text-[11px] text-slate-400 leading-relaxed line-clamp-3">
        {story.story}
      </p>

      {/* Persona */}
      <div className="flex items-center gap-1 text-[10px] text-slate-500">
        <User className="h-2.5 w-2.5" />
        <span className="truncate">{story.persona}</span>
      </div>

      {/* Tags */}
      {(story.tags?.length ?? 0) > 0 && (
        <div className="flex flex-wrap gap-1">
          {story.tags.slice(0, 4).map((tag) => (
            <span
              key={tag}
              className="inline-flex items-center gap-0.5 rounded px-1.5 py-0.5 text-[9px] font-medium bg-slate-700/80 text-slate-400"
            >
              <Tag className="h-2 w-2" />
              {tag}
            </span>
          ))}
          {story.tags.length > 4 && (
            <span className="text-[9px] text-slate-600">+{story.tags.length - 4}</span>
          )}
        </div>
      )}
    </div>
  );
}

export function StoryBoardView({ stories }: StoryBoardViewProps) {
  // Group stories by journey
  const columns = useMemo(() => {
    const map = new Map<string, Story[]>();
    for (const s of stories) {
      const key = s.journey || "Uncategorised";
      const col = map.get(key) ?? [];
      col.push(s);
      map.set(key, col);
    }
    return Array.from(map.entries());
  }, [stories]);

  if (stories.length === 0) {
    return (
      <div className="flex items-center justify-center h-full text-slate-500 text-sm">
        No stories to display.
      </div>
    );
  }

  return (
    <div className="h-full overflow-x-auto overflow-y-hidden">
      <div className="flex h-full gap-4 p-6" style={{ minWidth: `${columns.length * 280}px` }}>
        {columns.map(([journey, cols]) => (
          <div key={journey} className="flex w-64 flex-none flex-col gap-3">
            {/* Column header */}
            <div className="rounded-md bg-slate-800/60 px-3 py-2 border border-slate-700/40">
              <h3 className="text-xs font-semibold text-slate-300 truncate" title={journey}>
                {journey}
              </h3>
              <p className="text-[10px] text-slate-500 mt-0.5">
                {cols.length} {cols.length === 1 ? "story" : "stories"}
              </p>
            </div>

            {/* Cards */}
            <div className="flex-1 overflow-y-auto space-y-2 pr-0.5">
              {cols.map((story) => (
                <StoryCard key={story.id} story={story} />
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
