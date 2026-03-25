// apps/ui/src/components/blueprint/StoryMasterDetail.tsx
"use client";

import { useState, useMemo } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  ClipboardList,
  Search,
  CheckCircle2,
  ShieldAlert,
  MonitorSmartphone,
  Server,
  User,
  ChevronRight,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import type { Story, DevPlan } from "@/types/blueprint";
import { getPriorityBadge } from "./StoryRow"; // Reuse badge logic if needed
import { cn } from "@/lib/utils";

interface Props {
  stories: Story[];
  devPlan: DevPlan | null;
  runId: string;
  apiBase: string;
}

export function StoryMasterDetail({ stories, devPlan, runId, apiBase }: Props) {
  const [filter, setFilter] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(stories[0]?.id ?? null);
  const [showJiraForm, setShowJiraForm] = useState(false);
  const [jiraMode, setJiraMode] = useState<"simple" | "scrum" | "kanban">("scrum");
  const [jiraBusy, setJiraBusy] = useState<"dry-run" | "pull" | null>(null);
  const [jiraMessage, setJiraMessage] = useState("");
  const [jiraCreds, setJiraCreds] = useState({
    jira_base_url: "",
    jira_email: "",
    jira_api_token: "",
    jira_project_key: "",
    jira_story_issue_type: "Story",
    role: "admin",
  });

  // Filter Logic
  const q = filter.toLowerCase().trim();
  const filteredStories = useMemo(() => {
    if (!q) return stories;
    const norm = (v: unknown) => String(v ?? "").toLowerCase();
    return stories.filter(
      (s) =>
        norm(s.id).includes(q) ||
        norm(s.persona).includes(q) ||
        norm(s.journey).includes(q) ||
        norm(s.story).includes(q) ||
        norm(s.title).includes(q) ||
        (Array.isArray(s.tags) ? s.tags : []).some((t) => norm(t).includes(q))
    );
  }, [stories, q]);

  // Grouping for Master List
  const journeyGroups = useMemo(() => {
    const map = new Map<string, Story[]>();
    for (const story of filteredStories) {
      const key = story.journey || "Uncategorised";
      if (!map.has(key)) map.set(key, []);
      map.get(key)!.push(story);
    }
    return Array.from(map.entries()).sort(([a], [b]) => a.localeCompare(b));
  }, [filteredStories]);

  const selectedStory = useMemo(
    () => stories.find((s) => s.id === selectedId) ?? null,
    [selectedId, stories]
  );

  // Derive coverage from DevPlan for right pane
  const coverage = useMemo(() => {
    if (!selectedStory || !devPlan) return null;
    return {
      screens: devPlan.ui_contracts?.filter((c) =>
        c.derived_from_story_ids?.includes(selectedStory.id)
      ),
      apis: devPlan.api_endpoints?.filter((e) =>
        e.derived_from_story_ids?.includes(selectedStory.id)
      ),
      nfrs: selectedStory.linked_nfr_ids || [],
    };
  }, [selectedStory, devPlan]);

  async function triggerJira(action: "dry-run" | "pull") {
    try {
      setJiraBusy(action);
      setJiraMessage("");

      const payload = {
        workflow: jiraMode,
        jira_base_url: jiraCreds.jira_base_url.trim() || undefined,
        jira_email: jiraCreds.jira_email.trim() || undefined,
        jira_api_token: jiraCreds.jira_api_token.trim() || undefined,
        jira_project_key: jiraCreds.jira_project_key.trim() || undefined,
        jira_story_issue_type: jiraCreds.jira_story_issue_type.trim() || undefined,
        enable_epic_creation: jiraMode !== "simple",
        enable_sprint_creation: jiraMode === "scrum",
        auto_group_epics: jiraMode !== "simple",
        auto_plan_sprints: jiraMode === "scrum",
      };

      const res = await fetch(`${apiBase}/integrations/jira/${action}/${runId}`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-User-Role": jiraCreds.role || "admin",
        },
        body: JSON.stringify(payload),
      });
      const body = await res.json();

      if (!res.ok || !body?.ok) {
        throw new Error(body?.error?.message ?? `Jira ${action} failed`);
      }

      if (action === "dry-run") {
        setJiraMessage(`Dry-run ready: create=${body.data.create_count}, skip=${body.data.skip_count}`);
      } else {
        setJiraMessage(`Pull complete: created=${body.data.created_count}, failed=${body.data.failed_count}`);
      }
    } catch (err) {
      setJiraMessage(String((err as Error)?.message ?? err));
    } finally {
      setJiraBusy(null);
    }
  }

  function formatJourney(key: string): string {
    return key.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
  }

  return (
    <div className="flex h-full w-full bg-zinc-950 overflow-hidden">
      
      {/* ── Left Pane: Master List ── */}
      <div className="w-[320px] lg:w-[380px] xl:w-[420px] flex flex-col shrink-0 bg-zinc-950/40 backdrop-blur-md border-r border-zinc-800/60 relative z-10">
        
        {/* Header & Controls */}
        <div className="px-5 py-5 border-b border-zinc-800/60 flex flex-col gap-4 shrink-0 bg-zinc-900/20">
          <div className="flex items-center justify-between">
            <h2 className="text-[13px] font-bold text-zinc-100 flex items-center gap-2.5">
              <ClipboardList className="w-4 h-4 text-blue-400 drop-shadow-[0_0_8px_rgba(59,130,246,0.3)]" />
              Requirements
            </h2>
            <Button
              size="sm"
              variant="outline"
              onClick={() => setShowJiraForm(!showJiraForm)}
              className="text-[10px] h-6 px-2.5 border-blue-500/20 text-blue-300 hover:bg-blue-500/10 hover:border-blue-500/40 hover:text-blue-200 transition-colors bg-blue-500/5 shadow-sm"
            >
              Jira Sync
            </Button>
          </div>
          
          <div className="relative group">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-zinc-500 group-focus-within:text-blue-400 transition-colors" />
            <input
              type="text"
              placeholder="Search stories, personas, tags..."
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
              className="w-full bg-zinc-950/50 border border-zinc-800 rounded-lg pl-9 pr-3 py-2 text-[11px] font-medium text-zinc-200 placeholder:text-zinc-600 focus:outline-none focus:border-blue-500/40 focus:ring-1 focus:ring-blue-500/20 transition-all shadow-inner"
            />
          </div>
        </div>

        {/* Jira Form Dropdown */}
        <AnimatePresence>
          {showJiraForm && (
            <motion.div
              initial={{ height: 0, opacity: 0 }}
              animate={{ height: "auto", opacity: 1 }}
              exit={{ height: 0, opacity: 0 }}
              className="overflow-hidden border-b border-slate-800/60 bg-slate-900/50"
            >
              <div className="p-4 space-y-3">
                <div className="flex gap-2">
                  {(["simple", "scrum", "kanban"] as const).map(mode => (
                    <button
                      key={mode}
                      onClick={() => setJiraMode(mode)}
                      className={`text-[10px] uppercase font-bold px-2 py-1 rounded ${jiraMode === mode ? "bg-indigo-500 text-white" : "bg-slate-800 text-slate-400"}`}
                    >
                      {mode}
                    </button>
                  ))}
                </div>
                <div className="grid grid-cols-2 gap-2 text-xs">
                  <input placeholder="Base URL" value={jiraCreds.jira_base_url} onChange={e => setJiraCreds({...jiraCreds, jira_base_url: e.target.value})} className="bg-slate-950 border border-slate-800 rounded px-2 py-1 text-slate-300" />
                  <input placeholder="Project Key" value={jiraCreds.jira_project_key} onChange={e => setJiraCreds({...jiraCreds, jira_project_key: e.target.value})} className="bg-slate-950 border border-slate-800 rounded px-2 py-1 text-slate-300" />
                  <input placeholder="Email" value={jiraCreds.jira_email} onChange={e => setJiraCreds({...jiraCreds, jira_email: e.target.value})} className="bg-slate-950 border border-slate-800 rounded px-2 py-1 text-slate-300" />
                  <input type="password" placeholder="API Token" value={jiraCreds.jira_api_token} onChange={e => setJiraCreds({...jiraCreds, jira_api_token: e.target.value})} className="bg-slate-950 border border-slate-800 rounded px-2 py-1 text-slate-300" />
                </div>
                {jiraMessage && <p className="text-[10px] text-indigo-300 bg-indigo-500/10 p-2 rounded">{jiraMessage}</p>}
                <div className="flex gap-2">
                  <Button size="sm" onClick={() => triggerJira("dry-run")} disabled={!!jiraBusy} className="h-7 text-[10px]">Dry Run</Button>
                  <Button size="sm" onClick={() => triggerJira("pull")} disabled={!!jiraBusy} className="h-7 text-[10px] bg-indigo-600 hover:bg-indigo-500 text-white">Push to Jira</Button>
                </div>
              </div>
            </motion.div>
          )}
        </AnimatePresence>

        {/* List of Stories */}
        <div className="flex-1 overflow-y-auto w-full scrollbar-none pb-12">
          {filteredStories.length === 0 ? (
            <div className="p-8 text-center text-[11px] font-medium text-zinc-500">No stories found.</div>
          ) : (
            journeyGroups.map(([journey, groupStories], idx) => (
              <div key={journey}>
                {/* Visual Category Divider */}
                <div className={cn("sticky top-0 bg-zinc-950/98 backdrop-blur-xl z-20 px-5 py-3 flex items-center gap-3", idx > 0 && "mt-4")}>
                  <div className="flex items-center gap-2.5 px-0.5">
                    <div className="w-1.5 h-1.5 rounded-full bg-blue-500 shadow-[0_0_10px_rgba(59,130,246,0.8)] border border-white/10 ring-1 ring-blue-500/20" />
                    <span className="text-[10px] font-black uppercase tracking-[0.25em] text-blue-400/80 drop-shadow-sm">{formatJourney(journey)}</span>
                  </div>
                  <div className="h-px flex-1 bg-gradient-to-r from-blue-500/20 via-blue-500/5 to-transparent" />
                  <span className="text-[9px] font-black bg-blue-500/10 border border-blue-500/20 text-blue-400 px-2 py-0.5 rounded shadow-sm">{groupStories.length}</span>
                </div>

                <div className="flex flex-col">
                  {groupStories.map((story) => {
                    const isSelected = selectedId === story.id;
                    const displayTitle = story.title ?? (story.story ? story.story.replace(/^As an? [^,]+,?\s*/i, "").slice(0, 60) + "…" : story.id);
                    const pBadge = getPriorityBadge(story.tags);
                    
                    return (
                      <button
                        key={story.id}
                        onClick={() => setSelectedId(story.id)}
                        className={cn(
                          "w-full text-left p-4 transition-all duration-300 relative flex items-start gap-4 group border-b border-white/[0.03] last:border-b-0",
                          isSelected 
                            ? "bg-blue-500/5 shadow-[inset_0_1px_0_rgba(255,255,255,0.03)]" 
                            : "hover:bg-zinc-900/40"
                        )}
                      >
                        {/* Selected Glowing Indicator */}
                        {isSelected && (
                          <motion.div layoutId="active-indicator" className="absolute left-0 top-1/2 -translate-y-1/2 h-10 w-[4px] bg-blue-500 rounded-r-full shadow-[0_0_15px_rgba(59,130,246,1)] z-20" />
                        )}
                        {isSelected && (
                          <div className="absolute inset-0 bg-blue-500/5 backdrop-blur-3xl pointer-events-none" />
                        )}

                        <div className="flex-1 min-w-0 flex flex-col gap-2 relative z-10 mx-1">
                          <span className={cn("text-[14px] font-black leading-tight tracking-tight transition-colors uppercase", isSelected ? "text-white" : "text-zinc-400 group-hover:text-zinc-200")}>
                            {displayTitle}
                          </span>
                          <div className="flex items-center gap-3 text-[10px] font-black uppercase tracking-widest text-zinc-500">
                            <span className="flex items-center gap-2 truncate">
                              <User className="w-3.5 h-3.5 opacity-60 text-blue-500/50" />
                              {story.persona}
                            </span>
                            <span className="text-zinc-800 tracking-[0.5em]">&middot;</span>
                            <span className={cn(pBadge.className, "px-2 py-0.5 rounded-md border text-[9px] font-black uppercase tracking-widest bg-opacity-10 border-opacity-30 shadow-sm")}>
                              {pBadge.label}
                            </span>
                          </div>
                        </div>
                        {isSelected && <ChevronRight className="w-4 h-4 text-blue-400 shrink-0 self-center relative z-10 drop-shadow-[0_0_10px_rgba(59,130,246,0.6)]" />}
                      </button>
                    )
                  })}
                </div>
              </div>
            ))
          )}
        </div>
      </div>

      {/* ── Right Pane: Detail View ── */}
      <div className="flex-1 flex flex-col bg-zinc-950 overflow-hidden relative shadow-[inset_1px_0_0_rgba(255,255,255,0.02)]">
        <AnimatePresence mode="wait">
          {selectedStory ? (
            <motion.div
              key={selectedStory.id}
              initial={{ opacity: 0, scale: 0.99, y: 10 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.99, y: -10 }}
              transition={{ duration: 0.4, ease: [0.16, 1, 0.3, 1] }}
              className="flex-1 overflow-y-auto p-8 lg:p-14 space-y-12 max-w-5xl mx-auto w-full scrollbar-none"
            >
              
              {/* Header */}
              <div className="space-y-6">
                <div className="flex flex-wrap gap-3 items-center">
                  <span className="text-[10px] font-black font-mono bg-zinc-900 border border-white/5 text-zinc-500 px-2.5 py-1 rounded-md shadow-inner select-all uppercase tracking-widest">{selectedStory.id}</span>
                  <span className="text-[9px] font-black uppercase tracking-[0.25em] bg-blue-500/10 border border-blue-500/20 text-blue-400 px-3 py-1 rounded-full shadow-[inset_0_1px_0_rgba(255,255,255,0.05)] ring-1 ring-blue-500/20">{formatJourney(selectedStory.journey)}</span>
                </div>
                
                <h1 className="text-[36px] font-black text-white tracking-tight leading-[1.1] drop-shadow-2xl">
                  {selectedStory.title || "User Story"}
                </h1>
                
                <div className="flex items-center gap-3 pt-2">
                  <div className="flex items-center justify-center w-8 h-8 rounded-xl bg-blue-500/10 border border-blue-500/20 shadow-sm ring-1 ring-blue-500/10">
                    <User className="w-3.5 h-3.5 text-blue-400" />
                  </div>
                  <span className="font-black text-[14px] text-zinc-300 uppercase tracking-widest">{selectedStory.persona}</span>
                </div>
              </div>

              {/* The "As a" Statement Glass Panel */}
              <div className="p-8 md:p-10 rounded-3xl border border-white/10 bg-zinc-900/60 backdrop-blur-2xl relative overflow-hidden shadow-[0_20px_50px_rgba(0,0,0,0.5),inset_0_1px_0_rgba(255,255,255,0.05)] ring-1 ring-white/5 group/panel">
                <div className="absolute inset-0 bg-gradient-to-br from-blue-500/10 via-transparent to-transparent opacity-0 group-hover/panel:opacity-100 transition-opacity duration-700 pointer-events-none" />
                {/* Background Giant Quote Icon */}
                <div className="absolute -top-12 -left-8 text-[220px] font-serif text-blue-500/5 leading-none select-none pointer-events-none drop-shadow-[0_0_30px_rgba(59,130,246,0.2)] transition-transform group-hover/panel:scale-110 duration-700">
                  &ldquo;
                </div>
                <div className="relative z-10">
                  <span className="inline-flex items-center gap-2 bg-blue-500/10 border border-blue-500/30 px-3 py-1.5 rounded-lg mb-6 text-[10px] font-black uppercase tracking-[0.3em] text-blue-400 shadow-lg ring-1 ring-blue-500/20">
                    <div className="w-1.5 h-1.5 rounded-full bg-blue-400 shadow-[0_0_8px_rgba(59,130,246,1)] animate-pulse" />
                    Requirement Specification
                  </span>
                  <p className="text-[18px] sm:text-[22px] text-white leading-relaxed font-black tracking-tight drop-shadow-sm">
                    <span className="text-blue-500 mr-2 italic opacity-60">&ldquo;</span>
                    {selectedStory.story}
                    <span className="text-blue-500 ml-2 italic opacity-60">&rdquo;</span>
                  </p>
                </div>
              </div>

              {/* Acceptance Criteria Bento */}
              {selectedStory.ac && selectedStory.ac.length > 0 && (
                <div className="space-y-6">
                  <div className="flex items-center justify-between px-1">
                    <h3 className="text-[11px] font-black uppercase tracking-[0.3em] text-zinc-500 flex items-center gap-3">
                      <CheckCircle2 className="w-4 h-4 text-blue-500 drop-shadow-[0_0_8px_rgba(59,130,246,0.3)]" />
                      Acceptance Criteria
                    </h3>
                    <div className="h-px flex-1 bg-white/5 ml-6" />
                  </div>
                  <div className="grid grid-cols-1 gap-4">
                    {selectedStory.ac.map((crit, i) => (
                      <div key={i} className="flex gap-5 group p-5 rounded-2xl border border-white/5 bg-zinc-900/30 hover:bg-zinc-900/50 hover:border-blue-500/30 transition-all duration-500 shadow-xl ring-1 ring-white/5">
                        {/* Glorified Number Badge */}
                        <span className="shrink-0 w-8 h-8 rounded-xl bg-blue-500/10 border border-blue-500/20 shadow-[0_0_15px_rgba(59,130,246,0.1)] flex items-center justify-center text-[13px] font-black text-blue-400 group-hover:scale-110 group-hover:bg-blue-500/20 group-hover:text-white transition-all duration-300">
                          {i + 1}
                        </span>
                        <span className="pt-0.5 text-[15px] font-bold text-zinc-300 leading-relaxed group-hover:text-zinc-100 transition-colors">
                          {crit}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Tags & Traceability Links */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-8 pt-8 border-t border-zinc-800/80">
                
                {selectedStory.tags && selectedStory.tags.length > 0 && (
                  <div className="space-y-3.5">
                    <h3 className="text-[10px] font-black uppercase tracking-[0.2em] text-zinc-500">Taxonomy & Tags</h3>
                    <div className="flex flex-wrap gap-2">
                      {selectedStory.tags.map(tag => (
                        <span key={tag} className="text-[11px] font-bold bg-zinc-900 text-zinc-400 border border-zinc-800/80 px-2.5 py-1 rounded-md hover:bg-zinc-800 transition-colors shadow-sm">{tag}</span>
                      ))}
                    </div>
                  </div>
                )}

                {coverage && (
                  <div className="space-y-3.5">
                    <h3 className="text-[10px] font-black uppercase tracking-[0.2em] text-zinc-500">Related Assets</h3>
                    <div className="space-y-2.5">
                      {(coverage.screens?.length ?? 0) > 0 && (
                        <div className="flex items-center gap-2.5 text-[12px] font-semibold text-emerald-400 bg-emerald-500/5 border border-emerald-500/10 p-2.5 rounded-lg shadow-sm">
                          <MonitorSmartphone className="w-4 h-4 drop-shadow-[0_0_8px_rgba(52,211,153,0.5)]" />
                          <span>Linked to {coverage.screens?.length} UI Contract{coverage.screens?.length !== 1 ? "s" : ""}</span>
                        </div>
                      )}
                      {(coverage.apis?.length ?? 0) > 0 && (
                        <div className="flex items-center gap-2.5 text-[12px] font-semibold text-teal-400 bg-teal-500/5 border border-teal-500/10 p-2.5 rounded-lg shadow-sm">
                          <Server className="w-4 h-4 drop-shadow-[0_0_8px_rgba(45,212,191,0.5)]" />
                          <span>Linked to {coverage.apis?.length} API Endpoint{coverage.apis?.length !== 1 ? "s" : ""}</span>
                        </div>
                      )}
                      {coverage.nfrs.length > 0 && (
                        <div className="flex items-center gap-2.5 text-[12px] font-bold text-rose-400 bg-rose-500/10 border border-rose-500/20 p-2.5 rounded-lg shadow-sm">
                          <ShieldAlert className="w-4 h-4 tracking-wider animate-pulse drop-shadow-[0_0_8px_rgba(244,63,94,0.6)]" />
                          <span>Enforces {coverage.nfrs.length} NFR Control{coverage.nfrs.length !== 1 ? "s" : ""}</span>
                        </div>
                      )}
                      {!(coverage.screens?.length) && !(coverage.apis?.length) && !coverage.nfrs.length && (
                        <p className="text-[12px] text-zinc-500 italic bg-zinc-900/50 border border-zinc-800/50 p-2.5 rounded-lg">No assets linked in current plan.</p>
                      )}
                    </div>
                  </div>
                )}
              </div>

            </motion.div>
          ) : (
            <div className="flex-1 flex flex-col items-center justify-center text-zinc-600 bg-zinc-950/20">
              <div className="w-16 h-16 rounded-full bg-zinc-900 border border-zinc-800 flex items-center justify-center mb-5 shadow-inner">
                <ClipboardList className="w-8 h-8 opacity-40 text-zinc-500" />
              </div>
              <p className="text-[15px] font-bold text-zinc-400">No story selected</p>
              <p className="text-[12px] font-medium text-zinc-600 mt-1 max-w-[250px] text-center">Select a requirement from the master list to view its blueprint details</p>
            </div>
          )}
        </AnimatePresence>
      </div>

    </div>
  );
}
