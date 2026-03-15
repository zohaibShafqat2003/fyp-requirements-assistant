"use client";
// apps/ui/src/components/common/CompletenessMeter.tsx
// Generic completeness meter — repurposed from the old CoverageMeter.
// Shows a labelled progress bar for any 0–100 score.

import { motion } from "framer-motion";

interface Section {
  label: string;
  pct:   number;
}

interface Props {
  score:     number;         // 0–100
  label?:    string;
  sections?: Section[];
  compact?:  boolean;
}

function scoreColor(pct: number): string {
  if (pct >= 80) return "var(--success)";
  if (pct >= 50) return "var(--warning)";
  return "var(--danger)";
}

function scoreLabel(pct: number): string {
  if (pct >= 80) return "Strong";
  if (pct >= 55) return "Getting there";
  if (pct >= 30) return "Needs work";
  return "Incomplete";
}

export function CompletenessMeter({ score, label = "Completeness", sections, compact = false }: Props) {
  const color = scoreColor(score);

  if (compact) {
    return (
      <div className="flex items-center gap-2">
        <div className="flex-1 relative h-1.5 rounded-full overflow-hidden" style={{ backgroundColor: "var(--bar-track)" }}>
          <motion.div
            className="absolute left-0 top-0 h-full rounded-full"
            animate={{ width: `${score}%` }}
            transition={{ duration: 0.5, ease: "easeOut" }}
            style={{ backgroundColor: color }}
          />
        </div>
        <span className="text-[11px] font-mono tabular-nums w-8 text-right" style={{ color }}>
          {score}%
        </span>
      </div>
    );
  }

  return (
    <div className="space-y-2.5">
      <div className="flex items-center justify-between">
        <span className="text-xs font-semibold" style={{ color: "var(--text-2)" }}>{label}</span>
        <div className="flex items-center gap-2">
          <span className="text-[11px]" style={{ color: "var(--text-4)" }}>{scoreLabel(score)}</span>
          <span className="text-xs font-mono font-semibold tabular-nums" style={{ color }}>{score}%</span>
        </div>
      </div>

      <div className="relative h-2 rounded-full overflow-hidden" style={{ backgroundColor: "var(--bar-track)" }}>
        <motion.div
          className="absolute left-0 top-0 h-full rounded-full"
          animate={{ width: `${score}%` }}
          transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }}
          style={{
            backgroundColor: color,
            boxShadow: score > 10 ? `0 0 8px ${color}55` : "none",
          }}
        />
      </div>

      {sections && sections.length > 0 && (
        <div className="grid grid-cols-2 gap-x-4 gap-y-1 pt-0.5">
          {sections.map(sec => (
            <div key={sec.label} className="flex items-center justify-between gap-2">
              <span className="text-[11px] truncate" style={{ color: "var(--text-4)" }}>{sec.label}</span>
              <div className="flex items-center gap-1.5 shrink-0">
                <div className="w-12 h-1 rounded-full overflow-hidden" style={{ backgroundColor: "var(--bar-track)" }}>
                  <div
                    className="h-full rounded-full transition-all duration-500"
                    style={{ width: `${sec.pct}%`, backgroundColor: scoreColor(sec.pct) }}
                  />
                </div>
                <span className="text-[10px] font-mono tabular-nums w-6 text-right" style={{ color: scoreColor(sec.pct) }}>
                  {sec.pct}%
                </span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
