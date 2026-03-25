// apps/ui/src/components/blueprint/UIContractCard.tsx
"use client";

import { Monitor, Radio, ShieldCheck } from "lucide-react";
import type { UIContract } from "@/types/blueprint";

import { cn } from "@/lib/utils";

const METHOD_COLORS: Record<string, string> = {
  GET:    "bg-sky-500/10 text-sky-400 border border-sky-500/20 shadow-[0_0_8px_rgba(14,165,233,0.15)]",
  POST:   "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 shadow-[0_0_8px_rgba(16,185,129,0.15)]",
  PUT:    "bg-amber-500/10 text-amber-400 border border-amber-500/20 shadow-[0_0_8px_rgba(245,158,11,0.15)]",
  PATCH:  "bg-orange-500/10 text-orange-400 border border-orange-500/20 shadow-[0_0_8px_rgba(249,115,22,0.15)]",
  DELETE: "bg-red-500/10 text-red-400 border border-red-500/20 shadow-[0_0_8px_rgba(239,68,68,0.15)]",
};

export function UIContractCard({ contract, hideHeader = false }: { contract: UIContract; hideHeader?: boolean }) {
  const apiCalls = contract.api_calls ?? [];
  const auditEvents = contract.audit_events_emitted ?? [];
  const permissions = contract.permissions_required ?? [];

  return (
    <div className="rounded-2xl border border-white/5 bg-zinc-900/40 hover:bg-zinc-900/60 hover:border-emerald-500/20 transition-all duration-500 p-6 space-y-6 shadow-xl ring-1 ring-white/5 group/contract">
      
      {/* Screen header - Optional */}
      {!hideHeader && (
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center shadow-lg">
            <Monitor className="h-4 w-4 text-emerald-400" />
          </div>
          <span className="font-black text-[13px] text-zinc-100 tracking-widest uppercase">
            {contract.screen_name.replace(/_/g, " ")}
          </span>
          {(contract.derived_from_story_ids ?? []).length > 0 && (
            <div className="flex gap-1.5 ml-auto">
              {contract.derived_from_story_ids.map(id => (
                <span key={id} className="text-[9px] font-mono font-black uppercase text-zinc-600 bg-zinc-950 border border-white/5 px-2 py-0.5 rounded shadow-inner">
                  {id}
                </span>
              ))}
            </div>
          )}
        </div>
      )}

      {/* API calls */}
      {apiCalls.length > 0 && (
        <div className="space-y-3">
          <div className="flex items-center gap-3">
            <p className="text-[10px] font-black text-zinc-600 uppercase tracking-[0.3em]">
              Interface Contacts
            </p>
            <div className="h-px flex-1 bg-white/5" />
          </div>
          <div className="grid grid-cols-1 gap-2">
            {apiCalls.map(
              (
                call: { method: string; path: string; purpose?: string },
                i: number
              ) => {
                const color =
                  METHOD_COLORS[call.method?.toUpperCase()] ?? METHOD_COLORS.GET;
                return (
                  <div key={i} className="flex items-center gap-4 group/call p-3 rounded-xl bg-zinc-950/60 border border-white/5 hover:border-emerald-500/20 transition-all duration-300 shadow-inner">
                    <span
                      className={cn(
                        "rounded-lg px-3 py-1 text-[10px] font-black uppercase tracking-[0.15em] shrink-0 min-w-[64px] text-center",
                        color
                      )}
                    >
                      {call.method?.toUpperCase()}
                    </span>
                    <div className="min-w-0 flex-1">
                      <span className="font-mono font-black text-[13px] text-zinc-300 group-hover/call:text-emerald-400 transition-colors truncate block">
                        {call.path}
                      </span>
                      {call.purpose && (
                        <span className="text-[10px] text-zinc-600 font-bold uppercase tracking-wider block mt-0.5 truncate">
                          &middot; {call.purpose}
                        </span>
                      )}
                    </div>
                  </div>
                );
              }
            )}
          </div>
        </div>
      )}

      {/* Permissions & Security */}
      {(permissions.length > 0 || auditEvents.length > 0) && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 pt-2">
          {permissions.length > 0 && (
            <div className="space-y-3">
              <p className="text-[10px] font-black text-zinc-600 uppercase tracking-[0.3em]">
                Access Control
              </p>
              <div className="flex flex-wrap gap-2">
                {permissions.map((p: string) => (
                  <span
                    key={p}
                    className="rounded-lg px-3 py-1.5 text-[9px] uppercase tracking-widest font-black bg-amber-500/5 text-amber-500/80 border border-amber-500/20 shadow-sm"
                  >
                    {p}
                  </span>
                ))}
              </div>
            </div>
          )}

          {auditEvents.length > 0 && (
            <div className="space-y-3">
              <p className="text-[10px] font-black text-zinc-600 uppercase tracking-[0.3em]">
                Observability
              </p>
              <div className="space-y-1.5">
                {auditEvents.map((evt: string, i: number) => (
                  <div key={i} className="flex items-center gap-3 group/audit">
                    <div className="w-1.5 h-1.5 rounded-full bg-emerald-500 shadow-[0_0_8px_rgba(16,185,129,0.5)] group-hover/audit:scale-125 transition-transform" />
                    <span className="text-[11px] font-mono font-black text-emerald-500/60 group-hover/audit:text-emerald-400 transition-colors truncate">
                      {evt}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
