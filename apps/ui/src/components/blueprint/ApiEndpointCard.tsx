// apps/ui/src/components/blueprint/ApiEndpointCard.tsx
"use client";

import { useState } from "react";
import { ChevronDown, ChevronRight, Lock } from "lucide-react";
import type { ApiEndpoint } from "@/types/blueprint";

const METHOD_COLORS: Record<string, string> = {
  GET:    "bg-sky-500/10 text-sky-400 border border-sky-500/20 shadow-[0_0_8px_rgba(14,165,233,0.15)]",
  POST:   "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 shadow-[0_0_8px_rgba(16,185,129,0.15)]",
  PUT:    "bg-amber-500/10 text-amber-400 border border-amber-500/20 shadow-[0_0_8px_rgba(245,158,11,0.15)]",
  PATCH:  "bg-orange-500/10 text-orange-400 border border-orange-500/20 shadow-[0_0_8px_rgba(249,115,22,0.15)]",
  DELETE: "bg-red-500/10 text-red-400 border border-red-500/20 shadow-[0_0_8px_rgba(239,68,68,0.15)]",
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
    <div className="rounded-xl border border-white/5 bg-zinc-900/40 overflow-hidden shadow-sm transition-colors hover:border-zinc-700/60">
      {/* Header — always visible */}
      <button
        onClick={() => setOpen((o) => !o)}
        className="w-full flex items-center gap-4 px-5 py-4 text-left hover:bg-zinc-800/30 transition-colors"
      >
        <span
          className={`api-method-badge shrink-0 rounded-md px-2.5 py-1 text-[10px] tracking-wider uppercase font-black ${methodColor}`}
        >
          {endpoint.method?.toUpperCase()}
        </span>
        <span className="font-mono text-[13px] font-bold text-zinc-200 flex-1 truncate">
          {endpoint.path}
        </span>
        {(endpoint.authz ?? []).length > 0 && (
          <Lock className="shrink-0 h-3.5 w-3.5 text-amber-400" />
        )}
        <div className="w-6 h-6 rounded-full bg-zinc-800/40 flex items-center justify-center border border-zinc-700/50">
          {open ? (
            <ChevronDown className="shrink-0 h-4 w-4 text-zinc-400" />
          ) : (
            <ChevronRight className="shrink-0 h-4 w-4 text-zinc-400" />
          )}
        </div>
      </button>

      {/* Purpose line */}
      {endpoint.purpose && (
        <p className="px-5 pb-3 pt-0 text-[12px] font-medium text-zinc-400 leading-relaxed">
          {endpoint.purpose}
        </p>
      )}

      {/* Expanded detail */}
      {open && (
        <div className="border-t border-white/5 bg-zinc-950/40 px-5 py-5 space-y-6">
          {/* Auth roles */}
          {(endpoint.authz ?? []).length > 0 && (
             <div className="flex flex-wrap gap-2 items-center">
               <span className="text-[10px] font-black uppercase tracking-[0.2em] text-zinc-600 mr-1.5">Authorization:</span>
               {endpoint.authz.map((role) => (
                 <span
                   key={role}
                   className="rounded-md px-2 py-1 text-[10px] font-bold uppercase tracking-widest bg-amber-500/10 text-amber-400 border border-amber-500/20 shadow-[0_0_8px_rgba(245,158,11,0.15)]"
                 >
                   {role}
                 </span>
               ))}
             </div>
          )}

          {/* Request schema */}
          {reqEntries.length > 0 && (
            <div>
              <p className="text-[10px] font-black uppercase tracking-[0.2em] text-zinc-500 mb-2.5">
                Payload Schema
              </p>
              <div className="rounded-xl bg-zinc-950 border border-white/5 overflow-hidden shadow-[inset_0_2px_8px_rgba(0,0,0,0.5)]">
                <div className="flex flex-col">
                  {reqEntries.map(([field, type]) => (
                    <div
                      key={field}
                      className="flex items-center justify-between px-4 py-2 border-b border-white/5 last:border-0"
                    >
                      <span className="font-mono text-[12px] font-bold text-zinc-300">
                        {field}
                      </span>
                      <span className="font-mono text-[11px] font-black tracking-widest text-violet-400 bg-violet-500/10 px-2 py-0.5 rounded border border-violet-500/20 uppercase">
                        {type}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* Response schema */}
          {resEntries.length > 0 && (
            <div>
              <p className="text-[10px] font-black uppercase tracking-[0.2em] text-zinc-500 mb-2.5">
                Response Schema
              </p>
              <div className="rounded-xl bg-zinc-950 border border-white/5 overflow-hidden shadow-[inset_0_2px_8px_rgba(0,0,0,0.5)]">
                <div className="flex flex-col">
                  {resEntries.map(([field, type]) => (
                    <div
                      key={field}
                      className="flex items-center justify-between px-4 py-2 border-b border-white/5 last:border-0"
                    >
                      <span className="font-mono text-[12px] font-bold text-zinc-300">
                        {field}
                      </span>
                      <span className="font-mono text-[11px] font-black tracking-widest text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-500/20 uppercase">
                        {type}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* Empty schemas fallback */}
          {reqEntries.length === 0 && resEntries.length === 0 && (
            <p className="text-[11px] font-medium text-zinc-600 italic">No inbound or outbound schema modeled.</p>
          )}
        </div>
      )}
    </div>
  );
}
