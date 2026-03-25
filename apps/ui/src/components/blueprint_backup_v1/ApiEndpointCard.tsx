// apps/ui/src/components/blueprint/ApiEndpointCard.tsx
"use client";

import { useState } from "react";
import { ChevronDown, ChevronRight, Lock } from "lucide-react";
import type { ApiEndpoint } from "@/types/blueprint";

const METHOD_COLORS: Record<string, string> = {
  GET:    "bg-sky-500/20 text-sky-300 border border-sky-500/30",
  POST:   "bg-emerald-500/20 text-emerald-300 border border-emerald-500/30",
  PUT:    "bg-amber-500/20 text-amber-300 border border-amber-500/30",
  PATCH:  "bg-orange-500/20 text-orange-300 border border-orange-500/30",
  DELETE: "bg-red-500/20 text-red-300 border border-red-500/30",
};

export function ApiEndpointCard({ endpoint }: { endpoint: ApiEndpoint }) {
  const [open, setOpen] = useState(false);
  const methodColor =
    METHOD_COLORS[endpoint.method?.toUpperCase()] ?? METHOD_COLORS.GET;

  // Backend schema values are dict[str, Any] — serialize objects to prevent React child crash
  const stringifyVal = (v: unknown): string =>
    typeof v === "string" ? v : JSON.stringify(v);

  const reqEntries = Object.entries(endpoint.request_schema ?? {}).map(
    ([k, v]) => [k, stringifyVal(v)] as [string, string]
  );
  const resEntries = Object.entries(endpoint.response_schema ?? {}).map(
    ([k, v]) => [k, stringifyVal(v)] as [string, string]
  );

  return (
    <div className="rounded-lg border border-slate-700/50 bg-slate-800/40 overflow-hidden">
      {/* Header — always visible */}
      <button
        onClick={() => setOpen((o) => !o)}
        className="w-full flex items-center gap-3 px-4 py-3 text-left hover:bg-slate-700/30 transition-colors"
      >
        <span
          className={`shrink-0 rounded px-2 py-0.5 text-xs font-bold font-mono ${methodColor}`}
        >
          {endpoint.method?.toUpperCase()}
        </span>
        <span className="font-mono text-sm text-slate-200 flex-1 truncate">
          {endpoint.path}
        </span>
        {(endpoint.authz ?? []).length > 0 && (
          <Lock className="shrink-0 h-3.5 w-3.5 text-amber-400" />
        )}
        {open ? (
          <ChevronDown className="shrink-0 h-4 w-4 text-slate-500" />
        ) : (
          <ChevronRight className="shrink-0 h-4 w-4 text-slate-500" />
        )}
      </button>

      {/* Purpose line */}
      {endpoint.purpose && (
        <p className="px-4 pb-2 text-xs text-slate-400 leading-relaxed">
          {endpoint.purpose}
        </p>
      )}

      {/* Expanded detail */}
      {open && (
        <div className="border-t border-slate-700/50 px-4 py-3 space-y-3">
          {/* Auth roles */}
          {(endpoint.authz ?? []).length > 0 && (
            <div className="flex flex-wrap gap-1.5 items-center">
              <span className="text-xs text-slate-500 mr-1">Auth:</span>
              {endpoint.authz.map((role) => (
                <span
                  key={role}
                  className="rounded px-1.5 py-0.5 text-xs font-medium bg-amber-500/15 text-amber-300 border border-amber-500/25"
                >
                  {role}
                </span>
              ))}
            </div>
          )}

          {/* Request schema */}
          {reqEntries.length > 0 && (
            <div>
              <p className="text-xs font-semibold text-slate-400 mb-1.5">
                Request
              </p>
              <div className="rounded bg-slate-900/60 border border-slate-700/40 overflow-hidden">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="border-b border-slate-700/40">
                      <th className="px-3 py-1.5 text-left text-slate-500 font-medium">
                        field
                      </th>
                      <th className="px-3 py-1.5 text-left text-slate-500 font-medium">
                        type
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {reqEntries.map(([field, type]) => (
                      <tr
                        key={field}
                        className="border-b border-slate-800/60 last:border-0"
                      >
                        <td className="px-3 py-1.5 font-mono text-slate-300">
                          {field}
                        </td>
                        <td className="px-3 py-1.5 font-mono text-violet-400">
                          {type}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Response schema */}
          {resEntries.length > 0 && (
            <div>
              <p className="text-xs font-semibold text-slate-400 mb-1.5">
                Response
              </p>
              <div className="rounded bg-slate-900/60 border border-slate-700/40 overflow-hidden">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="border-b border-slate-700/40">
                      <th className="px-3 py-1.5 text-left text-slate-500 font-medium">
                        field
                      </th>
                      <th className="px-3 py-1.5 text-left text-slate-500 font-medium">
                        type
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {resEntries.map(([field, type]) => (
                      <tr
                        key={field}
                        className="border-b border-slate-800/60 last:border-0"
                      >
                        <td className="px-3 py-1.5 font-mono text-slate-300">
                          {field}
                        </td>
                        <td className="px-3 py-1.5 font-mono text-emerald-400">
                          {type}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Empty schemas fallback */}
          {reqEntries.length === 0 && resEntries.length === 0 && (
            <p className="text-xs text-slate-600 italic">No schema defined.</p>
          )}
        </div>
      )}
    </div>
  );
}
