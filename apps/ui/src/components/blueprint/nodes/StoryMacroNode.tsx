"use client";

import { Handle, Position } from "@xyflow/react";
import type { TraceNodeData } from "@/types/traceability";

export function StoryMacroNode({ data }: { data: TraceNodeData }) {
  if (data.nodeType !== "story") return null;

  return (
    <div className="w-[340px] bg-zinc-900/60 backdrop-blur-xl border border-white/10 border-l-[3px] border-l-blue-500 rounded-2xl shadow-[0_8px_32px_rgba(0,0,0,0.5)] overflow-hidden flex flex-col group transition-all duration-300 hover:bg-zinc-800/80 hover:border-blue-500/60 hover:-translate-y-1">
      <Handle type="target" position={Position.Top} className="opacity-0 group-hover:opacity-100 transition-opacity duration-300 w-3 h-3 bg-blue-400 border border-zinc-900" />
      
      {/* Header */}
      <div className="bg-blue-500/5 p-4 border-b border-white/5 flex items-center gap-4 relative overflow-hidden">
        <div className="absolute inset-0 bg-gradient-to-r from-blue-500/10 to-transparent pointer-events-none" />
        <div className="relative z-10 w-10 h-10 rounded-xl bg-blue-600/30 border border-blue-500/40 flex shrink-0 items-center justify-center text-xl shadow-inner">
          📖
        </div>
        <div className="min-w-0 relative z-10">
          <p className="text-[9px] font-black uppercase tracking-widest text-blue-400 mb-1.5 bg-blue-500/10 px-2 py-0.5 rounded-md border border-blue-500/20 w-fit drop-shadow-sm">User Story</p>
          <h2 className="text-[14px] font-black text-white truncate drop-shadow-sm">{data.label}</h2>
        </div>
      </div>

      {/* Body */}
      <div className="p-5 flex flex-col gap-4">
        {data.storyText && (
          <div className="text-zinc-300 text-[11px] leading-relaxed font-medium italic border-l-2 border-blue-500/50 pl-3 line-clamp-3">
            "{data.storyText}"
          </div>
        )}
        
        <div className="flex flex-wrap gap-2 mt-1 font-mono text-[10px] font-bold">
          {data.persona && (
            <span className="px-2.5 py-1 bg-zinc-950/40 rounded-md text-zinc-300 border border-white/5 truncate max-w-[140px] shadow-sm uppercase tracking-wide">
              <span className="text-teal-500/80">P#</span> {data.persona}
            </span>
          )}
          {data.journey && (
            <span className="px-2.5 py-1 bg-zinc-950/40 rounded-md text-zinc-300 border border-white/5 truncate max-w-[140px] shadow-sm uppercase tracking-wide">
              <span className="text-zinc-500">J#</span> {data.journey}
            </span>
          )}
        </div>
        
        {data.acceptanceCriteria && data.acceptanceCriteria.length > 0 && (
          <div className="mt-2 flex items-center gap-2 text-[10px] font-black tracking-widest text-emerald-400 uppercase bg-emerald-500/10 border border-emerald-500/20 px-2.5 py-1.5 rounded-lg w-fit shadow-sm">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.6)]"></span>
            {data.acceptanceCriteria.length} ACs Defined
          </div>
        )}
      </div>

      <Handle type="source" position={Position.Bottom} className="opacity-0 group-hover:opacity-100 transition-opacity duration-300 w-3 h-3 bg-blue-400 border border-zinc-900" />
    </div>
  );
}
