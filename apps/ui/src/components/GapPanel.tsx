import type { GapReport } from "@/types/gaps";

const EMPTY: string[] = [];

export function GapPanel({ report }: { report: GapReport }) {
  // Debug: log the raw report so coverage issues can be diagnosed in the browser console
  if (typeof window !== "undefined") {
    // eslint-disable-next-line no-console
    console.debug("[GapPanel] raw report:", JSON.parse(JSON.stringify(report)));
  }

  // coverage.summary has flat arrays: journeys_covered, journeys_missing, etc.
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
    <div className="space-y-4">
      {/* Coverage Summary Card */}
      <div className="rounded-xl border border-slate-300 dark:border-slate-600 p-5 bg-white dark:bg-slate-800/60 shadow-sm">
        <p className="text-sm uppercase text-slate-600 dark:text-slate-300 mb-4 font-bold">Coverage Summary</p>
        {!hasCoverageData ? (
          <p className="text-sm text-slate-500 dark:text-slate-400 italic">
            No coverage data available for this run — stories may not carry journey/role/NFR tags, or the pipeline ran without an ontology reference.
          </p>
        ) : (
          <div className="grid grid-cols-3 gap-4">
            {/* Journeys */}
            <div className="space-y-2">
              <p className="text-sm font-bold text-indigo-600 dark:text-indigo-200 flex items-center gap-2">
                <span className="text-lg">🗺️</span> Journeys
              </p>
              <div className="text-sm space-y-1">
                <p className="text-slate-800 dark:text-white">
                  <span className="text-green-600 dark:text-green-300 font-bold text-lg">{journeysCovered.length}</span> <span className="text-slate-600 dark:text-slate-300">covered</span>
                </p>
                <p className="text-slate-800 dark:text-white">
                  <span className="text-red-600 dark:text-red-300 font-bold text-lg">{journeysMissing.length}</span> <span className="text-slate-600 dark:text-slate-300">missing</span>
                </p>
              </div>
              {journeysCovered.length > 0 && (
                <details className="mt-2">
                  <summary className="text-[10px] text-slate-500 dark:text-slate-400 cursor-pointer hover:text-slate-700 dark:hover:text-slate-300">
                    View covered ({journeysCovered.length})
                  </summary>
                  <ul className="mt-1 ml-3 text-[10px] text-slate-600 dark:text-slate-300 list-disc list-inside">
                    {journeysCovered.map((j, idx) => (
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
                  <span className="text-green-600 dark:text-green-300 font-bold text-lg">{rolesCovered.length}</span> <span className="text-slate-600 dark:text-slate-300">covered</span>
                </p>
                <p className="text-slate-800 dark:text-white">
                  <span className="text-red-600 dark:text-red-300 font-bold text-lg">{rolesMissing.length}</span> <span className="text-slate-600 dark:text-slate-300">missing</span>
                </p>
              </div>
              {rolesCovered.length > 0 && (
                <details className="mt-2">
                  <summary className="text-[10px] text-slate-500 dark:text-slate-400 cursor-pointer hover:text-slate-700 dark:hover:text-slate-300">
                    View covered ({rolesCovered.length})
                  </summary>
                  <ul className="mt-1 ml-3 text-[10px] text-slate-600 dark:text-slate-300 list-disc list-inside">
                    {rolesCovered.map((p, idx) => (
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
                  <span className="text-green-600 dark:text-green-300 font-bold text-lg">{nfrCovered.length}</span> <span className="text-slate-600 dark:text-slate-300">covered</span>
                </p>
                <p className="text-slate-800 dark:text-white">
                  <span className="text-red-600 dark:text-red-300 font-bold text-lg">{nfrMissing.length}</span> <span className="text-slate-600 dark:text-slate-300">missing</span>
                </p>
              </div>
              {nfrCovered.length > 0 && (
                <details className="mt-2">
                  <summary className="text-[10px] text-slate-500 dark:text-slate-400 cursor-pointer hover:text-slate-700 dark:hover:text-slate-300">
                    View covered ({nfrCovered.length})
                  </summary>
                  <ul className="mt-1 ml-3 text-[10px] text-slate-600 dark:text-slate-300 list-disc list-inside">
                    {nfrCovered.map((nfr, idx) => (
                      <li key={idx}>{nfr}</li>
                    ))}
                  </ul>
                </details>
              )}
            </div>
          </div>
        )}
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
                className={`text-sm p-3 rounded-lg border-2 ${g.severity === "high"
                  ? "bg-red-500/20 dark:bg-red-500/10 border-red-500/50"
                  : g.severity === "med"
                    ? "bg-yellow-500/20 dark:bg-yellow-500/10 border-yellow-500/50"
                    : "bg-slate-500/20 dark:bg-slate-500/10 border-slate-500/50"
                  }`}
              >
                <div className="flex items-start gap-3">
                  <span
                    className={`inline-block px-3 py-1 rounded-lg text-xs font-bold uppercase whitespace-nowrap ${g.severity === "high"
                      ? "bg-red-500/30 text-red-700 dark:text-red-200 border-2 border-red-400"
                      : g.severity === "med"
                        ? "bg-yellow-500/30 text-yellow-700 dark:text-yellow-200 border-2 border-yellow-400"
                        : "bg-slate-500/30 text-slate-700 dark:text-slate-200 border-2 border-slate-400"
                      }`}
                  >
                    {/* g.type (not g.gap_type) matches Python GapItem.type */}
                    {(g.type ?? "").replace(/_/g, " ")}
                  </span>
                  <div className="flex-1">
                    <p className="text-slate-900 dark:text-white leading-relaxed">{g.message}</p>
                    {/* Removed: g.id — not in MAF GapItem model */}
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
        {duplicates.length === 0 ? (
          <p className="text-sm text-green-600 dark:text-green-300 flex items-center gap-2 font-semibold">
            <span className="text-lg">✓</span> No duplicate stories detected.
          </p>
        ) : (
          <div className="space-y-2">
            <p className="text-xs text-slate-600 dark:text-slate-300 mb-2">
              Found <span className="font-semibold text-yellow-600 dark:text-yellow-200">{duplicates.length}</span> potential duplicate(s)
            </p>
            <div className="space-y-1.5 max-h-48 overflow-auto pr-2">
              {/* Fixed: report.duplicates (was report.dedupe.merges), m.similarity (was m.score) */}
              {duplicates.map((m, idx) => (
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
                      className={`font-semibold ${m.strength === "strong" ? "text-red-600 dark:text-red-300" : "text-yellow-600 dark:text-yellow-300"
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
        {/* Removed: clusters section — not in MAF GapReport model */}
      </div>
    </div>
  );
}
