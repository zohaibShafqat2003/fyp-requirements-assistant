// apps/ui/src/components/blueprint/StoryBoardView.tsx
"use client";

import { useMemo } from "react";
import { User, Tag, Shield, MoreHorizontal } from "lucide-react";
import type { Story } from "@/types/blueprint";
import { motion } from "framer-motion";
import { getPriorityBadge } from "./StoryRow";

interface StoryBoardViewProps {
  stories: Story[];
}

interface StoryCardProps {
  story: Story;
}

function StoryCard({ story }: StoryCardProps) {
  const pBadge = getPriorityBadge(story.tags);
  
  return (
    <motion.div
      layout
      initial={{ opacity: 0, scale: 0.95 }}
      animate={{ opacity: 1, scale: 1 }}
      whileHover={{ y: -3, scale: 1.01 }}
      className="rounded-xl border border-slate-700/60 bg-slate-800/80 p-4 shadow-sm hover:shadow-lg hover:border-indigo-500/50 transition-colors flex flex-col gap-3 cursor-pointer group"
    >
      {/* Top Header Row (ID + Priority) */}
      <div className="flex items-start justify-between gap-2">
        <span className="shrink-0 font-mono text-[10px] text-slate-400 font-semibold group-hover:text-indigo-400 transition-colors">
          {story.id}
        </span>
        <div className="flex items-center gap-1.5">
          {(story.linked_nfr_ids?.length ?? 0) > 0 && (
            <span
              className="inline-flex items-center justify-center bg-rose-500/10 text-rose-400 rounded w-5 h-5"
              title={`${story.linked_nfr_ids.length} NFR(s)`}
            >
              <Shield className="h-3 w-3" />
            </span>
          )}
          <span className={pBadge.className + " px-1.5 py-0.5 rounded text-[9px] uppercase tracking-wider font-bold bg-transparent border-none p-0"}>
            {pBadge.label}
          </span>
        </div>
      </div>

      <p className="text-sm font-semibold text-slate-200 leading-snug line-clamp-2">
        {story.title ?? (story.story ? story.story.replace(/^As an? [^,]+,?\s*/i, "").slice(0, 60) + "…" : "Untitled")}
      </p>

      {/* Persona Footer */}
      <div className="flex items-center justify-between pt-1 border-t border-slate-700/40">
        <div className="flex items-center gap-1.5 text-[10px] text-slate-400">
          <div className="w-5 h-5 rounded-full bg-slate-700 flex items-center justify-center shrink-0">
            <User className="h-3 w-3 text-slate-300" />
          </div>
          <span className="truncate max-w-[120px] font-medium">{story.persona}</span>
        </div>
        
        {/* Tags */}
        {(story.tags?.length ?? 0) > 0 && (
          <div className="flex -space-x-1">
            {story.tags.slice(0, 3).map((tag, i) => (
              <div
                key={i}
                className="w-5 h-5 rounded-full bg-slate-800 border border-slate-600 flex items-center justify-center z-10"
                title={tag}
              >
                <Tag className="h-2.5 w-2.5 text-slate-400" />
              </div>
            ))}
            {story.tags.length > 3 && (
              <div className="w-5 h-5 rounded-full bg-slate-800 border border-slate-600 flex items-center justify-center z-0 text-[8px] text-slate-400 font-bold">
                +{story.tags.length - 3}
              </div>
            )}
          </div>
        )}
      </div>
    </motion.div>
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
    <div className="h-full overflow-x-auto overflow-y-hidden bg-slate-950 px-2 pb-2">
      <div className="flex h-full gap-5 p-6" style={{ minWidth: `${columns.length * 320}px` }}>
        {columns.map(([journey, cols], idx) => (
          <motion.div 
            key={journey}
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: idx * 0.05 }}
            className="flex w-80 flex-none flex-col gap-3 rounded-2xl bg-slate-900/40 backdrop-blur-md border border-slate-800/80 p-3 shadow-sm"
          >
            {/* Column header */}
            <div className="flex items-center justify-between px-2 py-1 mb-1">
              <div className="flex items-center gap-2">
                <span className="flex items-center justify-center w-5 h-5 rounded bg-indigo-500/20 text-indigo-400 text-[10px] font-bold">
                  {cols.length}
                </span>
                <h3 className="text-sm font-bold text-slate-200 uppercase tracking-wide truncate max-w-[180px]" title={journey}>
                  {journey}
                </h3>
              </div>
              <button className="text-slate-500 hover:text-slate-300 transition-colors">
                <MoreHorizontal className="w-4 h-4" />
              </button>
            </div>

            {/* Cards */}
            <div className="flex-1 overflow-y-auto space-y-3 px-1 pb-4 custom-scrollbar">
              {cols.map((story) => (
                <StoryCard key={story.id} story={story} />
              ))}
            </div>
          </motion.div>
        ))}
      </div>
    </div>
  );
}
