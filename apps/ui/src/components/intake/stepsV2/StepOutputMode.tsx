"use client";
// Step 6 — Output Mode (packs + depth, not checkboxes)

import type { IntakeOutputPrefs } from "@/lib/contracts/intakeSchemaV2";
import { StepCard, FieldGroup } from "../ui/StepCard";

interface Props {
  data:     IntakeOutputPrefs;
  onChange: (patch: IntakeOutputPrefs) => void;
}

const PACK_OPTIONS: { value: IntakeOutputPrefs["pack"]; emoji: string; label: string; description: string }[] = [
  {
    value:       "stories",
    emoji:       "📖",
    label:       "User Stories Pack",
    description: "Generates structured user stories with personas, flows, and acceptance criteria. Best for backlog building.",
  },
  {
    value:       "spec",
    emoji:       "📄",
    label:       "Requirements Spec Pack",
    description: "Full software requirements spec with functional, non-functional, and interface requirements. Best for documentation.",
  },
  {
    value:       "build",
    emoji:       "🏗️",
    label:       "Build Pack",
    description: "Full output: user stories + SRS + API contracts + data models + UI wireframes + traceability. Best for project kickoff.",
  },
];

const DEPTH_OPTIONS: { value: IntakeOutputPrefs["depth"]; emoji: string; label: string; hint: string }[] = [
  { value: "quick",    emoji: "⚡", label: "Quick Draft",  hint: "Faster, shorter output — good for early exploration" },
  { value: "standard", emoji: "✅", label: "Standard",    hint: "Balanced detail — recommended for most projects" },
  { value: "detailed", emoji: "🧠", label: "Detailed",    hint: "Comprehensive output — best for complex or regulated systems" },
];

const MAX_STORIES_OPTIONS: IntakeOutputPrefs["max_stories"][] = [10, 20, 30];

export function StepOutputMode({ data, onChange }: Props) {
  return (
    <div className="space-y-5">
      {/* Pack selection */}
      <StepCard accent title="Output Pack" hint="What kind of output do you need? Packs, not checkboxes — the system composes the right artifacts.">
        <div className="space-y-2.5">
          {PACK_OPTIONS.map(opt => {
            const active = data.pack === opt.value;
            return (
              <button
                key={opt.value}
                type="button"
                onClick={() => onChange({ ...data, pack: opt.value })}
                className="w-full flex items-start gap-3 p-4 rounded-xl border text-left transition-all"
                style={{
                  backgroundColor: active ? "var(--accent-bg)"  : "var(--card)",
                  borderColor:     active ? "var(--accent)"     : "var(--border)",
                  boxShadow:       active ? "0 0 0 1px var(--accent)" : undefined,
                }}
              >
                <span className="text-2xl mt-0.5 shrink-0">{opt.emoji}</span>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <p className="text-sm font-semibold" style={{ color: active ? "var(--accent)" : "var(--text-1)" }}>
                      {opt.label}
                    </p>
                    {opt.value === "build" && (
                      <span className="text-[10px] px-1.5 py-0.5 rounded font-medium" style={{ backgroundColor: "var(--accent-bg)", color: "var(--accent)" }}>
                        Full Output
                      </span>
                    )}
                  </div>
                  <p className="text-[12px] mt-0.5 leading-relaxed" style={{ color: "var(--text-4)" }}>
                    {opt.description}
                  </p>
                </div>
                {active && (
                  <div className="shrink-0 mt-1 w-4 h-4 rounded-full flex items-center justify-center"
                    style={{ backgroundColor: "var(--accent-solid)" }}>
                    <span className="text-[10px] text-white font-bold">✓</span>
                  </div>
                )}
              </button>
            );
          })}
        </div>
      </StepCard>

      {/* Depth */}
      <StepCard title="Output Depth">
        <FieldGroup label="Depth Level" hint="Controls how detailed each artifact is — deeper = more tokens and more time.">
          <div className="flex gap-2">
            {DEPTH_OPTIONS.map(opt => {
              const active = data.depth === opt.value;
              return (
                <button
                  key={opt.value}
                  type="button"
                  onClick={() => onChange({ ...data, depth: opt.value })}
                  className="flex-1 flex flex-col items-center gap-1 p-3 rounded-xl border transition-all"
                  style={{
                    backgroundColor: active ? "var(--accent-bg)" : "var(--card)",
                    borderColor:     active ? "var(--accent)"    : "var(--border)",
                  }}
                >
                  <span className="text-lg">{opt.emoji}</span>
                  <span className="text-xs font-semibold" style={{ color: active ? "var(--accent)" : "var(--text-1)" }}>{opt.label}</span>
                  <span className="text-[10px] text-center leading-relaxed" style={{ color: "var(--text-5)" }}>{opt.hint}</span>
                </button>
              );
            })}
          </div>
        </FieldGroup>
      </StepCard>

      {/* Max stories slider */}
      <StepCard title="Story Count Limit">
        <FieldGroup label="Maximum User Stories" hint="Caps the total stories generated. More = richer coverage, longer run time.">
          <div className="flex items-center gap-4">
            {MAX_STORIES_OPTIONS.map(n => {
              const active = data.max_stories === n;
              return (
                <button
                  key={n}
                  type="button"
                  onClick={() => onChange({ ...data, max_stories: n })}
                  className="flex flex-col items-center gap-1 px-6 py-3 rounded-xl border transition-all"
                  style={{
                    backgroundColor: active ? "var(--accent-bg)" : "var(--card)",
                    borderColor:     active ? "var(--accent)"    : "var(--border)",
                    color:           active ? "var(--accent)"    : "var(--text-2)",
                  }}
                >
                  <span className="text-xl font-bold">{n}</span>
                  <span className="text-[10px]">{n === 10 ? "Quick" : n === 20 ? "Standard" : "Detailed"}</span>
                </button>
              );
            })}
          </div>
        </FieldGroup>
      </StepCard>
    </div>
  );
}
