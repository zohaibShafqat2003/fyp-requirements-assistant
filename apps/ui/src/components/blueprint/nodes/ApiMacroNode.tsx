"use client";

import { Handle, Position } from "@xyflow/react";
import type { TraceNodeData } from "@/types/traceability";

export function ApiMacroNode({ data }: { data: TraceNodeData }) {
  if (data.nodeType !== "api") return null;

  return (
    <div className="w-[340px] bg-zinc-900/60 backdrop-blur-xl border border-white/10 border-l-[3px] border-l-teal-500 rounded-2xl shadow-[0_8px_32px_rgba(0,0,0,0.5)] overflow-hidden flex flex-col group transition-all duration-300 hover:bg-zinc-800/80 hover:border-teal-500/60 hover:-translate-y-1">
      <Handle type="target" position={Position.Top} className="opacity-0 group-hover:opacity-100 transition-opacity duration-300 w-3 h-3 bg-teal-400 border border-zinc-900" />
      
      {/* Terminal Header */}
      <div className="bg-zinc-950/80 px-4 py-2.5 border-b border-white/5 flex items-center justify-between">
        <div className="flex gap-1.5">
          <div className="w-2.5 h-2.5 rounded-full bg-rose-500 hover:shadow-[0_0_8px_rgba(244,63,94,0.6)] transition-shadow cursor-pointer"></div>
          <div className="w-2.5 h-2.5 rounded-full bg-amber-500 hover:shadow-[0_0_8px_rgba(245,158,11,0.6)] transition-shadow cursor-pointer"></div>
          <div className="w-2.5 h-2.5 rounded-full bg-emerald-500 hover:shadow-[0_0_8px_rgba(16,185,129,0.6)] transition-shadow cursor-pointer"></div>
        </div>
        <div className="text-[10px] font-mono text-zinc-500 uppercase tracking-[0.2em] font-black">API Route</div>
        <div className="w-[42px]"></div> {/* spacer for centering */}
      </div>

      <div className="p-5 flex flex-col gap-4">
        {/* Method & Path */}
        <div className="flex items-center gap-3">
          <span className={`px-2 py-0.5 rounded-md text-[11px] font-black tracking-widest uppercase shadow-sm ${
            data.method === 'GET' ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20' :
            data.method === 'POST' ? 'bg-blue-500/10 text-blue-400 border border-blue-500/20' :
            data.method === 'PUT' ? 'bg-amber-500/10 text-amber-400 border border-amber-500/20' :
            data.method === 'DELETE' ? 'bg-rose-500/10 text-rose-400 border border-rose-500/20' :
            'bg-zinc-800 text-zinc-400 border border-white/5'
          }`}>
            {data.method}
          </span>
          <h2 className="text-[13px] font-mono font-bold text-teal-400 truncate drop-shadow-sm">{data.label.split(" ")[1] ?? data.label}</h2>
        </div>

        <p className="text-zinc-400 text-[11px] leading-relaxed line-clamp-2">{data.purpose}</p>

        {/* Bento Details */}
        <div className="flex flex-col gap-2 relative">
          <div className="flex items-center justify-between text-[10px] bg-zinc-950/40 border border-white/5 px-3 py-2 rounded-lg shadow-inner">
            <span className="uppercase tracking-widest text-zinc-500 font-bold">Authz</span>
            <span className="font-mono font-bold text-teal-400 truncate max-w-[140px] drop-shadow-sm">
              {data.authz && data.authz.length > 0 ? data.authz.join(", ") : "Public"}
            </span>
          </div>
          {data.resource && (
            <div className="flex items-center justify-between text-[10px] bg-zinc-950/40 border border-white/5 px-3 py-2 rounded-lg shadow-inner">
              <span className="uppercase tracking-widest text-zinc-500 font-bold">Resource</span>
              <span className="font-mono font-bold text-amber-400 truncate max-w-[140px] drop-shadow-sm">{data.resource}</span>
            </div>
          )}
        </div>
      </div>

      <Handle type="source" position={Position.Bottom} className="opacity-0 group-hover:opacity-100 transition-opacity duration-300 w-3 h-3 bg-teal-400 border border-zinc-900" />
    </div>
  );
}
