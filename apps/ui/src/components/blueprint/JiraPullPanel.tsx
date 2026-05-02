"use client";

import { useEffect, useMemo, useState } from "react";
import { Button } from "@/components/ui/button";

type JiraArtifactMeta = {
  kind: string;
  storage_key: string;
  content_type: string;
  bytes: number | null;
  sha256: string | null;
  created_at: string | null;
  url?: string;
};

type JiraStatusResponse = {
  run_id: string;
  eligible: boolean;
  already_pulled: boolean;
  blocked_reasons: string[];
  artifacts: {
    jira_pull_report: JiraArtifactMeta | null;
    jira_issue_mapping: JiraArtifactMeta | null;
    jira_planning_preview: JiraArtifactMeta | null;
  };
};

type JiraDryRunData = {
  create_count: number;
  skip_count: number;
  proposed_epics?: Array<{ epic_id: string; name: string; story_ids: string[]; confidence: number }>;
  proposed_sprints?: Array<{ sprint_id: string; name: string; story_ids: string[]; capacity: number }>;
  assignment_preview?: Array<{ story_id: string; epic_id: string; sprint_id: string }>;
  warnings?: string[];
  planning_summary?: Record<string, unknown> | null;
};

type JiraPullData = {
  created_count: number;
  failed_count: number;
  created_epics?: Array<{ epic_key: string; name: string }>;
  created_sprints?: Array<{ sprint_id: number; name: string; board_id: number }>;
  story_assignments?: Array<{
    story_id: string;
    issue_key: string;
    epic_key?: string;
    sprint_id?: string;
    created_sprint_id?: number;
    status: string;
  }>;
};

type Props = {
  runId: string;
  apiBase: string;
};

export function JiraPullPanel({ runId, apiBase }: Props) {
  const [status, setStatus] = useState<JiraStatusResponse | null>(null);
  const [busy, setBusy] = useState<"dry-run" | "pull" | null>(null);
  const [message, setMessage] = useState<string>("");
  const [dryRunData, setDryRunData] = useState<JiraDryRunData | null>(null);
  const [pullData, setPullData] = useState<JiraPullData | null>(null);

  async function refreshStatus() {
    const resp = await fetch(`${apiBase}/integrations/jira/status/${runId}`);
    const body = await resp.json();
    if (!resp.ok || !body?.ok) {
      throw new Error(body?.error?.message ?? "Failed to load Jira status");
    }
    setStatus(body.data as JiraStatusResponse);
  }

  useEffect(() => {
    refreshStatus().catch((err) => setMessage(String(err?.message ?? err)));
  }, [runId, apiBase]);

  const blockedReasonText = useMemo(() => {
    const reasons = status?.blocked_reasons ?? [];
    if (reasons.length === 0) return "";
    return reasons.join(", ");
  }, [status]);

  const canPull = !!status && status.eligible && !status.already_pulled && (status.blocked_reasons?.length ?? 0) === 0;

  async function doDryRun() {
    try {
      setBusy("dry-run");
      setMessage("");
      const resp = await fetch(`${apiBase}/integrations/jira/dry-run/${runId}`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-User-Role": process.env.NEXT_PUBLIC_JIRA_USER_ROLE ?? "admin",
        },
      });
      const body = await resp.json();
      if (!resp.ok || !body?.ok) {
        throw new Error(body?.error?.message ?? "Dry-run failed");
      }
      setDryRunData(body.data as JiraDryRunData);
      setMessage(`Dry-run plan ready: create=${body.data.create_count}, skip=${body.data.skip_count}`);
    } catch (err) {
      setMessage(String((err as Error)?.message ?? err));
    } finally {
      setBusy(null);
    }
  }

  async function doPull() {
    try {
      setBusy("pull");
      setMessage("");
      const resp = await fetch(`${apiBase}/integrations/jira/pull/${runId}`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-User-Role": process.env.NEXT_PUBLIC_JIRA_USER_ROLE ?? "admin",
        },
      });
      const body = await resp.json();
      if (!resp.ok || !body?.ok) {
        throw new Error(body?.error?.message ?? "Jira pull failed");
      }
      setPullData(body.data as JiraPullData);
      setMessage(`Pull completed: created=${body.data.created_count}, failed=${body.data.failed_count}`);
      await refreshStatus();
    } catch (err) {
      setMessage(String((err as Error)?.message ?? err));
    } finally {
      setBusy(null);
    }
  }

  return (
    <section className="mx-6 mt-4 rounded-lg border border-slate-700 bg-slate-900/70 p-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h3 className="text-[10px] font-semibold text-slate-100">Jira Pull Controls</h3>
          <p className="text-[8px] text-slate-400">
            {status?.already_pulled
              ? "This run has already been pulled to Jira."
              : canPull
              ? "Run is export-eligible. You can dry-run or pull now."
              : `Pull blocked: ${blockedReasonText || "loading status"}`}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button size="sm" variant="outline" onClick={doDryRun} disabled={busy !== null}>
            {busy === "dry-run" ? "Running..." : "Dry-run"}
          </Button>
          <Button size="sm" onClick={doPull} disabled={!canPull || busy !== null}>
            {busy === "pull" ? "Pulling..." : "Pull to Jira"}
          </Button>
        </div>
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-4 text-[8px] text-slate-400">
        <span>Eligible: {String(status?.eligible ?? false)}</span>
        <span>Already pulled: {String(status?.already_pulled ?? false)}</span>
        {status?.artifacts?.jira_pull_report?.url && (
          <a className="text-cyan-300 underline" href={status.artifacts.jira_pull_report.url} target="_blank" rel="noreferrer">
            jira_pull_report.json
          </a>
        )}
        {status?.artifacts?.jira_issue_mapping?.url && (
          <a className="text-cyan-300 underline" href={status.artifacts.jira_issue_mapping.url} target="_blank" rel="noreferrer">
            jira_issue_mapping.json
          </a>
        )}
        {status?.artifacts?.jira_planning_preview?.url && (
          <a className="text-cyan-300 underline" href={status.artifacts.jira_planning_preview.url} target="_blank" rel="noreferrer">
            jira_planning_preview.json
          </a>
        )}
      </div>

      {message && <p className="mt-2 text-[8px] text-amber-300">{message}</p>}

      {dryRunData && (
        <div className="mt-3 rounded-md border border-slate-700 bg-slate-950/70 p-3 text-[8px] text-slate-300">
          <p className="font-medium text-slate-100">Dry-run Preview</p>
          <p className="mt-1">Proposed epics: {dryRunData.proposed_epics?.length ?? 0}</p>
          <p>Proposed sprints: {dryRunData.proposed_sprints?.length ?? 0}</p>
          <p>Assignments: {dryRunData.assignment_preview?.length ?? 0}</p>
          {(dryRunData.warnings?.length ?? 0) > 0 && (
            <ul className="mt-2 list-disc pl-5 text-amber-300">
              {dryRunData.warnings?.map((warning, idx) => (
                <li key={`${warning}-${idx}`}>{warning}</li>
              ))}
            </ul>
          )}
        </div>
      )}

      {pullData && (
        <div className="mt-3 rounded-md border border-slate-700 bg-slate-950/70 p-3 text-[8px] text-slate-300">
          <p className="font-medium text-slate-100">Pull Results</p>
          <p className="mt-1">Created stories: {pullData.created_count}</p>
          <p>Created epics: {pullData.created_epics?.length ?? 0}</p>
          <p>Created sprints: {pullData.created_sprints?.length ?? 0}</p>
          <p>Assignments tracked: {pullData.story_assignments?.length ?? 0}</p>
          {(pullData.story_assignments?.length ?? 0) > 0 && (
            <div className="mt-2 max-h-44 overflow-auto rounded border border-slate-800">
              <table className="w-full text-left text-[8px]">
                <thead className="bg-slate-900 text-slate-400">
                  <tr>
                    <th className="px-2 py-1">Story</th>
                    <th className="px-2 py-1">Issue</th>
                    <th className="px-2 py-1">Epic</th>
                    <th className="px-2 py-1">Sprint</th>
                    <th className="px-2 py-1">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {pullData.story_assignments?.slice(0, 20).map((row) => (
                    <tr key={`${row.story_id}-${row.issue_key}`} className="border-t border-slate-800">
                      <td className="px-2 py-1">{row.story_id}</td>
                      <td className="px-2 py-1">{row.issue_key}</td>
                      <td className="px-2 py-1">{row.epic_key || "-"}</td>
                      <td className="px-2 py-1">{row.created_sprint_id ?? row.sprint_id ?? "-"}</td>
                      <td className="px-2 py-1">{row.status}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
