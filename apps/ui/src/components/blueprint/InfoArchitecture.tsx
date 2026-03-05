// apps/ui/src/components/blueprint/InfoArchitecture.tsx
import { Network, Navigation } from "lucide-react";
import type { InformationArchitecture } from "@/types/blueprint";

interface InfoArchitectureProps {
  ia: InformationArchitecture;
}

export function InfoArchitecture({ ia }: InfoArchitectureProps) {
  const sections = ia.sections ?? [];
  const navigation = ia.navigation ?? [];

  return (
    <div className="rounded-xl border border-slate-700/40 bg-slate-900/40 overflow-hidden">
      {/* Header */}
      <div className="flex items-center gap-3 px-5 py-3.5 bg-slate-800/40 border-b border-slate-700/30">
        <div className="flex items-center justify-center w-7 h-7 rounded-md bg-violet-500/10 border border-violet-500/20">
          <Network className="h-3.5 w-3.5 text-violet-400" />
        </div>
        <h3 className="text-sm font-semibold text-slate-100">Information Architecture</h3>
        <span className="ml-auto text-xs text-slate-500">
          {sections.length} section{sections.length !== 1 ? "s" : ""}
        </span>
      </div>

      <div className="p-5 space-y-5">
        {/* IA Sections */}
        {sections.length > 0 && (
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-3">
              Sections
            </p>
            <div className="flex flex-wrap gap-2">
              {sections.map((section, i) => (
                <div
                  key={section.name ?? i}
                  className="flex items-start gap-2.5 rounded-lg bg-slate-800/50 border border-slate-700/30 px-3.5 py-2.5 max-w-xs"
                >
                  <div className="shrink-0 w-5 h-5 rounded-full bg-violet-500/15 flex items-center justify-center mt-0.5">
                    <span className="text-[9px] font-bold text-violet-400">{i + 1}</span>
                  </div>
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-slate-200 leading-snug">
                      {section.name}
                    </p>
                    {section.purpose && (
                      <p className="text-xs text-slate-500 mt-0.5 leading-snug">
                        {section.purpose}
                      </p>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Navigation */}
        {navigation.length > 0 && (
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-3 flex items-center gap-1.5">
              <Navigation className="h-3 w-3" />
              Navigation Items
            </p>
            <div className="flex flex-wrap gap-2">
              {navigation.map((item, i) => (
                <div
                  key={item + i}
                  className="flex items-center gap-1.5 rounded-md border border-slate-700/40 bg-slate-800/30 px-3 py-1.5"
                >
                  {i > 0 && (
                    <span className="text-slate-600 text-xs select-none">›</span>
                  )}
                  <span className="text-sm text-slate-300">{item}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
