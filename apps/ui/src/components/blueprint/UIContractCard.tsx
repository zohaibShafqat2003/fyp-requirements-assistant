// apps/ui/src/components/blueprint/UIContractCard.tsx
"use client";

import { Monitor, Sparkles, Loader2, AlertCircle, ExternalLink, LayoutGrid } from "lucide-react";
import type { UIContract, BlueprintData, ScreenSpec } from "@/types/blueprint";
import { triggerStitchGeneration } from "@/lib/triggerStitchGeneration";

import { cn } from "@/lib/utils";
import { useStitchStore } from "@/stores/useStitchStore";
import { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";

import { NativeAppShell } from "./NativeAppShell";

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
  apiBase?: string;
}

export function UIContractCard({ contract, hideHeader = false, blueprintData, screenSpec, apiBase }: UIContractCardProps) {
  const apiCalls = contract.api_calls ?? [];
  const auditEvents = contract.audit_events_emitted ?? [];
  const permissions = contract.permissions_required ?? [];

  const jobState = useStitchStore(state => state.getJobState(contract.screen_name));
  const setJobState = useStitchStore(state => state.setJobState);

  const genStatus = jobState.status;
  const jobId = jobState.jobId;
  const imgUrl = jobState.imgUrl;
  const htmlUrl = jobState.htmlUrl;
  const statusMessage = jobState.statusMessage;
  const [previewMode, setPreviewMode] = useState<"shell" | "raw">("shell");

  const proxiedHtmlUrl = htmlUrl
    ? `${(apiBase ?? "").replace(/\/$/, "") || "http://localhost:8000"}/api/stitch/proxy-html?url=${encodeURIComponent(htmlUrl)}`
    : null;
  const rawPreviewUrl = proxiedHtmlUrl ?? imgUrl ?? null;

  const handleGenerate = async () => {
    setJobState(contract.screen_name, { status: "generating" });
    const jobId = await triggerStitchGeneration(contract, screenSpec, blueprintData, undefined, undefined, apiBase);
    if (jobId) {
      setJobState(contract.screen_name, { jobId });
    } else {
      setJobState(contract.screen_name, { status: "failed" });
    }
  };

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
            <span>{statusMessage ?? "Generation failed. Check retry reason."}</span>
          </div>
        )}

        {genStatus === "complete" && (
          <div className="mt-2 flex items-center justify-center gap-1.5 text-emerald-300 text-[10px] uppercase font-bold tracking-wider">
            <Sparkles className="w-3.5 h-3.5" />
            <span>{statusMessage ?? "Generated and saved for this run"}</span>
          </div>
        )}
      </div>

      {(htmlUrl || imgUrl) && (
        <AnimatePresence>
          <motion.div 
             initial={{ opacity: 0, scale: 0.95 }}
             animate={{ opacity: 1, scale: 1 }}
             className="w-full mt-4"
          >
            <div className="mb-3 flex items-center justify-between gap-2">
              <div className="inline-flex items-center rounded-lg border border-white/10 bg-zinc-900/70 p-1">
                <button
                  type="button"
                  onClick={() => setPreviewMode("shell")}
                  className={`px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider rounded ${previewMode === "shell" ? "bg-emerald-500/20 text-emerald-300" : "text-zinc-500 hover:text-zinc-300"}`}
                >
                  <LayoutGrid className="w-3 h-3 inline mr-1" /> Shell
                </button>
                <button
                  type="button"
                  onClick={() => setPreviewMode("raw")}
                  className={`px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider rounded ${previewMode === "raw" ? "bg-emerald-500/20 text-emerald-300" : "text-zinc-500 hover:text-zinc-300"}`}
                >
                  Raw
                </button>
              </div>
              {rawPreviewUrl && (
                <a
                  href={rawPreviewUrl}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 px-2.5 py-1.5 text-[10px] font-bold uppercase tracking-wider rounded-lg border border-white/10 text-zinc-300 hover:bg-white/5"
                >
                  <ExternalLink className="w-3 h-3" /> Open Full Preview
                </a>
              )}
            </div>

            {previewMode === "shell" ? (
              <NativeAppShell blueprintData={blueprintData} activeScreenName={contract.screen_name}>
                {proxiedHtmlUrl ? (
                  <div className="w-full overflow-x-auto pb-4">
                    <iframe
                      src={proxiedHtmlUrl}
                      className="w-[1400px] min-w-[1200px] min-h-[900px] border-0 rounded shadow-[0_20px_50px_rgba(0,0,0,0.5)] ring-1 ring-white/10"
                      title={`HTML Prototype for ${contract.screen_name}`}
                    />
                  </div>
                ) : (
                  <div className="min-w-[1280px] w-full origin-top-left pb-10">
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={imgUrl!}
                      alt={contract.screen_name}
                      className="w-full h-auto rounded shadow-xl ring-1 ring-white/10 object-top"
                      style={{ imageRendering: "crisp-edges" }}
                    />
                  </div>
                )}
              </NativeAppShell>
            ) : (
              <div className="rounded-xl border border-white/10 bg-zinc-950/60 p-2 max-h-[82vh] overflow-x-auto overflow-y-auto">
                {proxiedHtmlUrl ? (
                  <iframe
                    src={proxiedHtmlUrl}
                    className="w-[1400px] min-w-[1200px] min-h-[1100px] border-0 rounded"
                    title={`Raw HTML Prototype for ${contract.screen_name}`}
                  />
                ) : (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={imgUrl!}
                    alt={contract.screen_name}
                    className="min-w-[1280px] h-auto rounded"
                    style={{ imageRendering: "crisp-edges" }}
                  />
                )}
              </div>
            )}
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
