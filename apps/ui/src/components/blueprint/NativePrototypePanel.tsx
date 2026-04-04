// apps/ui/src/components/blueprint/NativePrototypePanel.tsx
"use client";

import { useState, useEffect, useRef } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { HardDrive, Play, RefreshCw, Loader2, Sparkles, Code, Layout, Globe, AlertTriangle, Copy, AlertCircle } from "lucide-react";
import { useV0Store } from "@/stores/useV0Store";
import type { BlueprintData } from "@/types/blueprint";

interface Props {
  data: BlueprintData;
  apiBase: string;
}
export function NativePrototypePanel({ data, apiBase }: Props) {
  const { getJob } = useV0Store();
  const job = getJob("global_prototype");

  const [mode, setMode] = useState<"sandbox" | "bridge">("sandbox");
  const [isGenerating, setIsGenerating] = useState(false);
  const [prototypeCode, setPrototypeCode] = useState<string | null>(null);
  const [showCode, setShowCode] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string>("Infinity Sandbox initialized.");
  const [error, setError] = useState<string | null>(null);
  const pollInterval = useRef<NodeJS.Timeout | null>(null);

  // Derived v0 URL
  const v0Url = job.chatId 
    ? `https://v0.dev/chat/${job.chatId}` 
    : job.demoUrl;

  const bridgedUrl = v0Url 
    ? `${apiBase}/api/proxy/v0?url=${encodeURIComponent(v0Url)}` 
    : null;

  const cleanupPolling = () => {
    if (pollInterval.current) {
      clearInterval(pollInterval.current);
      pollInterval.current = null;
    }
  };

  useEffect(() => {
    return cleanupPolling;
  }, []);

  const handleGenerate = async () => {
    setIsGenerating(true);
    setError(null);
    setStatusMessage("Distilling blueprint requirements...");

    try {
      // 1. Start generation job
      const resp = await fetch(`${apiBase}/api/prototype/generate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          run_id: data.meta.run_id,
          system_brief: data.brief?.description || data.meta.summary,
          information_architecture: data.uiuxPack?.information_architecture.navigation || [],
          screens: data.uiuxPack?.screens || [],
          data_models: data.devPlan?.data_models || [],
          api_endpoints: data.devPlan?.api_endpoints || [],
          user_stories: data.stories || [],
          design_tokens: data.uiuxPack?.design_tokens || {}
        })
      });

      if (!resp.ok) throw new Error("Failed to start generation job");
      const { job_id } = await resp.json();

      // 2. Poll for status
      pollInterval.current = setInterval(async () => {
        try {
          const statusResp = await fetch(`${apiBase}/api/prototype/status/${job_id}`);
          if (!statusResp.ok) return;
          const statusData = await statusResp.json();

          if (statusData.status === "complete") {
            setPrototypeCode(statusData.code);
            setIsGenerating(false);
            setStatusMessage("Prototype ready.");
            cleanupPolling();
          } else if (statusData.status === "error") {
            setError(statusData.error || "Generation failed.");
            setIsGenerating(false);
            cleanupPolling();
          } else {
            setStatusMessage("AI is building the interface...");
          }
        } catch (e) {
          console.error("Polling error:", e);
        }
      }, 2000);

    } catch (err: any) {
      setError(err.message || "An unexpected error occurred.");
      setIsGenerating(false);
    }
  };

  const handleReset = () => {
    setPrototypeCode(null);
    setStatusMessage("Ready to initialize native sandbox.");
    setError(null);
    setIsGenerating(false);
    cleanupPolling();
  };

  return (
    <div className="h-full flex flex-col bg-zinc-950 relative overflow-hidden font-sans">
      <div className="flex-1 flex flex-col items-center justify-center p-12 relative">
        <div className="absolute inset-0 opacity-[0.03] pointer-events-none" 
             style={{ backgroundImage: 'radial-gradient(circle at 2px 2px, white 1px, transparent 0)', backgroundSize: '40px 40px' }} />

        <AnimatePresence mode="wait">
          {!prototypeCode ? (
            <motion.div 
              key="init-deck"
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.95 }}
              className="max-w-xl w-full text-center z-10"
            >
              <div className="w-20 h-20 rounded-3xl bg-zinc-900 border border-white/10 flex items-center justify-center mx-auto mb-8 shadow-2xl">
                <HardDrive className="w-10 h-10 text-blue-500" />
              </div>
              <h1 className="text-4xl font-black text-white tracking-tighter mb-4 uppercase">
                Native <span className="text-blue-500">Sandbox</span>
              </h1>
              <p className="text-zinc-500 text-sm mb-12">
                Generate a 100% local interactive prototype. Bypasses all cloud security restrictions using native browser rendering.
              </p>
              
              {error && (
                <div className="mb-8 p-4 bg-rose-500/10 border border-rose-500/30 rounded-2xl flex items-center gap-3 text-rose-400 text-xs text-left">
                  <AlertTriangle className="w-5 h-5 shrink-0" />
                  {error}
                </div>
              )}

              <button
                onClick={handleGenerate}
                disabled={isGenerating}
                className="w-full h-16 bg-blue-600 hover:bg-blue-500 text-white font-black uppercase tracking-widest rounded-2xl transition-all flex items-center justify-center gap-3 shadow-[0_20px_40px_-15px_rgba(37,99,235,0.3)] disabled:opacity-50"
              >
                {isGenerating ? (
                  <>
                    <Loader2 className="w-5 h-5 animate-spin" />
                    AI AGENT WORKING...
                  </>
                ) : (
                  <>
                    <Play className="w-5 h-5 fill-current" />
                    Initialize Local Prototype
                  </>
                )}
              </button>
              <p className="mt-6 text-[10px] text-zinc-600 font-bold uppercase tracking-[0.2em]">
                {statusMessage}
              </p>
            </motion.div>
          ) : (
            <motion.div 
              key="runner"
              initial={{ opacity: 0, scale: 0.98 }}
              animate={{ opacity: 1, scale: 1 }}
              className="w-full h-full flex flex-col gap-6"
            >
               {/* Toolbar */}
               <div className="flex items-center justify-between bg-zinc-900/50 border border-white/5 p-4 rounded-2xl backdrop-blur-xl shrink-0">
                  <div className="flex items-center gap-4">
                    <div className="flex items-center gap-2">
                       <Play className="w-4 h-4 text-blue-500" />
                       <span className="text-sm font-bold text-zinc-100 uppercase tracking-widest">Infinity Sandbox</span>
                    </div>
                    
                    {/* Infinity Toggle */}
                    <div className="flex bg-zinc-800/50 p-1 rounded-xl border border-white/5">
                        <button 
                            onClick={() => setMode("sandbox")}
                            className={`px-3 py-1.5 rounded-lg text-[10px] font-bold transition-all uppercase tracking-tighter ${mode === "sandbox" ? "bg-blue-600 text-white shadow-lg shadow-blue-500/20" : "text-zinc-500 hover:text-zinc-300"}`}
                        >
                            Local Sandbox
                        </button>
                        <button 
                            onClick={() => setMode("bridge")}
                            className={`px-3 py-1.5 rounded-lg text-[10px] font-bold transition-all uppercase tracking-tighter ${mode === "bridge" ? "bg-blue-600 text-white shadow-lg shadow-blue-500/20" : "text-zinc-500 hover:text-zinc-300"}`}
                        >
                            Live v0 Bridge
                        </button>
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    {mode === "sandbox" && (
                      <>
                        <button 
                          onClick={() => {
                            if (prototypeCode) {
                              navigator.clipboard.writeText(prototypeCode);
                              alert("Code copied to clipboard!");
                            }
                          }}
                          className="h-10 px-4 bg-zinc-800 hover:bg-zinc-700 text-zinc-300 rounded-xl text-xs font-bold transition-all flex items-center gap-2"
                          title="Copy Code"
                        >
                           <Copy className="w-3.5 h-3.5" />
                        </button>
                        <button 
                          onClick={() => setShowCode(!showCode)}
                          className={`h-10 px-4 rounded-xl text-xs font-bold transition-all flex items-center gap-2 ${showCode ? "bg-blue-600 text-white" : "bg-zinc-800 text-zinc-300 hover:bg-zinc-700"}`}
                        >
                           <Code className="w-3.5 h-3.5" />
                           {showCode ? "View Preview" : "View Source"}
                        </button>
                        <button 
                          onClick={handleReset}
                          className="h-10 px-4 bg-zinc-800 hover:bg-zinc-700 text-zinc-300 rounded-xl text-xs font-bold transition-all flex items-center gap-2"
                        >
                           <RefreshCw className="w-3.5 h-3.5" />
                           Reset
                        </button>
                        <button 
                          onClick={handleGenerate}
                          disabled={isGenerating}
                          className="h-10 px-4 bg-blue-600 hover:bg-blue-500 text-white rounded-xl text-xs font-bold transition-all flex items-center gap-2 disabled:opacity-50"
                        >
                           {isGenerating ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5" />}
                           Re-Prompt Engine
                        </button>
                      </>
                    )}
                    {mode === "bridge" && (
                       <div className="flex items-center gap-2 px-3 py-1.5 bg-green-500/10 border border-green-500/20 rounded-lg">
                          <div className="w-1.5 h-1.5 bg-green-500 rounded-full animate-pulse" />
                          <span className="text-[10px] font-bold text-green-400 uppercase tracking-widest">v0 Live Stream Active</span>
                       </div>
                    )}
                  </div>
               </div>

               {/* Frame or Code */}
               <div className="flex-1 overflow-hidden relative group rounded-2xl border border-white/10 bg-[#09090b] shadow-2xl">
                  {mode === "bridge" ? (
                      <div className="absolute inset-0 bg-zinc-950 flex flex-col items-center justify-center">
                         {!bridgedUrl ? (
                            <div className="text-center p-8">
                               <AlertCircle className="w-12 h-12 text-zinc-700 mx-auto mb-4" />
                               <h3 className="text-xl font-bold text-zinc-300">No v0 URL Found</h3>
                               <p className="text-sm text-zinc-500 mt-2 max-w-xs mx-auto">Please ensure a v0 project exists for this run or enter a URL in the settings.</p>
                            </div>
                         ) : (
                            <iframe 
                                src={bridgedUrl}
                                className="w-full h-full border-none bg-white"
                                title="v0 Live Bridge"
                            />
                         )}
                      </div>
                  ) : showCode ? (
                    <div className="absolute inset-0 overflow-auto p-6 font-mono text-[11px] text-zinc-400 selection:bg-blue-500/30">
                       <pre className="whitespace-pre-wrap break-words leading-relaxed">{prototypeCode}</pre>
                    </div>
                  ) : (
                    <div className="absolute inset-0 bg-white">
                        <iframe 
                            srcDoc={prototypeCode || ''}
                            className="w-full h-full border-none"
                            title="Native Sandbox Preview"
                        />
                    </div>
                  )}
                  <div className="absolute inset-0 pointer-events-none border-2 border-transparent group-hover:border-blue-500/10 transition-all rounded-2xl" />
               </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}
