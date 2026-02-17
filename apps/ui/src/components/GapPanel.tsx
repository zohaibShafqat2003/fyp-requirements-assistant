import type { GapReport } from "@/types/gaps";

export function GapPanel({ report }: { report: GapReport }) {
  const coverage = report.coverage.summary;
  const gaps = report.coverage.gaps;
  const merges = report.dedupe.merges;
  const clusters = report.dedupe.clusters;

  return (
    <div className="space-y-4">
      {/* Coverage Summary Card */}
      <div className="rounded-xl border border-slate-300 dark:border-slate-600 p-5 bg-white dark:bg-slate-800/60 shadow-sm">
        <p className="text-sm uppercase text-slate-600 dark:text-slate-300 mb-4 font-bold">Coverage Summary</p>
        <div className="grid grid-cols-3 gap-4">
          {/* Journeys */}
          <div className="space-y-2">
            <p className="text-sm font-bold text-indigo-600 dark:text-indigo-200 flex items-center gap-2">
              <span className="text-lg">🗺️</span> Journeys
            </p>
            <div className="text-sm space-y-1">
              <p className="text-slate-800 dark:text-white">
                <span className="text-green-600 dark:text-green-300 font-bold text-lg">{coverage.journeys_covered.length}</span> <span className="text-slate-600 dark:text-slate-300">covered</span>
              </p>
              <p className="text-slate-800 dark:text-white">
                <span className="text-red-600 dark:text-red-300 font-bold text-lg">{coverage.journeys_missing.length}</span> <span className="text-slate-600 dark:text-slate-300">missing</span>
              </p>
            </div>
            {coverage.journeys_covered.length > 0 && (
              <details className="mt-2">
                <summary className="text-[10px] text-slate-500 dark:text-slate-400 cursor-pointer hover:text-slate-700 dark:hover:text-slate-300">
                  View covered ({coverage.journeys_covered.length})
                </summary>
                <ul className="mt-1 ml-3 text-[10px] text-slate-600 dark:text-slate-300 list-disc list-inside">
                  {coverage.journeys_covered.map((j, idx) => (
                    <li key={idx}>{j}</li>
                  ))}
                </ul>
              </details>
            )}
          </div>

          {/* Personas/Roles */}
          <div className="space-y-2">
            <p className="text-sm font-bold text-purple-600 dark:text-purple-200 flex items-center gap-2">
              <span className="text-lg">👤</span> Roles
            </p>
            <div className="text-sm space-y-1">
              <p className="text-slate-800 dark:text-white">
                <span className="text-green-600 dark:text-green-300 font-bold text-lg">{coverage.roles_covered.length}</span> <span className="text-slate-600 dark:text-slate-300">covered</span>
              </p>
              <p className="text-slate-800 dark:text-white">
                <span className="text-red-600 dark:text-red-300 font-bold text-lg">{coverage.roles_missing.length}</span> <span className="text-slate-600 dark:text-slate-300">missing</span>
              </p>
            </div>
            {coverage.roles_covered.length > 0 && (
              <details className="mt-2">
                <summary className="text-[10px] text-slate-500 dark:text-slate-400 cursor-pointer hover:text-slate-700 dark:hover:text-slate-300">
                  View covered ({coverage.roles_covered.length})
                </summary>
                <ul className="mt-1 ml-3 text-[10px] text-slate-600 dark:text-slate-300 list-disc list-inside">
                  {coverage.roles_covered.map((p, idx) => (
                    <li key={idx}>{p}</li>
                  ))}
                </ul>
              </details>
            )}
          </div>

          {/* NFR Categories */}
          <div className="space-y-2">
            <p className="text-sm font-bold text-cyan-600 dark:text-cyan-200 flex items-center gap-2">
              <span className="text-lg">⚡</span> NFR Categories
            </p>
            <div className="text-sm space-y-1">
              <p className="text-slate-800 dark:text-white">
                <span className="text-green-600 dark:text-green-300 font-bold text-lg">{coverage.nfr_categories_covered.length}</span> <span className="text-slate-600 dark:text-slate-300">covered</span>
              </p>
              <p className="text-slate-800 dark:text-white">
                <span className="text-red-600 dark:text-red-300 font-bold text-lg">{coverage.nfr_categories_missing.length}</span> <span className="text-slate-600 dark:text-slate-300">missing</span>
              </p>
            </div>
            {coverage.nfr_categories_covered.length > 0 && (
              <details className="mt-2">
                <summary className="text-[10px] text-slate-500 dark:text-slate-400 cursor-pointer hover:text-slate-700 dark:hover:text-slate-300">
                  View covered ({coverage.nfr_categories_covered.length})
                </summary>
                <ul className="mt-1 ml-3 text-[10px] text-slate-600 dark:text-slate-300 list-disc list-inside">
                  {coverage.nfr_categories_covered.map((nfr, idx) => (
                    <li key={idx}>{nfr}</li>
                  ))}
                </ul>
              </details>
            )}
          </div>
        </div>
      </div>

      {/* Gaps/Missing Items */}
      <div className="rounded-xl border border-slate-300 dark:border-slate-600 p-5 bg-white dark:bg-slate-800/60 shadow-sm">
        <p className="text-sm uppercase text-slate-600 dark:text-slate-300 mb-3 flex items-center gap-2 font-bold">
          <span className="text-xl">📋</span>
          Coverage Gaps ({gaps.length})
        </p>
        {gaps.length === 0 ? (
          <p className="text-sm text-green-600 dark:text-green-300 flex items-center gap-2 font-semibold">
            <span className="text-lg">✓</span> No coverage gaps detected - excellent!
          </p>
        ) : (
          <div className="space-y-2 max-h-64 overflow-auto pr-2">
            {gaps.map((g, idx) => (
              <div
                key={idx}
                className={`text-sm p-3 rounded-lg border-2 ${
                  g.severity === "high"
                    ? "bg-red-500/20 dark:bg-red-500/10 border-red-500/50"
                    : g.severity === "medium"
                    ? "bg-yellow-500/20 dark:bg-yellow-500/10 border-yellow-500/50"
                    : "bg-slate-500/20 dark:bg-slate-500/10 border-slate-500/50"
                }`}
              >
                <div className="flex items-start gap-3">
                  <span
                    className={`inline-block px-3 py-1 rounded-lg text-xs font-bold uppercase whitespace-nowrap ${
                      g.severity === "high"
                        ? "bg-red-500/30 text-red-700 dark:text-red-200 border-2 border-red-400"
                        : g.severity === "medium"
                        ? "bg-yellow-500/30 text-yellow-700 dark:text-yellow-200 border-2 border-yellow-400"
                        : "bg-slate-500/30 text-slate-700 dark:text-slate-200 border-2 border-slate-400"
                    }`}
                  >
                    {g.type.replace("_", " ")}
                  </span>
                  <div className="flex-1">
                    <p className="text-slate-900 dark:text-white leading-relaxed">{g.message}</p>
                    {g.id && (
                      <p className="text-xs text-slate-600 dark:text-slate-300 mt-1 font-mono">ID: {g.id}</p>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Duplicate Stories Section */}
      <div className="rounded-xl border border-slate-300 dark:border-slate-600 p-5 bg-white dark:bg-slate-800/60 shadow-sm">
        <p className="text-sm uppercase text-slate-600 dark:text-slate-300 mb-3 flex items-center gap-2 font-bold">
          <span className="text-xl">🔄</span>
          Duplicate Stories
        </p>
        {merges.length === 0 ? (
          <p className="text-sm text-green-600 dark:text-green-300 flex items-center gap-2 font-semibold">
            <span className="text-lg">✓</span> No duplicate stories detected.
          </p>
        ) : (
          <div className="space-y-2">
            <p className="text-xs text-slate-600 dark:text-slate-300 mb-2">
              Found <span className="font-semibold text-yellow-600 dark:text-yellow-200">{merges.length}</span> potential merges
            </p>
            <div className="space-y-1.5 max-h-48 overflow-auto pr-2">
              {merges.map((m, idx) => (
                <div key={idx} className="border border-yellow-700/30 rounded-lg p-2 bg-yellow-500/5">
                  <p className="text-xs text-slate-700 dark:text-slate-200">
                    <span className="font-semibold text-green-600 dark:text-green-300">{m.keep_id}</span>
                    {" "}
                    <span className="text-slate-500 dark:text-slate-400">⇐</span>
                    {" "}
                    <span className="font-semibold text-red-600 dark:text-red-300 line-through">{m.drop_id}</span>
                  </p>
                  <p className="text-[10px] text-slate-500 dark:text-slate-400 mt-1">
                    Similarity: <span className="font-mono text-yellow-600 dark:text-yellow-200">{(m.score * 100).toFixed(1)}%</span>
                    {" · "}
                    Strength:{" "}
                    <span
                      className={`font-semibold ${
                        m.strength === "strong" ? "text-red-600 dark:text-red-300" : "text-yellow-600 dark:text-yellow-300"
                      }`}
                    >
                      {m.strength}
                    </span>
                  </p>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Clusters Section */}
        {clusters.length > 0 && (
          <div className="mt-3 pt-3 border-t border-slate-300/50 dark:border-slate-700/50">
            <p className="text-xs text-slate-600 dark:text-slate-400 mb-2">
              Grouped into <span className="font-semibold text-indigo-600 dark:text-indigo-300">{clusters.length}</span> cluster(s)
            </p>
            <div className="space-y-1.5 max-h-40 overflow-auto pr-2">
              {clusters.map((cluster, idx) => (
                <div key={idx} className="border border-indigo-700/30 rounded-lg p-2 bg-indigo-500/5">
                  <p className="text-xs text-slate-700 dark:text-slate-200">
                    <span className="text-indigo-600 dark:text-indigo-300 font-semibold">Cluster {idx + 1}:</span>{" "}
                    {cluster.member_ids.length} stories
                  </p>
                  <p className="text-[10px] text-slate-600 dark:text-slate-400 mt-0.5">
                    Representative: <span className="font-mono text-slate-700 dark:text-slate-300">{cluster.representative_id}</span>
                  </p>
                  <p className="text-[10px] text-slate-600 dark:text-slate-400">
                    Avg similarity: <span className="font-mono text-indigo-600 dark:text-indigo-300">{(cluster.avg_score * 100).toFixed(1)}%</span>
                  </p>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
