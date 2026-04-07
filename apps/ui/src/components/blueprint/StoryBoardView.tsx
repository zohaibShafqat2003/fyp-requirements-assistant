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
      whileHover={{ y: -3, scale: 1.02 }}
      className="rounded-xl border border-white/5 bg-zinc-900/40 p-5 shadow-[inset_1px_1px_2px_rgba(255,255,255,0.02)] hover:shadow-[0_8px_30px_rgba(0,0,0,0.5)] hover:border-blue-500/40 hover:bg-zinc-800/80 transition-all duration-300 flex flex-col gap-3.5 cursor-pointer group"
    >
      {/* Top Header Row (ID + Priority + NFR) */}
      <div className="flex items-start justify-between gap-2">
        <span className="shrink-0 font-mono text-[10px] text-zinc-500 bg-zinc-950/40 px-2 py-0.5 rounded-md border border-white/5 font-black uppercase tracking-widest group-hover:text-blue-400 group-hover:border-blue-500/30 transition-colors">
          {story.id}
        </span>
        <div className="flex items-center gap-2">
          {(story.linked_nfr_ids?.length ?? 0) > 0 && (
            <span
              className="inline-flex items-center justify-center bg-rose-500/10 text-rose-400 border border-rose-500/20 rounded-md px-1.5 py-0.5 shadow-sm"
              title={`${story.linked_nfr_ids.length} NFR(s)`}
            >
              <Shield className="h-3 w-3 drop-shadow-[0_0_6px_rgba(239,68,68,0.5)]" />
            </span>
          )}
          <span className={pBadge.className + " px-2 py-0.5 rounded-md text-[9px] uppercase tracking-[0.15em] font-black border border-white/5 p-0"}>
            {pBadge.label}
          </span>
        </div>
      </div>

      <p className="text-[12px] font-bold text-zinc-200 leading-snug line-clamp-3 group-hover:text-white transition-colors">
        {story.title ?? (story.story ? story.story.replace(/^As an? [^,]+,?\s*/i, "").slice(0, 100) + "…" : "Untitled")}
      </p>

      {/* Persona & Tags Footer */}
      <div className="flex items-center justify-between pt-2.5 border-t border-white/5 mt-1">
        <div className="flex items-center gap-2 text-[10px]">
          <div className="px-2.5 py-1 rounded-md bg-teal-500/10 border border-teal-500/20 shadow-[inset_0_1px_0_rgba(45,212,191,0.2)] flex items-center gap-1.5">
            <User className="h-3 w-3 text-teal-400" />
            <span className="font-black uppercase tracking-widest text-teal-300 truncate max-w-[120px]">{story.persona}</span>
          </div>
        </div>
        
        {/* Tags */}
        {(story.tags?.length ?? 0) > 0 && (
          <div className="flex -space-x-1">
            {story.tags.slice(0, 3).map((tag, i) => (
              <div
                key={i}
                className="w-5 h-5 rounded-full bg-zinc-800 border-2 border-zinc-900 flex items-center justify-center z-10 hover:z-20 hover:scale-110 transition-transform shadow-sm"
                title={tag}
              >
                <Tag className="h-2.5 w-2.5 text-zinc-400 drop-shadow-sm" />
              </div>
            ))}
            {story.tags.length > 3 && (
              <div className="w-5 h-5 rounded-full bg-zinc-800 border-2 border-zinc-900 flex items-center justify-center z-0 text-[8px] text-zinc-400 font-black tracking-tighter">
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
      const key = s.journey || "Uncategorized";
      const col = map.get(key) ?? [];
      col.push(s);
      map.set(key, col);
    }
    return Array.from(map.entries());
  }, [stories]);

  if (stories.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center h-full text-zinc-500 bg-zinc-950">
        <div className="w-12 h-12 rounded-2xl bg-zinc-900/60 border border-zinc-800 flex items-center justify-center mb-4">
          <MoreHorizontal className="w-5 h-5 text-zinc-600" />
        </div>
        <p className="text-[12px] font-black uppercase tracking-widest text-zinc-600">No stories mapped to board</p>
      </div>
    );
  }

  return (
    <div className="h-full overflow-x-auto overflow-y-hidden bg-zinc-950 px-2 pb-2 scrollbar-none">
      <div className="flex h-full gap-5 pl-8 pr-8 py-8" style={{ minWidth: `${columns.length * 340}px` }}>
        {columns.map(([journey, cols], idx) => (
          <motion.div 
            key={journey}
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: idx * 0.05 }}
            className="flex w-[320px] flex-none flex-col gap-4 rounded-2xl bg-zinc-900/30 backdrop-blur-xl border border-zinc-800/60 p-4 shadow-[0_8px_32px_rgba(0,0,0,0.5)]"
          >
            {/* Column header */}
            <div className="flex items-center justify-between px-1 mb-2">
              <div className="flex flex-col gap-2">
                <span className="flex items-center justify-center px-2 py-0.5 rounded-md bg-blue-500/10 border border-blue-500/20 text-blue-400 text-[10px] font-black tracking-widest shadow-[0_0_8px_rgba(59,130,246,0.2)] w-fit">
                  {cols.length} TIX
                </span>
                <h3 className="text-[13px] font-black text-transparent bg-clip-text bg-gradient-to-r from-zinc-100 to-zinc-400 uppercase tracking-[0.1em] truncate w-[240px]" title={journey}>
                  {journey}
                </h3>
              </div>
              <button className="text-zinc-600 hover:text-blue-400 hover:bg-blue-500/10 p-1.5 rounded-lg transition-colors border border-transparent hover:border-blue-500/20">
                <MoreHorizontal className="w-4 h-4" />
              </button>
            </div>

            {/* Cards */}
            <div className="flex-1 overflow-y-auto space-y-3.5 pb-8 scrollbar-none">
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
