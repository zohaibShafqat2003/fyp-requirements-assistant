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
  };
};

type Props = {
  runId: string;
  apiBase: string;
};

export function JiraPullPanel({ runId, apiBase }: Props) {
  const [status, setStatus] = useState<JiraStatusResponse | null>(null);
  const [busy, setBusy] = useState<"dry-run" | "pull" | null>(null);
  const [message, setMessage] = useState<string>("");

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
          <h3 className="text-sm font-semibold text-slate-100">Jira Pull Controls</h3>
          <p className="text-xs text-slate-400">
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

      <div className="mt-3 flex flex-wrap items-center gap-4 text-xs text-slate-400">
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
      </div>

      {message && <p className="mt-2 text-xs text-amber-300">{message}</p>}
    </section>
  );
}
