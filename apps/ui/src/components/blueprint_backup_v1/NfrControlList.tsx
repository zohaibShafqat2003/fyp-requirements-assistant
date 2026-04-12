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
  security:       { icon: <ShieldCheck className="h-4 w-4" />,   color: "text-red-400",    label: "Security" },
  performance:    { icon: <Zap className="h-4 w-4" />,            color: "text-amber-400",  label: "Performance" },
  audit:          { icon: <ClipboardList className="h-4 w-4" />,  color: "text-teal-400",   label: "Audit" },
  error_handling: { icon: <AlertTriangle className="h-4 w-4" />,  color: "text-orange-400", label: "Error Handling" },
  scalability:    { icon: <Settings className="h-4 w-4" />,        color: "text-violet-400", label: "Scalability" },
  compliance:     { icon: <FileText className="h-4 w-4" />,        color: "text-sky-400",    label: "Compliance" },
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
    <div className="space-y-3">
      {controls.map((nfr: NfrControl, i: number) => {
        const meta = getNfrMeta(nfr.category);
        return (
          <div
            key={i}
            className="rounded-lg border border-slate-700/50 bg-slate-800/40 px-4 py-3 space-y-2"
          >
            {/* Category header */}
            <div className={`flex items-center gap-2 ${meta.color}`}>
              {meta.icon}
              <span className="font-semibold text-sm">{meta.label}</span>
            </div>

            {/* Requirement statement */}
            <p className="text-xs text-slate-300 leading-relaxed">
              {nfr.requirement}
            </p>

            {/* Control list */}
            {(nfr.controls ?? []).length > 0 && (
              <ul className="space-y-0.5 pt-0.5">
                {nfr.controls.map((ctrl: string, j: number) => (
                  <li key={j} className="text-xs text-slate-400 flex gap-1.5">
                    <span className={`mt-0.5 shrink-0 ${meta.color}`}>•</span>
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
