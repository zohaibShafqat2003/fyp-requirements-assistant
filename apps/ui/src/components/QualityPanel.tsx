import type { QualityReport, StoryQuality } from "@/types/quality";

/** Derive invest total from either AF (flat) or native (nested) shape. */
function getInvestScore(sq: StoryQuality): number {
  return sq.invest_score ?? sq.invest?.total_invest ?? 0;
}
/** Derive ISO total from either AF (flat) or native (nested) shape. */
function getIsoScore(sq: StoryQuality): number {
  return sq.iso_score ?? sq.iso?.total_iso ?? 0;
}
/** Merge issues + notes into one display list. */
function getIssues(sq: StoryQuality): string[] {
  return [...(sq.issues ?? []), ...(sq.notes ?? [])];
}

export function QualityPanel({ report }: { report: QualityReport }) {
  const summary = report.global_summary;

  return (
    <div className="space-y-4">
      {/* Global Summary Card */}
      <div className="rounded-xl border border-slate-300 dark:border-slate-600 p-5 bg-white dark:bg-slate-800/60 shadow-sm">
        <div className="flex items-center justify-between mb-4">
          <div>
            <p className="text-sm uppercase text-slate-600 dark:text-slate-300 mb-1 font-semibold">Global Quality Score</p>
            <div className="flex gap-6 mt-2">
              <p className="text-base text-slate-900 dark:text-white">
                INVEST avg: <span className="font-bold text-2xl text-blue-600 dark:text-blue-400">{summary.avg_invest.toFixed(2)}</span>
                <span className="text-slate-500 dark:text-slate-400 text-sm"> / 6.0</span>
              </p>
              <p className="text-base text-slate-900 dark:text-white">
                ISO avg: <span className="font-bold text-2xl text-purple-600 dark:text-purple-400">{summary.avg_iso.toFixed(2)}</span>
                <span className="text-slate-500 dark:text-slate-400 text-sm"> / 5.0</span>
              </p>
            </div>
          </div>
          <div className="flex flex-col gap-2 items-end">
            <span
              className={`px-4 py-2 rounded-lg text-sm font-bold ${summary.status === "pass"
                  ? "bg-green-500/30 text-green-700 dark:text-green-200 border-2 border-green-400"
                  : summary.status === "fail"
                    ? "bg-red-500/30 text-red-700 dark:text-red-200 border-2 border-red-400"
                    : "bg-yellow-500/30 text-yellow-700 dark:text-yellow-200 border-2 border-yellow-400"
                }`}
            >
              {summary.status.toUpperCase()}
            </span>
            <span className={`text-xs font-semibold ${summary.thresholds_met ? "text-green-600 dark:text-green-300" : "text-red-600 dark:text-red-300"
              }`}>
              Thresholds: {summary.thresholds_met ? "✓ Met" : "✗ Not met"}
            </span>
          </div>
        </div>
      </div>

      {/* Ambiguities Section */}
      {(report.ambiguity_findings?.length ?? 0) > 0 && (
        <div className="rounded-xl border-2 border-yellow-600/60 p-5 bg-yellow-500/10 dark:bg-yellow-500/5">
          <p className="text-sm uppercase text-yellow-700 dark:text-yellow-200 mb-3 flex items-center gap-2 font-bold">
            <span className="text-xl">⚠️</span>
            Ambiguous Terms Detected ({report.ambiguity_findings?.length ?? 0})
          </p>
          <div className="space-y-2 max-h-48 overflow-auto pr-2">
            {report.ambiguity_findings?.map((amb, idx) => (
              <div key={idx} className="border border-yellow-700/30 rounded-lg p-2 bg-yellow-100/50 dark:bg-black/20">
                <p className="text-xs text-slate-700 dark:text-slate-300">
                  <span className="font-semibold text-yellow-700 dark:text-yellow-200">{amb.story_id}</span>
                  {" · "}
                  Term: <span className="text-yellow-800 dark:text-yellow-100 font-mono">"{amb.term}"</span>
                </p>
                <p className="text-xs text-slate-600 dark:text-slate-400 mt-1">
                  💡 Suggestion: <span className="text-green-700 dark:text-green-300">{amb.suggestion}</span>
                </p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Per-Story Scores */}
      <div className="rounded-xl border border-slate-300 dark:border-slate-600 p-5 bg-white dark:bg-slate-800/60 shadow-sm">
        <p className="text-sm uppercase text-slate-600 dark:text-slate-300 mb-3 font-bold">Per-Story Quality Scores</p>
        <div className="space-y-2 max-h-96 overflow-auto pr-2">
          {(report.story_scores ?? []).map((sq) => (
            <div
              key={sq.story_id}
              className={`border-2 rounded-lg p-4 ${sq.status === "pass"
                  ? "border-green-600/60 bg-green-500/15 dark:bg-green-500/10"
                  : sq.status === "warn"
                    ? "border-yellow-600/60 bg-yellow-500/15 dark:bg-yellow-500/10"
                    : "border-red-600/60 bg-red-500/15 dark:bg-red-500/10"
                }`}
            >
              <div className="flex items-center justify-between mb-3">
                <p className="text-sm font-bold text-slate-900 dark:text-white">{sq.story_id}</p>
                <span
                  className={`px-3 py-1 rounded-lg text-xs font-bold ${sq.status === "pass"
                      ? "bg-green-500/30 text-green-700 dark:text-green-200 border-2 border-green-400"
                      : sq.status === "warn"
                        ? "bg-yellow-500/30 text-yellow-700 dark:text-yellow-200 border-2 border-yellow-400"
                        : "bg-red-500/30 text-red-700 dark:text-red-200 border-2 border-red-400"
                    }`}
                >
                  {sq.status.toUpperCase()}
                </span>
              </div>

              <div className="grid grid-cols-2 gap-3 text-xs">
                <div>
                  <p className="text-slate-600 dark:text-slate-300 uppercase text-xs mb-2 font-bold">INVEST Score</p>
                  <p className="font-semibold text-slate-900 dark:text-slate-100 text-lg">
                    {getInvestScore(sq).toFixed(2)}
                    <span className="text-slate-500 dark:text-slate-400 text-sm font-normal">/6.0</span>
                  </p>
                  {/* Per-criterion breakdown if native validator data present */}
                  {sq.invest && (
                    <div className="mt-1 space-y-0.5">
                      {(["independent","negotiable","valuable","estimable","small","testable"] as const).map((k) => (
                        sq.invest![k] !== undefined && (
                          <p key={k} className="text-[10px] text-slate-500 dark:text-slate-400 flex justify-between">
                            <span className="capitalize">{k}</span>
                            <span className="font-mono">{(sq.invest![k] as number).toFixed(2)}</span>
                          </p>
                        )
                      ))}
                    </div>
                  )}
                </div>

                <div>
                  <p className="text-slate-600 dark:text-slate-300 uppercase text-xs mb-2 font-bold">ISO-29148 Score</p>
                  <p className="font-semibold text-slate-900 dark:text-slate-100 text-lg">
                    {getIsoScore(sq).toFixed(2)}
                    <span className="text-slate-500 dark:text-slate-400 text-sm font-normal">/5.0</span>
                  </p>
                  {/* Per-criterion breakdown if native validator data present */}
                  {sq.iso && (
                    <div className="mt-1 space-y-0.5">
                      {(["necessary","unambiguous","verifiable","achievable","traceable"] as const).map((k) => (
                        sq.iso![k] !== undefined && (
                          <p key={k} className="text-[10px] text-slate-500 dark:text-slate-400 flex justify-between">
                            <span className="capitalize">{k}</span>
                            <span className="font-mono">{(sq.iso![k] as number).toFixed(2)}</span>
                          </p>
                        )
                      ))}
                    </div>
                  )}
                </div>
              </div>

              {/* Issues list (if any) */}
              {getIssues(sq).length > 0 && (
                <div className="mt-3 pt-3 border-t border-slate-300/50 dark:border-slate-600/50">
                  <p className="text-xs text-slate-600 dark:text-slate-400 uppercase font-bold mb-1">Issues</p>
                  <ul className="space-y-0.5">
                    {getIssues(sq).map((issue, i) => (
                      <li key={i} className="text-xs text-yellow-700 dark:text-yellow-300 flex items-start gap-1">
                        <span className="mt-0.5">⚠</span>
                        {issue}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="mt-3 pt-3 border-t border-slate-300/50 dark:border-slate-600/50">
                <p className="text-sm text-slate-800 dark:text-white">
                  <span className="text-slate-600 dark:text-slate-300">Combined avg_score:</span>{" "}
                  <span className="font-bold text-blue-600 dark:text-blue-300">{((sq.avg_score ?? 0) * 100).toFixed(1)}%</span>
                  {" · "}
                  <span className="text-slate-600 dark:text-slate-300">Thresholds Met:</span>{" "}
                  <span className={sq.thresholds_met ? "text-green-600 dark:text-green-300 font-bold" : "text-red-600 dark:text-red-300 font-bold"}>
                    {sq.thresholds_met ? "✓ Yes" : "✗ No"}
                  </span>
                </p>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
