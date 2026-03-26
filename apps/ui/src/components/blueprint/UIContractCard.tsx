// apps/ui/src/components/blueprint/UIContractCard.tsx
"use client";

import { Monitor, Radio, ShieldCheck, Sparkles, Loader2, AlertCircle } from "lucide-react";
import type { UIContract, BlueprintData, ScreenSpec } from "@/types/blueprint";

import { cn } from "@/lib/utils";
import { useStitchStore } from "@/stores/useStitchStore";
import { useState, useEffect } from "react";
import { AnimatePresence, motion } from "framer-motion";

const METHOD_COLORS: Record<string, string> = {
  GET:    "bg-sky-500/10 text-sky-400 border border-sky-500/20 shadow-[0_0_8px_rgba(14,165,233,0.15)]",
  POST:   "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 shadow-[0_0_8px_rgba(16,185,129,0.15)]",
  PUT:    "bg-amber-500/10 text-amber-400 border border-amber-500/20 shadow-[0_0_8px_rgba(245,158,11,0.15)]",
  PATCH:  "bg-orange-500/10 text-orange-400 border border-orange-500/20 shadow-[0_0_8px_rgba(249,115,22,0.15)]",
  DELETE: "bg-red-500/10 text-red-400 border border-red-500/20 shadow-[0_0_8px_rgba(239,68,68,0.15)]",
};

interface UIContractCardProps {
  contract: UIContract;
  hideHeader?: boolean;
  blueprintData?: BlueprintData;
  screenSpec?: ScreenSpec;
}

export function UIContractCard({ contract, hideHeader = false, blueprintData, screenSpec }: UIContractCardProps) {
  const apiCalls = contract.api_calls ?? [];
  const auditEvents = contract.audit_events_emitted ?? [];
  const permissions = contract.permissions_required ?? [];

  const jobState = useStitchStore(state => state.getJobState(contract.screen_name));
  const setJobState = useStitchStore(state => state.setJobState);

  const genStatus = jobState.status;
  const jobId = jobState.jobId;
  const imgUrl = jobState.imgUrl;

  const handleGenerate = async () => {
    setJobState(contract.screen_name, { status: "generating" });
    try {
      // ── Resolve real domain from blueprint metadata ──────────────────────────
      const domain = (blueprintData as any)?.metadata?.domain ?? "SaaS";

      // ── Resolve real design tokens from UIUXPack ─────────────────────────────
      const designTokens = blueprintData?.uiuxPack?.design_tokens ?? {
        colors: ["#09090b", "#3b82f6", "#10b981"],
        typography: ["Inter", "font-black"],
        spacing: ["8px"],
      };

      // ── Resolve UI acceptance criteria for this screen ───────────────────────
      const uiAc: string[] = [
        ...(blueprintData?.uiuxPack?.ui_acceptance_criteria?.[contract.screen_name] ?? []),
      ];

      // ── Resolve linked user stories ──────────────────────────────────────────
      const storyIds = contract.derived_from_story_ids ?? [];
      const allStories = blueprintData?.stories ?? [];
      const linkedStories = storyIds
        .map(id => allStories.find(s => s.id === id))
        .filter(Boolean)
        .map(s => ({
          id: s!.id,
          title: s!.title,
          persona: s!.persona ?? "",
          story: s!.story ?? "",
          objective: s!.objective ?? "",
          flow: (s as any).flow ?? [],
          ac: s!.ac ?? [],
          preconditions: (s as any).preconditions ?? [],
          postconditions: (s as any).postconditions ?? [],
        }));

      const res = await fetch("http://localhost:8000/api/stitch/generate-screen", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          screen_name: contract.screen_name,
          purpose: screenSpec?.purpose ?? "Main screen",
          components: screenSpec?.components ?? ["Layout", "Container", "Header"],
          domain,
          journey: screenSpec?.journey ?? null,
          states: screenSpec?.states ?? {},
          permissions_required: permissions,
          design_tokens: designTokens,
          ui_acceptance_criteria: uiAc,
          linked_stories: linkedStories,
        })
      });
      if (!res.ok) throw new Error("Failed to trigger API");
      const json = await res.json();
      setJobState(contract.screen_name, { jobId: json.job_id });
    } catch (err) {
      console.error(err);
      setJobState(contract.screen_name, { status: "failed" });
    }
  };

  useEffect(() => {
    let interval: NodeJS.Timeout;
    const pollStatus = async () => {
      if (!jobId || genStatus !== "generating") return;
      try {
        const res = await fetch(`http://localhost:8000/api/stitch/screen-status?job_id=${jobId}`);
        if (!res.ok) return;
        const json = await res.json();
        if (json.status === "COMPLETE" && json.screenshot_url) {
          setJobState(contract.screen_name, { imgUrl: json.screenshot_url, status: "complete" });
          if (interval) clearInterval(interval);
        } else if (json.status === "FAILED") {
          setJobState(contract.screen_name, { status: "failed" });
          if (interval) clearInterval(interval);
        }
      } catch (err) {
        console.error("Polling error:", err);
      }
    };
    if (genStatus === "generating" && jobId) {
      interval = setInterval(pollStatus, 10000); // Poll every 10s
    }
    return () => clearInterval(interval);
  }, [jobId, genStatus, contract.screen_name, setJobState]);

  return (
    <div className="rounded-2xl border border-white/5 bg-zinc-900/40 hover:bg-zinc-900/60 hover:border-emerald-500/20 transition-all duration-500 p-6 space-y-6 shadow-xl ring-1 ring-white/5 group/contract">
      
      {/* Screen header - Optional */}
      {!hideHeader && (
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center shadow-lg">
            <Monitor className="h-4 w-4 text-emerald-400" />
          </div>
          <span className="font-black text-[13px] text-zinc-100 tracking-widest uppercase">
            {contract.screen_name.replace(/_/g, " ")}
          </span>
          {(contract.derived_from_story_ids ?? []).length > 0 && (
            <div className="flex gap-1.5 ml-auto">
              {contract.derived_from_story_ids.map(id => (
                <span key={id} className="text-[9px] font-mono font-black uppercase text-zinc-600 bg-zinc-950 border border-white/5 px-2 py-0.5 rounded shadow-inner">
                  {id}
                </span>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Stitch MCP High Fidelity Action */}
      <div className="pt-2">
        {genStatus === "idle" || genStatus === "failed" ? (
          <button 
            onClick={handleGenerate}
            className="w-full py-2.5 px-4 rounded-xl bg-emerald-500/10 hover:bg-emerald-500/20 border border-emerald-500/30 text-emerald-400 text-[11px] font-bold uppercase tracking-widest flex items-center justify-center gap-2 transition-all shadow-[0_4px_20px_rgba(16,185,129,0.1)] hover:shadow-[0_4px_25px_rgba(16,185,129,0.25)] active:scale-95 group/btn"
          >
            <Sparkles className="w-4 h-4 text-emerald-400 group-hover/btn:animate-pulse" />
            {genStatus === "failed" ? "Retry High Fidelity Mockup Generation" : "Generate High Fidelity Mockup"}
          </button>
        ) : genStatus === "generating" ? (
          <div className="w-full py-2.5 px-4 rounded-xl bg-blue-500/10 border border-blue-500/30 text-blue-400 text-[11px] font-bold uppercase tracking-widest flex items-center justify-center gap-2">
            <Loader2 className="w-4 h-4 animate-spin text-blue-400" />
            Generating via Google Stitch (2-5m)...
          </div>
        ) : (
           <div className="w-full py-2.5 px-4 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 text-[11px] font-bold uppercase tracking-widest flex items-center justify-center gap-2">
             <Sparkles className="w-4 h-4 text-emerald-400" />
             Mockup Generated
          </div>
        )}
        
        {genStatus === "failed" && (
          <div className="mt-2 flex items-center justify-center gap-1.5 text-rose-400 text-[10px] uppercase font-bold tracking-wider">
            <AlertCircle className="w-3.5 h-3.5" />
            <span>Generation failed. See console.</span>
          </div>
        )}
      </div>

      {imgUrl && (
        <AnimatePresence>
          <motion.div 
             initial={{ opacity: 0, scale: 0.95 }}
             animate={{ opacity: 1, scale: 1 }}
             className="w-full rounded-xl overflow-hidden border border-emerald-500/20 shadow-2xl ring-1 ring-emerald-500/50 mt-4 relative bg-black/50"
          >
             {/* eslint-disable-next-line @next/next/no-img-element */}
             <img src={imgUrl} alt={contract.screen_name} className="w-full h-auto max-h-[400px] object-contain object-top" />
          </motion.div>
        </AnimatePresence>
      )}

      {/* API calls */}
      {apiCalls.length > 0 && (
        <div className="space-y-3">
          <div className="flex items-center gap-3">
            <p className="text-[10px] font-black text-zinc-600 uppercase tracking-[0.3em]">
              Interface Contacts
            </p>
            <div className="h-px flex-1 bg-white/5" />
          </div>
          <div className="grid grid-cols-1 gap-2">
            {apiCalls.map(
              (
                call: { method: string; path: string; purpose?: string },
                i: number
              ) => {
                const color =
                  METHOD_COLORS[call.method?.toUpperCase()] ?? METHOD_COLORS.GET;
                return (
                  <div key={i} className="flex items-center gap-4 group/call p-3 rounded-xl bg-zinc-950/60 border border-white/5 hover:border-emerald-500/20 transition-all duration-300 shadow-inner">
                    <span
                      className={cn(
                        "rounded-lg px-3 py-1 text-[10px] font-black uppercase tracking-[0.15em] shrink-0 min-w-[64px] text-center",
                        color
                      )}
                    >
                      {call.method?.toUpperCase()}
                    </span>
                    <div className="min-w-0 flex-1">
                      <span className="font-mono font-black text-[13px] text-zinc-300 group-hover/call:text-emerald-400 transition-colors truncate block">
                        {call.path}
                      </span>
                      {call.purpose && (
                        <span className="text-[10px] text-zinc-600 font-bold uppercase tracking-wider block mt-0.5 truncate">
                          &middot; {call.purpose}
                        </span>
                      )}
                    </div>
                  </div>
                );
              }
            )}
          </div>
        </div>
      )}

      {/* Permissions & Security */}
      {(permissions.length > 0 || auditEvents.length > 0) && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 pt-2">
          {permissions.length > 0 && (
            <div className="space-y-3">
              <p className="text-[10px] font-black text-zinc-600 uppercase tracking-[0.3em]">
                Access Control
              </p>
              <div className="flex flex-wrap gap-2">
                {permissions.map((p: string) => (
                  <span
                    key={p}
                    className="rounded-lg px-3 py-1.5 text-[9px] uppercase tracking-widest font-black bg-amber-500/5 text-amber-500/80 border border-amber-500/20 shadow-sm"
                  >
                    {p}
                  </span>
                ))}
              </div>
            </div>
          )}

          {auditEvents.length > 0 && (
            <div className="space-y-3">
              <p className="text-[10px] font-black text-zinc-600 uppercase tracking-[0.3em]">
                Observability
              </p>
              <div className="space-y-1.5">
                {auditEvents.map((evt: string, i: number) => (
                  <div key={i} className="flex items-center gap-3 group/audit">
                    <div className="w-1.5 h-1.5 rounded-full bg-emerald-500 shadow-[0_0_8px_rgba(16,185,129,0.5)] group-hover/audit:scale-125 transition-transform" />
                    <span className="text-[11px] font-mono font-black text-emerald-500/60 group-hover/audit:text-emerald-400 transition-colors truncate">
                      {evt}
                    </span>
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
