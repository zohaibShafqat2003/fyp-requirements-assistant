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
      const message = err instanceof Error ? err.message : "Failed to fetch DDA preview";
      setError(message);
    } finally {
      setLoading(false);
    }
  };

  const handleAgentToggle = (agentId: string) => {
    setExpandedAgentId((prev) => (prev === agentId ? null : agentId));
  };

  const confidenceColor = preview
    ? preview.confidence >= 0.8
      ? "text-green-600"
      : preview.confidence >= 0.5
      ? "text-yellow-600"
      : "text-red-600"
    : "";

  return (
    <div className="space-y-6">
      {/* Brief form */}
      <form
        onSubmit={handleSubmit}
        className="space-y-4 rounded-xl border border-gray-200 bg-white p-5 shadow-sm"
      >
        <h2 className="text-lg font-semibold text-gray-900">1️⃣ Provide Brief</h2>

        <div className="space-y-1">
          <label className="block text-sm font-medium text-gray-700">Title</label>
          <input
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Hospital Management System"
          />
        </div>

        <div className="space-y-1">
          <label className="block text-sm font-medium text-gray-700">Scope</label>
          <textarea
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
            rows={4}
            value={scope}
            onChange={(e) => setScope(e.target.value)}
            placeholder="Describe what the system should do..."
          />
        </div>

        <div className="space-y-1">
          <label className="block text-sm font-medium text-gray-700">
            Domain hint (optional)
          </label>
          <input
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
            value={domainHint}
            onChange={(e) => setDomainHint(e.target.value)}
            placeholder="e.g. hospital, school, ecommerce"
          />
        </div>

        <button
          type="submit"
          disabled={loading || !title.trim() || !scope.trim()}
          className="inline-flex items-center rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-medium text-white shadow-sm hover:bg-indigo-700 disabled:cursor-not-allowed disabled:bg-indigo-300 transition-colors"
        >
          {loading ? (
            <>
              <svg className="animate-spin -ml-1 mr-2 h-4 w-4 text-white" fill="none" viewBox="0 0 24 24">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
              </svg>
              Running DDA Preview...
            </>
          ) : (
            "🚀 Run DDA Preview"
          )}
        </button>

        {error && (
          <div className="rounded-lg bg-red-50 border border-red-200 p-3">
            <p className="text-sm text-red-700">⚠️ {error}</p>
          </div>
        )}
      </form>

      {/* Preview panel */}
      {preview && (
        <div className="space-y-5 rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
          <h2 className="text-lg font-semibold text-gray-900">
            2️⃣ Detected Domain & Agents
          </h2>

          {/* Domain summary */}
          <div className="grid gap-4 text-sm md:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-lg bg-gray-50 p-3">
              <p className="font-medium text-gray-500 text-xs uppercase tracking-wide">Domain</p>
              <p className="mt-1 font-semibold text-gray-900">{preview.domain}</p>
            </div>
            <div className="rounded-lg bg-gray-50 p-3">
              <p className="font-medium text-gray-500 text-xs uppercase tracking-wide">Journey</p>
              <p className="mt-1 font-semibold text-gray-900">{preview.journey ?? "—"}</p>
            </div>
            <div className="rounded-lg bg-gray-50 p-3">
              <p className="font-medium text-gray-500 text-xs uppercase tracking-wide">Ontology Ref</p>
              <p className="mt-1 font-mono text-sm text-gray-900">{preview.ontology_ref ?? "—"}</p>
            </div>
            <div className="rounded-lg bg-gray-50 p-3">
              <p className="font-medium text-gray-500 text-xs uppercase tracking-wide">Confidence</p>
              <p className={`mt-1 font-semibold ${confidenceColor}`}>
                {(preview.confidence * 100).toFixed(1)}%
              </p>
            </div>
          </div>

          {/* Rationale */}
          <div className="rounded-lg bg-indigo-50 border border-indigo-100 p-4">
            <p className="font-medium text-indigo-900 text-sm mb-1">💡 Rationale</p>
            <p className="text-sm text-indigo-800">{preview.rationale}</p>
          </div>

          {/* Role chips */}
          <div>
            <p className="mb-2 text-sm font-medium text-gray-700">
              Detected Roles ({preview.agent_count})
            </p>
            <div className="flex flex-wrap gap-2">
              {preview.roles.map((role) => (
                <span
                  key={role}
                  className="inline-flex items-center rounded-full bg-indigo-100 border border-indigo-200 px-3 py-1.5 text-sm font-medium text-indigo-700"
                >
                  {role}
                </span>
              ))}
            </div>
          </div>

          {/* Agent list with expandable details */}
          <div>
            <p className="mb-3 text-sm font-medium text-gray-700">Dynamic Domain Agents (DDAs)</p>
            <div className="overflow-hidden rounded-lg border border-gray-200">
              <table className="min-w-full divide-y divide-gray-200">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Role</th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Agent ID</th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">KPs</th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Actions</th>
                  </tr>
                </thead>
                <tbody className="bg-white divide-y divide-gray-200">
                  {preview.agents.map((agent) => (
                    <React.Fragment key={agent.id}>
                      <tr className="hover:bg-gray-50 transition-colors">
                        <td className="px-4 py-3">
                          <span className="font-medium text-gray-900">{agent.role}</span>
                        </td>
                        <td className="px-4 py-3">
                          <code className="text-xs bg-gray-100 px-2 py-1 rounded text-gray-600">
                            {agent.id}
                          </code>
                        </td>
                        <td className="px-4 py-3">
                          <span className="inline-flex items-center justify-center w-6 h-6 rounded-full bg-indigo-100 text-xs font-medium text-indigo-700">
                            {agent.kp_ids.length}
                          </span>
                        </td>
                        <td className="px-4 py-3">
                          <button
                            type="button"
                            onClick={() => handleAgentToggle(agent.id)}
                            className="text-sm font-medium text-indigo-600 hover:text-indigo-800 transition-colors"
                          >
                            {expandedAgentId === agent.id ? "Hide details ▲" : "View details ▼"}
                          </button>
                        </td>
                      </tr>
                      {expandedAgentId === agent.id && (
                        <tr className="bg-gray-50">
                          <td className="px-4 py-4" colSpan={4}>
                            <AgentDetails agent={agent} />
                          </td>
                        </tr>
                      )}
                    </React.Fragment>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function AgentDetails({ agent }: { agent: AgentPreview }) {
  return (
    <div className="space-y-4">
      <div>
        <p className="font-semibold text-sm text-gray-700 mb-1">📝 Persona</p>
        <p className="text-sm text-gray-600 bg-white rounded-lg p-3 border border-gray-200">
          {agent.persona}
        </p>
      </div>
      
      <div className="grid gap-4 md:grid-cols-3">
        <div>
          <p className="font-semibold text-sm text-gray-700 mb-2">📚 Knowledge Packs</p>
          <div className="flex flex-wrap gap-1">
            {agent.kp_ids.length === 0 && (
              <span className="text-xs text-gray-500 italic">None</span>
            )}
            {agent.kp_ids.map((kp) => (
              <span
                key={kp}
                className="inline-flex items-center rounded-md bg-purple-100 px-2 py-1 text-xs font-medium text-purple-700"
              >
                {kp}
              </span>
            ))}
          </div>
        </div>
        
        <div>
          <p className="font-semibold text-sm text-gray-700 mb-2">🔧 Tools</p>
          <div className="flex flex-wrap gap-1">
            {agent.tools.length === 0 && (
              <span className="text-xs text-gray-500 italic">None</span>
            )}
            {agent.tools.map((tool) => (
              <span
                key={tool}
                className="inline-flex items-center rounded-md bg-blue-100 px-2 py-1 text-xs font-medium text-blue-700"
              >
                {tool}
              </span>
            ))}
          </div>
        </div>
        
        <div>
          <p className="font-semibold text-sm text-gray-700 mb-2">⚡ Triggers</p>
          <div className="flex flex-wrap gap-1">
            {agent.triggers.length === 0 && (
              <span className="text-xs text-gray-500 italic">None</span>
            )}
            {agent.triggers.map((t) => (
              <span
                key={t}
                className="inline-flex items-center rounded-md bg-green-100 px-2 py-1 text-xs font-medium text-green-700"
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

