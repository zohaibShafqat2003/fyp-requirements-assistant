"use client";

import { useState } from "react";
import { BriefInputSchema, type BriefInput } from "@aimares/contracts";
import { useRouter } from "next/navigation";
import { createSession, startRun } from "@aimares/client";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Sparkles, Send, X } from "lucide-react";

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
    <div className="min-h-screen bg-gradient-to-b from-slate-50 to-slate-100 dark:from-slate-900 dark:to-slate-950">
      <main className="max-w-4xl mx-auto py-12 px-4">
        {/* Hero Section */}
        <div className="text-center mb-12">
          <Badge variant="outline" className="mb-4 px-4 py-2 text-base bg-white dark:bg-slate-800 dark:border-slate-600">
            <span className="text-2xl mr-2">🧠</span>
            <span className="font-semibold">AIMARES</span>
          </Badge>
          <h1 className="text-4xl font-bold text-slate-900 dark:text-white mb-3">
            Start a New Requirements Run
          </h1>
          <p className="text-slate-600 dark:text-slate-400 max-w-2xl mx-auto">
            Provide a brief description of your project and let our AI-powered orchestrator 
            generate structured user stories, requirements, and documentation.
          </p>
        </div>

        {/* Form Card */}
        <Card className="shadow-xl dark:shadow-2xl dark:bg-slate-800 dark:border-slate-700">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Sparkles className="w-5 h-5" />
              Project Brief
            </CardTitle>
            <CardDescription>
              Fill in the details below to start the requirements generation pipeline
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={onSubmit} className="space-y-6">
            {/* Domain Selection */}
            <div>
              <label className="block text-sm font-semibold text-slate-900 dark:text-white mb-2">
                Domain (optional override)
              </label>
              <p className="text-xs text-slate-600 dark:text-slate-300 mb-3">
                Leave empty to auto-detect from your brief. Select a value only if you want to force a domain.
              </p>
              <select
                className="w-full border-2 border-slate-500 dark:border-slate-500 rounded-lg px-4 py-3 bg-white dark:bg-slate-600 text-slate-900 dark:text-white hover:border-indigo-500 dark:hover:border-indigo-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/50 transition-colors cursor-pointer"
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
              <label className="block text-sm font-semibold text-slate-900 dark:text-white mb-2">
                Title
              </label>
              <input
                className="w-full border-2 border-slate-500 dark:border-slate-500 rounded-lg px-4 py-3 bg-white dark:bg-slate-600 text-slate-900 dark:text-white placeholder:text-slate-400 dark:placeholder:text-slate-300 hover:border-indigo-500 dark:hover:border-indigo-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/50 transition-colors"
                value={form.title}
                onChange={onChange("title")}
                placeholder="Hospital Management System"
              />
            </div>

            {/* Scope Textarea */}
            <div>
              <label className="block text-sm font-semibold text-slate-900 dark:text-white mb-2">
                Scope
              </label>
              <textarea
                className="w-full border-2 border-slate-500 dark:border-slate-500 rounded-lg px-4 py-3 min-h-[140px] bg-white dark:bg-slate-600 text-slate-900 dark:text-white placeholder:text-slate-400 dark:placeholder:text-slate-300 hover:border-indigo-500 dark:hover:border-indigo-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/50 transition-colors resize-none"
                value={form.scope}
                onChange={onChange("scope")}
                placeholder="System to manage patients, appointments, billing..."
              />
            </div>

            {/* Constraints */}
            <div>
              <label className="block text-sm font-semibold text-slate-900 dark:text-white mb-2">
                Constraints (optional)
              </label>
              <div className="flex gap-2">
                <input
                  className="flex-1 border-2 border-slate-500 dark:border-slate-500 rounded-lg px-4 py-3 bg-white dark:bg-slate-600 text-slate-900 dark:text-white placeholder:text-slate-400 dark:placeholder:text-slate-300 hover:border-indigo-500 dark:hover:border-indigo-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/50 transition-colors"
                  value={constraintInput}
                  onChange={e => setConstraintInput(e.target.value)}
                  onKeyDown={onConstraintKeyDown}
                  placeholder='Type a constraint and press Enter (e.g. "web-based")'
                />
                <Button
                  type="button"
                  variant="outline"
                  size="default"
                  onClick={addConstraint}
                >
                  Add
                </Button>
              </div>
              
              {(form.constraints ?? []).length > 0 && (
                <div className="mt-3 flex flex-wrap gap-2">
                  {form.constraints.map(c => (
                    <Badge
                      key={c}
                      variant="secondary"
                      className="px-4 py-2 text-sm"
                    >
                      {c}
                      <button
                        type="button"
                        className="ml-2 hover:text-destructive"
                        onClick={() => removeConstraint(c)}
                      >
                        <X className="w-3 h-3" />
                      </button>
                    </Badge>
                  ))}
                </div>
              )}
            </div>

            {/* Error Message */}
            {error && (
              <div className="bg-red-50 dark:bg-red-900/20 border-2 border-red-200 dark:border-red-800 rounded-lg p-4 flex items-start gap-3" role="alert">
                <svg className="w-5 h-5 text-red-600 dark:text-red-400 shrink-0 mt-0.5" fill="currentColor" viewBox="0 0 20 20">
                  <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z" clipRule="evenodd" />
                </svg>
                <p className="text-sm text-red-800 dark:text-red-200 font-medium">{error}</p>
              </div>
            )}

            {/* Submit Button */}
            <Button
              type="submit"
              disabled={loading}
              className="w-full h-12"
              size="lg"
            >
              {loading ? (
                <>
                  <svg className="w-5 h-5 animate-spin mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                  </svg>
                  Starting Pipeline...
                </>
              ) : (
                <>
                  <Send className="w-5 h-5 mr-2" />
                  Run L3 Orchestrator
                </>
              )}
            </Button>
          </form>
          </CardContent>
        </Card>

        {/* Info Cards */}
        <div className="grid md:grid-cols-3 gap-4 mt-8">
          <Card className="hover:shadow-lg transition-all dark:bg-slate-800 dark:border-slate-700 hover:border-indigo-500/50">
            <CardContent className="pt-6">
              <div className="text-2xl mb-2">🎯</div>
              <h3 className="font-semibold text-slate-900 dark:text-white mb-1">Smart Detection</h3>
              <p className="text-xs text-slate-600 dark:text-slate-300">Auto-detects domain and generates context-aware agents</p>
            </CardContent>
          </Card>
          <Card className="hover:shadow-lg transition-all dark:bg-slate-800 dark:border-slate-700 hover:border-indigo-500/50">
            <CardContent className="pt-6">
              <div className="text-2xl mb-2">🔍</div>
              <h3 className="font-semibold text-slate-900 dark:text-white mb-1">RAG-Enhanced</h3>
              <p className="text-xs text-slate-600 dark:text-slate-300">Leverages similar stories from knowledge base</p>
            </CardContent>
          </Card>
          <Card className="hover:shadow-lg transition-all dark:bg-slate-800 dark:border-slate-700 hover:border-indigo-500/50">
            <CardContent className="pt-6">
              <div className="text-2xl mb-2">📋</div>
              <h3 className="font-semibold text-slate-900 dark:text-white mb-1">Full Artifacts</h3>
              <p className="text-xs text-slate-600 dark:text-slate-300">Generates stories, SRS, matrix, and quality reports</p>
            </CardContent>
          </Card>
        </div>
      </main>
    </div>
  );
}
