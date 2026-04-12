// apps/ui/src/components/blueprint/GenerateAllDialog.tsx
"use client";

import { useState, useMemo } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Sparkles, X, Clock, Zap, AlertTriangle, CheckSquare, Square, ChevronRight } from "lucide-react";
import type { UIContract } from "@/types/blueprint";
import { cn } from "@/lib/utils";

interface GenerateAllDialogProps {
  contracts: UIContract[];
  onConfirm: (selectedNames: string[], concurrency: number) => void;
  onClose: () => void;
}

const CONCURRENCY_OPTIONS = [2, 3, 5, 8, 99] as const;
const MINS_PER_SCREEN = 4;

export function GenerateAllDialog({ contracts, onConfirm, onClose }: GenerateAllDialogProps) {
  const [selected, setSelected] = useState<Set<string>>(
    new Set(contracts.map(c => c.screen_name))
  );
  const [concurrency, setConcurrency] = useState<number>(5);

  const toggleAll = () => {
    if (selected.size === contracts.length) {
      setSelected(new Set());
    } else {
      setSelected(new Set(contracts.map(c => c.screen_name)));
    }
  };

  const toggle = (name: string) => {
    const next = new Set(selected);
    if (next.has(name)) next.delete(name);
    else next.add(name);
    setSelected(next);
  };

  const estimateMins = useMemo(() => {
    return Math.ceil(selected.size / concurrency) * MINS_PER_SCREEN;
  }, [selected.size, concurrency]);

  const allSelected = selected.size === contracts.length;
  const noneSelected = selected.size === 0;

  const handleStart = () => {
    if (noneSelected) return;
    onConfirm(Array.from(selected), concurrency);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      {/* Backdrop */}
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        className="absolute inset-0 bg-black/70 backdrop-blur-sm"
        onClick={onClose}
      />

      {/* Dialog */}
      <motion.div
        initial={{ opacity: 0, scale: 0.96, y: 12 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        exit={{ opacity: 0, scale: 0.96, y: 12 }}
        transition={{ duration: 0.2, ease: "easeOut" }}
        className="relative z-10 w-full max-w-2xl mx-4 bg-zinc-950 border border-white/8 rounded-2xl shadow-2xl overflow-hidden"
      >
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-5 border-b border-white/5">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center">
              <Sparkles className="w-4 h-4 text-emerald-400" />
            </div>
            <div>
              <h2 className="text-[13px] font-black uppercase tracking-[0.25em] text-zinc-100">
                Generate All Mockups
              </h2>
              <p className="text-[11px] text-zinc-500 mt-0.5">
                {contracts.length} screen contracts detected
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="w-8 h-8 rounded-lg bg-white/5 hover:bg-white/10 flex items-center justify-center transition-colors"
          >
            <X className="w-4 h-4 text-zinc-400" />
          </button>
        </div>

        {/* Large warning banner for big batches */}
        {contracts.length > 10 && (
          <div className="mx-6 mt-5 px-4 py-3 rounded-xl bg-amber-500/8 border border-amber-500/20 flex items-start gap-3">
            <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
            <p className="text-[11px] text-amber-300/80 leading-relaxed">
              You have <span className="font-bold text-amber-300">{contracts.length} screens</span> — generation runs in the background.
              You don't need to keep this tab open.
            </p>
          </div>
        )}

        {/* Concurrency selector */}
        <div className="px-6 pt-5 pb-4">
          <div className="flex items-center justify-between mb-3">
            <span className="text-[11px] font-black uppercase tracking-[0.2em] text-zinc-500 flex items-center gap-2">
              <Zap className="w-3 h-3 text-emerald-500" />
              Concurrent Jobs
            </span>
            <div className="flex gap-1">
              {CONCURRENCY_OPTIONS.map(n => (
                <button
                  key={n}
                  onClick={() => setConcurrency(n)}
                  className={cn(
                    "w-10 h-7 rounded-lg text-[11px] font-bold transition-all border",
                    concurrency === n
                      ? "bg-emerald-500/20 border-emerald-500/40 text-emerald-300 shadow-[0_0_8px_rgba(16,185,129,0.2)]"
                      : "bg-white/5 border-white/8 text-zinc-500 hover:text-zinc-300 hover:border-white/15"
                  )}
                >
                  {n === 99 ? "ALL" : n}
                </button>
              ))}
            </div>
          </div>

          {/* Time estimate */}
          <div className="flex items-center gap-2 px-4 py-2.5 rounded-xl bg-zinc-900/60 border border-white/5">
            <Clock className="w-3.5 h-3.5 text-sky-400" />
            <span className="text-[11px] text-zinc-400">
              <span className="text-zinc-200 font-semibold">{selected.size}</span> selected ×{" "}
              <span className="text-zinc-200 font-semibold">~{MINS_PER_SCREEN} min</span> ÷{" "}
              <span className="text-zinc-200 font-semibold">{concurrency === 99 ? "ALL workers" : `${concurrency} workers`}</span> ={" "}
              <span className="text-emerald-300 font-bold">~{estimateMins} min total</span>
            </span>
          </div>
        </div>

        {/* Screen checklist */}
        <div className="px-6 pb-2">
          <div className="flex items-center justify-between mb-2">
            <span className="text-[11px] font-black uppercase tracking-[0.2em] text-zinc-500">
              Screens
            </span>
            <button
              onClick={toggleAll}
              className="text-[10px] text-emerald-400 hover:text-emerald-300 transition-colors font-semibold"
            >
              {allSelected ? "Deselect all" : "Select all"}
            </button>
          </div>

          <div className="max-h-56 overflow-y-auto space-y-1 pr-1 custom-scrollbar">
            {contracts.map(contract => {
              const isSelected = selected.has(contract.screen_name);
              return (
                <button
                  key={contract.screen_name}
                  onClick={() => toggle(contract.screen_name)}
                  className={cn(
                    "w-full flex items-center gap-3 px-3 py-2 rounded-lg transition-all text-left group",
                    isSelected
                      ? "bg-emerald-500/8 border border-emerald-500/15"
                      : "bg-white/[0.02] border border-transparent hover:border-white/8"
                  )}
                >
                  {isSelected
                    ? <CheckSquare className="w-4 h-4 text-emerald-400 shrink-0" />
                    : <Square className="w-4 h-4 text-zinc-600 shrink-0" />
                  }
                  <span className={cn(
                    "text-[11px] font-semibold tracking-wide truncate",
                    isSelected ? "text-zinc-200" : "text-zinc-500"
                  )}>
                    {contract.screen_name.replace(/_/g, " ")}
                  </span>
                  {contract.derived_from_story_ids?.length > 0 && (
                    <span className="ml-auto text-[10px] text-zinc-600 shrink-0">
                      {contract.derived_from_story_ids.length} stories
                    </span>
                  )}
                </button>
              );
            })}
          </div>
        </div>

        {/* CTA */}
        <div className="flex items-center gap-3 px-6 py-5 border-t border-white/5 mt-3">
          <button
            onClick={onClose}
            className="flex-1 py-2.5 rounded-xl bg-white/5 border border-white/8 text-zinc-400 text-[11px] font-bold uppercase tracking-widest hover:bg-white/8 transition-colors"
          >
            Cancel
          </button>
          <button
            onClick={handleStart}
            disabled={noneSelected}
            className={cn(
              "flex-[2] py-2.5 rounded-xl text-[11px] font-bold uppercase tracking-widest flex items-center justify-center gap-2 transition-all",
              noneSelected
                ? "bg-zinc-800 text-zinc-600 cursor-not-allowed border border-transparent"
                : "bg-emerald-500 hover:bg-emerald-400 text-black border border-emerald-400/50 shadow-[0_0_20px_rgba(16,185,129,0.25)] hover:shadow-[0_0_28px_rgba(16,185,129,0.4)]"
            )}
          >
            <Sparkles className="w-3.5 h-3.5" />
            Start Generation ({selected.size} screens)
            <ChevronRight className="w-3.5 h-3.5" />
          </button>
        </div>
      </motion.div>
    </div>
  );
}
