"use client";

import { Handle, Position } from "@xyflow/react";
import type { TraceNodeData } from "@/types/traceability";
import { ShieldAlert, ListChecks, Info } from "lucide-react";

export function NfrMacroNode({ data }: { data: TraceNodeData }) {
  if (data.nodeType !== "nfr") return null;

  return (
    <div className="w-[340px] bg-zinc-900/60 backdrop-blur-xl border border-white/10 border-l-[3px] border-l-rose-500 rounded-2xl shadow-[0_8px_32px_rgba(0,0,0,0.5)] overflow-hidden flex flex-col group transition-all duration-300 hover:bg-zinc-800/80 hover:border-rose-500/60 hover:-translate-y-1">
      <Handle type="target" position={Position.Top} className="opacity-0 group-hover:opacity-100 transition-opacity duration-300 w-3 h-3 bg-rose-400 border border-zinc-900" />
      
      {/* Header */}
      <div className="bg-rose-500/5 p-4 border-b border-white/5 flex items-center gap-4 relative overflow-hidden">
        <div className="absolute inset-0 bg-gradient-to-r from-rose-500/10 to-transparent pointer-events-none" />
        <div className="relative z-10 w-10 h-10 rounded-xl bg-rose-600/30 border border-rose-500/40 flex shrink-0 items-center justify-center text-xl shadow-inner">
          <ShieldAlert className="w-5 h-5 text-rose-100" />
        </div>
        <div className="min-w-0 font-sans relative z-10 text-left">
          <p className="text-[9px] font-black uppercase tracking-widest text-rose-400 mb-1.5 bg-rose-500/10 px-2 py-0.5 rounded-md border border-rose-500/20 w-fit drop-shadow-sm">NFR Control</p>
          <h2 className="text-[14px] font-black text-white truncate drop-shadow-sm">{data.label}</h2>
        </div>
      </div>

      {/* Body */}
      <div className="p-5 flex flex-col gap-5">
        {/* Requirement */}
        <div className="relative">
          <Info className="absolute -left-1 -top-1 w-3 h-3 text-rose-500/80 drop-shadow-[0_0_4px_rgba(244,63,94,0.6)]" />
          <p className="text-zinc-300 text-[11px] leading-relaxed italic border-l-2 border-rose-500/40 pl-4 py-1 font-medium">
            {data.requirement}
          </p>
        </div>

        {/* Controls List */}
        <div className="space-y-3">
          <div className="flex items-center gap-1.5 text-[10px] uppercase font-black tracking-[0.2em] text-zinc-500">
            <ListChecks className="w-3.5 h-3.5 text-zinc-600" />
            Integrity Protocols
          </div>
          
          <div className="flex flex-col gap-2 max-h-[120px] overflow-y-auto pr-1 scrollbar-none">
            {data.controls && data.controls.length > 0 ? (
              data.controls.map((ctrl, i) => (
                <div 
                  key={i} 
                  className="px-3 py-2.5 rounded-lg bg-zinc-950/40 border border-white/5 text-[10px] text-zinc-300 font-bold leading-snug flex items-start gap-2.5 shadow-inner"
                >
                  <span className="mt-1 w-1.5 h-1.5 rounded-full bg-rose-500 shadow-[0_0_8px_rgba(244,63,94,0.6)] shrink-0" />
                  {ctrl}
                </div>
              ))
            ) : (
              <p className="text-[10px] font-bold text-zinc-600 italic uppercase tracking-widest py-2 px-2">No active protocols detected</p>
            )}
          </div>
        </div>

        {data.controlCount > 0 && (
          <div className="flex items-center justify-between text-[10px] font-black text-rose-400 uppercase tracking-widest pt-2 border-t border-white/5">
            <span>Coverage Index</span>
            <span className="bg-rose-500/10 border border-rose-500/20 shadow-[inset_0_1px_0_rgba(244,63,94,0.2)] px-2 py-1 rounded-md">Elevated</span>
          </div>
        )}
      </div>

      <Handle type="source" position={Position.Bottom} className="opacity-0 group-hover:opacity-100 transition-opacity duration-300 w-3 h-3 bg-rose-400 border border-zinc-900" />
    </div>
  );
}
