import type { QualityReport, StoryQuality } from "@/types/quality";
import { motion } from "framer-motion";
import { ShieldAlert, AlertTriangle, CheckCircle2 } from "lucide-react";

function getInvestScore(sq: StoryQuality): number {
  return sq.invest_score ?? sq.invest?.total_invest ?? 0;
}
function getIsoScore(sq: StoryQuality): number {
  return sq.iso_score ?? sq.iso?.total_iso ?? 0;
}
function getIssues(sq: StoryQuality): string[] {
  return [...(sq.issues ?? []), ...(sq.notes ?? [])];
}

function formatScore(value: number): string {
  return Number.isFinite(value) ? value.toString() : "0";
}

export function QualityPanel({ report }: { report: QualityReport }) {
  const summary = report.global_summary;

  return (
    <div className="space-y-6">
      {/* ── Global Summary Bento ── */}
      <motion.div 
        initial={{ opacity: 0, scale: 0.98 }} animate={{ opacity: 1, scale: 1 }}
        className="quality-summary rounded-2xl border border-white/5 bg-zinc-900/60 p-6 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-6 shadow-[inset_1px_1px_2px_rgba(255,255,255,0.02)]"
      >
        <div className="space-y-4">
          <p className="text-[11px] font-black uppercase tracking-[0.2em] text-zinc-500">Global Scorecard</p>
          <div className="flex flex-wrap gap-10">
            <div>
              <p className="text-[10px] text-zinc-600 font-bold uppercase tracking-widest mb-1">INVEST Avg</p>
              <div className="flex items-baseline gap-1">
                <p className="text-3xl font-black text-blue-400 tracking-tight drop-shadow-[0_0_8px_rgba(59,130,246,0.3)]">
                  {formatScore(summary.avg_invest)}
                </p>
                <span className="text-zinc-600 text-[14px] font-bold">/6.0</span>
              </div>
            </div>
            <div className="quality-divider w-px h-12 bg-zinc-800" />
            <div>
              <p className="text-[10px] text-zinc-600 font-bold uppercase tracking-widest mb-1">ISO Avg</p>
              <div className="flex items-baseline gap-1">
                <p className="text-3xl font-black text-blue-400 tracking-tight drop-shadow-[0_0_8px_rgba(59,130,246,0.3)]">
                  {formatScore(summary.avg_iso)}
                </p>
                <span className="text-zinc-600 text-[14px] font-bold">/5.0</span>
              </div>
            </div>
          </div>
        </div>
        
        <div className="flex flex-col items-end gap-3 w-full sm:w-auto mt-4 sm:mt-0">
          <span
            className={`px-5 py-2.5 w-full sm:w-auto text-center rounded-xl text-[12px] font-black uppercase tracking-[0.2em] border shadow-sm ${
              summary.status === "pass"
                ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20 shadow-[0_0_8px_rgba(16,185,129,0.2)]"
                : summary.status === "fail"
                  ? "bg-rose-500/10 text-rose-400 border-rose-500/20 shadow-[0_0_8px_rgba(244,63,94,0.2)]"
                  : "bg-amber-500/10 text-amber-400 border-amber-500/20 shadow-[0_0_8px_rgba(245,158,11,0.2)]"
            }`}
          >
            {summary.status.toUpperCase()}
          </span>
          <span className={`text-[10px] font-black uppercase tracking-widest flex items-center gap-1.5 ${
            summary.thresholds_met ? "text-emerald-500" : "text-rose-500/80"
          }`}>
            {summary.thresholds_met ? <CheckCircle2 className="w-3.5 h-3.5" /> : <AlertTriangle className="w-3.5 h-3.5" />}
            {summary.thresholds_met ? "Thresholds Met" : "Thresholds Missed"}
          </span>
        </div>
      </motion.div>

      {/* ── Ambiguities Warnings ── */}
      {(report.ambiguity_findings?.length ?? 0) > 0 && (
        <motion.div 
          initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}
          className="quality-ambiguity rounded-xl border border-amber-500/20 bg-amber-500/5 p-6 shadow-[inset_0_1px_4px_rgba(245,158,11,0.05)]"
        >
          <div className="flex items-center gap-2.5 mb-5">
            <AlertTriangle className="w-5 h-5 text-amber-500 drop-shadow-[0_0_8px_rgba(245,158,11,0.6)]" />
            <p className="text-[13px] font-black uppercase tracking-[0.2em] text-amber-500">
              Ambiguous Terms Detected ({report.ambiguity_findings?.length ?? 0})
            </p>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {report.ambiguity_findings?.map((amb, idx) => (
              <div key={idx} className="quality-ambiguity-card rounded-xl border border-amber-500/20 bg-zinc-950/60 p-4 space-y-3 shadow-inner">
                <span className="text-[10px] font-mono font-bold text-amber-500/60 bg-amber-500/10 px-2 py-0.5 rounded-md border border-amber-500/10">
                  {amb.story_id}
                </span>
                <p className="text-[13px] text-zinc-300 font-medium leading-relaxed">
                  <span className="text-zinc-500">Term:</span> <span className="font-bold text-amber-400">"{amb.term}"</span>
                </p>
                <p className="text-[11px] font-bold text-blue-300 bg-blue-500/10 border border-blue-500/10 rounded-lg px-3 py-2 leading-relaxed">
                  <span className="text-blue-500">Suggestion:</span> {amb.suggestion}
                </p>
              </div>
            ))}
          </div>
        </motion.div>
      )}

      {/* ── Per-Story Data Table ── */}
      <div className="space-y-4">
        <h3 className="text-[11px] font-black uppercase tracking-[0.2em] text-zinc-500 flex items-center gap-2 px-1">
          <ShieldAlert className="w-4 h-4 text-blue-400" /> Story Breakdown
        </h3>
        
        <div className="quality-table rounded-xl border border-white/5 bg-zinc-900/40 overflow-hidden shadow-sm">
          <table className="w-full text-left">
            <thead>
              <tr className="quality-table-head border-b border-white/5 bg-zinc-900/60">
                <th className="px-5 py-3 text-[10px] font-black uppercase tracking-widest text-zinc-500">Story ID</th>
                <th className="px-5 py-3 text-[10px] font-black uppercase tracking-widest text-zinc-500">Status</th>
                <th className="px-5 py-3 text-[10px] font-black uppercase tracking-widest text-zinc-500 text-center">INVEST</th>
                <th className="px-5 py-3 text-[10px] font-black uppercase tracking-widest text-zinc-500 text-center">ISO</th>
                <th className="px-5 py-3 text-[10px] font-black uppercase tracking-widest text-zinc-500">Feedback / Issues</th>
              </tr>
            </thead>
            <tbody>
              {(report.story_scores ?? []).map((sq) => {
                const isPass = sq.status === "pass";
                const isWarn = sq.status === "warn";
                const issues = getIssues(sq);

                return (
                  <tr
                    key={sq.story_id}
                    className="border-b border-white/5 last:border-0 hover:bg-zinc-800/40 transition-colors"
                  >
                    <td className="px-5 py-4 align-top w-28">
                      <span className="font-mono text-[11px] font-bold text-blue-400">
                        {sq.story_id}
                      </span>
                    </td>
                    <td className="px-5 py-4 align-top w-24">
                      <span className={`text-[10px] font-black uppercase tracking-widest px-2.5 py-1 rounded-md border ${
                        isPass ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20" :
                        isWarn ? "bg-amber-500/10 text-amber-400 border-amber-500/20" :
                        "bg-rose-500/10 text-rose-400 border-rose-500/20"
                      }`}>
                        {sq.status}
                      </span>
                    </td>
                    <td className="px-5 py-4 text-center align-top w-20">
                      <p className="text-[14px] font-black text-zinc-200">
                        {formatScore(getInvestScore(sq))}
                      </p>
                    </td>
                    <td className="px-5 py-4 text-center align-top w-20">
                      <p className="text-[14px] font-black text-zinc-200">
                        {formatScore(getIsoScore(sq))}
                      </p>
                    </td>
                    <td className="px-5 py-4 align-top">
                      {issues.length > 0 ? (
                        <div className="space-y-1.5">
                          {issues.slice(0, 3).map((issue, i) => (
                            <div key={i} className="text-[11px] text-zinc-400 font-medium flex gap-2">
                              <span className="text-amber-500/80 font-bold shrink-0">•</span>
                              <span className="leading-snug">{issue}</span>
                            </div>
                          ))}
                          {issues.length > 3 && (
                            <p className="text-[10px] text-blue-400 font-black tracking-widest uppercase pt-1 px-3">
                              +{issues.length - 3} More
                            </p>
                          )}
                        </div>
                      ) : (
                        <span className="text-[11px] text-zinc-600 font-black uppercase tracking-widest">No Issues</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
