import type { GapReport } from "@/types/gaps";
import { motion } from "framer-motion";
import { Network, Users, Zap, FileWarning, Layers, CheckCircle2, AlertTriangle } from "lucide-react";

const EMPTY: string[] = [];

export function GapPanel({ report }: { report: GapReport }) {
  const summary = report.coverage?.summary;
  const journeysCovered = summary?.journeys_covered ?? EMPTY;
  const journeysMissing = summary?.journeys_missing ?? EMPTY;
  const rolesCovered = summary?.roles_covered ?? EMPTY;
  const rolesMissing = summary?.roles_missing ?? EMPTY;
  const nfrCovered = summary?.nfr_categories_covered ?? EMPTY;
  const nfrMissing = summary?.nfr_categories_missing ?? EMPTY;
  const gaps = report.coverage?.gaps ?? [];
  const duplicates = report.dedupe?.merges ?? [];

  const hasCoverageData =
    journeysCovered.length + journeysMissing.length +
    rolesCovered.length + rolesMissing.length +
    nfrCovered.length + nfrMissing.length > 0;

  return (
    <div className="space-y-6">
      {/* ── COVERAGE SUMMARY NODES ── */}
      <motion.div 
        initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}
        className="rounded-2xl border border-white/5 bg-zinc-900/60 p-6 flex flex-col xl:flex-row gap-6 items-start xl:items-center justify-between shadow-[inset_1px_1px_2px_rgba(255,255,255,0.02)]"
      >
        <div className="flex flex-col gap-1 items-start">
           <div className="flex items-center gap-2">
            <div className="p-1 rounded bg-blue-500/10 border border-blue-500/20 shadow-[0_0_8px_rgba(59,130,246,0.2)]">
              <Layers className="w-4 h-4 text-blue-400" />
            </div>
            <h3 className="text-[13px] font-black uppercase tracking-[0.2em] text-zinc-300">Coverage Dash</h3>
           </div>
           <p className="text-[10px] font-bold tracking-widest uppercase text-zinc-500 max-w-[200px] mt-1">Cross-matrix linking verification</p>
        </div>
        
        {!hasCoverageData ? (
          <div className="flex-1 w-full bg-zinc-950/40 rounded-xl border border-white/5 p-4 text-center">
             <p className="text-[11px] font-black uppercase tracking-widest text-zinc-600">No coverage tags detected</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 flex-1 w-full">
            {/* Journeys */}
            <div className="rounded-xl border border-white/5 bg-zinc-950/40 p-4 shadow-inner">
              <p className="text-[11px] font-black uppercase tracking-widest text-blue-400 flex items-center gap-2 mb-3 drop-shadow-[0_0_8px_rgba(59,130,246,0.3)]">
                <Network className="w-3.5 h-3.5" /> Journeys
              </p>
              <div className="flex justify-between items-center text-sm">
                <div className="flex flex-col">
                  <span className="text-emerald-400 font-black text-2xl">{journeysCovered.length}</span>
                  <span className="text-[9px] text-zinc-500 uppercase tracking-widest font-black">Covered</span>
                </div>
                <div className="w-px h-8 bg-zinc-800" />
                <div className="flex flex-col items-end">
                  <span className="text-rose-400/80 font-black text-2xl">{journeysMissing.length}</span>
                  <span className="text-[9px] text-zinc-500 uppercase tracking-widest font-black">Missing</span>
                </div>
              </div>
            </div>

            {/* Personas/Roles */}
            <div className="rounded-xl border border-white/5 bg-zinc-950/40 p-4 shadow-inner">
              <p className="text-[11px] font-black uppercase tracking-widest text-blue-400 flex items-center gap-2 mb-3 drop-shadow-[0_0_8px_rgba(59,130,246,0.3)]">
                <Users className="w-3.5 h-3.5" /> Roles
              </p>
              <div className="flex justify-between items-center text-sm">
                <div className="flex flex-col">
                  <span className="text-emerald-400 font-black text-2xl">{rolesCovered.length}</span>
                  <span className="text-[9px] text-zinc-500 uppercase tracking-widest font-black">Covered</span>
                </div>
                <div className="w-px h-8 bg-zinc-800" />
                <div className="flex flex-col items-end">
                  <span className="text-rose-400/80 font-black text-2xl">{rolesMissing.length}</span>
                  <span className="text-[9px] text-zinc-500 uppercase tracking-widest font-black">Missing</span>
                </div>
              </div>
            </div>

            {/* NFR Categories */}
            <div className="rounded-xl border border-white/5 bg-zinc-950/40 p-4 shadow-inner">
              <p className="text-[11px] font-black uppercase tracking-widest text-blue-400 flex items-center gap-2 mb-3 drop-shadow-[0_0_8px_rgba(59,130,246,0.3)]">
                <Zap className="w-3.5 h-3.5" /> NFRs
              </p>
              <div className="flex justify-between items-center text-sm">
                <div className="flex flex-col">
                  <span className="text-emerald-400 font-black text-2xl">{nfrCovered.length}</span>
                  <span className="text-[9px] text-zinc-500 uppercase tracking-widest font-black">Covered</span>
                </div>
                <div className="w-px h-8 bg-zinc-800" />
                <div className="flex flex-col items-end">
                  <span className="text-rose-400/80 font-black text-2xl">{nfrMissing.length}</span>
                  <span className="text-[9px] text-zinc-500 uppercase tracking-widest font-black">Missing</span>
                </div>
              </div>
            </div>
          </div>
        )}
      </motion.div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-start">
        {/* ── COVERAGE GAPS PANE ── */}
        <motion.div 
          initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.1 }}
          className="rounded-2xl border border-white/5 bg-zinc-900/40 p-5 shadow-sm flex flex-col xl:h-[450px]"
        >
          <div className="flex items-center justify-between mb-5 shrink-0">
            <h3 className="text-[12px] font-black uppercase tracking-[0.2em] text-zinc-400 flex items-center gap-2">
              <FileWarning className="w-4 h-4 text-amber-500 drop-shadow-[0_0_4px_rgba(245,158,11,0.5)]" /> Coverage Gaps
            </h3>
            <span className="bg-zinc-800 border border-white/5 text-zinc-400 text-[10px] uppercase font-black tracking-widest px-2.5 py-0.5 rounded-md">{gaps.length}</span>
          </div>
          
          <div className="flex-1 overflow-y-auto space-y-3 pr-2 scrollbar-none">
            {gaps.length === 0 ? (
              <div className="flex items-center gap-2 px-4 py-3 bg-emerald-500/10 border border-emerald-500/20 rounded-xl text-emerald-400">
                <CheckCircle2 className="w-4 h-4" />
                <p className="text-[12px] font-bold uppercase tracking-widest">No trace gaps detected.</p>
              </div>
            ) : (
              gaps.map((g, idx) => (
                <div
                  key={idx}
                  className={`p-4 rounded-xl border flex flex-col gap-2.5 shadow-sm transition-colors hover:bg-zinc-800/20 ${
                    g.severity === "high"
                      ? "bg-rose-500/5 border-rose-500/20 hover:border-rose-500/40"
                      : g.severity === "med"
                        ? "bg-amber-500/5 border-amber-500/20 hover:border-amber-500/40"
                        : "bg-zinc-900/60 border-white/5"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span
                      className={`text-[9px] font-black uppercase tracking-widest px-2 py-0.5 rounded-md border ${
                        g.severity === "high"
                          ? "bg-rose-500/10 text-rose-400 border-rose-500/20"
                          : g.severity === "med"
                            ? "bg-amber-500/10 text-amber-400 border-amber-500/20"
                            : "bg-zinc-800/80 text-zinc-400 border-white/5"
                      }`}
                    >
                      {(g.type ?? "").replace(/_/g, " ")}
                    </span>
                    {g.severity === "high" && <span className="text-[10px] text-rose-500 font-black uppercase tracking-widest flex items-center gap-1"><AlertTriangle className="w-3 h-3" /> CRITICAL</span>}
                  </div>
                  <p className="text-[12px] text-zinc-300 font-medium leading-relaxed">{g.message}</p>
                </div>
              ))
            )}
          </div>
        </motion.div>

        {/* ── DUPLICATE STORIES PANE ── */}
        <motion.div 
          initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.2 }}
          className="rounded-2xl border border-white/5 bg-zinc-900/40 p-5 shadow-sm flex flex-col xl:h-[450px]"
        >
          <div className="flex items-center justify-between mb-5 shrink-0">
            <h3 className="text-[12px] font-black uppercase tracking-[0.2em] text-zinc-400 flex items-center gap-2">
              <Layers className="w-4 h-4 text-blue-400 drop-shadow-[0_0_4px_rgba(59,130,246,0.5)]" /> Redundancies
            </h3>
            <span className="bg-zinc-800 border border-white/5 text-zinc-400 text-[10px] uppercase font-black tracking-widest px-2.5 py-0.5 rounded-md">{duplicates.length}</span>
          </div>

          <div className="flex-1 overflow-y-auto space-y-3 pr-2 scrollbar-none">
            {duplicates.length === 0 ? (
               <div className="flex items-center gap-2 px-4 py-3 bg-emerald-500/10 border border-emerald-500/20 rounded-xl text-emerald-400">
                 <CheckCircle2 className="w-4 h-4" />
                 <p className="text-[12px] font-bold uppercase tracking-widest">No duplicates detected.</p>
               </div>
            ) : (
              duplicates.map((m, idx) => (
                <div key={idx} className="p-4 rounded-xl border border-white/5 bg-zinc-900/80 shadow-inner flex flex-col gap-3">
                  <div className="flex items-center gap-3">
                    <span className="text-[11px] font-mono font-bold text-blue-400 bg-blue-500/10 border border-blue-500/20 px-2.5 py-1 rounded-md">{m.keep_id}</span>
                    <span className="text-zinc-600 font-bold text-[10px] uppercase tracking-widest">vs</span>
                    <span className="text-[11px] font-mono font-bold text-zinc-500 bg-zinc-800/80 border border-white/5 px-2.5 py-1 rounded-md line-through">{m.drop_id}</span>
                  </div>
                  <div className="flex items-center justify-between text-[10px] font-black uppercase tracking-[0.2em]">
                    <span className="text-zinc-500">Similarity: <span className="text-blue-400">{(m.score * 100).toFixed(1)}%</span></span>
                    <span className={m.strength === "strong" ? "text-rose-400" : "text-amber-400"}>{m.strength} Match</span>
                  </div>
                </div>
              ))
            )}
          </div>
        </motion.div>
      </div>
    </div>
  );
}
