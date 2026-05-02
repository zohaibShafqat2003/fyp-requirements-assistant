// apps/ui/src/components/blueprint/StoryFilter.tsx
"use client";

import { Search, X } from "lucide-react";

interface StoryFilterProps {
  value: string;
  onChange: (value: string) => void;
  totalCount: number;
  filteredCount: number;
}

export function StoryFilter({
  value,
  onChange,
  totalCount,
  filteredCount,
}: StoryFilterProps) {
  return (
    <div className="flex items-center gap-4">
      <div className="relative flex-1 max-w-md">
        <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
        <input
          type="text"
          placeholder="Search stories by ID, persona, journey…"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          className="w-full rounded-lg border border-slate-600/50 bg-slate-800/80 pl-10 pr-9 py-2.5 text-[10px] text-slate-100 placeholder:text-slate-500 focus:border-indigo-500/60 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 transition-colors"
        />
        {value && (
          <button
            onClick={() => onChange("")}
            className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-200 transition-colors"
          >
            <X className="h-4 w-4" />
          </button>
        )}
      </div>

      <div className="flex items-center gap-1.5 shrink-0">
        <span className="text-[10px] font-bold text-slate-100 tabular-nums">
          {value ? filteredCount : totalCount}
        </span>
        {value && (
          <span className="text-[10px] text-slate-500">/ {totalCount}</span>
        )}
        <span className="text-[10px] text-slate-400">stories</span>
      </div>
    </div>
  );
}
