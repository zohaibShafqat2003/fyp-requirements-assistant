// apps/ui/src/components/blueprint/UIUXPanel.tsx
import { Paintbrush, AlertTriangle, Monitor, FileCode2 } from "lucide-react";
import { InfoArchitecture } from "./InfoArchitecture";
import { DesignTokens } from "./DesignTokens";
import { ScreenCard } from "./ScreenCard";
import { UIContractCard } from "./UIContractCard";
import type { UIUXPack } from "@/types/blueprint";

interface UIUXPanelProps {
  uiuxPack: UIUXPack;
}

export function UIUXPanel({ uiuxPack }: UIUXPanelProps) {
  const screens = uiuxPack.screens ?? [];
  const risks = uiuxPack.risks ?? [];
  const uiContracts = uiuxPack.ui_contracts ?? [];
  const ia = uiuxPack.information_architecture;
  const hasIA =
    (ia?.sections?.length ?? 0) > 0 || (ia?.navigation?.length ?? 0) > 0;

  return (
    <div className="h-full flex flex-col overflow-hidden bg-slate-950">

      {/* ── Header ─────────────────────────────────────────────── */}
      <div className="shrink-0 px-8 py-6 border-b border-slate-800 shadow-sm bg-slate-900/60 backdrop-blur-md relative z-10">
        <div className="flex items-center gap-4">
          <div className="flex items-center justify-center w-12 h-12 rounded-xl bg-gradient-to-br from-emerald-500/20 to-teal-500/10 border border-emerald-500/30 shadow-[0_0_15px_rgba(16,185,129,0.15)]">
            <Paintbrush className="h-6 w-6 text-emerald-400" />
          </div>
          <div>
            <h2 className="text-lg font-bold text-slate-100 tracking-tight">UI/UX Specifications</h2>
            <p className="text-xs font-semibold uppercase tracking-widest text-slate-500 mt-1">
              {screens.length} screen{screens.length !== 1 ? "s" : ""}
              {(ia?.sections?.length ?? 0) > 0 &&
                ` · ${ia.sections.length} IA sections`}
              {uiContracts.length > 0 && ` · ${uiContracts.length} contracts`}
            </p>
          </div>
        </div>
      </div>

      {/* ── Scrollable content ──────────────────────────────────── */}
      <div className="flex-1 overflow-y-auto px-6 py-6 space-y-8 custom-scrollbar">

        {/* Information Architecture */}
        {hasIA && <InfoArchitecture ia={ia} />}

        {/* Design Tokens */}
        {uiuxPack.design_tokens && (
          <DesignTokens tokens={uiuxPack.design_tokens} />
        )}

        {/* Screen Cards */}
        {screens.length > 0 && (
          <div>
            <div className="flex items-center gap-2 mb-4">
              <Monitor className="h-4 w-4 text-slate-400" />
              <h3 className="text-sm font-semibold text-slate-300">
                Screens ({screens.length})
              </h3>
            </div>
            <div className="space-y-3">
              {screens.map((screen, i) => (
                <ScreenCard
                  key={screen.name}
                  screen={screen}
                  globalUiAc={uiuxPack.ui_acceptance_criteria?.[screen.name]}
                  index={i}
                />
              ))}
            </div>
          </div>
        )}

        {/* UI Contracts */}
        {uiContracts.length > 0 && (
          <div className="rounded-xl border border-slate-700/40 bg-slate-900/40 overflow-hidden">
            <div className="flex items-center gap-3 px-5 py-3.5 bg-slate-800/40 border-b border-slate-700/30">
              <div className="flex items-center justify-center w-7 h-7 rounded-md bg-sky-500/10 border border-sky-500/20">
                <FileCode2 className="h-3.5 w-3.5 text-sky-400" />
              </div>
              <h3 className="text-sm font-semibold text-slate-100">UI Contracts</h3>
              <span className="ml-auto text-xs text-slate-500">
                {uiContracts.length} screen{uiContracts.length !== 1 ? "s" : ""}
              </span>
            </div>
            <div className="p-4 space-y-3">
              {uiContracts.map((contract) => (
                <UIContractCard key={contract.screen_name} contract={contract} />
              ))}
            </div>
          </div>
        )}

        {/* Risks */}
        {risks.length > 0 && (
          <div className="rounded-xl border border-amber-500/20 bg-amber-500/5 overflow-hidden">
            <div className="flex items-center gap-3 px-5 py-3.5 border-b border-amber-500/15">
              <AlertTriangle className="h-4 w-4 text-amber-400" />
              <h3 className="text-sm font-semibold text-amber-300">
                Design Risks ({risks.length})
              </h3>
            </div>
            <ul className="px-5 py-4 space-y-2.5">
              {risks.map((risk, i) => (
                <li key={i} className="flex gap-3 text-sm text-amber-200/80 leading-snug">
                  <span className="shrink-0 text-amber-500 mt-0.5">⚠</span>
                  {risk}
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* Empty state */}
        {screens.length === 0 && (
          <div className="flex flex-col items-center justify-center h-[60vh] text-slate-500 gap-4">
            <div className="w-20 h-20 rounded-full bg-slate-900/80 border border-slate-800 flex items-center justify-center">
              <Paintbrush className="h-8 w-8 text-slate-600" />
            </div>
            <p className="text-sm font-semibold uppercase tracking-widest">No screen specs available</p>
          </div>
        )}
      </div>
    </div>
  );
}
