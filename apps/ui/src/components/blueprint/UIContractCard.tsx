// apps/ui/src/components/blueprint/UIContractCard.tsx
"use client";

import { Monitor, Radio, ShieldCheck } from "lucide-react";
import type { UIContract } from "@/types/blueprint";

const METHOD_COLORS: Record<string, string> = {
  GET:    "bg-sky-500/10 text-sky-400 border border-sky-500/20 shadow-[0_0_8px_rgba(14,165,233,0.15)]",
  POST:   "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 shadow-[0_0_8px_rgba(16,185,129,0.15)]",
  PUT:    "bg-amber-500/10 text-amber-400 border border-amber-500/20 shadow-[0_0_8px_rgba(245,158,11,0.15)]",
  PATCH:  "bg-orange-500/10 text-orange-400 border border-orange-500/20 shadow-[0_0_8px_rgba(249,115,22,0.15)]",
  DELETE: "bg-red-500/10 text-red-400 border border-red-500/20 shadow-[0_0_8px_rgba(239,68,68,0.15)]",
};

export function UIContractCard({ contract }: { contract: UIContract }) {
  const apiCalls = contract.api_calls ?? [];
  const auditEvents = contract.audit_events_emitted ?? [];
  const permissions = contract.permissions_required ?? [];

  return (
    <div className="rounded-xl border border-white/5 bg-zinc-900/40 hover:bg-zinc-800/40 transition-colors px-5 py-4 space-y-4 shadow-sm">
      {/* Screen header */}
      <div className="flex items-center gap-3">
        <div className="p-1 rounded-md bg-blue-500/10 shadow-[0_0_8px_rgba(59,130,246,0.2)] border border-blue-500/20 shrink-0">
          <Monitor className="h-4 w-4 text-blue-400" />
        </div>
        <span className="font-bold text-[14px] text-zinc-100 tracking-tight">
          {contract.screen_name}
        </span>
        {(contract.derived_from_story_ids ?? []).length > 0 && (
          <span className="text-[10px] font-mono font-bold uppercase text-zinc-500 border border-white/5 bg-zinc-950/40 px-2 py-0.5 rounded shadow-inner">
            {contract.derived_from_story_ids.join(", ")}
          </span>
        )}
      </div>

      {/* API calls */}
      {apiCalls.length > 0 && (
        <div className="space-y-2">
          <p className="text-[10px] font-black text-zinc-500 uppercase tracking-[0.2em]">
            API Contacts
          </p>
          {apiCalls.map(
            (
              call: { method: string; path: string; purpose?: string },
              i: number
            ) => {
              const color =
                METHOD_COLORS[call.method?.toUpperCase()] ?? METHOD_COLORS.GET;
              return (
                <div key={i} className="flex flex-wrap items-center gap-2.5 text-[12px] bg-zinc-950/40 border border-white/5 p-2 rounded-lg shadow-[inset_1px_1px_2px_rgba(255,255,255,0.02)]">
                  <span
                    className={`rounded-md px-2 py-0.5 text-[10px] font-black uppercase tracking-wider ${color}`}
                  >
                    {call.method?.toUpperCase()}
                  </span>
                  <span className="font-mono font-bold text-zinc-300">{call.path}</span>
                  {call.purpose && (
                    <span className="text-zinc-500 font-medium truncate">— {call.purpose}</span>
                  )}
                </div>
              );
            }
          )}
        </div>
      )}

      {/* Permissions */}
      {permissions.length > 0 && (
        <div className="flex flex-wrap gap-2 items-center">
          <ShieldCheck className="h-4 w-4 text-amber-500 shrink-0 opacity-80" />
          {permissions.map((p: string) => (
            <span
              key={p}
              className="rounded-md px-2 py-0.5 text-[10px] uppercase tracking-widest font-black bg-amber-500/10 text-amber-400 border border-amber-500/20 shadow-sm"
            >
              {p}
            </span>
          ))}
        </div>
      )}

      {/* Audit events */}
      {auditEvents.length > 0 && (
        <div className="space-y-2 pt-1 border-t border-white/5">
          <div className="flex items-center gap-2 mt-2">
            <Radio className="h-3.5 w-3.5 text-blue-400" />
            <p className="text-[10px] font-black text-zinc-500 uppercase tracking-[0.2em]">
              Audit Hooks
            </p>
          </div>
          <ul className="space-y-1.5 pl-5 border-l-2 border-blue-500/10 ml-1">
            {auditEvents.map((evt: string, i: number) => (
              <li key={i} className="text-[11px] font-mono font-bold text-blue-300/80">
                {evt}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
