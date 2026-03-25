"use client";

import { Handle, Position } from "@xyflow/react";
import type { TraceNodeData } from "@/types/traceability";
import { Database, Key, Hash } from "lucide-react";

export function ModelMacroNode({ data }: { data: TraceNodeData }) {
  if (data.nodeType !== "datamodel") return null;

  const keySet = new Set(data.keyFields ?? []);
  const displayFields = data.fields ?? [];

  return (
    <div className="w-[340px] bg-zinc-900/60 backdrop-blur-xl border border-white/10 border-l-[3px] border-l-amber-500 rounded-2xl shadow-[0_8px_32px_rgba(0,0,0,0.5)] overflow-hidden flex flex-col group transition-all duration-300 hover:bg-zinc-800/80 hover:border-amber-500/60 hover:-translate-y-1">
      <Handle type="target" position={Position.Top} className="opacity-0 group-hover:opacity-100 transition-opacity duration-300 w-3 h-3 bg-amber-400 border border-zinc-900" />
      
      {/* Header */}
      <div className="bg-amber-500/5 p-4 border-b border-white/5 flex items-center gap-4 relative overflow-hidden">
        <div className="absolute inset-0 bg-gradient-to-r from-amber-500/10 to-transparent pointer-events-none" />
        <div className="relative z-10 w-10 h-10 rounded-xl bg-amber-600/30 border border-amber-500/40 flex shrink-0 items-center justify-center text-xl shadow-inner">
          <Database className="w-5 h-5 text-amber-100" />
        </div>
        <div className="min-w-0 font-sans relative z-10 text-left">
          <p className="text-[9px] font-black uppercase tracking-widest text-amber-400 mb-1.5 bg-amber-500/10 px-2 py-0.5 rounded-md border border-amber-500/20 w-fit drop-shadow-sm">Data Model</p>
          <h2 className="text-[14px] font-black text-white truncate drop-shadow-sm">{data.label}</h2>
        </div>
      </div>

      {/* Body */}
      <div className="p-5 flex flex-col gap-4">
        <div className="space-y-2">
          <div className="flex items-center gap-1.5 mb-3 text-[10px] uppercase font-black tracking-widest text-zinc-500">
            <Hash className="w-3.5 h-3.5 text-zinc-600" />
            Attributes
          </div>
          
          <div className="flex flex-col gap-2 max-h-[160px] overflow-y-auto pr-1 scrollbar-none">
            {displayFields.map((field, i) => {
              const isKey = keySet.has(field.name);
              return (
                <div 
                  key={i} 
                  className={`flex items-center justify-between px-3 py-2 rounded-lg border text-[11px] transition-colors shadow-inner ${
                    isKey 
                      ? "bg-amber-500/10 border-amber-500/30 text-amber-300 shadow-[inset_0_1px_0_rgba(251,191,36,0.1)]" 
                      : "bg-zinc-950/40 border-white/5 text-zinc-400"
                  }`}
                >
                  <div className="flex items-center gap-2 truncate">
                    {isKey && <Key className="w-3 h-3 text-amber-400 shrink-0 drop-shadow-[0_0_4px_rgba(251,191,36,0.8)]" />}
                    <span className="font-mono font-bold truncate">{field.name}</span>
                  </div>
                  <span className={`text-[9px] uppercase tracking-wider font-black px-1.5 py-0.5 rounded ml-2 ${isKey ? "bg-amber-500/20 text-amber-200" : "bg-zinc-800 text-zinc-500"}`}>
                    {field.type}
                  </span>
                </div>
              );
            })}
            {displayFields.length === 0 && (
              <p className="text-[10px] font-bold text-zinc-600 italic uppercase tracking-widest px-2 py-4">No attributes defined</p>
            )}
          </div>
        </div>

        {data.fieldCount > 0 && (
          <div className="mt-2 flex items-center justify-between gap-2 text-[10px] font-black tracking-widest text-zinc-300 uppercase bg-zinc-950/40 border border-white/5 px-3 py-2 rounded-lg shadow-sm">
            <span className="flex items-center gap-2">
              <span className="w-1.5 h-1.5 rounded-full bg-amber-500 shadow-[0_0_8px_rgba(251,191,36,0.6)]"></span>
              Internal Fields
            </span>
            <span className="text-amber-400 tabular-nums bg-amber-500/20 px-1.5 py-0.5 rounded">{data.fieldCount}</span>
          </div>
        )}
      </div>

      <Handle type="source" position={Position.Bottom} className="opacity-0 group-hover:opacity-100 transition-opacity duration-300 w-3 h-3 bg-amber-400 border border-zinc-900" />
    </div>
  );
}
