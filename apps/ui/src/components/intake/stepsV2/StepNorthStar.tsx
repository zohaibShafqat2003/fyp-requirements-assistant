"use client";
// Step 1 — North Star (Primary Objective)

import { useEffect, useMemo, useState } from "react";
import { ChevronDown } from "lucide-react";
import type { NorthStar } from "@/lib/contracts/intakeSchemaV2";
import { StepCard, FieldGroup } from "../ui/StepCard";

const REGION_OPTIONS: { value: string; label: string }[] = [
  { value: "pakistan",    label: "Pakistan"      },
  { value: "usa",         label: "United States" },
  { value: "uk_eu",       label: "UK / EU"       },
  { value: "middle_east", label: "Middle East"   },
  { value: "other",       label: "Other"         },
];

interface Props {
  data:     NorthStar;
  onChange: (patch: Partial<NorthStar>) => void;
}

export function StepNorthStar({ data, onChange }: Props) {
  const [objectiveIdle, setObjectiveIdle] = useState(false);

  const objLen        = data.primary_objective.length;
  const objMinTarget  = 30;
  const objFillPct    = Math.min(100, Math.round((objLen / objMinTarget) * 100));
  const objColor      = objLen === 0 ? "var(--bar-track)" : objLen < objMinTarget ? "var(--warning)" : "var(--success)";

  useEffect(() => {
    setObjectiveIdle(false);
    const timer = setTimeout(() => setObjectiveIdle(true), 700);
    return () => clearTimeout(timer);
  }, [data.primary_objective]);

  const objectiveHints = useMemo(() => {
    const hints: string[] = [];
    const text = data.primary_objective.trim();
    if (!text) return hints;

    const implHeavyPattern = /(react|next\.?js|node\.?js|postgres|mongodb|microservice|api endpoint|docker|kubernetes|redis|fastapi|tailwind)/i;
    const measurablePattern = /(\d|%|ms|seconds?|minutes?|uptime|sla|kpi|target)/i;

    if (text.length < 35) {
      hints.push("Objective looks short. Add expected outcome and business impact.");
    }
    if (implHeavyPattern.test(text)) {
      hints.push("Objective sounds implementation-heavy. Focus on business outcome, not stack choices.");
    }
    if (!measurablePattern.test(text)) {
      hints.push("No measurable target detected. Add a KPI/target in the objective.");
    }
    return hints;
  }, [data.primary_objective]);

  return (
    <div className="space-y-5">
      <StepCard
        accent
        title="North Star — Primary Objective"
        hint="What is this system fundamentally trying to achieve? This drives every architecture decision downstream."
      >
        <FieldGroup label="Project Name" required>
          <input
            type="text"
            value={data.project_name}
            onChange={e => onChange({ project_name: e.target.value })}
            placeholder="e.g. HMIS — Hospital Management Information System"
            className="w-full rounded-xl px-4 py-3 text-sm bg-card border border-white/10 hover:border-white/20 placeholder:text-text-5 text-text-1 focus:outline-none focus:border-blue-500/50 focus:ring-2 focus:ring-blue-500/20 transition-all shadow-inner"
          />
        </FieldGroup>

        <FieldGroup
          label="Primary Objective"
          required
          hint="Describe the core purpose in 1–3 sentences. Avoid implementation details."
        >
          <textarea
            value={data.primary_objective}
            onChange={e => onChange({ primary_objective: e.target.value })}
            placeholder="e.g. Enable clinic staff to manage patient records, appointments, and prescriptions digitally — eliminating paper-based inefficiencies and improving care coordination."
            className="w-full rounded-xl px-4 py-3 text-sm bg-card border border-white/10 hover:border-white/20 placeholder:text-text-5 text-text-1 focus:outline-none focus:border-blue-500/50 focus:ring-2 focus:ring-blue-500/20 transition-all shadow-inner resize-none min-h-[100px]"
          />
          {/* Character progress bar */}
          <div className="flex items-center gap-2 mt-1">
            <div className="flex-1 h-1 rounded-full overflow-hidden bg-bar-track">
              <div
                className="h-full rounded-full transition-all duration-300"
                style={{ width: `${objFillPct}%`, backgroundColor: objColor }}
              />
            </div>
            <span className={`text-[11px] tabular-nums shrink-0 ${objLen < objMinTarget && objLen > 0 ? "text-warning" : "text-text-5"}`}>
              {objLen} {objLen < objMinTarget && objLen > 0 ? `/ ${objMinTarget} min` : "chars"}
            </span>
          </div>
          {objectiveIdle && objectiveHints.length > 0 && (
            <div className="mt-2 rounded-lg border border-warning/25 bg-warning-bg/20 px-3 py-2 space-y-1">
              {objectiveHints.map((hint) => (
                <p key={hint} className="text-[11px] leading-relaxed text-warning">{hint}</p>
              ))}
            </div>
          )}
        </FieldGroup>

      </StepCard>

      <StepCard title="Region" hint="Deployment region determines compliance defaults.">
        <FieldGroup label="Deployment Region" hint="Controls compliance reminder defaults in the Architectural Consequences panel.">
          {/* Custom select with chevron icon overlay */}
          <div className="relative">
            <select
              value={data.region ?? ""}
              onChange={e => onChange({ region: (e.target.value as NorthStar["region"]) || undefined })}
              className="w-full rounded-xl px-4 py-3 text-sm appearance-none pr-9 bg-card border border-white/10 hover:border-white/20 text-text-1 focus:outline-none focus:border-blue-500/50 focus:ring-2 focus:ring-blue-500/20 transition-all shadow-inner cursor-pointer"
              style={{ colorScheme: "dark" }}
            >
              <option value="" className="bg-card text-text-4">— Select region (optional) —</option>
              {REGION_OPTIONS.map(o => (
                <option key={o.value} value={o.value} className="bg-card text-text-1">{o.label}</option>
              ))}
            </select>
            <ChevronDown className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 w-4 h-4 text-text-4" />
          </div>
        </FieldGroup>
      </StepCard>
    </div>
  );
}
