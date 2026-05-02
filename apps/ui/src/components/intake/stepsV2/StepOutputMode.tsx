"use client";
// Step 6 — Output Mode

import { BookOpen, FileText, Layers, Zap, CheckCircle2, Brain } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import type { IntakeOutputPrefs } from "@/lib/contracts/intakeSchemaV2";
import { StepCard, FieldGroup } from "../ui/StepCard";

interface Props {
  data:     IntakeOutputPrefs;
  onChange: (patch: IntakeOutputPrefs) => void;
}

const PACK_OPTIONS: {
  value: IntakeOutputPrefs["pack"];
  Icon:  LucideIcon;
  label: string;
  badge?: string;
  description: string;
}[] = [
  {
    value:       "stories",
    Icon:        BookOpen,
    label:       "User Stories Pack",
    description: "Structured user stories with personas, flows, and acceptance criteria. Best for backlog building.",
  },
  {
    value:       "spec",
    Icon:        FileText,
    label:       "Requirements Spec Pack",
    description: "Full software requirements spec with functional, non-functional, and interface requirements. Best for documentation.",
  },
  {
    value:       "build",
    Icon:        Layers,
    label:       "Build Pack",
    badge:       "Full Output",
    description: "User stories + SRS + API contracts + data models + UI wireframes + traceability. Best for project kickoff.",
  },
];

const DEPTH_OPTIONS: {
  value: IntakeOutputPrefs["depth"];
  Icon:  LucideIcon;
  label: string;
  hint:  string;
}[] = [
  { value: "quick",    Icon: Zap,          label: "Quick Draft", hint: "Faster, shorter output — good for early exploration" },
  { value: "standard", Icon: CheckCircle2, label: "Standard",    hint: "Balanced detail — recommended for most projects"     },
  { value: "detailed", Icon: Brain,        label: "Detailed",    hint: "Comprehensive output — best for complex systems"      },
];

const MAX_STORIES_OPTIONS: IntakeOutputPrefs["max_stories"][] = [10, 20, 30, 50];

export function StepOutputMode({ data, onChange }: Props) {
  return (
    <div className="space-y-5">
      {/* Pack selection */}
      <StepCard accent title="Output Pack" hint="What kind of output do you need? Packs compose the right artifacts automatically.">
        <div className="space-y-2.5">
          {PACK_OPTIONS.map(({ value, Icon, label, badge, description }) => {
            const active = data.pack === value;
            return (
              <button
                key={value}
                type="button"
                onClick={() => onChange({ ...data, pack: value })}
                className={`w-full flex items-start gap-3.5 p-4 rounded-xl border text-left transition-all duration-150 cursor-pointer ${
                  active
                    ? "bg-accent-bg border-accent/50 ring-1 ring-accent/15"
                    : "bg-card border-border-default/40 hover:border-accent/25 hover:bg-card-hover"
                }`}
                style={active ? { boxShadow: "0 0 16px var(--btn-glow)" } : undefined}
              >
                {/* Icon box */}
                <div className={`w-9 h-9 rounded-lg shrink-0 flex items-center justify-center transition-colors ${
                  active ? "bg-accent-solid text-white" : "bg-chip text-text-4 border border-border-default/50"
                }`}>
                  <Icon className="w-4 h-4" />
                </div>

                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 mb-0.5">
                    <p className={`text-sm font-semibold ${active ? "text-accent" : "text-text-1"}`}>
                      {label}
                    </p>
                    {badge && (
                      <span className="text-sm px-1.5 py-0.5 rounded font-semibold bg-warning/10 text-warning/80 border border-warning/20">
                        {badge}
                      </span>
                    )}
                  </div>
                  <p className="text-base leading-relaxed text-text-4">
                    {description}
                  </p>
                </div>

                {active && (
                  <div className="shrink-0 mt-1 w-4 h-4 rounded-full flex items-center justify-center bg-accent-solid" style={{ boxShadow: "0 0 6px var(--btn-glow)" }}>
                    <span className="text-xs text-white font-bold">✓</span>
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
            {DEPTH_OPTIONS.map(({ value, Icon, label, hint }) => {
              const active = data.depth === value;
              return (
                <button
                  key={value}
                  type="button"
                  onClick={() => onChange({ ...data, depth: value })}
                  className={`flex-1 flex flex-col items-center gap-2 p-3 rounded-xl border transition-all cursor-pointer ${
                    active
                      ? "bg-accent-bg border-accent/50"
                      : "bg-card border-border-default/40 hover:border-accent/25 hover:bg-card-hover"
                  }`}
                  style={active ? { boxShadow: "0 0 12px var(--btn-glow)" } : undefined}
                >
                  <Icon className={`w-4 h-4 ${active ? "text-accent" : "text-text-4"}`} />
                  <span className={`text-sm font-semibold ${active ? "text-accent" : "text-text-2"}`}>{label}</span>
                  <span className="text-sm text-center leading-relaxed text-text-5">{hint}</span>
                </button>
              );
            })}
          </div>
        </FieldGroup>
      </StepCard>

      {/* Max stories */}
      <StepCard title="Story Count Limit">
        <FieldGroup label="Maximum User Stories" hint="Caps the total stories generated. More = richer coverage, longer run time.">
          <div className="flex items-center gap-3">
            {MAX_STORIES_OPTIONS.map(n => {
              const active = data.max_stories === n;
              return (
                <button
                  key={n}
                  type="button"
                  onClick={() => onChange({ ...data, max_stories: n })}
                  className={`flex-1 flex flex-col items-center gap-1 py-3 rounded-xl border transition-all cursor-pointer ${
                    active
                      ? "bg-accent-bg border-accent/50 text-accent"
                      : "bg-card border-border-default/40 text-text-3 hover:border-accent/25 hover:bg-card-hover"
                  }`}
                  style={active ? { boxShadow: "0 0 12px var(--btn-glow)" } : undefined}
                >
                  <span className={`text-2xl font-bold tabular-nums ${active ? "text-accent" : "text-text-1"}`}>{n}</span>
                  <span className="text-sm font-medium">{n === 10 ? "Quick" : n === 20 ? "Standard" : n === 30 ? "Detailed" : "Full"}</span>
                </button>
              );
            })}
          </div>
        </FieldGroup>
      </StepCard>
    </div>
  );
}
