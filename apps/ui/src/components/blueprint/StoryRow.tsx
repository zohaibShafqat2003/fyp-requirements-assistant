// apps/ui/src/components/blueprint/StoryRow.tsx
"use client";

import { useState } from "react";
import { ChevronRight, User } from "lucide-react";
import { StoryDetail } from "./StoryDetail";
import type { Story, DevPlan } from "@/types/blueprint";

interface StoryRowProps {
  story: Story;
  devPlan: DevPlan | null;
}

// Exported so StoryTable (or other consumers) can use the same logic
export function getPriorityBadge(
  tags: string[] | undefined | null
): { label: string; className: string } {
  const t = tags ?? [];
  if (t.includes("critical") || t.includes("security"))
    return {
      label: "P1 · Critical",
      className: "bg-red-500/15 text-red-300 border-red-500/25",
    };
  if (
    t.includes("core") ||
    t.includes("billing") ||
    t.includes("payment")
  )
    return {
      label: "P2 · High",
      className: "bg-orange-500/15 text-orange-300 border-orange-500/25",
    };
  if (t.includes("optional") || t.includes("enhancement"))
    return {
      label: "P3 · Low",
      className: "bg-slate-600/20 text-slate-400 border-slate-600/30",
    };
  return {
    label: "P2 · Medium",
    className: "bg-blue-500/10 text-blue-400 border-blue-500/20 shadow-[0_0_8px_rgba(59,130,246,0.1)]",
  };
}

export function StoryRow({ story, devPlan }: StoryRowProps) {
  const [expanded, setExpanded] = useState(false);
  const priority = getPriorityBadge(story.tags);

  // Display title: use explicit title field if present, else derive from story text
  const displayTitle =
    story.title ??
    (story.story
      ? story.story.replace(/^As an? [^,]+,?\s*/i, "").slice(0, 80) + "…"
      : story.id);

  return (
    <div className={expanded ? "bg-zinc-900/60 backdrop-blur-md" : ""}>
      <button
        onClick={() => setExpanded((v) => !v)}
        className="w-full text-left px-5 py-4 hover:bg-zinc-800/40 transition-all grid grid-cols-[90px_1fr_64px_28px] items-center gap-4 group/row"
      >
        {/* ID */}
        <span className="text-[10px] font-black font-mono text-blue-400/90 bg-blue-500/10 border border-blue-500/20 rounded-md px-1.5 py-0.5 truncate text-center shadow-sm">
          {story.id.length > 10 ? story.id.slice(0, 10) + "…" : story.id}
        </span>

        {/* Title + Persona row */}
        <div className="min-w-0">
          <p className="text-[13px] font-black text-zinc-100 truncate tracking-tight group-hover/row:text-white transition-colors">
            {displayTitle}
          </p>
          <div className="flex items-center gap-2 mt-1">
            <User className="h-3 w-3 text-zinc-500 shrink-0" />
            <span className="text-[11px] font-bold text-zinc-500/80 truncate uppercase tracking-wider">{story.persona}</span>
            {story.tags?.length > 0 && (
              <>
                <span className="text-zinc-700 mx-1">&middot;</span>
                <span className="text-[10px] font-bold text-zinc-600 truncate uppercase tracking-widest">
                  {story.tags.slice(0, 3).join(", ")}
                </span>
              </>
            )}
          </div>
        </div>

        {/* Priority badge */}
        <span
          className={`text-[10px] font-black px-2 py-1 rounded-md border text-center uppercase tracking-tighter shadow-sm ${priority.className}`}
        >
          {priority.label}
        </span>

        {/* Expand chevron */}
        <ChevronRight
          className={`h-4 w-4 text-zinc-700 group-hover/row:text-blue-400 transition-all ${
            expanded ? "rotate-90 text-blue-400 shadow-[0_0_10px_rgba(59,130,246,0.3)]" : ""
          }`}
        />
      </button>

      {expanded && <StoryDetail story={story} devPlan={devPlan} />}
    </div>
  );
}
