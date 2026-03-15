"use client";
// Step 1 — North Star (Primary Objective)

import type { NorthStar } from "@/lib/contracts/intakeSchemaV2";
import { StepCard, FieldGroup } from "../ui/StepCard";

const AUDIENCE_CHIPS = ["students", "staff", "customers", "admins", "regulators", "developers", "patients", "vendors"];
const REGION_OPTIONS: { value: string; label: string }[] = [
  { value: "pakistan",    label: "Pakistan" },
  { value: "usa",         label: "United States" },
  { value: "uk_eu",       label: "UK / EU" },
  { value: "middle_east", label: "Middle East" },
  { value: "other",       label: "Other" },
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
      className="px-3 py-1 rounded-full text-xs font-medium transition-all border"
      style={{
        backgroundColor: selected ? "var(--accent-bg)"   : "var(--chip)",
        borderColor:     selected ? "var(--accent)"      : "var(--border)",
        color:           selected ? "var(--accent)"      : "var(--text-3)",
      }}
    >
      {label}
    </button>
  );
}

function toggleArr(arr: string[], val: string): string[] {
  return arr.includes(val) ? arr.filter(x => x !== val) : [...arr, val];
}

export function StepNorthStar({ data, onChange }: Props) {
  const inputCls = "w-full rounded-lg border px-3 py-2.5 text-sm transition-colors";
  const textareaCls = "w-full rounded-lg border px-3 py-2.5 text-sm transition-colors resize-none min-h-[90px]";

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
            className={inputCls}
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
            className={textareaCls}
          />
          <span className="text-[11px]" style={{ color: data.primary_objective.length < 30 ? "var(--text-5)" : "var(--text-4)" }}>
            {data.primary_objective.length} chars
            {data.primary_objective.length < 30 && data.primary_objective.length > 0 && " — be more specific"}
          </span>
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
          <select
            value={data.region ?? ""}
            onChange={e => onChange({ region: e.target.value as NorthStar["region"] || undefined })}
            className="w-full rounded-lg border px-3 py-2.5 text-sm transition-colors"
          >
            <option value="">— Select region (optional) —</option>
            {REGION_OPTIONS.map(o => (
              <option key={o.value} value={o.value}>{o.label}</option>
            ))}
          </select>
        </FieldGroup>
      </StepCard>
    </div>
  );
}

// ── Chip-input (Enter/comma to add) ──────────────────────────────────────────
function ChipInput({ values, onChange, placeholder }: {
  values: string[];
  onChange: (v: string[]) => void;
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
              className="flex items-center gap-1 pl-2.5 pr-1 py-0.5 rounded-full text-[11px] font-medium border"
              style={{ backgroundColor: "var(--chip)", borderColor: "var(--border)", color: "var(--text-2)" }}
            >
              {v}
              <button
                type="button"
                onClick={() => remove(v)}
                className="ml-0.5 rounded-full w-4 h-4 flex items-center justify-center transition-colors hover:bg-red-500/20"
                style={{ color: "var(--text-4)" }}
              >×</button>
            </span>
          ))}
        </div>
      )}
      <input
        type="text"
        placeholder={placeholder}
        className="w-full rounded-lg border px-3 py-2 text-sm transition-colors"
        onKeyDown={e => {
          if (e.key === "Enter" || e.key === ",") {
            e.preventDefault();
            add(e.currentTarget.value);
            e.currentTarget.value = "";
          }
        }}
        onBlur={e => { if (e.target.value.trim()) { add(e.target.value); e.target.value = ""; } }}
      />
      <p className="text-[11px]" style={{ color: "var(--text-5)" }}>Press Enter or comma to add each metric</p>
    </div>
  );
}
