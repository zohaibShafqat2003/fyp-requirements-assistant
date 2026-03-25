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
    className: "bg-blue-500/15 text-blue-300 border-blue-500/25",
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
    <div className={expanded ? "bg-slate-800/20" : ""}>
      <button
        onClick={() => setExpanded((v) => !v)}
        className="w-full text-left px-5 py-3.5 hover:bg-slate-800/30 transition-colors grid grid-cols-[90px_1fr_64px_28px] items-center gap-4 group"
      >
        {/* ID */}
        <span className="text-xs font-mono text-indigo-400/90 bg-indigo-500/8 rounded px-1.5 py-0.5 truncate text-center">
          {story.id.length > 10 ? story.id.slice(0, 10) + "…" : story.id}
        </span>

        {/* Title + Persona row */}
        <div className="min-w-0">
          <p className="text-sm font-medium text-slate-100 truncate leading-snug">
            {displayTitle}
          </p>
          <div className="flex items-center gap-1.5 mt-0.5">
            <User className="h-3 w-3 text-slate-500 shrink-0" />
            <span className="text-xs text-slate-400 truncate">{story.persona}</span>
            {story.tags?.length > 0 && (
              <>
                <span className="text-slate-600 mx-1">&middot;</span>
                <span className="text-xs text-slate-500 truncate">
                  {story.tags.slice(0, 3).join(", ")}
                </span>
              </>
            )}
          </div>
        </div>

        {/* Priority badge */}
        <span
          className={`text-[11px] font-semibold px-2 py-1 rounded-md border text-center whitespace-nowrap ${priority.className}`}
        >
          {priority.label}
        </span>

        {/* Expand chevron */}
        <ChevronRight
          className={`h-4 w-4 text-slate-600 group-hover:text-slate-300 transition-all ${
            expanded ? "rotate-90 text-indigo-400" : ""
          }`}
        />
      </button>

      {expanded && <StoryDetail story={story} devPlan={devPlan} />}
    </div>
  );
}
