import React, { useState, useEffect } from "react";
import { Sparkles, Key, Lock, Loader2, ExternalLink, RefreshCw, CheckCircle2, AlertCircle } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import { useV0Store } from "@/stores/useV0Store";
import { BlueprintData } from "@/types/blueprint";

export function PrototypePanel({ data, apiBase }: { data: BlueprintData; apiBase: string }) {
  const { v0ApiKey, setV0ApiKey, jobs, setJob, getJob } = useV0Store();
  const [inputKey, setInputKey] = useState("");
  const [isUnlocking, setIsUnlocking] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  
  // Use a global key for the "Main Prototype"
  const mainJobKey = "global_prototype";
  const job = getJob(mainJobKey);

  // DEBUG: log apiBase on mount
  useEffect(() => {
    console.log("[v0 Debug] PrototypePanel initialized with apiBase:", apiBase);
    if (!apiBase) console.error("[v0 Debug] apiBase IS MISSING!");
  }, [apiBase]);

  // Clear message after 3s
  useEffect(() => {
    if (statusMessage) {
      const timer = setTimeout(() => setStatusMessage(null), 3000);
      return () => clearTimeout(timer);
    }
  }, [statusMessage]);

  // Polling logic
  useEffect(() => {
    let interval: NodeJS.Timeout;
    if (job.status === "generating" && job.id) {
      console.log("[v0 Status] Starting polling for job:", job.id);
      interval = setInterval(async () => {
        try {
          const res = await fetch(`${apiBase}/api/v0/status?job_id=${job.id}`);
          if (!res.ok) {
            console.error("[v0 Status] Polling failed:", await res.text());
            return;
          }
          const statusData = await res.json();
          setJob(mainJobKey, {
            status: statusData.status.toLowerCase(),
            demoUrl: statusData.demo_url,
            chatId: statusData.chat_id,
            error: statusData.error
          });
        } catch (err) {
          console.error("Polling error:", err);
        }
      }, 3000);
    }
    return () => clearInterval(interval);
  }, [job.status, job.id, setJob, apiBase]);

  const handleUnlock = () => {
    if (!inputKey.trim()) return;
    setIsUnlocking(true);
    setTimeout(() => {
      setV0ApiKey(inputKey.trim());
      setIsUnlocking(false);
      setStatusMessage("V0 API Key saved securely.");
    }, 800);
  };

  const handleGenerate = async () => {
    if (!v0ApiKey) return;
    
    console.log("[v0 Generate] Starting generation request to:", `${apiBase}/api/v0/generate`);
    setJob(mainJobKey, { status: "generating", error: undefined });
    
    try {
      // Compress SRS Payload with DEEP CONTEXT
      const payload = {
        system_brief: typeof data.brief === 'string' ? data.brief : JSON.stringify(data.brief),
        information_architecture: data.uiuxPack?.information_architecture?.navigation || [],
        user_stories: data.stories.map(s => ({
          title: s.title,
          story: s.story,
          ac: s.ac
        })),
        screens: data.uiuxPack?.screens || [],
        api_endpoints: data.devPlan?.api_endpoints || [],
        data_models: data.devPlan?.data_models || [],
        design_tokens: {
          colors: data.uiuxPack?.design_tokens?.colors || [],
          typography: data.uiuxPack?.design_tokens?.typography || []
        }
      };

      const res = await fetch(`${apiBase}/api/v0/generate`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-V0-Api-Key": v0ApiKey
        },
        body: JSON.stringify(payload)
      });

      if (!res.ok) {
        const errText = await res.text();
        console.error("[v0 Generate] Request failed with body:", errText);
        throw new Error(errText);
      }
      
      const jobData = await res.json();
      console.log("[v0 Generate] Job created:", jobData.job_id);
      setJob(mainJobKey, { id: jobData.job_id, status: "generating" });
      setStatusMessage("Performing Deep Architectural Mapping...");
      
    } catch (err: any) {
      setJob(mainJobKey, { status: "error", error: err.message });
      setStatusMessage(`Generation failed: ${err.message}`);
    }
  };

  const handleOpenSidecar = () => {
    const url = job.demoUrl || (job.chatId ? `https://v0.dev/chat/${job.chatId}` : null);
    if (!url) return;
    
    // Seamless Sidecar Window Bridge
    const width = 1200;
    const height = 900;
    const left = (window.screen.width / 2) - (width / 2);
    const top = (window.screen.height / 2) - (height / 2);
    
    window.open(
      url, 
      "v0Sidecar", 
      `width=${width},height=${height},left=${left},top=${top},menubar=no,toolbar=no,location=no,status=no`
    );
  };

  const handleReset = () => {
    setV0ApiKey(null);
    setInputKey("");
  };

  if (!v0ApiKey) {
    return (
      <div className="h-full flex flex-col bg-zinc-950 overflow-hidden relative font-sans">
        {/* Abstract Background */}
        <div className="absolute inset-0 overflow-hidden pointer-events-none">
          <div className="absolute top-[-20%] right-[-10%] w-[60%] h-[60%] bg-blue-600/10 blur-[140px] rounded-full animate-pulse" />
          <div className="absolute bottom-[-20%] left-[-10%] w-[60%] h-[60%] bg-indigo-600/5 blur-[140px] rounded-full" />
        </div>

        <div className="flex-1 flex flex-col items-center justify-center p-8 relative z-10 text-center">
          <motion.div initial={{ opacity: 0, y: 30 }} animate={{ opacity: 1, y: 0 }} className="max-w-md w-full">
            <div className="w-24 h-24 rounded-[2.5rem] bg-gradient-to-br from-blue-600 to-indigo-700 flex items-center justify-center mx-auto mb-10 shadow-[0_0_50px_-12px_rgba(37,99,235,0.5)] border border-blue-400/30 text-white">
              <Sparkles className="w-12 h-12" />
            </div>
            
            <h1 className="text-4xl font-black text-white tracking-tighter mb-4 uppercase leading-none">
              Infinity <span className="text-blue-500">Pipeline</span>
            </h1>
            <p className="text-zinc-500 text-[10px] font-medium mb-12 max-w-xs mx-auto">
              Initialize the Vercel v0 generation pipeline with your secure platform key.
            </p>

            <div className="p-8 rounded-[2.5rem] bg-zinc-900/40 border border-white/5 backdrop-blur-3xl shadow-2xl relative overflow-hidden group">
              <div className="absolute inset-0 bg-blue-500/5 opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none" />
              
              <div className="space-y-6 relative z-10">
                <div className="relative text-left">
                  <Key className="absolute left-5 top-1/2 -translate-y-1/2 w-4 h-4 text-zinc-600" />
                  <input
                    type="password"
                    value={inputKey}
                    onChange={(e) => setInputKey(e.target.value)}
                    placeholder="v0_token_..."
                    className="w-full h-16 bg-zinc-950/80 border border-white/10 rounded-2xl pl-14 pr-4 text-white placeholder:text-zinc-700 focus:border-blue-500/50 focus:ring-4 focus:ring-blue-500/10 transition-all font-mono text-[10px]"
                  />
                </div>
                <button 
                  onClick={handleUnlock}
                  disabled={isUnlocking}
                  className="w-full h-16 bg-white text-black font-black uppercase tracking-[0.2em] text-[8px] rounded-2xl hover:bg-blue-50 transition-all flex items-center justify-center gap-3 shadow-[0_20px_40px_-15px_rgba(255,255,255,0.1)] active:scale-95 disabled:opacity-50"
                >
                  {isUnlocking ? <Loader2 className="w-5 h-5 animate-spin" /> : "Access Pipeline"}
                </button>
              </div>
            </div>
          </motion.div>
        </div>
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col bg-zinc-950 relative overflow-hidden font-sans">
      <AnimatePresence mode="wait">
        {job.status === "complete" && (job.demoUrl || job.chatId) ? (
          <motion.div 
            key="sidecar-deck"
            initial={{ opacity: 0, scale: 0.98 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0, scale: 1.02 }}
            className="flex-1 flex flex-col p-4 relative"
          >
            <div className="flex items-center justify-between p-4 border-b border-white/5 bg-zinc-900/50 backdrop-blur-xl rounded-t-2xl">
              <div className="flex items-center gap-4">
                <div className="w-10 h-10 rounded-xl bg-blue-600/10 flex items-center justify-center border border-blue-500/20">
                   <CheckCircle2 className="w-5 h-5 text-blue-500" />
                </div>
                <div>
                   <h2 className="text-[10px] font-black text-white uppercase tracking-widest">Infinity Sidecar</h2>
                   <p className="text-[7px] font-bold text-zinc-500 uppercase tracking-tighter">Legacy Window Bridge v2</p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <button 
                   onClick={handleGenerate}
                   className="h-10 px-4 bg-zinc-800 hover:bg-zinc-700 text-zinc-300 rounded-xl text-[8px] font-bold transition-all flex items-center gap-2"
                >
                  <RefreshCw className="w-3.5 h-3.5" />
                  Regenerate
                </button>
                <div className="px-3 py-1.5 bg-blue-500/10 border border-blue-500/20 rounded-lg flex items-center gap-2">
                   <div className="w-1.5 h-1.5 bg-blue-500 rounded-full animate-pulse" />
                   <span className="text-[7px] font-bold text-blue-400">BRIDGE READY</span>
                </div>
              </div>
            </div>

            <div className="flex-1 rounded-b-2xl border-x border-b border-white/5 bg-zinc-950 flex flex-col items-center justify-center p-8 relative overflow-hidden group">
               {/* Background Glow */}
               <div className="absolute inset-0 overflow-hidden pointer-events-none opacity-0 group-hover:opacity-100 transition-opacity">
                 <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[500px] h-[500px] bg-blue-600/10 blur-[100px] rounded-full" />
               </div>

               <motion.div 
                 initial={{ opacity: 0, y: 20 }}
                 animate={{ opacity: 1, y: 0 }}
                 className="flex flex-col items-center max-w-sm w-full text-center relative z-10"
               >
                 <div className="w-24 h-24 rounded-[2.5rem] bg-zinc-900 border border-white/10 flex items-center justify-center mb-8 shadow-2xl">
                    <ExternalLink className="w-10 h-10 text-blue-500" />
                 </div>
                 
                 <h2 className="text-[10px] font-black text-white tracking-tighter uppercase mb-4 leading-none">Launch Prototype</h2>
                 <p className="text-zinc-500 text-[8px] font-medium mb-12">
                   High-fidelity v0 orchestration complete. Your application is ready for interaction in a dedicated workspace.
                 </p>

                 <button 
                   onClick={handleOpenSidecar}
                   className="w-full h-16 bg-white text-black font-black uppercase tracking-[0.2em] text-[8px] rounded-2xl hover:bg-blue-50 transition-all flex items-center justify-center gap-3 shadow-[0_20px_40px_-15px_rgba(255,255,255,0.1)] active:scale-95"
                 >
                   Launch Sidecar <Sparkles className="w-4 h-4" />
                 </button>

                 <div className="mt-8 flex items-center gap-4">
                    <a 
                      href={job.demoUrl || `https://v0.dev/chat/${job.chatId}`} 
                      target="_blank" 
                      className="text-[7px] font-black text-zinc-600 hover:text-white transition-colors uppercase tracking-widest border-b border-transparent hover:border-zinc-700 pb-0.5"
                    >
                      Direct URL Access
                    </a>
                 </div>
               </motion.div>
            </div>
          </motion.div>
        ) : (
          <motion.div 
            key="orchestrator"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="flex-1 flex flex-col items-center justify-center p-8 text-center overflow-y-auto"
          >
            <div className="max-w-2xl w-full py-12">
              <div className="mb-12 relative inline-block">
                <div className="w-24 h-24 rounded-[2rem] bg-blue-600/10 flex items-center justify-center mx-auto border border-blue-500/20 relative z-10">
                  {job.status === "generating" ? (
                    <Loader2 className="w-12 h-12 text-blue-500 animate-spin" />
                  ) : (
                    <Sparkles className="w-12 h-12 text-blue-400" />
                  )}
                </div>
                {job.status === "generating" && (
                  <motion.div 
                    animate={{ rotate: 360 }}
                    transition={{ duration: 8, repeat: Infinity, ease: "linear" }}
                    className="absolute inset-[-20px] border border-dashed border-blue-500/20 rounded-full"
                  />
                )}
              </div>

              <h2 className="text-3xl font-black text-white tracking-tighter uppercase mb-2 leading-none">
                {job.status === "generating" ? "Constructing Prototype" : "Prototype Orchestrator"}
              </h2>
              
              <div className="flex items-center justify-center gap-2 mb-8">
                <div className="px-3 py-1 rounded-full bg-zinc-900 border border-white/5 text-[7px] font-black text-zinc-500 uppercase tracking-widest">
                  Focus: Top 15 Requirements
                </div>
                {statusMessage && (
                  <motion.div 
                    initial={{ opacity: 0, scale: 0.95 }}
                    animate={{ opacity: 1, scale: 1 }}
                    className="px-4 py-1 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 text-[7px] font-black uppercase tracking-widest"
                  >
                    {statusMessage}
                  </motion.div>
                )}
              </div>

              <p className="text-zinc-500 text-[10px] max-w-lg mx-auto mb-12 font-medium leading-relaxed">
                {job.status === "generating" 
                  ? "Our AI agents are currently translating your stories and IA into a live React application. This usually takes 30-60 seconds."
                  : "Ready to transform your technical requirements into a high-fidelity interactive prototype. This will include navigation, forms, and core functional flows."}
              </p>

              <div className="grid grid-cols-2 gap-4 mb-8">
                <div className="p-6 rounded-3xl bg-zinc-900/50 border border-white/5 text-left group hover:border-blue-500/30 transition-all cursor-help relative overflow-hidden">
                  <div className="absolute inset-0 bg-blue-500/0 group-hover:bg-blue-500/[0.02] transition-colors" />
                  <h4 className="text-[7px] font-black text-zinc-500 uppercase tracking-widest mb-1 relative z-10">Functional Scope</h4>
                  <p className="text-[10px] text-white font-bold relative z-10">{data.stories.length} User Stories Available</p>
                  <p className="text-[7px] text-zinc-600 mt-1 font-bold uppercase tracking-tighter relative z-10">15 prioritized for launch.</p>
                </div>
                <div className="p-6 rounded-3xl bg-zinc-900/50 border border-white/5 text-left group hover:border-blue-500/30 transition-all cursor-help relative overflow-hidden">
                  <div className="absolute inset-0 bg-blue-500/0 group-hover:bg-blue-500/[0.02] transition-colors" />
                  <h4 className="text-[7px] font-black text-zinc-500 uppercase tracking-widest mb-1 relative z-10">Sitemap Mapping</h4>
                  <p className="text-[10px] text-white font-bold relative z-10">{data.uiuxPack?.information_architecture?.navigation?.length || 0} Routes Extracted</p>
                  <p className="text-[7px] text-zinc-600 mt-1 font-bold uppercase tracking-tighter relative z-10">Mapped from IA Pack.</p>
                </div>
              </div>

              {job.status === "error" && (
                <div className="mb-8 p-5 rounded-2xl bg-red-500/10 border border-red-500/20 flex items-center gap-4 text-red-500 text-[8px] font-bold text-left">
                  <AlertCircle className="w-6 h-6 shrink-0" />
                  <div>
                    <span className="uppercase tracking-widest block text-[7px] mb-0.5">Generation Pipeline Interrupted</span>
                    {job.error}
                  </div>
                </div>
              )}

              <div className="flex flex-col gap-4">
                <button 
                  onClick={handleGenerate}
                  disabled={job.status === "generating"}
                  className="h-16 rounded-2xl bg-blue-600 hover:bg-blue-500 disabled:bg-zinc-800 disabled:text-zinc-600 transition-all flex items-center justify-center gap-3 text-white font-black uppercase tracking-widest shadow-xl shadow-blue-900/20"
                >
                  {job.status === "generating" ? (
                    <>
                      <Loader2 className="w-5 h-5 animate-spin" /> Constructing Native App...
                    </>
                  ) : (
                    <>Initialize Live Prototype</>
                  )}
                </button>
                
                <div className="flex items-center justify-center gap-6 mt-4">
                  <button onClick={handleReset} className="text-[7px] font-black text-zinc-600 hover:text-white transition-colors uppercase tracking-widest">Rotate Key</button>
                  <div className="w-1 h-1 rounded-full bg-zinc-800" />
                  <button 
                    onClick={() => {
                        const input = prompt("Enter v0 Deployment URL or Chat ID:");
                        if (input) {
                            let cid = input;
                            if (input.includes("/chat/")) cid = input.split("/chat/")[1].split("?")[0];
                            else if (input.includes("/t/")) cid = input.split("/t/")[1].split("?")[0];
                            setJob(mainJobKey, { 
                                id: cid, 
                                status: "complete", 
                                demoUrl: input.startsWith("http") ? input : `https://v0.dev/chat/${input}`,
                                chatId: cid
                            });
                        }
                    }}
                    className="text-[7px] font-black text-blue-500/50 hover:text-blue-400 transition-colors uppercase tracking-widest"
                  >
                    Manual Sync
                  </button>
                  <div className="w-1 h-1 rounded-full bg-zinc-800" />
                  <a href="https://v0.dev/chat" target="_blank" className="text-[7px] font-black text-zinc-600 hover:text-white transition-colors uppercase tracking-widest">Dashboard</a>
                </div>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
