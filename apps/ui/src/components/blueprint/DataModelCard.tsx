// apps/ui/src/components/blueprint/DataModelCard.tsx
"use client";

import { useState } from "react";
import { DatabaseZap, ChevronDown, ChevronRight } from "lucide-react";
import type { DataModelEntity, DataModelRelation } from "@/types/blueprint";

export function DataModelCard({ model }: { model: DataModelEntity }) {
  const [open, setOpen] = useState(false);

  // Build pseudo-Python class lines from fields
  const classLines: string[] = [
    `class ${model.name}(Base):`,
    `    __tablename__ = "${model.name.toLowerCase()}"`,
    `    `,
  ];

  for (const field of model.fields ?? []) {
    const isPii = field.constraints?.some((c) =>
      /pii|encrypted|hashed/i.test(c)
    );
    const constraintNote = field.constraints?.length
      ? `  # ${field.constraints.join(", ")}`
      : "";
    const piiNote = isPii ? "  ⚠ PII" : "";
    classLines.push(
      `    ${field.name} = Column(${field.type}${constraintNote}${piiNote})`
    );
  }

  const relations: DataModelRelation[] = model.relations ?? [];

  return (
    <div className="rounded-xl border border-white/5 bg-zinc-900/40 overflow-hidden shadow-sm transition-colors hover:border-zinc-700/60">
      {/* Header */}
      <button
        onClick={() => setOpen((o) => !o)}
        className="w-full flex items-center gap-4 px-5 py-4 text-left hover:bg-zinc-800/30 transition-colors"
      >
        <div className="shrink-0 w-8 h-8 rounded-lg bg-blue-500/10 border border-blue-500/20 shadow-[inset_0_1px_0_rgba(255,255,255,0.05),0_0_8px_rgba(59,130,246,0.2)] flex items-center justify-center">
          <DatabaseZap className="h-4 w-4 text-blue-400 drop-shadow-[0_0_8px_rgba(59,130,246,0.5)]" />
        </div>
        <span className="font-bold text-[14px] text-zinc-100 flex-1 tracking-tight">
          {model.name}
        </span>
        {(model.key_fields ?? []).map((kf) => (
          <span
            key={kf}
            className="rounded-md px-2 py-0.5 text-[10px] uppercase font-black tracking-widest bg-blue-500/10 text-blue-400 border border-blue-500/20 shadow-sm"
          >
            PK: {kf}
          </span>
        ))}
        <span className="text-[11px] font-black uppercase tracking-widest text-zinc-500 mx-1">
          {(model.fields ?? []).length} Fields
        </span>
        <div className="w-6 h-6 rounded-full bg-zinc-800/40 flex items-center justify-center border border-zinc-700/50">
          {open ? (
            <ChevronDown className="shrink-0 h-4 w-4 text-zinc-400" />
          ) : (
            <ChevronRight className="shrink-0 h-4 w-4 text-zinc-400" />
          )}
        </div>
      </button>

      {/* Expanded: pseudo-code block + relations */}
      {open && (
        <div className="border-t border-white/5 bg-zinc-950/40 px-5 py-5 space-y-5">
          {/* Pseudo-Python code block */}
          <pre className="rounded-xl bg-zinc-950 border border-white/5 p-4 text-[12px] font-mono font-medium text-zinc-300 overflow-x-auto leading-relaxed whitespace-pre shadow-[inset_0_2px_8px_rgba(0,0,0,0.5)]">
            {classLines.join("\n")}
          </pre>

          {/* Relations */}
          {relations.length > 0 && (
            <div>
              <p className="text-[10px] font-black uppercase tracking-[0.2em] text-zinc-500 mb-2.5">
                Entity Relations
              </p>
              <div className="space-y-1.5 bg-zinc-900/40 rounded-xl border border-white/5 p-3 shadow-inner">
                {relations.map((rel: DataModelRelation, i: number) => (
                  <div key={i} className="flex items-center flex-wrap gap-2 text-[12px] font-medium text-zinc-400">
                    <span className="font-mono font-bold text-blue-400">{model.name}</span>
                    <span className="text-zinc-600 font-bold">→</span>
                    <span className="font-mono font-bold text-zinc-200">{rel.target}</span>
                    <span className="text-zinc-500 px-1 py-0.5 rounded bg-zinc-800/50 border border-white/5 uppercase text-[10px] font-black tracking-widest shadow-sm">
                      {rel.type}
                    </span>
                    {rel.foreign_key && (
                      <span className="ml-2 text-amber-500 font-mono text-[11px] font-bold">
                        FK: {rel.foreign_key}
                      </span>
                    )}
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
