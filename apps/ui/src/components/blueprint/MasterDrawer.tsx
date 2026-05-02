"use client";

import { motion, AnimatePresence } from "framer-motion";
import { X, ExternalLink, Layers, Activity, Database, ShieldAlert } from "lucide-react";
import type { BlueprintData } from "@/types/blueprint";
import { StoryMasterDetail } from "./StoryMasterDetail";
import { WireframeGenerator } from "./WireframeGenerator";
import { useStitchStore } from "@/stores/useStitchStore";

interface Props {
  data: BlueprintData;
  selectedNode: { id: string; type: string } | null;
  onClose: () => void;
}

export function MasterDrawer({ data, selectedNode, onClose }: Props) {
  // Helpers to resolve entity data
  const story = selectedNode?.type === "story" ? data.stories.find(s => s.id === selectedNode.id) : null;
  const api = selectedNode?.type === "api" ? data.devPlan?.api_endpoints.find(e => `api__${e.method}__${e.path}` === selectedNode.id) : null;
  const screen = selectedNode?.type === "screen" ? data.uiuxPack?.screens.find(s => `screen__${s.name}` === selectedNode.id) : null;
  const datamodel = selectedNode?.type === "datamodel" ? data.devPlan?.data_models.find(dm => `dm__${dm.name}` === selectedNode.id) : null;
  const nfr = selectedNode?.type === "nfr" ? data.devPlan?.nfr_controls.find(n => `nfr__${n.category.toLowerCase()}` === selectedNode.id) : null;

  // Track global generation state for the selected screen
  const jobState = useStitchStore(state => state.getJobState(screen?.name || ""));

  return (
    <AnimatePresence>
      {selectedNode && (
        <motion.div
          initial={{ x: "100%", opacity: 0.5 }}
          animate={{ x: 0, opacity: 1 }}
          exit={{ x: "100%", opacity: 0.5 }}
          transition={{ type: "spring", damping: 25, stiffness: 200 }}
          className="absolute right-0 top-0 bottom-0 w-[800px] bg-slate-900/90 backdrop-blur-2xl border-l border-slate-700/50 shadow-[-10px_0_40px_rgba(0,0,0,0.5)] z-40 flex flex-col"
        >
          {/* Drawer Header */}
          <div className="flex items-center justify-between px-6 py-4 border-b border-slate-800/80 bg-slate-900/50">
            <h2 className="text-[10px] font-bold text-slate-200 truncate flex items-center gap-2">
              <span className="uppercase tracking-widest text-[7px] bg-slate-800 text-slate-400 px-2 py-1 rounded">
                {selectedNode.type}
              </span>
              {story?.title || api?.path || screen?.name || datamodel?.name || (nfr ? (nfr.category.charAt(0).toUpperCase() + nfr.category.slice(1)) : selectedNode.id)}
            </h2>
            <button
              onClick={onClose}
              className="p-2 hover:bg-slate-800 rounded-lg text-slate-400 hover:text-white transition-colors"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          {/* Drawer Content Area */}
          <div className="flex-1 overflow-y-auto w-full custom-scrollbar">
            {selectedNode.type === "story" && story && (
              <StoryMasterDetail 
                stories={[story]} 
                devPlan={data.devPlan} 
                runId={data.meta.run_id} 
                apiBase="" 
              />
            )}
            {selectedNode.type === "api" && api && (
              <div className="p-6 space-y-6">
                {/* Bento Grid layout */}
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  
                  {/* API Hero Block */}
                  <div className="col-span-1 md:col-span-3 bg-slate-950/50 backdrop-blur-md border border-slate-700/50 p-6 rounded-2xl flex flex-col justify-center">
                    <div className="flex items-center gap-3 mb-3">
                      <span className={`px-3 py-1 rounded-md text-[10px] font-black tracking-widest uppercase ${
                        api.method === 'GET' ? 'bg-emerald-500/20 text-emerald-400' :
                        api.method === 'POST' ? 'bg-blue-500/20 text-blue-400' :
                        api.method === 'PUT' ? 'bg-amber-500/20 text-amber-400' :
                        api.method === 'DELETE' ? 'bg-rose-500/20 text-rose-400' :
                        'bg-slate-500/20 text-slate-400'
                      }`}>
                        {api.method}
                      </span>
                      <h3 className="text-[10px] font-mono text-slate-200 truncate">{api.path}</h3>
                    </div>
                    <p className="text-slate-400 text-[10px] leading-relaxed">{api.purpose}</p>
                  </div>

                  {/* Auth & Metadata Block */}
                  <div className="col-span-1 border border-slate-700/50 bg-slate-900/40 p-5 rounded-2xl">
                    <h4 className="text-[7px] font-bold tracking-widest uppercase text-slate-500 mb-3">Authentication</h4>
                    <div className="flex flex-wrap gap-2">
                      {api.authz && api.authz.length > 0 ? api.authz.map(a => (
                        <span key={a} className="px-2.5 py-1 bg-slate-800 rounded text-[8px] text-slate-300 font-medium border border-slate-700/60">
                          {a}
                        </span>
                      )) : (
                        <span className="text-slate-500 text-[10px] italic">Public Access</span>
                      )}
                    </div>
                    {api.resource && (
                      <div className="mt-4">
                        <h4 className="text-[7px] font-bold tracking-widest uppercase text-slate-500 mb-2">Resource Entity</h4>
                        <span className="px-2.5 py-1 bg-amber-900/20 text-amber-400 rounded text-[8px] font-mono border border-amber-700/40">
                          {api.resource}
                        </span>
                      </div>
                    )}
                  </div>

                  {/* Request Playground Block */}
                  <div className="col-span-1 md:col-span-2 bg-[#0d1117] border border-slate-700/60 p-5 rounded-2xl relative overflow-hidden group">
                    <div className="absolute top-0 left-0 right-0 h-1 bg-gradient-to-r from-teal-500 to-emerald-400 opacity-50"></div>
                    <div className="flex items-center justify-between mb-3">
                      <h4 className="text-[7px] font-bold tracking-widest uppercase text-slate-500 flex items-center gap-2">
                        <span className="w-2 h-2 rounded-full bg-teal-500 animate-pulse"></span>
                        Expected Request Schema
                      </h4>
                      <span className="text-[8px] text-slate-500 font-mono">JSON</span>
                    </div>
                    <pre className="text-[8px] font-mono text-teal-200 overflow-x-auto custom-scrollbar leading-relaxed">
                      {api.request_schema && Object.keys(api.request_schema).length > 0 
                        ? JSON.stringify(api.request_schema, null, 2) 
                        : "{\n  // No request body required\n}"}
                    </pre>
                  </div>
                </div>
              </div>
            )}

            {selectedNode.type === "screen" && screen && (
              <div className="p-6 space-y-6">
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                  {/* Wireframe Mock Block (Spans 2 columns) */}
                  <div className="col-span-1 lg:col-span-2 bg-slate-950/80 border border-indigo-500/30 p-8 rounded-3xl flex flex-col items-center justify-center min-h-[300px] relative overflow-hidden">
                    <div className="absolute top-4 left-4 flex space-x-2">
                      <div className="w-3 h-3 rounded-full bg-rose-500/50"></div>
                      <div className="w-3 h-3 rounded-full bg-amber-500/50"></div>
                      <div className="w-3 h-3 rounded-full bg-emerald-500/50"></div>
                    </div>
                    <div className="absolute inset-0 border-2 border-dashed border-indigo-500/20 rounded-3xl m-4 pointer-events-none mix-blend-overlay"></div>
                    <h3 className="text-[10px] font-black text-transparent bg-clip-text bg-gradient-to-b from-white to-slate-500 z-10">
                      {screen.name}
                    </h3>
                    <p className="text-slate-400 mt-2 text-center max-w-md z-10">{screen.purpose}</p>
                    
                    
                    {/* Algorithmic Wireframe shapes OR High Fidelity Mockup */}
                    <div className="mt-8 w-3/4 max-w-lg min-h-[240px] z-10 shadow-2xl relative rounded-xl overflow-hidden group">
                      {jobState.status === "complete" && jobState.imgUrl ? (
                        <motion.img 
                          initial={{ opacity: 0, scale: 0.95 }}
                          animate={{ opacity: 1, scale: 1 }}
                          src={jobState.imgUrl} 
                          alt={screen.name} 
                          className="w-full h-full object-cover shadow-[0_0_50px_rgba(16,185,129,0.3)] ring-1 ring-emerald-500/50" 
                        />
                      ) : (
                        <div className="w-full h-full relative">
                          <WireframeGenerator components={screen.components} className="w-full h-full shadow-[0_0_50px_rgba(99,102,241,0.4)] mix-blend-screen" />
                          {jobState.status === "generating" && (
                            <div className="absolute inset-0 bg-slate-950/40 backdrop-blur-[2px] border border-blue-500/20 flex flex-col items-center justify-center rounded-xl animate-pulse">
                              <span className="text-[7px] uppercase tracking-widest text-blue-400 font-bold mb-2">Generating Backend Node...</span>
                              <div className="w-32 h-1 bg-slate-800 rounded-full overflow-hidden">
                                <div className="h-full bg-blue-500 w-1/2 animate-[progress_1.5s_ease-in-out_infinite]"></div>
                              </div>
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Components Bento */}
                  <div className="col-span-1 bg-slate-900/40 border border-slate-700/50 p-5 rounded-2xl h-full">
                    <h4 className="text-[7px] font-bold tracking-widest uppercase text-slate-500 mb-4 inline-flex items-center gap-2">
                      <Layers className="w-3 h-3" />
                      UI Components
                    </h4>
                    <div className="flex flex-col gap-2">
                      {screen.components?.map(c => (
                        <div key={c} className="bg-slate-800/60 border border-slate-700/50 px-3 py-2.5 rounded-xl text-[10px] font-medium text-violet-200 flex items-center shadow-sm">
                          <span className="w-1.5 h-1.5 rounded-full bg-violet-500 mr-2"></span>
                          {c}
                        </div>
                      ))}
                    </div>
                  </div>

                  {/* Permissions Bento */}
                  <div className="col-span-1 bg-slate-900/40 border border-slate-700/50 p-5 rounded-2xl h-full">
                    <h4 className="text-[7px] font-bold tracking-widest uppercase text-slate-500 mb-4 inline-flex items-center gap-2">
                      <Activity className="w-3 h-3" />
                      Access Permissions
                    </h4>
                    <div className="flex flex-wrap gap-2">
                      {screen.permissions_required?.map(p => (
                        <div key={p} className="bg-rose-950/30 border border-rose-900/50 px-3 py-1.5 rounded-lg text-[8px] font-mono text-rose-300">
                          {p}
                        </div>
                      ))}
                      {!screen.permissions_required?.length && (
                        <span className="text-slate-500 text-[10px] italic">Public Screen</span>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            )}
            
            {selectedNode.type === "datamodel" && datamodel && (
              <div className="p-6 space-y-6">
                <div className="bg-slate-950/50 border border-amber-500/20 p-6 rounded-2xl">
                  <h3 className="text-[10px] font-bold text-amber-400 mb-2 flex items-center gap-2">
                    <Database className="w-5 h-5" />
                    {datamodel.name} Entity
                  </h3>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mt-6">
                    <div className="bg-slate-900/40 p-4 rounded-xl border border-slate-700/50">
                      <h4 className="text-[7px] font-bold uppercase tracking-widest text-slate-500 mb-3">Field Definitions</h4>
                      <div className="space-y-2">
                        {datamodel.fields.map(f => (
                          <div key={f.name} className="flex items-center justify-between text-[8px] bg-slate-950/40 px-3 py-2 rounded-lg border border-slate-800">
                            <span className="font-mono text-slate-200">{f.name}</span>
                            <span className="text-[7px] text-amber-500 bg-amber-500/10 px-1.5 py-0.5 rounded font-bold">{f.type}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                    <div className="bg-slate-900/40 p-4 rounded-xl border border-slate-700/50">
                      <h4 className="text-[7px] font-bold uppercase tracking-widest text-slate-500 mb-3">Relationships</h4>
                      <div className="space-y-2">
                        {datamodel.relations?.map((r, i) => (
                          <div key={i} className="text-[8px] bg-slate-950/40 px-3 py-2 rounded-lg border border-slate-800 flex items-center justify-between gap-2">
                            <span className="text-slate-400">{r.type}</span>
                            <span className="font-mono text-amber-400">→ {r.target}</span>
                          </div>
                        ))}
                        {(!datamodel.relations || datamodel.relations.length === 0) && (
                          <p className="text-[7px] text-slate-600 italic">No external relations</p>
                        )}
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            )}

            {selectedNode.type === "nfr" && nfr && (
              <div className="p-6 space-y-6">
                <div className="bg-slate-950/50 border border-rose-500/20 p-6 rounded-2xl">
                  <h3 className="text-[10px] font-bold text-rose-400 mb-4 flex items-center gap-2 uppercase tracking-tight">
                    <ShieldAlert className="w-5 h-5" />
                    {nfr.category} Control Group
                  </h3>
                  <div className="bg-rose-950/10 border border-rose-500/20 p-5 rounded-xl mb-6 italic text-slate-300 text-[10px] leading-relaxed">
                    "{nfr.requirement}"
                  </div>
                  <h4 className="text-[7px] font-bold uppercase tracking-widest text-slate-500 mb-4">Implementation Specs</h4>
                  <div className="space-y-3">
                    {nfr.controls.map((c, i) => (
                      <div key={i} className="flex gap-3 text-[10px] text-slate-300 bg-slate-900/40 p-4 rounded-xl border border-slate-800/60">
                        <div className="w-1.5 h-1.5 rounded-full bg-rose-500 mt-1.5 shrink-0" />
                        {c}
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}
            
            {!story && !api && !screen && !datamodel && !nfr && (
              <div className="p-8 text-slate-500">
                Data for {selectedNode.id} not found immediately.
              </div>
            )}
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
