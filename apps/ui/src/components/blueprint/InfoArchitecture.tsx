// apps/ui/src/components/blueprint/InfoArchitecture.tsx
import { Network, Navigation, ChevronRight } from "lucide-react";
import type { InformationArchitecture } from "@/types/blueprint";

interface InfoArchitectureProps {
  ia: InformationArchitecture;
}

export function InfoArchitecture({ ia }: InfoArchitectureProps) {
  const sections = ia.sections ?? [];
  const navigation = ia.navigation ?? [];

  return (
    <div className="space-y-12">
      {/* ── Hierarchy Mapping ── */}
      <div className="space-y-6">
        <div className="flex items-center gap-3 px-1">
          <div className="w-1.5 h-1.5 rounded-full bg-emerald-500 shadow-[0_0_8px_rgba(16,185,129,1)]" />
          <h3 className="text-[11px] font-black text-zinc-500 uppercase tracking-[0.3em]">Hierarchical Segmentation</h3>
          <div className="h-px flex-1 bg-white/5 ml-4" />
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {sections.map((section, i) => (
            <div
              key={section.name ?? i}
              className="group relative p-6 rounded-2xl border border-white/5 bg-zinc-900/40 hover:bg-zinc-900/60 hover:border-emerald-500/30 transition-all duration-500 shadow-xl ring-1 ring-white/5"
            >
              <div className="absolute top-0 right-0 p-4 opacity-10 group-hover:opacity-30 transition-opacity">
                <Network className="w-12 h-12 text-emerald-500" />
              </div>
              
              <div className="flex items-center gap-4 mb-4">
                <div className="w-8 h-8 rounded-xl bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center text-[11px] font-black text-emerald-400 shadow-[0_0_15px_rgba(16,185,129,0.1)] group-hover:scale-110 group-hover:bg-emerald-500/20 transition-all">
                  {String(i + 1).padStart(2, "0")}
                </div>
                <h4 className="text-[14px] font-black text-zinc-100 uppercase tracking-widest">{section.name}</h4>
              </div>
              
              {section.purpose && (
                <p className="text-[12px] font-bold text-zinc-500 leading-relaxed uppercase tracking-tight group-hover:text-zinc-400 transition-colors">
                  {section.purpose}
                </p>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* ── Navigation Conduit ── */}
      {navigation.length > 0 && (
        <div className="space-y-6">
          <div className="flex items-center gap-3 px-1">
            <div className="w-1.5 h-1.5 rounded-full bg-emerald-500 shadow-[0_0_8px_rgba(16,185,129,1)]" />
            <h3 className="text-[11px] font-black text-zinc-500 uppercase tracking-[0.3em]">Access Path Blueprint</h3>
            <div className="h-px flex-1 bg-white/5 ml-4" />
          </div>

          <div className="p-8 rounded-3xl border border-white/5 bg-zinc-950/60 flex flex-wrap items-center gap-4 relative overflow-hidden shadow-inner">
             {/* Abstract background graphics */}
             <div className="absolute inset-0 opacity-[0.03] pointer-events-none">
                <div className="absolute top-0 left-0 w-full h-full bg-[radial-gradient(circle_at_20%_30%,#10b981_0%,transparent_50%)]" />
             </div>

            {navigation.map((item, i) => (
              <div key={item + i} className="flex items-center gap-4 group">
                <div className="relative">
                  <div className="px-5 py-2.5 rounded-xl border border-white/10 bg-zinc-900 shadow-2xl group-hover:border-emerald-500/40 group-hover:shadow-[0_0_20px_rgba(16,185,129,0.15)] transition-all duration-300">
                    <span className="text-[12px] font-black text-zinc-200 uppercase tracking-[0.1em] group-hover:text-white transition-colors">{item}</span>
                  </div>
                </div>
                {i < navigation.length - 1 && (
                  <div className="flex items-center">
                    <div className="w-6 h-[2px] bg-gradient-to-r from-emerald-500/40 to-emerald-500/10" />
                    <ChevronRight className="w-3.5 h-3.5 text-emerald-500/40 animate-pulse" />
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
