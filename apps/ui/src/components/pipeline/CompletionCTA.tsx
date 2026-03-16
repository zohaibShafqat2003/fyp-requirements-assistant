// apps/ui/src/components/pipeline/CompletionCTA.tsx
// Full-celebration completion panel — replaces the tiny green footer bar.
"use client";

import { useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  CheckCircle2, ExternalLink, Download, Network,
  BookOpen, Cpu, Layers, Sparkles,
} from "lucide-react";

interface CompletionCTAProps {
  runId: string;
  apiBase: string;
  stats?: {
    stories?: number;
    screens?: number;
    endpoints?: number;
    qualityPct?: number;
    domain?: string | null;
  } | null;
}

function AnimatedCounter({ to, suffix = "" }: { to: number; suffix?: string }) {
  const [val, setVal] = useState(0);
  useEffect(() => {
    if (to === 0) return;
    let start = 0;
    const step = Math.max(1, Math.floor(to / 24));
    const id = setInterval(() => {
      start = Math.min(start + step, to);
      setVal(start);
      if (start >= to) clearInterval(id);
    }, 35);
    return () => clearInterval(id);
  }, [to]);
  return <>{val}{suffix}</>;
}

export function CompletionCTA({ runId, apiBase, stats }: CompletionCTAProps) {
  const [visible, setVisible] = useState(false);

  // Small delay so the panel animates in after the last node completes
  useEffect(() => {
    const t = setTimeout(() => setVisible(true), 300);
    return () => clearTimeout(t);
  }, []);

  const statCards = [
    stats?.stories != null && stats.stories > 0 && {
      icon: <BookOpen className="w-4 h-4" />,
      label: "User Stories",
      value: stats.stories,
      color: "text-accent",
      bg: "bg-accent-bg border-accent/20",
    },
    stats?.screens != null && stats.screens > 0 && {
      icon: <Layers className="w-4 h-4" />,
      label: "UI Screens",
      value: stats.screens,
      color: "text-pink-400",
      bg: "bg-pink-500/10 border-pink-500/20",
    },
    stats?.endpoints != null && stats.endpoints > 0 && {
      icon: <Cpu className="w-4 h-4" />,
      label: "API Endpoints",
      value: stats.endpoints,
      color: "text-emerald-400",
      bg: "bg-emerald-500/10 border-emerald-500/20",
    },
    stats?.qualityPct != null && stats.qualityPct > 0 && {
      icon: <CheckCircle2 className="w-4 h-4" />,
      label: "Quality Score",
      value: stats.qualityPct,
      suffix: "%",
      color: stats.qualityPct >= 70 ? "text-success" : stats.qualityPct >= 40 ? "text-warning" : "text-danger",
      bg: stats.qualityPct >= 70 ? "bg-success/10 border-success/20" : "bg-warning/10 border-warning/20",
    },
  ].filter(Boolean) as { icon: React.ReactNode; label: string; value: number; suffix?: string; color: string; bg: string }[];

  const hasStats = statCards.length > 0;

  return (
    <AnimatePresence>
      {visible && (
        <motion.div
          initial={{ opacity: 0, y: 40, scale: 0.97 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          exit={{ opacity: 0, y: 20 }}
          transition={{ type: "spring", stiffness: 300, damping: 28 }}
          className="shrink-0 border-t border-success/25 overflow-hidden"
          style={{ background: "linear-gradient(to right, rgba(52,211,153,0.06), rgba(37,99,235,0.06), rgba(52,211,153,0.04))" }}
        >
          <div className="px-5 py-4 space-y-4">

            {/* Header row */}
            <div className="flex items-center justify-between gap-4 flex-wrap">
              <div className="flex items-center gap-3">
                {/* Pulsing success ring */}
                <div className="relative">
                  <motion.div
                    className="absolute inset-0 rounded-full"
                    animate={{ scale: [1, 1.8], opacity: [0.5, 0] }}
                    transition={{ duration: 1.5, repeat: Infinity, ease: "easeOut" }}
                    style={{ background: "var(--success)", borderRadius: "50%" }}
                  />
                  <div className="relative w-8 h-8 rounded-full flex items-center justify-center"
                    style={{ background: "rgba(52,211,153,0.15)", border: "1px solid rgba(52,211,153,0.35)" }}>
                    <CheckCircle2 className="w-4 h-4 text-success" />
                  </div>
                </div>

                <div>
                  <p className="text-sm font-bold text-text-1 flex items-center gap-1.5">
                    <Sparkles className="w-3.5 h-3.5 text-success" />
                    Requirements Brief Ready
                  </p>
                  <p className="text-[11px] text-text-5">
                    {stats?.domain ? (
                      <span>
                        <span className="text-text-3 capitalize font-medium">{stats.domain}</span> · {statCards.length} output{statCards.length !== 1 ? "s" : ""} generated
                      </span>
                    ) : "All artefacts generated — explore your blueprint below"}
                  </p>
                </div>
              </div>

              {/* Action buttons */}
              <div className="flex flex-wrap items-center gap-2">
                <a
                  href={`/run/${runId}?view=blueprint`}
                  className="flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-semibold text-white transition-all hover:opacity-85 active:scale-95"
                  style={{ backgroundColor: "var(--accent-solid)", boxShadow: "0 0 12px var(--btn-glow)" }}
                >
                  <ExternalLink className="h-3.5 w-3.5" />
                  View Blueprint
                </a>

                <a
                  href={`/run/${runId}?view=traceability`}
                  className="flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-medium border transition-colors hover:bg-card-hover"
                  style={{ borderColor: "var(--border)", color: "var(--text-3)", background: "var(--chip)" }}
                >
                  <Network className="h-3.5 w-3.5" />
                  Traceability
                </a>

                <a
                  href={`${apiBase}/maf/runs/${runId}/bundle`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-medium border transition-colors hover:bg-card-hover"
                  style={{ borderColor: "var(--border)", color: "var(--text-3)", background: "var(--chip)" }}
                >
                  <Download className="h-3.5 w-3.5" />
                  Bundle
                </a>
              </div>
            </div>

            {/* Animated stat counters */}
            {hasStats && (
              <motion.div
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.25, duration: 0.3 }}
                className="grid gap-2"
                style={{ gridTemplateColumns: `repeat(${statCards.length}, minmax(0, 1fr))` }}
              >
                {statCards.map((card) => (
                  <div
                    key={card.label}
                    className={`rounded-lg border px-3 py-2.5 text-center ${card.bg}`}
                  >
                    <div className={`flex items-center justify-center gap-1.5 mb-1 ${card.color}`}>
                      {card.icon}
                    </div>
                    <p className={`text-2xl font-bold tabular-nums ${card.color}`}>
                      <AnimatedCounter to={card.value} suffix={card.suffix} />
                    </p>
                    <p className="text-[9px] uppercase tracking-widest text-text-5 mt-0.5 font-bold">
                      {card.label}
                    </p>
                  </div>
                ))}
              </motion.div>
            )}
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
