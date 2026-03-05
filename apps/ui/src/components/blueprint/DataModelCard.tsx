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
    <div className="rounded-lg border border-slate-700/50 bg-slate-800/40 overflow-hidden">
      {/* Header */}
      <button
        onClick={() => setOpen((o) => !o)}
        className="w-full flex items-center gap-3 px-4 py-3 text-left hover:bg-slate-700/30 transition-colors"
      >
        <DatabaseZap className="shrink-0 h-4 w-4 text-violet-400" />
        <span className="font-semibold text-sm text-slate-200 flex-1">
          {model.name}
        </span>
        {(model.key_fields ?? []).map((kf) => (
          <span
            key={kf}
            className="rounded px-1.5 py-0.5 text-xs font-mono bg-violet-500/15 text-violet-300 border border-violet-500/25"
          >
            PK: {kf}
          </span>
        ))}
        <span className="text-xs text-slate-500">
          {(model.fields ?? []).length} fields
        </span>
        {open ? (
          <ChevronDown className="shrink-0 h-4 w-4 text-slate-500" />
        ) : (
          <ChevronRight className="shrink-0 h-4 w-4 text-slate-500" />
        )}
      </button>

      {/* Expanded: pseudo-code block + relations */}
      {open && (
        <div className="border-t border-slate-700/50 px-4 py-3 space-y-3">
          {/* Pseudo-Python code block */}
          <pre className="rounded bg-slate-950/70 border border-slate-700/40 p-3 text-xs font-mono text-slate-300 overflow-x-auto leading-relaxed whitespace-pre">
            {classLines.join("\n")}
          </pre>

          {/* Relations */}
          {relations.length > 0 && (
            <div>
              <p className="text-xs font-semibold text-slate-400 mb-1.5">
                Relations
              </p>
              <ul className="space-y-1">
                {relations.map((rel: DataModelRelation, i: number) => (
                  <li key={i} className="flex items-center gap-2 text-xs text-slate-400">
                    <span className="font-mono text-violet-400">{model.name}</span>
                    <span className="text-slate-600">→</span>
                    <span className="font-mono text-slate-300">{rel.target}</span>
                    <span className="text-slate-600">({rel.type})</span>
                    {rel.foreign_key && (
                      <span className="text-slate-500 font-mono">
                        FK: {rel.foreign_key}
                      </span>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
