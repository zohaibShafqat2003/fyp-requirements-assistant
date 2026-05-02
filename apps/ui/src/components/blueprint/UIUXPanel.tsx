"use client";

import { useState, useMemo, useCallback } from "react";
import { 
  Paintbrush, 
  Monitor, 
  FileCode2, 
  ChevronRight, 
  Map, 
  Palette, 
  AlertTriangle,
  Layers,
  Search,
  Sparkles,
  Loader2
} from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import { InfoArchitecture } from "./InfoArchitecture";
import { DesignTokens } from "./DesignTokens";
import { ScreenCard } from "./ScreenCard";
import { UIContractCard } from "./UIContractCard";
import { GenerateAllDialog } from "./GenerateAllDialog";
import type { UIUXPack } from "@/types/blueprint";
import type { BlueprintData } from "@/types/blueprint";
import { useStitchStore } from "@/stores/useStitchStore";
import { triggerStitchGeneration } from "@/lib/triggerStitchGeneration";
import { cn } from "@/lib/utils";

interface UIUXPanelProps {
  uiuxPack: UIUXPack;
  data: BlueprintData;
  apiBase: string;
}

export function UIUXPanel({ uiuxPack, data, apiBase }: UIUXPanelProps) {
  const screens = uiuxPack.screens ?? [];
  const risks = uiuxPack.risks ?? [];
  const uiContracts = uiuxPack.ui_contracts ?? [];
  const ia = uiuxPack.information_architecture;
  const tokens = uiuxPack.design_tokens;

  const [selectedId, setSelectedId] = useState<string>("ia");
  const [filter, setFilter] = useState("");
  const [showGenerateDialog, setShowGenerateDialog] = useState(false);
  const [isBulkRunning, setIsBulkRunning] = useState(false);
  const [bulkScreenNames, setBulkScreenNames] = useState<string[]>([]);

  const getBulkProgress = useStitchStore(state => state.getBulkProgress);
  const setJobState = useStitchStore(state => state.setJobState);

  const progress = isBulkRunning ? getBulkProgress(bulkScreenNames) : null;

  const sleep = (ms: number) => new Promise(r => setTimeout(r, ms));

  const handleBulkConfirm = useCallback(async (selectedNames: string[], concurrency: number) => {
    setShowGenerateDialog(false);
    setIsBulkRunning(true);
    setBulkScreenNames(selectedNames);

    const queue = [...selectedNames];
    const projectName = (data?.brief as { title?: string } | null)?.title ?? data?.meta?.summary ?? "AIMARES Project";
    
    // ── Design Anchoring ──
    // We'll use the first COMPLETED screen's image as the guide for all others.
    let masterAnchorUrl: string | undefined = undefined;

    // Check if any screen is ALREADY complete (e.g. user generated a master manually)
    for (const name of selectedNames) {
      const state = useStitchStore.getState().jobs[name];
      if (state?.status === "complete" && state.imgUrl) {
        masterAnchorUrl = state.imgUrl ?? undefined;
        break;
      }
    }

    // Trigger one pioneer first when no anchor exists, then wait for it to finish.
    // This establishes a stable visual anchor before blasting the remaining queue.
    if (!masterAnchorUrl && queue.length > 0) {
      const pioneer = queue.shift()!;
      console.log(`[Stitch Bulk] No Master Anchor found. Triggering pioneer ${pioneer} first...`);
      
      const pContract = uiContracts.find(c => c.screen_name === pioneer);
      const pSpec = screens.find(s => s.name === pioneer);
      
      if (pContract) {
        setJobState(pioneer, { status: "generating", jobId: null, imgUrl: null, htmlUrl: null });
        const jobId = await triggerStitchGeneration(pContract, pSpec, data, projectName, undefined, apiBase);
        if (jobId) {
          setJobState(pioneer, { jobId });

          let terminal = false;
          while (!terminal) {
            const current = useStitchStore.getState().jobs[pioneer];
            const status = current?.status;
            terminal = status === "complete" || status === "failed";
            if (!terminal) await sleep(1500);
          }

          const completed = useStitchStore.getState().jobs[pioneer];
          if (completed?.status === "complete" && completed.imgUrl) {
            masterAnchorUrl = completed.imgUrl ?? undefined;
            console.log(`[Stitch Bulk] Master Anchor established from pioneer ${pioneer}`);
          }
        } else {
          setJobState(pioneer, { status: "failed" });
        }
      }
    }

    // At this point, we either have a master anchor or the pioneer failed.
    // Proceed with max concurrency for the remaining queue.
    const worker = async () => {
      while (queue.length > 0) {
        const screenName = queue.shift();
        if (!screenName) break;

        if (!masterAnchorUrl) {
          const finished = Object.entries(useStitchStore.getState().jobs)
            .find(([name, state]) => selectedNames.includes(name) && state.status === "complete" && state.imgUrl);
          if (finished) {
            masterAnchorUrl = finished[1].imgUrl ?? undefined;
            console.log(`[Stitch Bulk] Master Anchor established from ${finished[0]}`);
          }
        }

        const contract = uiContracts.find(c => c.screen_name === screenName);
        const spec = screens.find(s => s.name === screenName);
        if (!contract) continue;

        console.log(`[Stitch Bulk] Triggering ${screenName} (Anchor: ${masterAnchorUrl ? "Yes" : "No"})`);
        setJobState(screenName, { status: "generating", jobId: null, imgUrl: null, htmlUrl: null });
        
        const jobId = await triggerStitchGeneration(
          contract, 
          spec, 
          data, 
          projectName, 
          masterAnchorUrl,
          apiBase
        );

        if (jobId) {
          setJobState(screenName, { jobId });
        } else {
          setJobState(screenName, { status: "failed" });
        }

        // Fire-and-continue mode: do not wait for completion before dequeuing next.
        // Completion is tracked by global polling and handled in the terminal wait loop below.
        await sleep(120);
      }
    };

    // Launch workers to trigger the remaining generations
    const workers = Array.from({ length: Math.min(concurrency, queue.length) }, () => worker());
    await Promise.all(workers);

    // ── Terminal State Wait Loop ──
    // The workers only triggered the jobs. We must now wait for the Store's 
    // Global Polling (useStitchPolling) to reach a terminal state for all of them.
    let allFinished = false;
    while (!allFinished) {
      const stats = useStitchStore.getState().getBulkProgress(selectedNames);
      
      // If we don't have a master anchor yet, check if one just finished
      if (!masterAnchorUrl) {
        const finished = Object.entries(useStitchStore.getState().jobs)
          .find(([name, state]) => selectedNames.includes(name) && state.status === "complete" && state.imgUrl);
        if (finished) {
          masterAnchorUrl = finished[1].imgUrl ?? undefined;
          console.log(`[Stitch Bulk] Master Anchor established from ${finished[0]}`);
        }
      }

      if (stats.done === stats.total) {
        allFinished = true;
      } else {
        await sleep(2000); // Check progress every 2s
      }
    }

    setIsBulkRunning(false);
  }, [uiContracts, screens, data, setJobState]);

  const filteredScreens = useMemo(() => {
    if (!filter) return screens;
    return screens.filter(s => 
      s.name.toLowerCase().includes(filter.toLowerCase()) || 
      s.purpose?.toLowerCase().includes(filter.toLowerCase())
    );
  }, [screens, filter]);

  const activeScreen = useMemo(() => 
    screens.find(s => s.name === selectedId), 
    [screens, selectedId]
  );

  return (
    <div className="flex h-full w-full flex-col lg:flex-row bg-zinc-950 overflow-hidden text-zinc-100">
      
      {/* ── Left Pane: Navigation Index ── */}
      <div className="w-full lg:w-[340px] xl:w-[380px] flex flex-col shrink-0 bg-zinc-950/40 backdrop-blur-xl border-b lg:border-b-0 lg:border-r border-white/5 relative z-20">
        
        {/* Header Section */}
        <div className="px-4 sm:px-6 py-5 sm:py-6 border-b border-white/5 bg-zinc-900/20 space-y-5">
          <div className="flex items-center gap-4">
            <div className="flex items-center justify-center w-10 h-10 rounded-xl bg-emerald-500/10 border border-emerald-500/20 shadow-[0_0_15px_rgba(16,185,129,0.15)] ring-1 ring-emerald-500/10 transition-transform hover:scale-105">
              <Paintbrush className="h-5 w-5 text-emerald-400 drop-shadow-[0_0_8px_rgba(16,185,129,0.5)]" />
            </div>
            <div>
              <h2 className="text-[14px] font-black text-white tracking-[0.1em] uppercase">Interface OS</h2>
              <p className="text-[10px] font-bold text-zinc-500 uppercase tracking-widest mt-1">
                {screens.length} Screens &middot; {uiContracts.length} Contracts
              </p>
            </div>
          </div>

          {/* Generate All Button + Progress HUD */}
          {uiContracts.length > 0 && (
            <div className="space-y-2">
              {isBulkRunning && progress ? (
                <div className="flex items-center gap-2.5 px-4 py-2.5 rounded-xl bg-emerald-500/8 border border-emerald-500/20">
                  <Loader2 className="w-3.5 h-3.5 text-emerald-400 animate-spin shrink-0" />
                  <div className="flex-1 min-w-0">
                    {(() => {
                      const queued = Math.max(0, progress.total - progress.done - progress.active);
                      return (
                        <>
                          <div className="flex items-center justify-between mb-1">
                            <span className="text-[10px] font-bold text-emerald-300">
                              {progress.total} selected ({progress.active} active)
                            </span>
                            <span className="text-[10px] text-zinc-500">
                              {progress.done} done · {queued} queued
                            </span>
                          </div>
                          <div className="w-full bg-zinc-800 rounded-full h-1">
                            <div
                              className="bg-emerald-500 h-1 rounded-full transition-all duration-500 shadow-[0_0_6px_rgba(16,185,129,0.6)]"
                              style={{ width: `${Math.round((progress.done / progress.total) * 100)}%` }}
                            />
                          </div>
                        </>
                      );
                    })()}
                  </div>
                </div>
              ) : (
                <button
                  onClick={() => setShowGenerateDialog(true)}
                  className="w-full flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-emerald-300 hover:bg-emerald-500/20 hover:border-emerald-500/40 transition-all text-[10px] font-black uppercase tracking-widest shadow-[0_0_12px_rgba(16,185,129,0.1)] hover:shadow-[0_0_18px_rgba(16,185,129,0.2)]"
                >
                  <Sparkles className="w-3.5 h-3.5" />
                  ⚡ Generate All Mockups
                </button>
              )}
            </div>
          )}

          <div className="relative group">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-zinc-600 group-focus-within:text-emerald-400 transition-colors" />
            <input
              type="text"
              placeholder="Search screen specs..."
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
              className="w-full bg-zinc-950/60 border border-white/5 rounded-lg pl-9 pr-3 py-2 text-[11px] font-black uppercase tracking-widest text-zinc-200 placeholder:text-zinc-600 focus:outline-none focus:border-emerald-500/40 focus:ring-1 focus:ring-emerald-500/20 transition-all shadow-inner"
            />
          </div>
        </div>

        {/* Navigation Groups */}
        <div className="flex-1 overflow-y-auto scrollbar-none pb-12">
          
          {/* Global Architecture Group */}
          <div className="px-4 py-5 space-y-1">
            <div className="px-3 mb-3 flex items-center gap-2.5">
              <div className="w-1.5 h-1.5 rounded-full bg-emerald-500 shadow-[0_0_8px_rgba(16,185,129,0.8)]" />
              <span className="text-[10px] font-black uppercase tracking-[0.25em] text-emerald-500/70">Architecture</span>
            </div>
            
            <NavButton 
              id="ia"
              label="Information Architecture"
              icon={Map}
              selected={selectedId === "ia"}
              onClick={() => setSelectedId("ia")}
            />
            <NavButton 
              id="tokens"
              label="Design Tokens"
              icon={Palette}
              selected={selectedId === "tokens"}
              onClick={() => setSelectedId("tokens")}
            />
            {risks.length > 0 && (
              <NavButton 
                id="risks"
                label="Design Risks"
                icon={AlertTriangle}
                selected={selectedId === "risks"}
                onClick={() => setSelectedId("risks")}
                variant="alert"
              />
            )}
          </div>

          <div className="h-px mx-6 bg-white/5 my-2" />

          {/* Screen Index Group */}
          <div className="px-4 py-4 space-y-1">
            <div className="px-3 mb-3 flex items-center gap-2.5">
              <div className="w-1.5 h-1.5 rounded-full bg-emerald-500 shadow-[0_0_8px_rgba(16,185,129,0.8)]" />
              <span className="text-[10px] font-black uppercase tracking-[0.25em] text-emerald-500/70">Screen Index</span>
            </div>
            
            {filteredScreens.map(screen => (
              <button
                key={screen.name}
                onClick={() => setSelectedId(screen.name)}
                className={cn(
                  "w-full text-left p-3.5 transition-all duration-300 relative flex items-center gap-3.5 group rounded-xl border border-transparent",
                  selectedId === screen.name 
                    ? "bg-emerald-500/10 border-emerald-500/20 shadow-[0_8px_20px_rgba(0,0,0,0.3)]" 
                    : "hover:bg-zinc-900/50"
                )}
              >
                {selectedId === screen.name && (
                  <motion.div layoutId="ui-indicator" className="absolute left-0 top-1/2 -translate-y-1/2 h-8 w-[3px] bg-emerald-500 rounded-r-full shadow-[0_0_15px_rgba(16,185,129,1)] z-10" />
                )}
                <div className={cn(
                  "w-9 h-9 rounded-lg flex items-center justify-center border transition-all duration-500 shadow-sm",
                  selectedId === screen.name 
                    ? "bg-emerald-500/20 border-emerald-500/30 ring-1 ring-emerald-500/20" 
                    : "bg-zinc-900 border-white/5 group-hover:bg-zinc-800"
                )}>
                  <Monitor className={cn("w-4 h-4 transition-colors", selectedId === screen.name ? "text-emerald-400" : "text-zinc-500 group-hover:text-zinc-400")} />
                </div>
                <div className="min-w-0 flex-1">
                  <p className={cn("text-[11px] font-black uppercase tracking-widest transition-colors truncate", selectedId === screen.name ? "text-white" : "text-zinc-400 group-hover:text-zinc-200")}>
                    {screen.name.replace(/_/g, " ")}
                  </p>
                  <p className="text-[9px] font-bold text-zinc-600 mt-1 uppercase tracking-wider truncate">
                    {screen.journey?.replace(/_/g, " ") ?? "Global Asset"}
                  </p>
                </div>
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* ── Right Pane: Specification Detail ── */}
      <div className="flex-1 flex flex-col bg-zinc-950 overflow-hidden relative shadow-[inset_1px_0_0_rgba(255,255,255,0.02)]">
        
        {/* Detail Content */}
        <div className="flex-1 overflow-y-auto scrollbar-none">
          <AnimatePresence mode="wait">
            {selectedId === "ia" && (
              <motion.div 
                key="ia"
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -20 }}
                className="p-5 sm:p-8 lg:p-14 max-w-6xl mx-auto w-full"
              >
                <div className="mb-12">
                  <div className="flex items-center gap-3 mb-4">
                    <div className="w-8 h-8 rounded-lg bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center">
                      <Map className="w-4 h-4 text-emerald-400" />
                    </div>
                    <span className="text-[7px] font-black uppercase tracking-[0.3em] text-emerald-500">Information Map</span>
                  </div>
                  <h1 className="text-[24px] sm:text-[34px] lg:text-[42px] font-black text-white tracking-tighter leading-none mb-4">Information Architecture</h1>
                  <p className="text-zinc-500 text-[10px] font-medium max-w-2xl leading-relaxed">Hierarchical structure and navigation flow defining the core system accessibility and content relationship mapping.</p>
                </div>
                <InfoArchitecture ia={ia} />
              </motion.div>
            )}

            {selectedId === "tokens" && (
              <motion.div 
                key="tokens"
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -20 }}
                className="p-5 sm:p-8 lg:p-14 max-w-6xl mx-auto w-full"
              >
                 <div className="mb-12">
                  <div className="flex items-center gap-3 mb-4">
                    <div className="w-8 h-8 rounded-lg bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center">
                      <Palette className="w-4 h-4 text-emerald-400" />
                    </div>
                    <span className="text-[7px] font-black uppercase tracking-[0.3em] text-emerald-500">Visual Core</span>
                  </div>
                  <h1 className="text-[24px] sm:text-[34px] lg:text-[42px] font-black text-white tracking-tighter leading-none mb-4">Design Language</h1>
                  <p className="text-zinc-500 text-[10px] font-medium max-w-2xl leading-relaxed">Typography scales, color distributions, and spatial tokens defining the system's aesthetic integrity and UX guidelines.</p>
                </div>
                {tokens && <DesignTokens tokens={tokens} />}
              </motion.div>
            )}

            {activeScreen && (
              <motion.div 
                key={activeScreen.name}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -20 }}
                className="p-5 sm:p-8 lg:p-14 max-w-6xl mx-auto w-full"
              >
                <ScreenCard 
                  screen={activeScreen}
                  globalUiAc={uiuxPack.ui_acceptance_criteria?.[activeScreen.name]}
                  index={0}
                />
                
                {/* Embedded UI Contracts for this screen */}
                {uiContracts.filter(c => c.screen_name === activeScreen.name).length > 0 && (
                  <div className="mt-12 space-y-6">
                    <div className="flex items-center justify-between px-1">
                      <h3 className="text-[8px] font-black uppercase tracking-[0.3em] text-zinc-500 flex items-center gap-3">
                        <FileCode2 className="w-4 h-4 text-emerald-500 drop-shadow-[0_0_8px_rgba(16,185,129,0.3)]" />
                        Screen Implementation Contracts
                      </h3>
                      <div className="h-px flex-1 bg-white/5 ml-6" />
                    </div>
                    <div className="space-y-4">
                      {uiContracts.filter(c => c.screen_name === activeScreen.name).map((contract) => (
                        <UIContractCard 
                          key={contract.screen_name} 
                          contract={contract} 
                          blueprintData={data}
                          screenSpec={activeScreen}
                          apiBase={apiBase}
                        />
                      ))}
                    </div>
                  </div>
                )}
              </motion.div>
            )}

            {selectedId === "risks" && risks.length > 0 && (
              <motion.div 
                key="risks"
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -20 }}
                className="p-5 sm:p-8 lg:p-14 max-w-6xl mx-auto w-full"
              >
                <div className="mb-12">
                  <div className="flex items-center gap-3 mb-4">
                    <div className="w-8 h-8 rounded-lg bg-amber-500/10 border border-amber-500/20 flex items-center justify-center">
                      <AlertTriangle className="w-4 h-4 text-amber-500" />
                    </div>
                    <span className="text-[7px] font-black uppercase tracking-[0.3em] text-amber-500">Stability Report</span>
                  </div>
                  <h1 className="text-[24px] sm:text-[34px] lg:text-[42px] font-black text-white tracking-tighter leading-none mb-4">Design Risks & Edge Cases</h1>
                  <p className="text-zinc-500 text-[10px] font-medium max-w-2xl leading-relaxed">Critical interface vulnerabilities and complex interaction states requiring enhanced engineering focus.</p>
                </div>
                
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {risks.map((risk, i) => (
                    <div key={i} className="flex gap-5 group p-6 rounded-2xl border border-amber-500/10 bg-amber-500/[0.03] hover:bg-amber-500/5 transition-all duration-500 shadow-xl ring-1 ring-white/5">
                      <div className="shrink-0 w-8 h-8 rounded-xl bg-amber-500/10 border border-amber-500/20 flex items-center justify-center text-[10px] font-black text-amber-500">!</div>
                      <p className="text-[13px] font-bold text-zinc-300 leading-relaxed group-hover:text-amber-100 transition-colors uppercase tracking-tight">{risk}</p>
                    </div>
                  ))}
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>
      {/* Generate All Dialog */}
      <AnimatePresence>
        {showGenerateDialog && (
          <GenerateAllDialog
            contracts={uiContracts}
            onConfirm={handleBulkConfirm}
            onClose={() => setShowGenerateDialog(false)}
          />
        )}
      </AnimatePresence>

    </div>
  );
}

function NavButton({ id, label, icon: Icon, selected, onClick, variant = "default" }: any) {
  return (
    <button
      onClick={onClick}
      className={cn(
        "w-full text-left p-3.5 transition-all duration-300 relative flex items-center gap-3.5 group rounded-xl border border-transparent",
        selected 
          ? "bg-emerald-500/10 border-emerald-500/20 shadow-[0_8px_20px_rgba(0,0,0,0.3)]" 
          : "hover:bg-zinc-900/50"
      )}
    >
      {selected && (
        <motion.div layoutId="ui-indicator-arch" className="absolute left-0 top-1/2 -translate-y-1/2 h-8 w-[3px] bg-emerald-500 rounded-r-full shadow-[0_0_15px_rgba(16,185,129,1)] z-10" />
      )}
      <div className={cn(
        "w-9 h-9 rounded-lg flex items-center justify-center border transition-all duration-500 shadow-sm",
        selected 
          ? "bg-emerald-500/20 border-emerald-500/30 ring-1 ring-emerald-500/20" 
          : "bg-zinc-900 border-white/5 group-hover:bg-zinc-800"
      )}>
        <Icon className={cn("w-4 h-4 transition-colors", 
          selected 
            ? "text-emerald-400" 
            : (variant === "alert" ? "text-amber-500 opacity-60 group-hover:opacity-100" : "text-zinc-500 group-hover:text-zinc-400")
        )} />
      </div>
      <div className="min-w-0 flex-1">
        <p className={cn("text-[11px] font-black uppercase tracking-widest transition-colors truncate", selected ? "text-white" : "text-zinc-400 group-hover:text-zinc-200")}>
          {label}
        </p>
      </div>
    </button>
  );
}

