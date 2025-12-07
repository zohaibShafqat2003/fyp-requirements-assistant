"use client";

import { useState } from "react";
import { BriefInputSchema, type BriefInput } from "@aimares/contracts";
import { useRouter } from "next/navigation";
import { createSession, startRun } from "@aimares/client";

const DOMAIN_OPTIONS = [
  { value: "", label: "Let system detect automatically" },
  { value: "hospital", label: "Hospital" },
  { value: "school", label: "School" },
  { value: "ecommerce", label: "E-commerce" }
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
    <main className="max-w-2xl mx-auto py-10 space-y-6">
      <h1 className="text-2xl font-semibold">AIMARES — Start a New Run</h1>

      <form onSubmit={onSubmit} className="space-y-4">
        {/* domain_hint select */}
        <div>
          <label className="block text-sm font-medium mb-1">
            Domain (optional override)
          </label>
          <p className="text-xs text-gray-600 mb-1">
            Leave empty to auto-detect from your brief. Select a value only if you want to force a domain.
          </p>
          <select
            className="w-full border rounded px-3 py-2 bg-white"
            value={form.domain_hint ?? ""}
            onChange={onDomainChange}
          >
            {DOMAIN_OPTIONS.map(opt => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        {/* title */}
        <div>
          <label className="block text-sm font-medium mb-1">Title</label>
          <input
            className="w-full border rounded px-3 py-2"
            value={form.title}
            onChange={onChange("title")}
            placeholder="Hospital Management System"
          />
        </div>

        {/* scope */}
        <div>
          <label className="block text-sm font-medium mb-1">Scope</label>
          <textarea
            className="w-full border rounded px-3 py-2 min-h-[120px]"
            value={form.scope}
            onChange={onChange("scope")}
            placeholder="System to manage patients, appointments, billing..."
          />
        </div>

        {/* constraints chips */}
        <div>
          <label className="block text-sm font-medium mb-1">
            Constraints (optional)
          </label>
          <div className="flex gap-2">
            <input
              className="flex-1 border rounded px-3 py-2"
              value={constraintInput}
              onChange={e => setConstraintInput(e.target.value)}
              onKeyDown={onConstraintKeyDown}
              placeholder='Type a constraint and press Enter (e.g. "web-based")'
            />
            <button
              type="button"
              onClick={addConstraint}
              className="px-3 py-2 border rounded bg-gray-100 text-sm"
            >
              Add
            </button>
          </div>
          <div className="mt-2 flex flex-wrap gap-2">
            {(form.constraints ?? []).map(c => (
              <span
                key={c}
                className="inline-flex items-center gap-1 rounded-full border px-3 py-1 text-xs bg-gray-50"
              >
                {c}
                <button
                  type="button"
                  className="text-gray-500 hover:text-black"
                  onClick={() => removeConstraint(c)}
                >
                  ✕
                </button>
              </span>
            ))}
          </div>
        </div>

        {error && (
          <p className="text-sm text-red-600" role="alert">
            {error}
          </p>
        )}

        <button
          type="submit"
          disabled={loading}
          className="px-4 py-2 rounded bg-black text-white disabled:opacity-60"
        >
          {loading ? "Starting..." : "Run"}
        </button>
      </form>
    </main>
  );
}
