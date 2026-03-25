// apps/ui/src/components/blueprint/NfrControlList.tsx
"use client";

import {
  ShieldCheck,
  Zap,
  ClipboardList,
  AlertTriangle,
  Settings,
  FileText,
} from "lucide-react";
import type { ReactNode } from "react";
import type { NfrControl } from "@/types/blueprint";

interface NfrMeta {
  icon: ReactNode;
  color: string;
  label: string;
}

const CATEGORY_META: Record<string, NfrMeta> = {
  security:       { icon: <ShieldCheck className="h-4 w-4" />,   color: "text-blue-400",    label: "Security" },
  performance:    { icon: <Zap className="h-4 w-4" />,           color: "text-blue-400",    label: "Performance" },
  audit:          { icon: <ClipboardList className="h-4 w-4" />, color: "text-blue-400",    label: "Audit" },
  error_handling: { icon: <AlertTriangle className="h-4 w-4" />, color: "text-blue-400",    label: "Error Handling" },
  scalability:    { icon: <Settings className="h-4 w-4" />,       color: "text-blue-400",    label: "Scalability" },
  compliance:     { icon: <FileText className="h-4 w-4" />,       color: "text-blue-400",    label: "Compliance" },
};

function getNfrMeta(category: string): NfrMeta {
  return (
    CATEGORY_META[category.toLowerCase()] ?? {
      icon: <Settings className="h-4 w-4" />,
      color: "text-slate-400",
      label: category,
    }
  );
}

export function NfrControlList({ controls }: { controls: NfrControl[] }) {
  if (!controls?.length) return null;

  return (
    <div className="space-y-4">
      {controls.map((nfr: NfrControl, i: number) => {
        const meta = getNfrMeta(nfr.category);
        return (
          <div
            key={i}
            className="rounded-xl border border-white/5 bg-zinc-900/40 hover:bg-zinc-800/40 px-5 py-4 space-y-3 shadow-[inset_1px_1px_2px_rgba(255,255,255,0.02)] transition-colors"
          >
            {/* Category header */}
            <div className={`flex items-center gap-2.5 ${meta.color}`}>
              <div className="p-1 rounded bg-blue-500/10 shadow-[0_0_8px_rgba(59,130,246,0.3)]">
                {meta.icon}
              </div>
              <span className="font-bold text-[13px] tracking-tight">{meta.label}</span>
            </div>

            {/* Requirement statement */}
            <p className="text-[12px] font-medium text-zinc-300 leading-relaxed bg-zinc-950/40 p-3 rounded-lg border border-white/5 shadow-inner">
              {nfr.requirement}
            </p>

            {/* Control list */}
            {(nfr.controls ?? []).length > 0 && (
              <ul className="space-y-1.5 pt-1">
                {nfr.controls.map((ctrl: string, j: number) => (
                  <li key={j} className="text-[12px] font-medium text-zinc-400 flex gap-2">
                    <span className={`mt-[1px] shrink-0 font-bold ${meta.color}`}>•</span>
                    <span>{ctrl}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        );
      })}
    </div>
  );
}
