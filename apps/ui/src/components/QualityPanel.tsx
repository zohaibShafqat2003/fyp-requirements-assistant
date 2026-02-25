import type { QualityReport } from "@/types/quality";

export function QualityPanel({ report }: { report: QualityReport }) {
  const summary = report.global_summary;

  return (
    <div className="space-y-4">
      {/* Global Summary Card */}
      <div className="rounded-xl border border-slate-300 dark:border-slate-600 p-5 bg-white dark:bg-slate-800/60 shadow-sm">
        <div className="flex items-center justify-between mb-4">
          <div>
            <p className="text-sm uppercase text-slate-600 dark:text-slate-300 mb-1 font-semibold">Global Quality Score</p>
            <p className="text-base text-slate-900 dark:text-white">
              Average: <span className="font-bold text-2xl text-blue-600 dark:text-blue-400">{summary.avg_score_global.toFixed(2)}</span> <span className="text-slate-500 dark:text-slate-400">/ 11.0</span>
            </p>
          </div>
          <span
            className={`px-4 py-2 rounded-lg text-sm font-bold ${
              summary.passed === summary.total_stories
                ? "bg-green-500/30 text-green-700 dark:text-green-200 border-2 border-green-400"
                : summary.failed > 0
                ? "bg-red-500/30 text-red-700 dark:text-red-200 border-2 border-red-400"
                : "bg-yellow-500/30 text-yellow-700 dark:text-yellow-200 border-2 border-yellow-400"
            }`}
          >
            {summary.passed === summary.total_stories ? "ALL PASS" : `${summary.passed}/${summary.total_stories} PASS`}
          </span>
        </div>
        
        <div className="grid grid-cols-3 gap-4">
          <div className="text-center p-4 rounded-lg bg-green-500/20 border-2 border-green-500/40">
            <p className="text-green-700 dark:text-green-200 font-bold text-2xl">{summary.passed}</p>
            <p className="text-slate-600 dark:text-slate-300 uppercase text-xs font-semibold mt-1">Passed</p>
          </div>
          <div className="text-center p-4 rounded-lg bg-yellow-500/20 border-2 border-yellow-500/40">
            <p className="text-yellow-700 dark:text-yellow-200 font-bold text-2xl">{summary.warned}</p>
            <p className="text-slate-600 dark:text-slate-300 uppercase text-xs font-semibold mt-1">Warned</p>
          </div>
          <div className="text-center p-4 rounded-lg bg-red-500/20 border-2 border-red-500/40">
            <p className="text-red-700 dark:text-red-200 font-bold text-2xl">{summary.failed}</p>
            <p className="text-slate-600 dark:text-slate-300 uppercase text-xs font-semibold mt-1">Failed</p>
          </div>
        </div>
      </div>

      {/* Ambiguities Section */}
      {report.ambiguities.length > 0 && (
        <div className="rounded-xl border-2 border-yellow-600/60 p-5 bg-yellow-500/10 dark:bg-yellow-500/5">
          <p className="text-sm uppercase text-yellow-700 dark:text-yellow-200 mb-3 flex items-center gap-2 font-bold">
            <span className="text-xl">⚠️</span>
            Ambiguous Terms Detected ({report.ambiguities.length})
          </p>
          <div className="space-y-2 max-h-48 overflow-auto pr-2">
            {report.ambiguities.map((amb, idx) => (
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
          {report.story_qualities.map((sq) => (
            <div
              key={sq.story_id}
              className={`border-2 rounded-lg p-4 ${
                sq.status === "pass"
                  ? "border-green-600/60 bg-green-500/15 dark:bg-green-500/10"
                  : sq.status === "warn"
                  ? "border-yellow-600/60 bg-yellow-500/15 dark:bg-yellow-500/10"
                  : "border-red-600/60 bg-red-500/15 dark:bg-red-500/10"
              }`}
            >
              <div className="flex items-center justify-between mb-3">
                <p className="text-sm font-bold text-slate-900 dark:text-white">{sq.story_id}</p>
                <span
                  className={`px-3 py-1 rounded-lg text-xs font-bold ${
                    sq.status === "pass"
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
                  <div className="space-y-1 text-xs text-slate-700 dark:text-slate-200">
                    <p>Independent: {sq.invest.independent}/1</p>
                    <p>Negotiable: {sq.invest.negotiable}/1</p>
                    <p>Valuable: {sq.invest.valuable}/1</p>
                    <p>Estimable: {sq.invest.estimable}/1</p>
                    <p>Small: {sq.invest.small}/1</p>
                    <p>Testable: {sq.invest.testable}/1</p>
                    <p className="font-semibold text-slate-900 dark:text-slate-100 mt-1">
                      Total: {sq.invest.total_invest.toFixed(2)}/6.0
                    </p>
                  </div>
                </div>

                <div>
                  <p className="text-slate-600 dark:text-slate-300 uppercase text-xs mb-2 font-bold">ISO-29148 Score</p>
                  <div className="space-y-1 text-xs text-slate-700 dark:text-slate-200">
                    <p>Necessary: {sq.iso.necessary}/1</p>
                    <p>Unambiguous: {sq.iso.unambiguous}/1</p>
                    <p>Verifiable: {sq.iso.verifiable}/1</p>
                    <p>Achievable: {sq.iso.achievable}/1</p>
                    <p>Traceable: {sq.iso.traceable}/1</p>
                    <p className="font-bold text-slate-900 dark:text-white mt-2">
                      Total: {sq.iso.total_iso.toFixed(2)}/5.0
                    </p>
                  </div>
                </div>
              </div>

              <div className="mt-3 pt-3 border-t border-slate-300/50 dark:border-slate-600/50">
                <p className="text-sm text-slate-800 dark:text-white">
                  <span className="text-slate-600 dark:text-slate-300">Combined Average:</span>{" "}
                  <span className="font-bold text-blue-600 dark:text-blue-300">{sq.avg_score.toFixed(2)}/11.0</span>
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
