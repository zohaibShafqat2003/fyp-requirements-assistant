"use client";

import { Handle, Position } from "@xyflow/react";
import type { TraceNodeData } from "@/types/traceability";
import { Layers } from "lucide-react";
import { WireframeGenerator } from "../WireframeGenerator";

export function ScreenMacroNode({ data }: { data: TraceNodeData }) {
  if (data.nodeType !== "screen") return null;

  return (
    <div className="w-[340px] bg-zinc-900/60 backdrop-blur-xl border border-white/10 border-l-[3px] border-l-emerald-500 rounded-2xl shadow-[0_8px_32px_rgba(0,0,0,0.5)] flex flex-col group transition-all hover:bg-zinc-800/80 hover:border-emerald-500/60 overflow-hidden hover:-translate-y-1">
      <Handle type="target" position={Position.Top} className="opacity-0 group-hover:opacity-100 transition-opacity duration-300 w-3 h-3 bg-emerald-400 border border-zinc-900 z-50" />
      
      {/* Header Info */}
      <div className="p-4 border-b border-white/5 bg-emerald-500/5 relative overflow-hidden">
        <div className="absolute inset-0 bg-gradient-to-r from-emerald-500/10 to-transparent pointer-events-none" />
        <div className="relative z-10">
          <div className="flex items-center gap-2 mb-1.5">
            <Layers className="w-3.5 h-3.5 text-emerald-400 drop-shadow-sm" />
            <span className="text-[9px] font-black uppercase tracking-widest text-emerald-400 bg-emerald-500/10 border border-emerald-500/20 px-2 py-0.5 rounded-md drop-shadow-sm w-fit">Interface Contract</span>
          </div>
          <h2 className="text-base font-black text-white truncate drop-shadow-sm">{data.label}</h2>
          <p className="text-[10px] font-medium text-zinc-400 mt-1 line-clamp-1">{data.purpose}</p>
        </div>
      </div>

      {/* Abstract Wireframe Background Pattern & Content */}
      <div className="px-5 pb-5 pt-0 relative flex-1 flex flex-col mt-4">
        <WireframeGenerator components={data.components} className="flex-1 w-full" />
        
        <div className="flex gap-2 mt-4 text-[10px] font-mono mx-auto justify-center w-full font-bold">
            <span className="px-2.5 py-1.5 rounded-lg bg-emerald-500/10 text-emerald-300 border border-emerald-500/20 shadow-[0_0_10px_rgba(16,185,129,0.15)] truncate">
              {data.components?.length ?? 0} Components
            </span>
            <span className="px-2.5 py-1.5 rounded-lg bg-zinc-950/40 text-zinc-300 border border-white/5 shadow-inner grow text-center truncate uppercase tracking-widest">
              {data.permissions?.length ? "Secured" : "Public"}
            </span>
        </div>
      </div>

      <Handle type="source" position={Position.Bottom} className="opacity-0 group-hover:opacity-100 transition-opacity duration-300 w-3 h-3 bg-emerald-400 border border-zinc-900 z-50" />
    </div>
  );
}
