# Phase 4 — Technical Layer (Section C): Step-by-Step Implementation Guide

> **Date**: March 2, 2026  
> **Branch**: `maf`  
> **Target app**: `apps/ui` (Next.js 16, React 19, Tailwind v4)  
> **Prerequisite**: Phase 1 + 2 + 3 complete, `tsc --noEmit` clean  
> **Reference**: `docs/ui/BLUEPRINT-EXPERIENCE-IMPLEMENTATION.md` § 7

---

## Overview

Phase 4 replaces the `technical` `PlaceholderPanel` in `BlueprintClient.tsx` with a real interactive **Technical Panel** showing:

- **Architecture Notes** — high-level architecture decisions from the LeadDev agent
- **API Endpoints** — all REST endpoints with method badge, path, purpose, authz, request/response schemas
- **Data Models** — entity definitions rendered as pseudo-Python class blocks with field table + relations
- **UI Contracts** — screen → API call → audit event mapping
- **NFR Controls** — non-functional requirements grouped by category with icons
- **Dev Tasks** — implementation task list with dependencies + linked stories
- **Deployment Notes** — infrastructure notes from the LeadDev agent

**Data is already loaded** — `data.devPlan` is populated from `GET /maf/debug/state/{run_id}/Compose` → `state.dev_plan` by the existing `useBlueprintData` hook. No new API calls needed.

---

## What This Phase Creates

| File | Type | Purpose |
|------|------|---------|
| `types/blueprint.ts` | Update | Fix type mismatches vs. actual backend shape |
| `components/blueprint/TechnicalPanel.tsx` | New | Main panel — composes all sub-components |
| `components/blueprint/ApiEndpointCard.tsx` | New | Single API endpoint card with method badge + schema |
| `components/blueprint/DataModelCard.tsx` | New | Data model with pseudo-Python class block |
| `components/blueprint/UIContractCard.tsx` | New | Screen → API calls → audit events mapping |
| `components/blueprint/NfrControlList.tsx` | New | NFR controls with category icons |
| `app/run/[id]/BlueprintClient.tsx` | Update | Import + wire `TechnicalPanel` for `case "technical"` |

---

## Step 4.1 — Fix TypeScript Types

> **Critical first step.** The current `blueprint.ts` types were written before inspecting the actual backend `contracts.py`. Several fields differ from the real Pydantic models. Fix them now so all Phase 4 components compile cleanly.

**File**: `apps/ui/src/types/blueprint.ts`

### 4.1a — Fix `DataField` → `DataModelField`

The backend model is `DataModelField`, not `DataField`. It has no `pii` field, and `constraints` is just `string[]`.

```typescript
// REMOVE old DataField
export interface DataField {
  name: string;
  type: string;
  constraints: string[];
  pii: boolean;
}

// REPLACE with exact match to maf/state/contracts.py DataModelField
export interface DataModelField {
  name: string;
  type: string;                // default "string"
  constraints: string[];       // e.g. ["NOT NULL", "UNIQUE", "FK→Patient"]
}
```

### 4.1b — Fix `DataModelRelation` (new interface)

The backend `DataModelEntity.relations` is `list[DataModelRelation]` (objects), not `string[]`.

```typescript
// ADD new interface (does not exist yet in blueprint.ts)
export interface DataModelRelation {
  target: string;              // Target model name
  type: string;                // "many-to-one" | "one-to-many" | "many-to-many"
  foreign_key: string | null;
}
```

### 4.1c — Fix `DataModelEntity`

Backend has `key_fields: list[str]` and no `storage` field. Relations are objects, not strings.

```typescript
// BEFORE
export interface DataModelEntity {
  name: string;
  fields: DataField[];
  relations: string[];
  storage: string;
}

// AFTER — exact match to maf/state/contracts.py DataModelEntity
export interface DataModelEntity {
  name: string;
  key_fields: string[];                  // primary key field names
  fields: DataModelField[];              // was DataField[]
  relations: DataModelRelation[];        // was string[]
}
```

### 4.1d — Fix `UIContract`

Backend uses `audit_events_emitted` (not `audit_events`) and adds `permissions_required`.

```typescript
// BEFORE
export interface UIContract {
  screen_name: string;
  derived_from_story_ids: string[];
  api_calls: Array<{ method: string; path: string }>;
  audit_events: string[];
}

// AFTER — exact match to maf/state/contracts.py UIContract
export interface UIContract {
  screen_name: string;
  derived_from_story_ids: string[];
  api_calls: Array<{ method: string; path: string; purpose?: string }>;
  permissions_required: string[];        // ADDED
  audit_events_emitted: string[];        // was audit_events
}
```

### 4.1e — Fix `DevPlan`

Backend adds `non_functional_plan` and `error_envelope` which are not in the current TS type.

```typescript
// BEFORE
export interface DevPlan {
  architecture_notes: string[];
  api_endpoints: ApiEndpoint[];
  data_models: DataModelEntity[];
  ui_contracts: UIContract[];
  nfr_controls: NfrControl[];
  tasks: DevTask[];
  deployment_notes: string[];
}

// AFTER — adds missing backend fields
export interface DevPlan {
  architecture_notes: string[];
  api_endpoints: ApiEndpoint[];
  data_models: DataModelEntity[];
  tasks: DevTask[];
  non_functional_plan: string[];         // ADDED — high-level NFR prose notes
  nfr_controls: NfrControl[];
  ui_contracts: UIContract[];
  error_envelope: Record<string, unknown>;  // ADDED — standard error response template
  deployment_notes: string[];
}
```

---

## Step 4.2 — Create `ApiEndpointCard.tsx`

**File**: `apps/ui/src/components/blueprint/ApiEndpointCard.tsx`

Renders a single `ApiEndpoint` with:
- Colored method badge (GET=blue, POST=green, PUT=amber, PATCH=orange, DELETE=red)
- Path in monospace
- Purpose, authz pill, collapsible request/response schema tables

```tsx
"use client";

import { useState } from "react";
import { ChevronDown, ChevronRight, Lock } from "lucide-react";
import type { ApiEndpoint } from "@/types/blueprint";

const METHOD_COLORS: Record<string, string> = {
  GET:    "bg-sky-500/20 text-sky-300 border border-sky-500/30",
  POST:   "bg-emerald-500/20 text-emerald-300 border border-emerald-500/30",
  PUT:    "bg-amber-500/20 text-amber-300 border border-amber-500/30",
  PATCH:  "bg-orange-500/20 text-orange-300 border border-orange-500/30",
  DELETE: "bg-red-500/20 text-red-300 border border-red-500/30",
};

export function ApiEndpointCard({ endpoint }: { endpoint: ApiEndpoint }) {
  const [open, setOpen] = useState(false);
  const methodColor = METHOD_COLORS[endpoint.method.toUpperCase()] ?? METHOD_COLORS.GET;

  const reqEntries = Object.entries(endpoint.request_schema ?? {});
  const resEntries = Object.entries(endpoint.response_schema ?? {});

  return (
    <div className="rounded-lg border border-slate-700/50 bg-slate-800/40 overflow-hidden">
      {/* Header — always visible */}
      <button
        onClick={() => setOpen((o) => !o)}
        className="w-full flex items-center gap-3 px-4 py-3 text-left hover:bg-slate-700/30 transition-colors"
      >
        <span className={`shrink-0 rounded px-2 py-0.5 text-xs font-bold font-mono ${methodColor}`}>
          {endpoint.method.toUpperCase()}
        </span>
        <span className="font-mono text-sm text-slate-200 flex-1 truncate">{endpoint.path}</span>
        {(endpoint.authz ?? []).length > 0 && (
          <Lock className="shrink-0 h-3.5 w-3.5 text-amber-400" />
        )}
        {open ? (
          <ChevronDown className="shrink-0 h-4 w-4 text-slate-500" />
        ) : (
          <ChevronRight className="shrink-0 h-4 w-4 text-slate-500" />
        )}
      </button>

      {/* Purpose line */}
      {endpoint.purpose && (
        <p className="px-4 pb-2 text-xs text-slate-400 leading-relaxed">{endpoint.purpose}</p>
      )}

      {/* Expanded detail */}
      {open && (
        <div className="border-t border-slate-700/50 px-4 py-3 space-y-3">
          {/* Auth roles */}
          {(endpoint.authz ?? []).length > 0 && (
            <div className="flex flex-wrap gap-1.5 items-center">
              <span className="text-xs text-slate-500 mr-1">Auth:</span>
              {endpoint.authz.map((role) => (
                <span
                  key={role}
                  className="rounded px-1.5 py-0.5 text-xs font-medium bg-amber-500/15 text-amber-300 border border-amber-500/25"
                >
                  {role}
                </span>
              ))}
            </div>
          )}

          {/* Request schema */}
          {reqEntries.length > 0 && (
            <div>
              <p className="text-xs font-semibold text-slate-400 mb-1.5">Request</p>
              <div className="rounded bg-slate-900/60 border border-slate-700/40 overflow-hidden">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="border-b border-slate-700/40">
                      <th className="px-3 py-1.5 text-left text-slate-500 font-medium">field</th>
                      <th className="px-3 py-1.5 text-left text-slate-500 font-medium">type</th>
                    </tr>
                  </thead>
                  <tbody>
                    {reqEntries.map(([field, type]) => (
                      <tr key={field} className="border-b border-slate-800/60 last:border-0">
                        <td className="px-3 py-1.5 font-mono text-slate-300">{field}</td>
                        <td className="px-3 py-1.5 font-mono text-violet-400">{type}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Response schema */}
          {resEntries.length > 0 && (
            <div>
              <p className="text-xs font-semibold text-slate-400 mb-1.5">Response</p>
              <div className="rounded bg-slate-900/60 border border-slate-700/40 overflow-hidden">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="border-b border-slate-700/40">
                      <th className="px-3 py-1.5 text-left text-slate-500 font-medium">field</th>
                      <th className="px-3 py-1.5 text-left text-slate-500 font-medium">type</th>
                    </tr>
                  </thead>
                  <tbody>
                    {resEntries.map(([field, type]) => (
                      <tr key={field} className="border-b border-slate-800/60 last:border-0">
                        <td className="px-3 py-1.5 font-mono text-slate-300">{field}</td>
                        <td className="px-3 py-1.5 font-mono text-emerald-400">{type}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
```

---

## Step 4.3 — Create `DataModelCard.tsx`

**File**: `apps/ui/src/components/blueprint/DataModelCard.tsx`

Renders a `DataModelEntity` as:
- Pseudo-Python class block (using `key_fields` + `fields`)
- PII warning on fields with `constraints` containing `"PII"` or `"ENCRYPTED"`
- Relations list with arrow notation

```tsx
"use client";

import { useState } from "react";
import { DatabaseZap, ChevronDown, ChevronRight } from "lucide-react";
import type { DataModelEntity } from "@/types/blueprint";

export function DataModelCard({ model }: { model: DataModelEntity }) {
  const [open, setOpen] = useState(false);

  // Build pseudo-Python class lines from fields
  const classLines: string[] = [
    `class ${model.name}(Base):`,
    `    __tablename__ = "${model.name.toLowerCase()}"`,
    `    `,
  ];

  for (const field of (model.fields ?? [])) {
    const isPii = field.constraints?.some((c) =>
      /pii|encrypted|hashed/i.test(c)
    );
    const constraintNote = field.constraints?.length
      ? `  # ${field.constraints.join(", ")}`
      : "";
    const piiNote = isPii ? "  ⚠ PII" : "";
    classLines.push(
      `    ${field.name} = Column(${field.type}${constraintNote}${piiNote})`
    );
  }

  return (
    <div className="rounded-lg border border-slate-700/50 bg-slate-800/40 overflow-hidden">
      {/* Header */}
      <button
        onClick={() => setOpen((o) => !o)}
        className="w-full flex items-center gap-3 px-4 py-3 text-left hover:bg-slate-700/30 transition-colors"
      >
        <DatabaseZap className="shrink-0 h-4 w-4 text-violet-400" />
        <span className="font-semibold text-sm text-slate-200 flex-1">{model.name}</span>
        {(model.key_fields ?? []).map((kf) => (
          <span key={kf} className="rounded px-1.5 py-0.5 text-xs font-mono bg-violet-500/15 text-violet-300 border border-violet-500/25">
            PK: {kf}
          </span>
        ))}
        <span className="text-xs text-slate-500">{(model.fields ?? []).length} fields</span>
        {open ? (
          <ChevronDown className="shrink-0 h-4 w-4 text-slate-500" />
        ) : (
          <ChevronRight className="shrink-0 h-4 w-4 text-slate-500" />
        )}
      </button>

      {/* Expanded: pseudo-code block + relations */}
      {open && (
        <div className="border-t border-slate-700/50 px-4 py-3 space-y-3">
          {/* Pseudo-Python code block */}
          <pre className="rounded bg-slate-950/70 border border-slate-700/40 p-3 text-xs font-mono text-slate-300 overflow-x-auto leading-relaxed">
            {classLines.join("\n")}
          </pre>

          {/* Relations */}
          {(model.relations ?? []).length > 0 && (
            <div>
              <p className="text-xs font-semibold text-slate-400 mb-1.5">Relations</p>
              <ul className="space-y-1">
                {model.relations.map((rel, i) => (
                  <li key={i} className="flex items-center gap-2 text-xs text-slate-400">
                    <span className="font-mono text-violet-400">{model.name}</span>
                    <span className="text-slate-600">→</span>
                    <span className="font-mono text-slate-300">{rel.target}</span>
                    <span className="text-slate-600">({rel.type})</span>
                    {rel.foreign_key && (
                      <span className="text-slate-500 font-mono">FK: {rel.foreign_key}</span>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
```

---

## Step 4.4 — Create `UIContractCard.tsx`

**File**: `apps/ui/src/components/blueprint/UIContractCard.tsx`

Renders a `UIContract` mapping screen → API calls → audit events → permissions.

```tsx
"use client";

import { Monitor, Radio, ShieldCheck } from "lucide-react";
import type { UIContract } from "@/types/blueprint";

const METHOD_COLORS: Record<string, string> = {
  GET:    "bg-sky-500/20 text-sky-300",
  POST:   "bg-emerald-500/20 text-emerald-300",
  PUT:    "bg-amber-500/20 text-amber-300",
  PATCH:  "bg-orange-500/20 text-orange-300",
  DELETE: "bg-red-500/20 text-red-300",
};

export function UIContractCard({ contract }: { contract: UIContract }) {
  const apiCalls = contract.api_calls ?? [];
  const auditEvents = contract.audit_events_emitted ?? [];
  const permissions = contract.permissions_required ?? [];

  return (
    <div className="rounded-lg border border-slate-700/50 bg-slate-800/40 px-4 py-3 space-y-3">
      {/* Screen header */}
      <div className="flex items-center gap-2">
        <Monitor className="h-4 w-4 text-sky-400 shrink-0" />
        <span className="font-semibold text-sm text-slate-200">{contract.screen_name}</span>
        {(contract.derived_from_story_ids ?? []).length > 0 && (
          <span className="text-xs text-slate-500">
            ({contract.derived_from_story_ids.join(", ")})
          </span>
        )}
      </div>

      {/* API calls */}
      {apiCalls.length > 0 && (
        <div className="space-y-1">
          <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide">API Calls</p>
          {apiCalls.map((call, i) => {
            const color = METHOD_COLORS[call.method?.toUpperCase()] ?? METHOD_COLORS.GET;
            return (
              <div key={i} className="flex items-center gap-2 text-xs">
                <span className={`rounded px-1.5 py-0.5 text-xs font-bold font-mono ${color}`}>
                  {call.method?.toUpperCase()}
                </span>
                <span className="font-mono text-slate-300">{call.path}</span>
                {call.purpose && (
                  <span className="text-slate-500 truncate">{call.purpose}</span>
                )}
              </div>
            );
          })}
        </div>
      )}

      {/* Permissions */}
      {permissions.length > 0 && (
        <div className="flex flex-wrap gap-1.5 items-center">
          <ShieldCheck className="h-3.5 w-3.5 text-amber-400" />
          {permissions.map((p) => (
            <span key={p} className="rounded px-1.5 py-0.5 text-xs bg-amber-500/15 text-amber-300 border border-amber-500/25 font-mono">
              {p}
            </span>
          ))}
        </div>
      )}

      {/* Audit events */}
      {auditEvents.length > 0 && (
        <div className="space-y-1">
          <div className="flex items-center gap-1.5">
            <Radio className="h-3.5 w-3.5 text-teal-400" />
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide">Audit Events</p>
          </div>
          <ul className="space-y-0.5">
            {auditEvents.map((evt, i) => (
              <li key={i} className="text-xs font-mono text-teal-400">• {evt}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
```

---

## Step 4.5 — Create `NfrControlList.tsx`

**File**: `apps/ui/src/components/blueprint/NfrControlList.tsx`

Renders all `NfrControl[]` grouped by category with a matching icon.

```tsx
"use client";

import {
  ShieldCheck,
  Zap,
  ClipboardList,
  AlertTriangle,
  Settings,
  FileText,
} from "lucide-react";
import type { NfrControl } from "@/types/blueprint";

const CATEGORY_META: Record<string, { icon: React.ReactNode; color: string; label: string }> = {
  security:      { icon: <ShieldCheck className="h-4 w-4" />, color: "text-red-400",    label: "Security" },
  performance:   { icon: <Zap className="h-4 w-4" />,          color: "text-amber-400",  label: "Performance" },
  audit:         { icon: <ClipboardList className="h-4 w-4" />, color: "text-teal-400",  label: "Audit" },
  error_handling:{ icon: <AlertTriangle className="h-4 w-4" />, color: "text-orange-400", label: "Error Handling" },
  scalability:   { icon: <Settings className="h-4 w-4" />,      color: "text-violet-400", label: "Scalability" },
  compliance:    { icon: <FileText className="h-4 w-4" />,       color: "text-sky-400",   label: "Compliance" },
};

function getNfrMeta(category: string) {
  return (
    CATEGORY_META[category.toLowerCase()] ?? {
      icon: <Settings className="h-4 w-4" />,
      color: "text-slate-400",
      label: category,
    }
  );
}

export function NfrControlList({ controls }: { controls: NfrControl[] }) {
  if (!controls?.length) return null;

  return (
    <div className="space-y-3">
      {controls.map((nfr, i) => {
        const meta = getNfrMeta(nfr.category);
        return (
          <div
            key={i}
            className="rounded-lg border border-slate-700/50 bg-slate-800/40 px-4 py-3 space-y-2"
          >
            {/* Category header */}
            <div className={`flex items-center gap-2 ${meta.color}`}>
              {meta.icon}
              <span className="font-semibold text-sm">{meta.label}</span>
            </div>

            {/* Requirement statement */}
            <p className="text-xs text-slate-300 leading-relaxed">{nfr.requirement}</p>

            {/* Control list */}
            {(nfr.controls ?? []).length > 0 && (
              <ul className="space-y-0.5 pt-0.5">
                {nfr.controls.map((ctrl, j) => (
                  <li key={j} className="text-xs text-slate-400 flex gap-1.5">
                    <span className={`mt-0.5 shrink-0 ${meta.color}`}>•</span>
                    <span>{ctrl}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        );
      })}
    </div>
  );
}
```

---

## Step 4.6 — Create `TechnicalPanel.tsx`

**File**: `apps/ui/src/components/blueprint/TechnicalPanel.tsx`

Main panel composing all four sub-components. Sections rendered in order:
1. Architecture Notes banner (if any)
2. API Endpoints section (collapsible list)
3. Data Models section
4. UI Contracts section
5. NFR Controls section
6. Dev Tasks section (simple table)
7. Deployment Notes footer (if any)

```tsx
"use client";

import { useState } from "react";
import {
  Code2,
  Database,
  Monitor,
  ShieldCheck,
  ClipboardList,
  Rocket,
  ChevronDown,
  ChevronRight,
  Info,
} from "lucide-react";
import type { DevPlan } from "@/types/blueprint";
import { ApiEndpointCard } from "./ApiEndpointCard";
import { DataModelCard } from "./DataModelCard";
import { UIContractCard } from "./UIContractCard";
import { NfrControlList } from "./NfrControlList";

interface Props {
  devPlan: DevPlan;
}

function SectionHeader({
  icon,
  title,
  count,
  open,
  onToggle,
}: {
  icon: React.ReactNode;
  title: string;
  count?: number;
  open: boolean;
  onToggle: () => void;
}) {
  return (
    <button
      onClick={onToggle}
      className="w-full flex items-center gap-2 text-left py-2 group"
    >
      <span className="text-slate-400 group-hover:text-slate-300 transition-colors">{icon}</span>
      <span className="font-semibold text-slate-200 text-sm flex-1">{title}</span>
      {count !== undefined && (
        <span className="rounded-full bg-slate-700 text-slate-400 text-xs px-2 py-0.5">
          {count}
        </span>
      )}
      {open ? (
        <ChevronDown className="h-4 w-4 text-slate-500" />
      ) : (
        <ChevronRight className="h-4 w-4 text-slate-500" />
      )}
    </button>
  );
}

export function TechnicalPanel({ devPlan }: Props) {
  const [openSections, setOpenSections] = useState<Record<string, boolean>>({
    api: true,
    models: true,
    contracts: false,
    nfr: true,
    tasks: false,
    deploy: false,
  });

  const toggle = (key: string) =>
    setOpenSections((prev) => ({ ...prev, [key]: !prev[key] }));

  const endpoints = devPlan.api_endpoints ?? [];
  const models = devPlan.data_models ?? [];
  const contracts = devPlan.ui_contracts ?? [];
  const nfrs = devPlan.nfr_controls ?? [];
  const tasks = devPlan.tasks ?? [];
  const archNotes = devPlan.architecture_notes ?? [];
  const deployNotes = devPlan.deployment_notes ?? [];

  return (
    <div className="h-full overflow-y-auto px-6 py-5 space-y-6">
      {/* Panel header */}
      <div className="flex items-center gap-3">
        <Code2 className="h-5 w-5 text-violet-400 shrink-0" />
        <div>
          <h2 className="text-base font-bold text-slate-100">Technical Specifications</h2>
          <p className="text-xs text-slate-500">
            {endpoints.length} endpoints · {models.length} models · {tasks.length} tasks
          </p>
        </div>
      </div>

      {/* Architecture Notes */}
      {archNotes.length > 0 && (
        <div className="rounded-lg border border-sky-500/20 bg-sky-500/5 px-4 py-3 space-y-1.5">
          <div className="flex items-center gap-2 text-sky-400">
            <Info className="h-4 w-4" />
            <span className="text-xs font-semibold uppercase tracking-wide">Architecture Notes</span>
          </div>
          <ul className="space-y-1">
            {archNotes.map((note, i) => (
              <li key={i} className="text-xs text-sky-300/80 leading-relaxed">• {note}</li>
            ))}
          </ul>
        </div>
      )}

      {/* API Endpoints */}
      <div>
        <SectionHeader
          icon={<Code2 className="h-4 w-4" />}
          title="API Endpoints"
          count={endpoints.length}
          open={openSections.api}
          onToggle={() => toggle("api")}
        />
        {openSections.api && (
          <div className="mt-2 space-y-2">
            {endpoints.length === 0 ? (
              <p className="text-xs text-slate-500 py-2">No endpoints defined.</p>
            ) : (
              endpoints.map((ep, i) => <ApiEndpointCard key={i} endpoint={ep} />)
            )}
          </div>
        )}
      </div>

      <div className="border-t border-slate-800" />

      {/* Data Models */}
      <div>
        <SectionHeader
          icon={<Database className="h-4 w-4" />}
          title="Data Models"
          count={models.length}
          open={openSections.models}
          onToggle={() => toggle("models")}
        />
        {openSections.models && (
          <div className="mt-2 space-y-2">
            {models.length === 0 ? (
              <p className="text-xs text-slate-500 py-2">No data models defined.</p>
            ) : (
              models.map((m, i) => <DataModelCard key={i} model={m} />)
            )}
          </div>
        )}
      </div>

      <div className="border-t border-slate-800" />

      {/* UI Contracts */}
      <div>
        <SectionHeader
          icon={<Monitor className="h-4 w-4" />}
          title="UI Contracts"
          count={contracts.length}
          open={openSections.contracts}
          onToggle={() => toggle("contracts")}
        />
        {openSections.contracts && (
          <div className="mt-2 space-y-2">
            {contracts.length === 0 ? (
              <p className="text-xs text-slate-500 py-2">No UI contracts defined.</p>
            ) : (
              contracts.map((c, i) => <UIContractCard key={i} contract={c} />)
            )}
          </div>
        )}
      </div>

      <div className="border-t border-slate-800" />

      {/* NFR Controls */}
      <div>
        <SectionHeader
          icon={<ShieldCheck className="h-4 w-4" />}
          title="NFR Controls"
          count={nfrs.length}
          open={openSections.nfr}
          onToggle={() => toggle("nfr")}
        />
        {openSections.nfr && (
          <div className="mt-2">
            {nfrs.length === 0 ? (
              <p className="text-xs text-slate-500 py-2">No NFR controls defined.</p>
            ) : (
              <NfrControlList controls={nfrs} />
            )}
          </div>
        )}
      </div>

      <div className="border-t border-slate-800" />

      {/* Dev Tasks */}
      <div>
        <SectionHeader
          icon={<ClipboardList className="h-4 w-4" />}
          title="Dev Tasks"
          count={tasks.length}
          open={openSections.tasks}
          onToggle={() => toggle("tasks")}
        />
        {openSections.tasks && (
          <div className="mt-2">
            {tasks.length === 0 ? (
              <p className="text-xs text-slate-500 py-2">No tasks defined.</p>
            ) : (
              <div className="rounded-lg border border-slate-700/50 bg-slate-800/30 overflow-hidden">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="border-b border-slate-700/50 bg-slate-800/60">
                      <th className="px-3 py-2 text-left text-slate-500 font-medium">ID</th>
                      <th className="px-3 py-2 text-left text-slate-500 font-medium">Title</th>
                      <th className="px-3 py-2 text-left text-slate-500 font-medium">Category</th>
                      <th className="px-3 py-2 text-left text-slate-500 font-medium">Stories</th>
                      <th className="px-3 py-2 text-left text-slate-500 font-medium">Deps</th>
                    </tr>
                  </thead>
                  <tbody>
                    {tasks.map((task) => (
                      <tr key={task.id} className="border-b border-slate-800/60 last:border-0 hover:bg-slate-700/20">
                        <td className="px-3 py-2 font-mono text-violet-400">{task.id}</td>
                        <td className="px-3 py-2 text-slate-300">{task.title}</td>
                        <td className="px-3 py-2">
                          <span className="rounded px-1.5 py-0.5 bg-slate-700 text-slate-400">
                            {task.category}
                          </span>
                        </td>
                        <td className="px-3 py-2 text-slate-500 font-mono">
                          {(task.story_ids ?? []).join(", ") || "—"}
                        </td>
                        <td className="px-3 py-2 text-slate-500 font-mono">
                          {(task.depends_on ?? []).join(", ") || "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Deployment Notes */}
      {deployNotes.length > 0 && (
        <>
          <div className="border-t border-slate-800" />
          <div>
            <SectionHeader
              icon={<Rocket className="h-4 w-4" />}
              title="Deployment Notes"
              count={deployNotes.length}
              open={openSections.deploy}
              onToggle={() => toggle("deploy")}
            />
            {openSections.deploy && (
              <ul className="mt-2 space-y-1">
                {deployNotes.map((note, i) => (
                  <li key={i} className="text-xs text-slate-400 flex gap-1.5">
                    <Rocket className="h-3 w-3 mt-0.5 shrink-0 text-slate-600" />
                    {note}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </>
      )}

      {/* Bottom padding */}
      <div className="h-8" />
    </div>
  );
}
```

---

## Step 4.7 — Wire `TechnicalPanel` into `BlueprintClient.tsx`

**File**: `apps/ui/src/app/run/[id]/BlueprintClient.tsx`

### 4.7a — Add import

```typescript
// Add after the UIUXPanel import line:
import { TechnicalPanel } from "@/components/blueprint/TechnicalPanel";
```

### 4.7b — Replace the `case "technical"` block

```typescript
// BEFORE
case "technical":
  // Phase 4 replaces this with <TechnicalPanel />
  return (
    <PlaceholderPanel
      moduleId="technical"
      count={data!.devPlan?.api_endpoints?.length}
    />
  );

// AFTER
case "technical":
  return data!.devPlan ? (
    <TechnicalPanel devPlan={data!.devPlan} />
  ) : (
    <PlaceholderPanel
      moduleId="technical"
      count={data!.devPlan?.api_endpoints?.length}
    />
  );
```

---

## Step 4.8 — Verify with `tsc --noEmit`

Run from `apps/ui`:

```powershell
cd apps/ui
.\node_modules\.bin\tsc.cmd --noEmit 2>&1 | Select-Object -First 40
```

**Expected**: zero output (zero errors).

### Common errors and fixes

| Error | Cause | Fix |
|-------|-------|-----|
| `Property 'pii' does not exist on type 'DataModelField'` | Old `DataField` type still used somewhere | Check Step 4.1a — rename `DataField` → `DataModelField` everywhere |
| `Property 'audit_events' does not exist on type 'UIContract'` | Old field name | Check Step 4.1d — rename to `audit_events_emitted` |
| `Type 'string[]' is not assignable to type 'DataModelRelation[]'` | Old `relations: string[]` | Check Step 4.1b + 4.1c — add `DataModelRelation` interface and update `DataModelEntity` |
| `Property 'storage' does not exist on type 'DataModelEntity'` | Old field removed from backend | Remove `storage` usages — check Step 4.1c |
| `Parameter 'rel' implicitly has 'any' type` | `model.relations.map(rel => ...)` loses type | Add explicit `: DataModelRelation` type annotation on the `rel` parameter |

---

## Verification Checklist

After completing all 8 steps:

- [ ] `tsc --noEmit` → zero errors
- [ ] Navigate to a run page → click **API & Technical** in sidebar
- [ ] `TechnicalPanel` renders (not `PlaceholderPanel`)
- [ ] Architecture notes banner visible (if run has any)
- [ ] API Endpoints section: method badge colors correct (GET=blue, POST=green, DELETE=red)
- [ ] Click an endpoint → expands with auth roles + request/response schema tables
- [ ] Data Models section: pseudo-`class` block renders in monospace preformatted block
- [ ] Relations list visible on models that have them
- [ ] UI Contracts section: screen name, method+path pills, audit events
- [ ] NFR Controls: icon matches category (🔐 security, ⚡ performance, 📋 audit)
- [ ] Dev Tasks table: task ID in violet monospace, category badge, story IDs shown
- [ ] Sections collapse/expand independently
- [ ] If `devPlan` is `null`, `PlaceholderPanel` renders instead (no crash)

---

## File Map After Phase 4

```
apps/ui/src/components/blueprint/
├── BlueprintHeader.tsx        ✅ Phase 1
├── BlueprintSidebar.tsx       ✅ Phase 1
├── BlueprintSkeleton.tsx      ✅ Phase 1
├── PlaceholderPanel.tsx       ✅ Phase 1
├── StoryFilter.tsx            ✅ Phase 2
├── StoryDetail.tsx            ✅ Phase 2
├── StoryRow.tsx               ✅ Phase 2
├── StoryTable.tsx             ✅ Phase 2
├── InfoArchitecture.tsx       ✅ Phase 3
├── WireframeBlock.tsx         ✅ Phase 3
├── DesignTokens.tsx           ✅ Phase 3
├── ScreenCard.tsx             ✅ Phase 3
├── UIUXPanel.tsx              ✅ Phase 3
├── ApiEndpointCard.tsx        ← Phase 4 (this phase)
├── DataModelCard.tsx          ← Phase 4 (this phase)
├── UIContractCard.tsx         ← Phase 4 (this phase)
├── NfrControlList.tsx         ← Phase 4 (this phase)
└── TechnicalPanel.tsx         ← Phase 4 (this phase)
```
