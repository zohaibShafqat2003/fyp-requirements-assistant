// apps/ui/src/components/blueprint/ViewModeToggle.tsx
"use client";

import { LayoutDashboard, FileText, Columns3, Grid3x3, Activity } from "lucide-react";
import type { ViewMode } from "@/types/blueprint";

interface ViewModeToggleProps {
  current: ViewMode;
  onChange: (mode: ViewMode) => void;
}

const MODES: { id: ViewMode; label: string; Icon: React.ComponentType<{ className?: string }> }[] = [
  { id: "blueprint", label: "Blueprint", Icon: LayoutDashboard },
  { id: "document",  label: "Document",  Icon: FileText },
  { id: "board",     label: "Board",     Icon: Columns3 },
  { id: "heatmap",   label: "Heatmap",   Icon: Grid3x3  },
  { id: "pipeline",  label: "Live",      Icon: Activity },
];

export function ViewModeToggle({ current, onChange }: ViewModeToggleProps) {
  return (
    <div className="flex items-center rounded-lg border border-slate-700 bg-slate-900 p-0.5 gap-0.5">
      {MODES.map(({ id, label, Icon }) => {
        const active = current === id;
        return (
          <button
            key={id}
            onClick={() => onChange(id)}
            className={[
              "inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-[8px] font-medium transition-colors",
              active
                ? "bg-indigo-600 text-white shadow-sm"
                : "text-slate-400 hover:text-slate-200 hover:bg-slate-800",
            ].join(" ")}
            title={label}
          >
            <Icon className="h-3 w-3" />
            {label}
          </button>
        );
      })}
    </div>
  );
}
