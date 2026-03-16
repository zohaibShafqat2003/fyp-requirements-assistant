"use client";
// Step 1 — North Star (Primary Objective)

import { ChevronDown } from "lucide-react";
import type { NorthStar } from "@/lib/contracts/intakeSchemaV2";
import { StepCard, FieldGroup } from "../ui/StepCard";

const AUDIENCE_CHIPS = ["students", "staff", "customers", "admins", "regulators", "developers", "patients", "vendors"];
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

function Chip({ label, selected, onClick }: { label: string; selected: boolean; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`px-3 py-1 rounded-full text-xs font-medium transition-all border cursor-pointer ${
        selected
          ? "bg-accent-bg border-accent/60 text-accent"
          : "bg-chip border-border-default/40 text-text-3 hover:border-accent/30 hover:text-text-2"
      }`}
    >
      {label}
    </button>
  );
}

function toggleArr(arr: string[], val: string): string[] {
  return arr.includes(val) ? arr.filter(x => x !== val) : [...arr, val];
}

export function StepNorthStar({ data, onChange }: Props) {
  const objLen        = data.primary_objective.length;
  const objMinTarget  = 30;
  const objFillPct    = Math.min(100, Math.round((objLen / objMinTarget) * 100));
  const objColor      = objLen === 0 ? "var(--bar-track)" : objLen < objMinTarget ? "var(--warning)" : "var(--success)";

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
            className="w-full rounded-xl px-4 py-3 text-sm bg-card border border-border-default/40 placeholder:text-text-5 text-text-1 focus:outline-none focus:border-accent focus:ring-1 focus:ring-accent/50 transition-all shadow-inner"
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
            className="w-full rounded-xl px-4 py-3 text-sm bg-card border border-border-default/40 placeholder:text-text-5 text-text-1 focus:outline-none focus:border-accent focus:ring-1 focus:ring-accent/50 transition-all shadow-inner resize-none min-h-[100px]"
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
        </FieldGroup>
      </StepCard>

      <StepCard title="Success Metrics" hint="Optional: how will you measure success? These become acceptance criteria hints.">
        <FieldGroup label="Success Metric Tags (press Enter to add)">
          <ChipInput
            values={data.success_metrics}
            placeholder="e.g. 90% patient records digital in 3 months"
            onChange={v => onChange({ success_metrics: v })}
          />
        </FieldGroup>
      </StepCard>

      <StepCard title="Audience & Region" hint="Who uses this system? Region determines compliance defaults.">
        <FieldGroup label="Primary Audiences">
          <div className="flex flex-wrap gap-2">
            {AUDIENCE_CHIPS.map(chip => (
              <Chip
                key={chip}
                label={chip}
                selected={data.audience.includes(chip)}
                onClick={() => onChange({ audience: toggleArr(data.audience, chip) })}
              />
            ))}
          </div>
        </FieldGroup>

        <FieldGroup label="Deployment Region" hint="Controls compliance reminder defaults in the Architectural Consequences panel.">
          {/* Custom select with chevron icon overlay */}
          <div className="relative">
            <select
              value={data.region ?? ""}
              onChange={e => onChange({ region: (e.target.value as NorthStar["region"]) || undefined })}
              className="w-full rounded-lg px-3 py-2.5 text-sm appearance-none pr-9"
            >
              <option value="">— Select region (optional) —</option>
              {REGION_OPTIONS.map(o => (
                <option key={o.value} value={o.value}>{o.label}</option>
              ))}
            </select>
            <ChevronDown className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 w-4 h-4 text-text-4" />
          </div>
        </FieldGroup>
      </StepCard>
    </div>
  );
}

// ── Chip-input (Enter/comma to add) ──────────────────────────────────────────
function ChipInput({ values, onChange, placeholder }: {
  values:      string[];
  onChange:    (v: string[]) => void;
  placeholder?: string;
}) {
  function add(raw: string) {
    const val = raw.trim();
    if (val && !values.includes(val)) onChange([...values, val]);
  }
  function remove(v: string) {
    onChange(values.filter(x => x !== v));
  }

  return (
    <div className="space-y-2">
      {values.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {values.map(v => (
            <span
              key={v}
              className="flex items-center gap-1 pl-2.5 pr-1 py-0.5 rounded-full text-[11px] font-medium border bg-chip border-border-default text-text-2"
            >
              {v}
              <button
                type="button"
                onClick={() => remove(v)}
                className="ml-0.5 rounded-full w-4 h-4 flex items-center justify-center transition-colors hover:bg-danger/20 text-text-4 cursor-pointer"
              >×</button>
            </span>
          ))}
        </div>
      )}
      <input
        type="text"
        placeholder={placeholder}
        className="w-full rounded-lg px-3 py-2 text-sm"
        onKeyDown={e => {
          if (e.key === "Enter" || e.key === ",") {
            e.preventDefault();
            add(e.currentTarget.value);
            e.currentTarget.value = "";
          }
        }}
        onBlur={e => { if (e.target.value.trim()) { add(e.target.value); e.target.value = ""; } }}
      />
      <p className="text-[11px] text-text-5">Press Enter or comma to add each metric</p>
    </div>
  );
}
