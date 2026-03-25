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
    <div className="rounded-xl border border-white/5 bg-zinc-900/40 overflow-hidden shadow-sm">
      {/* Header */}
      <div className="flex items-center gap-3 px-6 py-4 bg-zinc-900/40 border-b border-white/5">
        <div className="flex items-center justify-center w-8 h-8 rounded-lg bg-blue-500/10 border border-blue-500/20 shadow-[inset_0_1px_0_rgba(255,255,255,0.05),0_0_8px_rgba(59,130,246,0.2)]">
          <Network className="h-4 w-4 text-blue-400 drop-shadow-[0_0_8px_rgba(59,130,246,0.5)]" />
        </div>
        <h3 className="text-[13px] font-bold text-zinc-100 uppercase tracking-widest">Information Architecture</h3>
        <span className="ml-auto text-[10px] uppercase font-bold text-zinc-500 tracking-wider">
          {sections.length} Section{sections.length !== 1 ? "s" : ""}
        </span>
      </div>

      <div className="p-6 space-y-7">
        {/* IA Sections */}
        {sections.length > 0 && (
          <div>
            <p className="text-[10px] font-black uppercase tracking-[0.2em] text-zinc-500 mb-3.5">
              Sections
            </p>
            <div className="flex flex-wrap gap-3">
              {sections.map((section, i) => (
                <div
                  key={section.name ?? i}
                  className="flex items-start gap-3 rounded-xl bg-zinc-900/50 hover:bg-zinc-800/40 transition-colors border border-white/5 shadow-[inset_1px_1px_2px_rgba(255,255,255,0.02)] px-4 py-3 max-w-xs"
                >
                  <div className="shrink-0 w-6 h-6 rounded-full bg-blue-500/10 border border-blue-500/20 flex items-center justify-center mt-0.5 shadow-sm">
                    <span className="text-[10px] font-black text-blue-400">{i + 1}</span>
                  </div>
                  <div className="min-w-0">
                    <p className="text-[13px] font-bold text-zinc-200 leading-snug">
                      {section.name}
                    </p>
                    {section.purpose && (
                      <p className="text-[11px] font-medium text-zinc-400 mt-1 leading-snug">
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
            <p className="text-[10px] font-black uppercase tracking-[0.2em] text-zinc-500 mb-3.5 flex items-center gap-2">
              <Navigation className="h-3.5 w-3.5 text-blue-400" />
              Navigation Flow
            </p>
            <div className="flex flex-wrap items-center gap-2">
              {navigation.map((item, i) => (
                <div key={item + i} className="flex items-center gap-2">
                  <div className="flex items-center gap-1.5 rounded-md border border-white/5 bg-zinc-900/40 px-3.5 py-1.5 shadow-[inset_1px_1px_2px_rgba(255,255,255,0.02)]">
                    <span className="text-[12px] font-bold text-zinc-300 tracking-wide">{item}</span>
                  </div>
                  {i < navigation.length - 1 && (
                    <span className="text-zinc-600 font-bold px-1 select-none">→</span>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
