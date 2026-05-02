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
  Link2,
  Send,
  X,
  Loader2,
  AlertCircle,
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
  const [jiraStatusTone, setJiraStatusTone] = useState<"idle" | "success" | "error">("idle");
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
      const key = story.journey || "Uncategorized";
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
      setJiraStatusTone("idle");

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
        const code = body?.error?.code ? ` [${body.error.code}]` : "";
        const details = body?.error?.details ? ` ${JSON.stringify(body.error.details)}` : "";
        throw new Error(`${body?.error?.message ?? `Jira ${action} failed`}${code}${details}`);
      }

      if (action === "dry-run") {
        setJiraMessage(`Dry-run ready: create=${body.data.create_count}, skip=${body.data.skip_count}`);
        setJiraStatusTone("success");
      } else {
        const failures = Array.isArray(body?.data?.failures) ? body.data.failures : [];
        const storyCreateFailures = failures.filter((f: { scope?: string }) => f?.scope === "story_create").length;
        const ancillaryFailures = Math.max(0, failures.length - storyCreateFailures);

        if (storyCreateFailures === 0) {
          setJiraMessage(
            ancillaryFailures > 0
              ? `Pull complete: created=${body.data.created_count}/${stories.length} stories, story failed=0, warnings=${ancillaryFailures}`
              : `Pull complete: created=${body.data.created_count}/${stories.length} stories, story failed=0`
          );
          setJiraStatusTone("success");
        } else {
          setJiraMessage(
            `Pull complete: created=${body.data.created_count}/${stories.length} stories, story failed=${storyCreateFailures}${ancillaryFailures > 0 ? `, warnings=${ancillaryFailures}` : ""}`
          );
          setJiraStatusTone("error");
        }
        setShowJiraForm(false);
      }
    } catch (err) {
      setJiraMessage(String((err as Error)?.message ?? err));
      setJiraStatusTone("error");
    } finally {
      setJiraBusy(null);
    }
  }

  function formatJourney(key: unknown): string {
    const text = String(key ?? "").trim();
    if (!text) return "Uncategorized";
    return text
      .replace(/_/g, " ")
      .toLowerCase()
      .replace(/\b\w/g, (c) => c.toUpperCase());
  }

  function formatTitle(value: string): string {
    return String(value || "")
      .replace(/_/g, " ")
      .toLowerCase()
      .replace(/\b\w/g, (c) => c.toUpperCase())
      .trim();
  }

  function journeyKey(value: unknown): string {
    return String(value ?? "Uncategorized").trim().toLowerCase().replace(/\s+/g, " ");
  }

  return (
    <div className="flex h-full w-full flex-col lg:flex-row bg-zinc-950 overflow-hidden">
      
      {/* ── Left Pane: Master List ── */}
      <div className="w-full lg:w-[320px] xl:w-[380px] 2xl:w-[420px] flex flex-col shrink-0 bg-zinc-950/40 backdrop-blur-md border-b lg:border-b-0 lg:border-r border-zinc-800/60 relative z-10">
        
        {/* Header & Controls */}
        <div className="px-4 sm:px-5 py-4 sm:py-5 border-b border-zinc-800/60 flex flex-col gap-4 shrink-0 bg-zinc-900/20">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-[16px] font-bold text-zinc-100 flex items-center gap-2.5">
              <ClipboardList className="w-4 h-4 text-blue-400 drop-shadow-[0_0_8px_rgba(59,130,246,0.3)]" />
              Requirements
            </h2>
            <Button
              size="sm"
              onClick={() => setShowJiraForm(true)}
              className="jira-sync-button text-[12px] h-10 px-4 border border-cyan-400/50 text-cyan-100 bg-cyan-400/20 hover:bg-cyan-400/30 hover:border-cyan-300/70 hover:text-white transition-all shadow-[0_0_16px_rgba(34,211,238,0.35)]"
            >
              <Link2 className="w-3.5 h-3.5 mr-1.5" />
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
              className="w-full bg-zinc-950/50 border border-zinc-800 rounded-lg pl-9 pr-3 py-2 text-[13px] font-medium text-zinc-200 placeholder:text-zinc-600 focus:outline-none focus:border-blue-500/40 focus:ring-1 focus:ring-blue-500/20 transition-all shadow-inner"
            />
          </div>

          {jiraMessage && (
            <div
              className={cn(
                "rounded-xl border px-3 py-2 text-[10px] font-semibold tracking-[0.03em]",
                jiraStatusTone === "success"
                  ? "bg-emerald-500/10 border-emerald-500/25 text-emerald-300"
                  : jiraStatusTone === "error"
                    ? "bg-rose-500/10 border-rose-500/25 text-rose-300"
                    : "bg-zinc-900/70 border-zinc-700 text-zinc-400"
              )}
            >
              <div className="flex items-center gap-2">
                {jiraStatusTone === "success" ? (
                  <CheckCircle2 className="w-3.5 h-3.5" />
                ) : jiraStatusTone === "error" ? (
                  <AlertCircle className="w-3.5 h-3.5" />
                ) : null}
                <span>{jiraMessage}</span>
              </div>
            </div>
          )}
        </div>

        {/* List of Stories */}
        <div className="flex-1 overflow-y-auto w-full scrollbar-none pb-12">
          {filteredStories.length === 0 ? (
            <div className="p-8 text-center text-[13px] font-medium text-zinc-500">No stories found.</div>
          ) : (
            journeyGroups.map(([journey, groupStories], idx) => {
              const isActiveJourney = journeyKey(journey) === journeyKey(selectedStory?.journey ?? "Uncategorized");
              return (
              <div key={journey} className="relative">
                {isActiveJourney && (
                  <div className="pointer-events-none absolute inset-x-2 top-8 h-24 rounded-2xl bg-blue-500/8 blur-2xl" />
                )}
                {/* Visual Category Divider */}
                <div className={cn("sticky top-0 bg-zinc-950/98 backdrop-blur-xl z-20 px-5 py-3 flex items-center gap-3", idx > 0 && "mt-5") }>
                  <div className="flex items-center gap-2.5 px-0.5">
                    <div className="w-1.5 h-1.5 rounded-full bg-blue-500 shadow-[0_0_10px_rgba(59,130,246,0.8)] border border-white/10 ring-1 ring-blue-500/20" />
                    <span className="text-[13px] font-semibold tracking-[0.08em] text-blue-300/90 drop-shadow-sm">{formatJourney(journey)}</span>
                  </div>
                  <div className="h-px flex-1 bg-gradient-to-r from-blue-500/20 via-blue-500/5 to-transparent" />
                  <span className="text-[11px] font-black bg-blue-500/10 border border-blue-500/20 text-blue-400 px-2 py-0.5 rounded shadow-sm">{groupStories.length}</span>
                </div>

                <div className="flex flex-col gap-1 py-1 px-1.5">
                  {groupStories.map((story) => {
                    const isSelected = selectedId === story.id;
                    const rawDisplayTitle = story.title ?? (story.story ? story.story.replace(/^As an? [^,]+,?\s*/i, "").slice(0, 60) + "…" : story.id);
                    const displayTitle = formatTitle(rawDisplayTitle);
                    const pBadge = getPriorityBadge(story.tags);
                    
                    return (
                      <button
                        key={story.id}
                        onClick={() => setSelectedId(story.id)}
                        className={cn(
                          "w-full text-left p-3.5 transition-all duration-250 relative flex items-start gap-4 group rounded-lg",
                          isSelected 
                            ? "bg-blue-500/10 shadow-[inset_0_1px_0_rgba(255,255,255,0.03)]" 
                            : "bg-transparent hover:bg-zinc-900/35"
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
                          <span className={cn("text-[17px] font-semibold leading-tight tracking-tight transition-colors", isSelected ? "text-white" : "text-zinc-400 group-hover:text-zinc-200")}>
                            {displayTitle}
                          </span>
                          <div className="flex items-center gap-3 text-[13px] font-semibold tracking-[0.04em] text-zinc-500">
                            <span className="flex items-center gap-2 truncate">
                              <User className="w-3.5 h-3.5 opacity-60 text-blue-500/50" />
                              {story.persona}
                            </span>
                            <span className="text-zinc-800 tracking-[0.5em]">&middot;</span>
                            <span className={cn(pBadge.className, "px-2 py-0.5 rounded-md border text-[12px] font-semibold tracking-[0.06em] bg-opacity-10 border-opacity-30 shadow-sm")}>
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
            )})
          )}
        </div>
      </div>

      {/* ── Right Pane: Detail View ── */}
      <div className="flex-1 flex flex-col bg-zinc-950 overflow-hidden relative shadow-[inset_1px_0_0_rgba(255,255,255,0.02)]">
        <div className="pointer-events-none absolute inset-0 opacity-[0.08] [background-size:28px_28px] [background-image:linear-gradient(to_right,rgba(96,165,250,0.14)_1px,transparent_1px),linear-gradient(to_bottom,rgba(96,165,250,0.14)_1px,transparent_1px)]" />
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_72%_18%,rgba(56,189,248,0.10),transparent_42%),radial-gradient(circle_at_80%_60%,rgba(59,130,246,0.08),transparent_48%)]" />
        <AnimatePresence mode="wait">
          {selectedStory ? (
            <motion.div
              key={selectedStory.id}
              initial={{ opacity: 0, scale: 0.99, y: 10 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.99, y: -10 }}
              transition={{ duration: 0.4, ease: [0.16, 1, 0.3, 1] }}
              className="relative flex-1 overflow-y-auto p-5 sm:p-6 lg:p-8 xl:p-10 space-y-8 max-w-6xl mr-auto ml-0 w-full scrollbar-none"
            >
              <div className="pointer-events-none absolute top-20 right-16 h-40 w-[26rem] rounded-full bg-cyan-400/8 blur-3xl" />
              <div className="pointer-events-none absolute top-[20rem] right-28 h-52 w-[30rem] rounded-full bg-blue-500/6 blur-3xl" />
              
              {/* Header */}
              <div className="space-y-5">
                <div className="flex flex-wrap gap-3 items-center">
                  <span className="text-[10px] font-black font-mono bg-zinc-900 border border-white/5 text-zinc-500 px-2.5 py-1 rounded-md shadow-[0_6px_18px_rgba(15,23,42,0.45)] select-all uppercase tracking-widest">{selectedStory.id}</span>
                  <span className="text-[9px] font-black uppercase tracking-[0.25em] bg-blue-500/10 border border-blue-500/20 text-blue-400 px-3 py-1 rounded-full shadow-[0_8px_20px_rgba(59,130,246,0.15)] ring-1 ring-blue-500/20">{formatJourney(selectedStory.journey)}</span>
                </div>
                
                <h1 className="text-[24px] sm:text-[30px] lg:text-[34px] font-black text-white tracking-tight leading-[1.1] drop-shadow-2xl">
                  {selectedStory.title || "User Story"}
                </h1>
                
                <div className="flex items-center gap-3 pt-2">
                  <div className="flex items-center justify-center w-8 h-8 rounded-xl bg-blue-500/10 border border-blue-500/20 shadow-sm ring-1 ring-blue-500/10">
                    <User className="w-3.5 h-3.5 text-blue-400" />
                  </div>
                  <span className="font-black text-[12px] sm:text-[14px] text-zinc-300 uppercase tracking-widest">{selectedStory.persona}</span>
                </div>
              </div>

              {/* The "As a" Statement Glass Panel */}
              <div className="p-6 md:p-8 rounded-3xl border border-white/10 bg-zinc-900/60 backdrop-blur-2xl relative overflow-hidden shadow-[0_24px_60px_rgba(2,6,23,0.42),0_8px_22px_rgba(34,211,238,0.06),inset_0_1px_0_rgba(255,255,255,0.05)] ring-1 ring-white/5 group/panel">
                <div className="absolute inset-0 bg-gradient-to-br from-blue-500/10 via-transparent to-transparent opacity-0 group-hover/panel:opacity-100 transition-opacity duration-700 pointer-events-none" />
                {/* Background Giant Quote Icon */}
                <div className="absolute -top-10 -left-6 text-[160px] font-serif text-blue-500/5 leading-none select-none pointer-events-none drop-shadow-[0_0_30px_rgba(59,130,246,0.2)] transition-transform group-hover/panel:scale-110 duration-700">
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
                      <div key={i} className="flex gap-5 group p-5 rounded-2xl border border-white/5 bg-zinc-900/30 hover:bg-zinc-900/50 hover:border-blue-500/30 transition-all duration-500 shadow-[0_18px_40px_rgba(2,6,23,0.34)] ring-1 ring-white/5">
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

      {/* Jira Sync Fullscreen Modal */}
      <AnimatePresence>
        {showJiraForm && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="jira-modal-overlay fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4 sm:p-6"
          >
            <motion.div
              initial={{ opacity: 0, y: 16, scale: 0.98 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: 12, scale: 0.98 }}
              className="jira-modal w-full max-w-3xl rounded-2xl border border-cyan-400/30 bg-zinc-950 shadow-[0_0_40px_rgba(34,211,238,0.2)]"
            >
              <div className="flex items-center justify-between px-6 py-5 border-b border-white/10">
                <div>
                  <h3 className="text-[14px] font-black uppercase tracking-[0.22em] text-cyan-200">Jira Sync</h3>
                  <p className="text-[11px] text-zinc-400 mt-1">Configure connection and submit this run to Jira.</p>
                </div>
                <button
                  onClick={() => setShowJiraForm(false)}
                  className="w-8 h-8 rounded-lg border border-white/10 hover:border-white/20 bg-white/5 hover:bg-white/10 flex items-center justify-center"
                  aria-label="Close Jira Sync"
                >
                  <X className="w-4 h-4 text-zinc-300" />
                </button>
              </div>

              <div className="p-6 space-y-5">
                <div className="flex gap-2">
                  {(["scrum"] as const).map((mode) => (
                    <button
                      key={mode}
                      onClick={() => setJiraMode(mode)}
                      className={cn(
                        "text-[11px] uppercase font-black px-4 py-2 rounded-lg border tracking-widest",
                        jiraMode === mode
                          ? "bg-cyan-400/20 border-cyan-400/40 text-cyan-200 shadow-[0_0_12px_rgba(34,211,238,0.25)]"
                          : "bg-zinc-900 border-zinc-700 text-zinc-400 hover:text-zinc-200"
                      )}
                    >
                      {mode}
                    </button>
                  ))}
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  <input
                    placeholder="Jira Base URL"
                    value={jiraCreds.jira_base_url}
                    onChange={(e) => setJiraCreds({ ...jiraCreds, jira_base_url: e.target.value })}
                    className="jira-modal-input bg-zinc-900 border border-zinc-700 rounded-lg px-3 py-2 text-[12px] text-zinc-200"
                  />
                  <input
                    placeholder="Project Key"
                    value={jiraCreds.jira_project_key}
                    onChange={(e) => setJiraCreds({ ...jiraCreds, jira_project_key: e.target.value })}
                    className="jira-modal-input bg-zinc-900 border border-zinc-700 rounded-lg px-3 py-2 text-[12px] text-zinc-200"
                  />
                  <input
                    placeholder="Jira Email"
                    value={jiraCreds.jira_email}
                    onChange={(e) => setJiraCreds({ ...jiraCreds, jira_email: e.target.value })}
                    className="jira-modal-input bg-zinc-900 border border-zinc-700 rounded-lg px-3 py-2 text-[12px] text-zinc-200"
                  />
                  <input
                    type="password"
                    placeholder="Jira API Token"
                    value={jiraCreds.jira_api_token}
                    onChange={(e) => setJiraCreds({ ...jiraCreds, jira_api_token: e.target.value })}
                    className="jira-modal-input bg-zinc-900 border border-zinc-700 rounded-lg px-3 py-2 text-[12px] text-zinc-200"
                  />
                </div>

                <div className="flex items-center justify-end gap-2 pt-2">
                  <Button
                    size="sm"
                    onClick={() => triggerJira("dry-run")}
                    disabled={!!jiraBusy}
                    className="jira-modal-button h-9 text-[12px] border border-white/15 bg-zinc-900 hover:bg-zinc-800 text-zinc-200"
                  >
                    {jiraBusy === "dry-run" && <Loader2 className="w-3.5 h-3.5 mr-1.5 animate-spin" />}
                    Dry Run
                  </Button>
                  <Button
                    size="sm"
                    onClick={() => triggerJira("pull")}
                    disabled={!!jiraBusy}
                    className="jira-modal-primary h-9 text-[12px] bg-cyan-500 hover:bg-cyan-400 text-black font-black"
                  >
                    {jiraBusy === "pull" ? (
                      <Loader2 className="w-3.5 h-3.5 mr-1.5 animate-spin" />
                    ) : (
                      <Send className="w-3.5 h-3.5 mr-1.5" />
                    )}
                    Submit to Jira
                  </Button>
                </div>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

    </div>
  );
}
