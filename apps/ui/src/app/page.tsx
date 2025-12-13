"use client";

import { useState } from "react";
import { BriefInputSchema, type BriefInput } from "@aimares/contracts";
import { useRouter } from "next/navigation";
import { createSession, startRun } from "@aimares/client";

const DOMAIN_OPTIONS = [
  { value: "", label: "Let system detect automatically", icon: "🤖" },
  { value: "hospital", label: "Hospital", icon: "🏥" },
  { value: "school", label: "School", icon: "🎓" },
  { value: "ecommerce", label: "E-commerce", icon: "🛒" }
];

export default function HomePage() {
  const router = useRouter();

  const [form, setForm] = useState<BriefInput>({
    domain_hint: null,
    title: "",
    scope: "",
    constraints: []
  });

  const [constraintInput, setConstraintInput] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  // generic change handler for title/scope
  const onChange =
    (field: "title" | "scope") =>
    (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
      setForm(prev => ({ ...prev, [field]: e.target.value }));
    };

  const onDomainChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const value = e.target.value;
    const v = value === "hospital" || value === "school" || value === "ecommerce" ? value : null;
    setForm(prev => ({ ...prev, domain_hint: v }));
  };

  // constraints chip logic
  const addConstraint = () => {
    const trimmed = constraintInput.trim();
    if (!trimmed) return;
    const existing = form.constraints ?? [];
    if (existing.includes(trimmed)) {
      setConstraintInput("");
      return;
    }
    setForm(prev => ({
      ...prev,
      constraints: [...(prev.constraints ?? []), trimmed]
    }));
    setConstraintInput("");
  };

  const removeConstraint = (value: string) => {
    setForm(prev => ({
      ...prev,
      constraints: (prev.constraints ?? []).filter(c => c !== value)
    }));
  };

  const onConstraintKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter") {
      e.preventDefault();
      addConstraint();
    }
  };

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);

    const result = BriefInputSchema.safeParse(form);
    if (!result.success) {
      setError(result.error.issues[0]?.message ?? "Invalid brief");
      return;
    }

    setLoading(true);
    try {
      const session = await createSession(result.data);
      await startRun(session.session_id, result.data);
      router.push(`/run/${session.session_id}`);
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : "Failed to start run";
      setError(message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-linear-to-br from-slate-50 to-slate-100">
      <main className="max-w-4xl mx-auto py-12 px-4">
        {/* Hero Section */}
        <div className="text-center mb-12">
          <div className="inline-flex items-center gap-2 bg-white px-4 py-2 rounded-full shadow-sm border border-slate-200 mb-4">
            <span className="text-2xl">🧠</span>
            <span className="font-semibold text-slate-800">AIMARES</span>
          </div>
          <h1 className="text-4xl font-bold text-slate-800 mb-3">
            Start a New Requirements Run
          </h1>
          <p className="text-slate-600 max-w-2xl mx-auto">
            Provide a brief description of your project and let our AI-powered orchestrator 
            generate structured user stories, requirements, and documentation.
          </p>
        </div>

        {/* Form Card */}
        <div className="bg-white rounded-lg shadow-lg border border-slate-200 p-8">
          <form onSubmit={onSubmit} className="space-y-6">
            {/* Domain Selection */}
            <div>
              <label className="block text-sm font-semibold text-slate-700 mb-2">
                Domain (optional override)
              </label>
              <p className="text-xs text-slate-500 mb-3">
                Leave empty to auto-detect from your brief. Select a value only if you want to force a domain.
              </p>
              <select
                className="w-full border-2 border-slate-200 rounded-lg px-4 py-3 bg-white hover:border-blue-400 focus:border-blue-500 focus:ring-2 focus:ring-blue-200 transition-colors"
                value={form.domain_hint ?? ""}
                onChange={onDomainChange}
              >
                {DOMAIN_OPTIONS.map(opt => (
                  <option key={opt.value} value={opt.value}>
                    {opt.icon} {opt.label}
                  </option>
                ))}
              </select>
            </div>

            {/* Title Input */}
            <div>
              <label className="block text-sm font-semibold text-slate-700 mb-2">
                Title
              </label>
              <input
                className="w-full border-2 border-slate-200 rounded-lg px-4 py-3 hover:border-blue-400 focus:border-blue-500 focus:ring-2 focus:ring-blue-200 transition-colors"
                value={form.title}
                onChange={onChange("title")}
                placeholder="Hospital Management System"
              />
            </div>

            {/* Scope Textarea */}
            <div>
              <label className="block text-sm font-semibold text-slate-700 mb-2">
                Scope
              </label>
              <textarea
                className="w-full border-2 border-slate-200 rounded-lg px-4 py-3 min-h-[140px] hover:border-blue-400 focus:border-blue-500 focus:ring-2 focus:ring-blue-200 transition-colors resize-none"
                value={form.scope}
                onChange={onChange("scope")}
                placeholder="System to manage patients, appointments, billing..."
              />
            </div>

            {/* Constraints */}
            <div>
              <label className="block text-sm font-semibold text-slate-700 mb-2">
                Constraints (optional)
              </label>
              <div className="flex gap-2">
                <input
                  className="flex-1 border-2 border-slate-200 rounded-lg px-4 py-3 hover:border-blue-400 focus:border-blue-500 focus:ring-2 focus:ring-blue-200 transition-colors"
                  value={constraintInput}
                  onChange={e => setConstraintInput(e.target.value)}
                  onKeyDown={onConstraintKeyDown}
                  placeholder='Type a constraint and press Enter (e.g. "web-based")'
                />
                <button
                  type="button"
                  onClick={addConstraint}
                  className="px-5 py-3 border-2 border-slate-300 rounded-lg bg-slate-50 hover:bg-slate-100 text-sm font-medium transition-colors"
                >
                  Add
                </button>
              </div>
              
              {(form.constraints ?? []).length > 0 && (
                <div className="mt-3 flex flex-wrap gap-2">
                  {form.constraints.map(c => (
                    <span
                      key={c}
                      className="inline-flex items-center gap-2 rounded-full border-2 border-blue-200 bg-blue-50 px-4 py-2 text-sm text-blue-800 font-medium"
                    >
                      {c}
                      <button
                        type="button"
                        className="text-blue-600 hover:text-blue-800 font-bold"
                        onClick={() => removeConstraint(c)}
                      >
                        ✕
                      </button>
                    </span>
                  ))}
                </div>
              )}
            </div>

            {/* Error Message */}
            {error && (
              <div className="bg-red-50 border-2 border-red-200 rounded-lg p-4 flex items-start gap-3" role="alert">
                <svg className="w-5 h-5 text-red-600 shrink-0 mt-0.5" fill="currentColor" viewBox="0 0 20 20">
                  <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z" clipRule="evenodd" />
                </svg>
                <p className="text-sm text-red-800 font-medium">{error}</p>
              </div>
            )}

            {/* Submit Button */}
            <button
              type="submit"
              disabled={loading}
              className="w-full px-6 py-4 rounded-lg bg-slate-800 text-white font-semibold hover:bg-slate-900 disabled:bg-slate-400 disabled:cursor-not-allowed transition-colors flex items-center justify-center gap-2 shadow-md"
            >
              {loading ? (
                <>
                  <svg className="w-5 h-5 animate-spin" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                  </svg>
                  Starting Pipeline...
                </>
              ) : (
                <>
                  <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 10V3L4 14h7v7l9-11h-7z" />
                  </svg>
                  Run L3 Orchestrator
                </>
              )}
            </button>
          </form>
        </div>

        {/* Info Cards */}
        <div className="grid md:grid-cols-3 gap-4 mt-8">
          <div className="bg-white rounded-lg p-4 border border-slate-200 shadow-sm">
            <div className="text-2xl mb-2">🎯</div>
            <h3 className="font-semibold text-slate-800 mb-1">Smart Detection</h3>
            <p className="text-xs text-slate-600">Auto-detects domain and generates context-aware agents</p>
          </div>
          <div className="bg-white rounded-lg p-4 border border-slate-200 shadow-sm">
            <div className="text-2xl mb-2">🔍</div>
            <h3 className="font-semibold text-slate-800 mb-1">RAG-Enhanced</h3>
            <p className="text-xs text-slate-600">Leverages similar stories from knowledge base</p>
          </div>
          <div className="bg-white rounded-lg p-4 border border-slate-200 shadow-sm">
            <div className="text-2xl mb-2">📋</div>
            <h3 className="font-semibold text-slate-800 mb-1">Full Artifacts</h3>
            <p className="text-xs text-slate-600">Generates stories, SRS, matrix, and quality reports</p>
          </div>
        </div>
      </main>
    </div>
  );
}
