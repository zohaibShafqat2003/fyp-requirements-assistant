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
    <div className="flex h-full w-full bg-slate-950 overflow-hidden divide-x divide-slate-800/60">
      
      {/* ── Left Pane: Master List ────────────────────────────────────────────── */}
      <div className="w-[320px] lg:w-[380px] xl:w-[420px] flex flex-col shrink-0 bg-slate-950/50">
        
        {/* Header & Controls */}
        <div className="p-4 border-b border-slate-800/60 flex flex-col gap-3 shrink-0">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-100 flex items-center gap-2">
              <ClipboardList className="w-4 h-4 text-indigo-400" />
              Requirements
            </h2>
            <Button
              size="sm"
              variant="outline"
              onClick={() => setShowJiraForm(!showJiraForm)}
              className="text-[10px] h-6 px-2.5 border-indigo-500/30 text-indigo-300 hover:bg-indigo-500/10"
            >
              Jira Sync
            </Button>
          </div>
          
          <div className="relative">
            <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-slate-500" />
            <input
              type="text"
              placeholder="Search stories, personas, tags..."
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
              className="w-full bg-slate-900 border border-slate-800 rounded-md pl-8 pr-3 py-1.5 text-xs text-slate-200 placeholder:text-slate-600 focus:outline-none focus:border-indigo-500/50 transition-colors"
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
        <div className="flex-1 overflow-y-auto w-full">
          {filteredStories.length === 0 ? (
            <div className="p-8 text-center text-xs text-slate-500">No stories found.</div>
          ) : (
            journeyGroups.map(([journey, groupStories]) => (
              <div key={journey}>
                <div className="sticky top-0 bg-slate-950/95 backdrop-blur-sm z-10 px-4 py-2 border-y border-slate-800/40 first:border-t-0 flex justify-between items-center">
                  <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500">{formatJourney(journey)}</span>
                  <span className="text-[9px] bg-slate-800 text-slate-400 px-1.5 py-0.5 rounded-full">{groupStories.length}</span>
                </div>
                <div className="divide-y divide-slate-800/30">
                  {groupStories.map((story) => {
                    const isSelected = selectedId === story.id;
                    const displayTitle = story.title ?? (story.story ? story.story.replace(/^As an? [^,]+,?\s*/i, "").slice(0, 60) + "…" : story.id);
                    const pBadge = getPriorityBadge(story.tags);
                    return (
                      <button
                        key={story.id}
                        onClick={() => setSelectedId(story.id)}
                        className={`w-full text-left p-3 transition-colors relative flex items-start gap-3 hover:bg-slate-800/30
                          ${isSelected ? "bg-indigo-500/5 hover:bg-indigo-500/10" : ""}`}
                      >
                        {/* Selected Indicator */}
                        {isSelected && (
                          <motion.div layoutId="active-indicator" className="absolute left-0 top-0 bottom-0 w-0.5 bg-indigo-500" />
                        )}
                        <div className="flex-1 min-w-0 flex flex-col gap-1.5">
                          <span className="text-xs font-semibold text-slate-200 line-clamp-2 leading-tight">
                            {displayTitle}
                          </span>
                          <div className="flex items-center gap-2 text-[10px] text-slate-500">
                            <span className="truncate">{story.persona}</span>
                            <span className="text-slate-700">&middot;</span>
                            <span className={pBadge.className + " px-1 py-0.5 rounded whitespace-nowrap bg-transparent border-none p-0"}>{pBadge.label}</span>
                          </div>
                        </div>
                        {isSelected && <ChevronRight className="w-4 h-4 text-indigo-400 shrink-0 self-center" />}
                      </button>
                    )
                  })}
                </div>
              </div>
            ))
          )}
        </div>
      </div>

      {/* ── Right Pane: Detail View ───────────────────────────────────────────── */}
      <div className="flex-1 flex flex-col bg-slate-950 overflow-hidden relative">
        <AnimatePresence mode="wait">
          {selectedStory ? (
            <motion.div
              key={selectedStory.id}
              initial={{ opacity: 0, y: 15 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -15 }}
              transition={{ duration: 0.2 }}
              className="flex-1 overflow-y-auto p-8 lg:p-12 space-y-8 max-w-4xl"
            >
              
              {/* Header */}
              <div className="space-y-4">
                <div className="flex flex-wrap gap-2 items-center">
                  <span className="text-[10px] font-mono bg-slate-800 text-slate-400 px-2 py-1 rounded select-all">{selectedStory.id}</span>
                  <span className="text-[10px] font-bold uppercase tracking-widest bg-indigo-500/20 text-indigo-300 px-2 py-1 rounded-full">{formatJourney(selectedStory.journey)}</span>
                </div>
                
                <h1 className="text-2xl font-bold text-slate-50 leading-tight">
                  {selectedStory.title || "User Story"}
                </h1>
                
                <div className="flex items-center gap-2 text-sm text-slate-400">
                  <User className="w-4 h-4 text-slate-500" />
                  <span className="font-medium text-slate-300">{selectedStory.persona}</span>
                </div>
              </div>

              {/* The "As a" Statement */}
              <div className="p-5 rounded-xl border border-slate-800 bg-slate-900/40 relative">
                <span className="absolute -top-3 left-4 bg-slate-950 px-2 text-[10px] font-bold uppercase tracking-widest text-indigo-400">Statement</span>
                <p className="text-sm text-slate-300 leading-relaxed italic">
                  &ldquo;{selectedStory.story}&rdquo;
                </p>
              </div>

              {/* Acceptance Criteria */}
              {selectedStory.ac && selectedStory.ac.length > 0 && (
                <div className="space-y-3">
                  <h3 className="text-xs font-bold uppercase tracking-widest text-slate-500 flex items-center gap-2">
                    <CheckCircle2 className="w-4 h-4 text-emerald-500/70" />
                    Acceptance Criteria
                  </h3>
                  <ul className="space-y-2.5">
                    {selectedStory.ac.map((crit, i) => (
                      <li key={i} className="flex gap-3 text-sm text-slate-300 p-3 rounded-lg border border-slate-800/60 bg-slate-900/20">
                        <span className="shrink-0 w-5 h-5 rounded-full border border-slate-700 flex items-center justify-center text-[10px] text-slate-500">{i + 1}</span>
                        <span className="pt-0.5 leading-snug">{crit}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Tags & Traceability Links */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6 pt-6 border-t border-slate-800/60">
                
                {selectedStory.tags && selectedStory.tags.length > 0 && (
                  <div className="space-y-3">
                    <h3 className="text-xs font-bold uppercase tracking-widest text-slate-500">Taxonomy & Tags</h3>
                    <div className="flex flex-wrap gap-2">
                      {selectedStory.tags.map(tag => (
                        <span key={tag} className="text-xs bg-slate-800 text-slate-300 border border-slate-700 px-2 py-1 rounded-md">{tag}</span>
                      ))}
                    </div>
                  </div>
                )}

                {coverage && (
                  <div className="space-y-3">
                    <h3 className="text-xs font-bold uppercase tracking-widest text-slate-500">Related Assets</h3>
                    <div className="space-y-2">
                      {(coverage.screens?.length ?? 0) > 0 && (
                        <div className="flex items-center gap-2 text-xs text-violet-400">
                          <MonitorSmartphone className="w-4 h-4" />
                          <span>Linked to {coverage.screens?.length} UI Contract{coverage.screens?.length !== 1 ? "s" : ""}</span>
                        </div>
                      )}
                      {(coverage.apis?.length ?? 0) > 0 && (
                        <div className="flex items-center gap-2 text-xs text-teal-400">
                          <Server className="w-4 h-4" />
                          <span>Linked to {coverage.apis?.length} API Endpoint{coverage.apis?.length !== 1 ? "s" : ""}</span>
                        </div>
                      )}
                      {coverage.nfrs.length > 0 && (
                        <div className="flex items-center gap-2 text-xs text-rose-400">
                          <ShieldAlert className="w-4 h-4" />
                          <span>Enforces {coverage.nfrs.length} NFR Control{coverage.nfrs.length !== 1 ? "s" : ""}</span>
                        </div>
                      )}
                      {!(coverage.screens?.length) && !(coverage.apis?.length) && !coverage.nfrs.length && (
                        <p className="text-xs text-slate-500 italic">No assets linked in current plan.</p>
                      )}
                    </div>
                  </div>
                )}
              </div>

            </motion.div>
          ) : (
            <div className="flex-1 flex flex-col items-center justify-center text-slate-500">
              <ClipboardList className="w-12 h-12 opacity-20 mb-4" />
              <p className="text-sm font-medium">No story selected</p>
              <p className="text-xs opacity-70">Select a requirement from the list to view its details</p>
            </div>
          )}
        </AnimatePresence>
      </div>

    </div>
  );
}
