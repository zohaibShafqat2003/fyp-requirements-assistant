// apps/ui/src/components/blueprint/StoryTable.tsx
"use client";

import { useState, useMemo } from "react";
import { ClipboardList, ChevronDown, ChevronRight, Layers } from "lucide-react";
import { Button } from "@/components/ui/button";
import { StoryFilter } from "./StoryFilter";
import { StoryRow } from "./StoryRow";
import type { Story, DevPlan } from "@/types/blueprint";

interface StoryTableProps {
  stories: Story[];
  devPlan: DevPlan | null;
  runId: string;
  apiBase: string;
}

// Format a snake_case journey key into a readable heading
function formatJourney(key: string): string {
  return key.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

export function StoryTable({ stories, devPlan, runId, apiBase }: StoryTableProps) {
  const [jiraMode, setJiraMode] = useState<"simple" | "scrum" | "kanban">("scrum");
  const [filter, setFilter] = useState("");
  const [collapsedJourneys, setCollapsedJourneys] = useState<Set<string>>(
    new Set()
  );
  const [showJiraForm, setShowJiraForm] = useState(false);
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

  // ── Filter ──────────────────────────────────────────────────────────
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

  // ── Group by journey ────────────────────────────────────────────────
  const journeyGroups = useMemo(() => {
    const map = new Map<string, Story[]>();
    for (const story of filteredStories) {
      const key = story.journey || "Uncategorized";
      if (!map.has(key)) map.set(key, []);
      map.get(key)!.push(story);
    }
    return Array.from(map.entries()).sort(([a], [b]) => a.localeCompare(b));
  }, [filteredStories]);

  const toggleJourney = (journey: string) => {
    setCollapsedJourneys((prev) => {
      const next = new Set(prev);
      if (next.has(journey)) next.delete(journey);
      else next.add(journey);
      return next;
    });
  };

  async function triggerJira(action: "dry-run" | "pull") {
    try {
      setJiraBusy(action);
      setJiraMessage("");

      const payload =
        jiraMode === "simple"
          ? {
              workflow: "simple",
              jira_base_url: jiraCreds.jira_base_url.trim() || undefined,
              jira_email: jiraCreds.jira_email.trim() || undefined,
              jira_api_token: jiraCreds.jira_api_token.trim() || undefined,
              jira_project_key: jiraCreds.jira_project_key.trim() || undefined,
              jira_story_issue_type: jiraCreds.jira_story_issue_type.trim() || undefined,
              enable_epic_creation: false,
              enable_sprint_creation: false,
            }
          : jiraMode === "scrum"
          ? {
              workflow: "scrum",
              jira_base_url: jiraCreds.jira_base_url.trim() || undefined,
              jira_email: jiraCreds.jira_email.trim() || undefined,
              jira_api_token: jiraCreds.jira_api_token.trim() || undefined,
              jira_project_key: jiraCreds.jira_project_key.trim() || undefined,
              jira_story_issue_type: jiraCreds.jira_story_issue_type.trim() || undefined,
              enable_epic_creation: true,
              enable_sprint_creation: true,
              auto_group_epics: true,
              auto_plan_sprints: true,
            }
          : {
              workflow: "kanban",
              jira_base_url: jiraCreds.jira_base_url.trim() || undefined,
              jira_email: jiraCreds.jira_email.trim() || undefined,
              jira_api_token: jiraCreds.jira_api_token.trim() || undefined,
              jira_project_key: jiraCreds.jira_project_key.trim() || undefined,
              jira_story_issue_type: jiraCreds.jira_story_issue_type.trim() || undefined,
              enable_epic_creation: true,
              enable_sprint_creation: false,
              auto_group_epics: true,
              auto_plan_sprints: false,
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
        const statusCode = body?.error?.details?.status_code
          ? ` (jira_status=${body.error.details.status_code})`
          : "";
        const details = body?.error?.details?.response
          ? ` ${JSON.stringify(body.error.details.response)}`
          : "";
        throw new Error(
          `${body?.error?.message ?? `Jira ${action} failed`}${code}${statusCode}${details}`
        );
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

  return (
    <div className="h-full flex flex-col overflow-hidden">

      {/* ── Header bar ───────────────────────────────────────────────── */}
      <div className="shrink-0 px-8 py-6 border-b border-white/5 bg-zinc-950/60 relative overflow-hidden">
        <div className="absolute inset-0 bg-blue-500/[0.03] animate-pulse pointer-events-none" />
        <div className="flex items-center justify-between gap-6 relative z-10">
          <div className="flex items-center gap-4">
            <div className="flex items-center justify-center w-10 h-10 rounded-xl bg-blue-600/10 border border-blue-500/20 shadow-[0_0_15px_rgba(59,130,246,0.15)] ring-1 ring-blue-500/20">
              <ClipboardList className="h-5 w-5 text-blue-400 drop-shadow-sm" />
            </div>
            <div>
              <h2 className="text-[10px] font-black text-white tracking-[0.1em] uppercase">Requirements Engine</h2>
              <p className="text-[7px] font-bold text-zinc-500 uppercase tracking-widest mt-1">
                {journeyGroups.length} Active Journeys &middot; {stories.length} Unit Specs
              </p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <Button
              size="sm"
              variant="outline"
              onClick={() => setShowJiraForm((v) => !v)}
              className="bg-blue-500/5 border-blue-500/30 text-blue-400 hover:bg-blue-500/10 hover:border-blue-500/50 font-black text-[7px] tracking-widest uppercase transition-all"
            >
              JIRA SYNC
            </Button>
            <StoryFilter
              value={filter}
              onChange={setFilter}
              totalCount={stories.length}
              filteredCount={filteredStories.length}
            />
          </div>
        </div>

        {showJiraForm && (
          <div className="mt-4 rounded-lg border border-slate-700 bg-slate-900/70 p-3 space-y-3">
            <div className="flex flex-wrap items-center gap-2 text-[8px]">
              <span className="text-slate-300">Jira Workflow:</span>
              <Button
                size="sm"
                variant={jiraMode === "simple" ? "default" : "outline"}
                onClick={() => setJiraMode("simple")}
                className="h-7 px-3"
              >
                Simple
              </Button>
              <Button
                size="sm"
                variant={jiraMode === "scrum" ? "default" : "outline"}
                onClick={() => setJiraMode("scrum")}
                className="h-7 px-3"
              >
                Scrum
              </Button>
              <Button
                size="sm"
                variant={jiraMode === "kanban" ? "default" : "outline"}
                onClick={() => setJiraMode("kanban")}
                className="h-7 px-3"
              >
                Kanban
              </Button>
            </div>

            <p className="text-[8px] text-slate-300">
              Required Jira REST credentials: Base URL, Atlassian email, API token, project key.
            </p>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
              <input
                className="rounded border border-slate-600 bg-slate-800 px-2 py-1 text-[8px] text-slate-100"
                placeholder="JIRA_BASE_URL (https://yourorg.atlassian.net)"
                value={jiraCreds.jira_base_url}
                onChange={(e) => setJiraCreds((p) => ({ ...p, jira_base_url: e.target.value }))}
              />
              <input
                className="rounded border border-slate-600 bg-slate-800 px-2 py-1 text-[8px] text-slate-100"
                placeholder="JIRA_EMAIL"
                value={jiraCreds.jira_email}
                onChange={(e) => setJiraCreds((p) => ({ ...p, jira_email: e.target.value }))}
              />
              <input
                className="rounded border border-slate-600 bg-slate-800 px-2 py-1 text-[8px] text-slate-100"
                placeholder="JIRA_API_TOKEN"
                type="password"
                value={jiraCreds.jira_api_token}
                onChange={(e) => setJiraCreds((p) => ({ ...p, jira_api_token: e.target.value }))}
              />
              <input
                className="rounded border border-slate-600 bg-slate-800 px-2 py-1 text-[8px] text-slate-100"
                placeholder="JIRA_PROJECT_KEY (e.g. HE)"
                value={jiraCreds.jira_project_key}
                onChange={(e) => setJiraCreds((p) => ({ ...p, jira_project_key: e.target.value.toUpperCase() }))}
              />
              <input
                className="rounded border border-slate-600 bg-slate-800 px-2 py-1 text-[8px] text-slate-100"
                placeholder="JIRA_STORY_ISSUE_TYPE (default Story)"
                value={jiraCreds.jira_story_issue_type}
                onChange={(e) => setJiraCreds((p) => ({ ...p, jira_story_issue_type: e.target.value }))}
              />
              <input
                className="rounded border border-slate-600 bg-slate-800 px-2 py-1 text-[8px] text-slate-100"
                placeholder="X-User-Role (RBAC, e.g. admin)"
                value={jiraCreds.role}
                onChange={(e) => setJiraCreds((p) => ({ ...p, role: e.target.value }))}
              />
            </div>

            <p className="text-[8px] text-slate-400">
              {jiraMode === "scrum"
                ? "Scrum mode: creates epics and sprints, then assigns stories."
                : jiraMode === "kanban"
                ? "Kanban mode: creates epics, no sprint creation/assignment."
                : "Simple mode: creates stories without epic/sprint automation."}
            </p>

            <div className="flex items-center gap-2">
              <Button size="sm" variant="outline" disabled={jiraBusy !== null} onClick={() => triggerJira("dry-run")}>
                {jiraBusy === "dry-run" ? "Running..." : "Dry-run"}
              </Button>
              <Button size="sm" disabled={jiraBusy !== null} onClick={() => triggerJira("pull")}>
                {jiraBusy === "pull" ? "Pulling..." : "Pull to Jira"}
              </Button>
            </div>

            <p className="text-[8px] text-slate-400">
              REST auth used by backend: Basic auth with Atlassian email + API token to POST /rest/api/3/issue.
            </p>
            {jiraMessage && <p className="text-[8px] text-amber-300">{jiraMessage}</p>}
          </div>
        )}
      </div>

      {/* ── Scrollable journey groups ─────────────────────────────────── */}
      <div className="flex-1 overflow-y-auto px-4 py-4 space-y-4">
        {journeyGroups.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-56 text-slate-500 gap-3">
            <ClipboardList className="h-10 w-10 opacity-20" />
            <p className="text-[10px]">No stories match &ldquo;{filter}&rdquo;</p>
          </div>
        ) : (
          journeyGroups.map(([journey, journeyStories]) => {
            const isCollapsed = collapsedJourneys.has(journey);
            return (
              <div
                key={journey}
                className="rounded-xl border border-slate-700/40 bg-slate-900/40 overflow-hidden"
              >
                {/* Journey heading */}
                <button
                  onClick={() => toggleJourney(journey)}
                  className="w-full flex items-center gap-3 px-5 py-3.5 bg-zinc-900/60 hover:bg-zinc-800/80 transition-all text-left border-b border-white/5 border-l-2 border-blue-500/30 group/journey"
                >
                  <div className="flex items-center justify-center w-6 h-6 rounded-md bg-blue-500/10 border border-blue-500/20 shadow-[0_0_10px_rgba(59,130,246,0.1)]">
                    {isCollapsed ? (
                      <ChevronRight className="h-3.5 w-3.5 text-blue-400 shrink-0" />
                    ) : (
                      <ChevronDown className="h-3.5 w-3.5 text-blue-400 shrink-0" />
                    )}
                  </div>
                  <Layers className="h-3.5 w-3.5 text-blue-500/50 group-hover/journey:text-blue-400 transition-colors" />
                  <span className="text-[10px] font-black tracking-widest uppercase text-zinc-100 drop-shadow-sm">
                    {formatJourney(journey)}
                  </span>
                  <span className="ml-auto text-[7px] font-black tabular-nums text-blue-400 bg-blue-500/10 border border-blue-500/20 px-2.5 py-1 rounded-lg shadow-sm">
                    {journeyStories.length}{" "}
                    {journeyStories.length !== 1 ? "UNITS" : "UNIT"}
                  </span>
                </button>

                {/* Column headers row inside each journey group */}
                {!isCollapsed && (
                  <>
                    <div className="px-5 py-2.5 border-b border-white/5 bg-zinc-950/40 relative grid grid-cols-[90px_1fr_64px_28px] gap-4">
                      <div className="absolute inset-0 bg-blue-500/[0.02] pointer-events-none" />
                      {(["UID", "SPECIFICATION", "STATUS", ""] as const).map((h) => (
                        <span
                          key={h}
                          className="text-[7px] font-black tracking-[0.2em] text-zinc-500 uppercase relative z-10"
                        >
                          {h}
                        </span>
                      ))}
                    </div>

                    {/* Story rows */}
                    <div className="divide-y divide-slate-700/20">
                      {journeyStories.map((story) => (
                        <StoryRow
                          key={story.id}
                          story={story}
                          devPlan={devPlan}
                        />
                      ))}
                    </div>
                  </>
                )}
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
