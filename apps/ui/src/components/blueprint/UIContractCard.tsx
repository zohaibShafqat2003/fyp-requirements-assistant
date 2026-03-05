// apps/ui/src/components/blueprint/UIContractCard.tsx
"use client";

import { Monitor, Radio, ShieldCheck } from "lucide-react";
import type { UIContract } from "@/types/blueprint";

const METHOD_COLORS: Record<string, string> = {
  GET:    "bg-sky-500/20 text-sky-300",
  POST:   "bg-emerald-500/20 text-emerald-300",
  PUT:    "bg-amber-500/20 text-amber-300",
  PATCH:  "bg-orange-500/20 text-orange-300",
  DELETE: "bg-red-500/20 text-red-300",
};

export function UIContractCard({ contract }: { contract: UIContract }) {
  const apiCalls = contract.api_calls ?? [];
  const auditEvents = contract.audit_events_emitted ?? [];
  const permissions = contract.permissions_required ?? [];

  return (
    <div className="rounded-lg border border-slate-700/50 bg-slate-800/40 px-4 py-3 space-y-3">
      {/* Screen header */}
      <div className="flex items-center gap-2">
        <Monitor className="h-4 w-4 text-sky-400 shrink-0" />
        <span className="font-semibold text-sm text-slate-200">
          {contract.screen_name}
        </span>
        {(contract.derived_from_story_ids ?? []).length > 0 && (
          <span className="text-xs text-slate-500">
            ({contract.derived_from_story_ids.join(", ")})
          </span>
        )}
      </div>

      {/* API calls */}
      {apiCalls.length > 0 && (
        <div className="space-y-1">
          <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide">
            API Calls
          </p>
          {apiCalls.map(
            (
              call: { method: string; path: string; purpose?: string },
              i: number
            ) => {
              const color =
                METHOD_COLORS[call.method?.toUpperCase()] ?? METHOD_COLORS.GET;
              return (
                <div key={i} className="flex items-center gap-2 text-xs">
                  <span
                    className={`rounded px-1.5 py-0.5 text-xs font-bold font-mono ${color}`}
                  >
                    {call.method?.toUpperCase()}
                  </span>
                  <span className="font-mono text-slate-300">{call.path}</span>
                  {call.purpose && (
                    <span className="text-slate-500 truncate">{call.purpose}</span>
                  )}
                </div>
              );
            }
          )}
        </div>
      )}

      {/* Permissions */}
      {permissions.length > 0 && (
        <div className="flex flex-wrap gap-1.5 items-center">
          <ShieldCheck className="h-3.5 w-3.5 text-amber-400 shrink-0" />
          {permissions.map((p: string) => (
            <span
              key={p}
              className="rounded px-1.5 py-0.5 text-xs bg-amber-500/15 text-amber-300 border border-amber-500/25 font-mono"
            >
              {p}
            </span>
          ))}
        </div>
      )}

      {/* Audit events */}
      {auditEvents.length > 0 && (
        <div className="space-y-1">
          <div className="flex items-center gap-1.5">
            <Radio className="h-3.5 w-3.5 text-teal-400" />
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide">
              Audit Events
            </p>
          </div>
          <ul className="space-y-0.5">
            {auditEvents.map((evt: string, i: number) => (
              <li key={i} className="text-xs font-mono text-teal-400">
                • {evt}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
