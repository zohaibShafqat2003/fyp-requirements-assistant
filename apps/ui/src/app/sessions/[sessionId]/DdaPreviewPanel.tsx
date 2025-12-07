"use client";

import React, { useState } from "react";
import { fetchDDAPreview, BriefInputPayload } from "@/lib/api/dda";
import type { DDAPreviewData, AgentPreview } from "@/types/ddaPreview";

interface Props {
  sessionId: string;
}

export function DdaPreviewPanel({ sessionId }: Props) {
  const [title, setTitle] = useState("Hospital Management System");
  const [scope, setScope] = useState(
    "Patients book appointments with doctors and receive lab test reports and bills."
  );
  const [domainHint, setDomainHint] = useState<string | "">("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [preview, setPreview] = useState<DDAPreviewData | null>(null);
  const [expandedAgentId, setExpandedAgentId] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);

    const brief: BriefInputPayload = {
      title,
      scope,
      constraints: [],
      domain_hint: domainHint || null,
    };

    try {
      const data = await fetchDDAPreview(sessionId, brief);
      setPreview(data);
      setExpandedAgentId(null);
    } catch (err: unknown) {
      const message =
        err instanceof Error ? err.message : "Failed to fetch DDA preview";
      setError(message);
    } finally {
      setLoading(false);
    }
  };

  const handleAgentToggle = (agentId: string) => {
    setExpandedAgentId((prev) => (prev === agentId ? null : agentId));
  };

  return (
    <div className="space-y-6">
      {/* 1) Brief form */}
      <form
        onSubmit={handleSubmit}
        className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
      >
        <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-600">
          1 · Provide Brief
        </h2>

        <div className="space-y-1">
          <label className="block text-sm font-medium text-slate-700">
            Title
          </label>
          <input
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-transparent focus:outline-none focus:ring-2 focus:ring-indigo-500"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Hospital Management System"
          />
        </div>

        <div className="space-y-1">
          <label className="block text-sm font-medium text-slate-700">
            Scope
          </label>
          <textarea
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-transparent focus:outline-none focus:ring-2 focus:ring-indigo-500"
            rows={4}
            value={scope}
            onChange={(e) => setScope(e.target.value)}
            placeholder="Describe what the system should do..."
          />
        </div>

        <div className="space-y-1">
          <label className="block text-sm font-medium text-slate-700">
            Domain hint (optional)
          </label>
          <input
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-transparent focus:outline-none focus:ring-2 focus:ring-indigo-500"
            value={domainHint}
            onChange={(e) => setDomainHint(e.target.value)}
            placeholder="e.g. hospital, school, ecommerce"
          />
          <p className="text-xs text-slate-500">
            Leave empty to let AIMARES auto-detect from the brief. Use a value
            only when you want to force a domain.
          </p>
        </div>

        <button
          type="submit"
          disabled={loading || !title.trim() || !scope.trim()}
          className="inline-flex items-center rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-medium text-white shadow-sm transition-colors hover:bg-indigo-700 disabled:cursor-not-allowed disabled:bg-indigo-300"
        >
          {loading ? (
            <>
              <svg
                className="mr-2 h-4 w-4 animate-spin text-white"
                fill="none"
                viewBox="0 0 24 24"
              >
                <circle
                  className="opacity-25"
                  cx="12"
                  cy="12"
                  r="10"
                  stroke="currentColor"
                  strokeWidth="4"
                />
                <path
                  className="opacity-75"
                  fill="currentColor"
                  d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
                />
              </svg>
              Running DDA Preview...
            </>
          ) : (
            "🚀 Run DDA Preview"
          )}
        </button>

        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 p-3">
            <p className="text-sm text-red-700">⚠️ {error}</p>
          </div>
        )}
      </form>

      {/* 2) Preview – gradient banner + agent cards */}
      {preview && (
        <div className="space-y-5">
          {/* Gradient detection banner */}
          <section className="overflow-hidden rounded-2xl border border-slate-200 bg-gradient-to-r from-indigo-500 via-sky-500 to-emerald-500 text-white shadow-md">
            <div className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex items-start gap-3">
                {/* Icon bubble */}
                <div className="mt-1 flex h-9 w-9 items-center justify-center rounded-full bg-white/15 backdrop-blur">
                  <span className="text-lg">🧠</span>
                </div>

                <div>
                  <h2 className="text-sm font-semibold tracking-wide uppercase text-white/80">
                    Detected Domain
                  </h2>

                  <p className="text-base font-semibold">
                    {preview.domain}
                    {preview.journey && (
                      <span className="ml-2 text-sm font-normal text-white/90">
                        · Journey:{" "}
                        <span className="font-semibold uppercase">
                          {preview.journey}
                        </span>
                      </span>
                    )}
                  </p>

                  <p className="mt-1 text-xs text-white/85">
                    {preview.rationale}
                  </p>

                  {preview.rationale
                    ?.toLowerCase()
                    .includes("domain_hint=") && (
                    <p className="mt-1 text-[11px] text-amber-200">
                      Override from domain hint was applied.
                    </p>
                  )}
                </div>
              </div>

              <div className="flex flex-col items-end gap-1 text-right text-xs">
                <div className="inline-flex items-center gap-1 rounded-full bg-black/15 px-3 py-1">
                  <span className="text-[10px] uppercase tracking-wide text-white/70">
                    Confidence
                  </span>
                  <span className="text-sm font-semibold">
                    {Math.round((preview.confidence ?? 0) * 100)}%
                  </span>
                </div>
                <p className="text-[11px] text-white/80">
                  Ontology:{" "}
                  <span className="font-medium">
                    {preview.ontology_ref ?? "—"}
                  </span>
                </p>
                <p className="text-[11px] text-white/70">
                  Session: <span className="font-mono">{sessionId}</span>
                </p>
              </div>
            </div>
          </section>

          {/* Roles as chips */}
          <section className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
            <p className="mb-2 text-sm font-medium text-slate-700">
              Detected Roles ({preview.agent_count})
            </p>
            <div className="flex flex-wrap gap-2">
              {preview.roles.map((role) => (
                <span
                  key={role}
                  className="inline-flex items-center rounded-full bg-indigo-50 px-3 py-1 text-xs font-medium text-indigo-700 ring-1 ring-indigo-100"
                >
                  {role}
                </span>
              ))}
            </div>
          </section>

          {/* Agent cards grid */}
          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-indigo-50 text-xs">
                  👥
                </span>
                <div>
                  <h3 className="text-sm font-semibold text-slate-900">
                    Dynamic Domain Agents
                  </h3>
                  <p className="text-xs text-slate-500">
                    {preview.agent_count} agent
                    {preview.agent_count === 1 ? "" : "s"} built from the
                    detected domain and ontology.
                  </p>
                </div>
              </div>

              <div className="inline-flex items-center gap-2 rounded-full border border-slate-200 px-3 py-1 text-[11px] text-slate-600">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                <span>Deterministic run</span>
              </div>
            </div>

            <div className="grid gap-3 md:grid-cols-2">
              {preview.agents.map((agent) => (
                <article
                  key={agent.id}
                  className="flex flex-col gap-2 rounded-xl border border-slate-100 bg-slate-50/60 p-3 text-xs transition-colors hover:border-indigo-200 hover:bg-slate-50"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <h4 className="text-sm font-semibold text-slate-900">
                        {agent.role}
                      </h4>
                      <p className="mt-0.5 text-[11px] text-slate-500">
                        {agent.persona}
                      </p>
                    </div>
                    <span className="rounded-full bg-white px-2 py-0.5 text-[10px] font-mono text-slate-500">
                      {agent.id}
                    </span>
                  </div>

                  <div className="space-y-1.5 pt-1">
                    <KeyValueRow
                      label="Tools"
                      value={
                        agent.tools.length ? agent.tools.join(", ") : "None"
                      }
                    />
                    {agent.kp_ids.length > 0 && (
                      <KeyValueRow
                        label="Knowledge packs"
                        value={truncateList(agent.kp_ids, 3)}
                      />
                    )}
                    {agent.triggers.length > 0 && (
                      <KeyValueRow
                        label="Triggers"
                        value={agent.triggers.join(", ")}
                      />
                    )}
                  </div>

                  <button
                    type="button"
                    onClick={() => handleAgentToggle(agent.id)}
                    className="mt-2 self-start text-[11px] font-medium text-indigo-600 hover:text-indigo-800"
                  >
                    {expandedAgentId === agent.id
                      ? "Hide details ▲"
                      : "View details ▼"}
                  </button>

                  {expandedAgentId === agent.id && (
                    <div className="mt-2 rounded-lg border border-slate-200 bg-white p-3">
                      <AgentDetails agent={agent} />
                    </div>
                  )}
                </article>
              ))}
            </div>
          </section>
        </div>
      )}
    </div>
  );
}

/* Helper row for label/value pairs inside agent cards */
function KeyValueRow(props: { label: string; value: string }) {
  return (
    <div className="flex gap-1">
      <span className="w-24 shrink-0 text-[11px] font-medium text-slate-500">
        {props.label}
      </span>
      <span className="text-[11px] text-slate-700">{props.value}</span>
    </div>
  );
}

/* Truncate a list to `max` items and append "+N more" when needed */
function truncateList(items: string[], max: number): string {
  if (items.length <= max) return items.join(", ");
  const head = items.slice(0, max).join(", ");
  const rest = items.length - max;
  return `${head}, +${rest} more`;
}

function AgentDetails({ agent }: { agent: AgentPreview }) {
  return (
    <div className="space-y-4 text-xs">
      <div>
        <p className="mb-1 text-sm font-semibold text-slate-700">📝 Persona</p>
        <p className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-slate-700">
          {agent.persona}
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        <div>
          <p className="mb-2 text-sm font-semibold text-slate-700">
            📚 Knowledge Packs
          </p>
          <div className="flex flex-wrap gap-1">
            {agent.kp_ids.length === 0 && (
              <span className="text-[11px] italic text-slate-500">None</span>
            )}
            {agent.kp_ids.map((kp) => (
              <span
                key={kp}
                className="inline-flex items-center rounded-md bg-purple-100 px-2 py-1 text-[11px] font-medium text-purple-700"
              >
                {kp}
              </span>
            ))}
          </div>
        </div>

        <div>
          <p className="mb-2 text-sm font-semibold text-slate-700">🔧 Tools</p>
          <div className="flex flex-wrap gap-1">
            {agent.tools.length === 0 && (
              <span className="text-[11px] italic text-slate-500">None</span>
            )}
            {agent.tools.map((tool) => (
              <span
                key={tool}
                className="inline-flex items-center rounded-md bg-blue-100 px-2 py-1 text-[11px] font-medium text-blue-700"
              >
                {tool}
              </span>
            ))}
          </div>
        </div>

        <div>
          <p className="mb-2 text-sm font-semibold text-slate-700">⚡ Triggers</p>
          <div className="flex flex-wrap gap-1">
            {agent.triggers.length === 0 && (
              <span className="text-[11px] italic text-slate-500">None</span>
            )}
            {agent.triggers.map((t) => (
              <span
                key={t}
                className="inline-flex items-center rounded-md bg-green-100 px-2 py-1 text-[11px] font-medium text-green-700"
              >
                {t}
              </span>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

export default DdaPreviewPanel;
