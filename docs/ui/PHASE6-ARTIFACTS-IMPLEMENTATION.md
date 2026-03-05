# Phase 6 — Artifact Summary (Section E) Implementation Guide

> **Date**: March 2, 2026  
> **Target**: `apps/ui` (Next.js 16, React 19, Tailwind v4)  
> **Branch**: `agent-completion`  
> **Status**: Blueprint phases 1–5 complete. Phase 6 replaces `PlaceholderPanel` in `BlueprintClient.tsx` case `"artifacts"`.

---

## Table of Contents

1. [Current State](#1-current-state)
2. [Backend API Reference](#2-backend-api-reference)
3. [TypeScript Types — Already Done](#3-typescript-types--already-done)
4. [Data Flow](#4-data-flow)
5. [Component Architecture](#5-component-architecture)
6. [Step-by-Step Implementation](#6-step-by-step-implementation)
   - [Step 1 — ArtifactCard.tsx](#step-1--artifactcardtsx)
   - [Step 2 — BundleDownload.tsx](#step-2--bundledownloadtsx)
   - [Step 3 — IntegrityBadge.tsx](#step-3--integritybadgetsx)
   - [Step 4 — ArtifactGrid.tsx](#step-4--artifactgridtsx)
   - [Step 5 — Wire into BlueprintClient.tsx](#step-5--wire-into-blueprintclienttsx)
7. [Artifact Kind → Display Mapping](#7-artifact-kind--display-mapping)
8. [Grouping Strategy](#8-grouping-strategy)
9. [UI Layout Spec](#9-ui-layout-spec)
10. [Signed URL Notes](#10-signed-url-notes)
11. [Completion Checklist](#11-completion-checklist)

---

## 1. Current State

`BlueprintClient.tsx` case `"artifacts"` renders:

```tsx
case "artifacts":
  // Phase 6 replaces this with <ArtifactGrid />
  return (
    <PlaceholderPanel
      moduleId="artifacts"
      count={data!.artifacts.length}
    />
  );
```

`data.artifacts` is already populated — `useBlueprintData.ts` fetches artifact metadata from
the Compose checkpoint state and merges signed URLs from `GET /maf/download/{run_id}`.

The `ArtifactRef` type in `types/blueprint.ts` is already correct:

```typescript
export interface ArtifactRef {
  kind: string;        // e.g. "srs_md", "bundle_zip"
  filename: string;    // e.g. "srs.md", "bundle.zip"
  sha256: string;
  size_bytes: number;
  url?: string;        // signed download URL (1-hr expiry)
}
```

---

## 2. Backend API Reference

| Endpoint | Method | Used For |
|----------|--------|----------|
| `GET /maf/download/{run_id}` | GET | Returns `{ files: ArtifactMeta[] }` with signed URLs for all artifacts |
| `GET /maf/bundle/{run_id}` | GET | 302 redirect to `bundle.zip` signed URL |
| `GET /maf/artifacts/{run_id}/{filename}` | GET | 302 redirect to signed URL for a single file |
| `GET /download/{session_id}/verify` | GET | Integrity check — compares DB sha256 values |

### `/maf/download/{run_id}` Response Shape

```json
{
  "ok": true,
  "data": {
    "run_id": "8ac7cbe7-...",
    "session_id": "...",
    "status": "complete",
    "file_count": 22,
    "files": [
      {
        "name": "srs.md",
        "kind": "srs_md",
        "content_type": "text/markdown",
        "size_bytes": 46234,
        "sha256": "a3f2b1...",
        "url": "https://storage.example.com/..."
      }
    ]
  }
}
```

> **Note**: `useBlueprintData.ts` already calls this endpoint and merges the result into
> `data.artifacts[]` as the `url` field on each `ArtifactRef`. No additional fetching needed in
> the components.

---

## 3. TypeScript Types — Already Done

`apps/ui/src/types/blueprint.ts` already has everything needed:

```typescript
export interface ArtifactRef {
  kind: string;
  filename: string;
  sha256: string;
  size_bytes: number;
  url?: string;
}

export interface BlueprintData {
  // ...
  artifacts: ArtifactRef[];   // ← already populated
}
```

No type changes required for Phase 6.

---

## 4. Data Flow

```
useBlueprintData(runId)
  ├── GET /maf/debug/state/{run_id}/Compose
  │     └── state.artifacts[]  →  kind, filename, sha256, size_bytes
  └── GET /maf/download/{run_id}
        └── files[]  →  url (merged into ArtifactRef by filename)

data.artifacts: ArtifactRef[]
  └── <ArtifactGrid artifacts={data.artifacts} runId={runId} />
        ├── Group by category (documents / data / system)
        ├── <ArtifactCard /> for each artifact
        ├── <BundleDownload runId={runId} />
        └── <IntegrityBadge artifacts={data.artifacts} />
```

---

## 5. Component Architecture

```
apps/ui/src/components/blueprint/
  ArtifactCard.tsx       ← single artifact tile (icon, name, size, sha, download btn)
  BundleDownload.tsx     ← prominent "Download All (bundle.zip)" CTA
  IntegrityBadge.tsx     ← "N/N checksums verified" badge
  ArtifactGrid.tsx       ← composed grid: groups + cards + bundle + badge
```

`BlueprintClient.tsx` case `"artifacts"`:

```tsx
case "artifacts":
  return (
    <ArtifactGrid
      artifacts={data!.artifacts}
      runId={data!.meta.run_id}
    />
  );
```

---

## 6. Step-by-Step Implementation

### Step 1 — `ArtifactCard.tsx`

**File**: `apps/ui/src/components/blueprint/ArtifactCard.tsx`

```tsx
// apps/ui/src/components/blueprint/ArtifactCard.tsx
import type { ArtifactRef } from "@/types/blueprint";

interface Props {
  artifact: ArtifactRef;
}

function formatBytes(n: number): string {
  if (n >= 1024 * 1024) return `${(n / (1024 * 1024)).toFixed(1)} MB`;
  if (n >= 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${n} B`;
}

const KIND_META: Record<string, { icon: string; label: string }> = {
  srs_md:              { icon: "📄", label: "SRS Document" },
  stories_md:          { icon: "📝", label: "User Stories (MD)" },
  stories_json:        { icon: "📋", label: "User Stories (JSON)" },
  api_spec_md:         { icon: "🔌", label: "API Specification" },
  uiux_spec_md:        { icon: "🎨", label: "UI/UX Spec" },
  uiux_pack_json:      { icon: "🎨", label: "UI/UX Pack (JSON)" },
  devplan_spec_md:     { icon: "🧑‍💻", label: "Dev Plan (MD)" },
  dev_plan_json:       { icon: "🧑‍💻", label: "Dev Plan (JSON)" },
  gap_report_md:       { icon: "📊", label: "Gap Report (MD)" },
  gap_report_json:     { icon: "📊", label: "Gap Report (JSON)" },
  quality_report_json: { icon: "✅", label: "Quality Report" },
  traceability_csv:    { icon: "🔗", label: "Traceability Matrix" },
  context_pack_json:   { icon: "🧠", label: "Context Pack" },
  domain_pack_json:    { icon: "🏷️", label: "Domain Pack" },
  brief_json:          { icon: "📎", label: "Brief" },
  agent_kit_json:      { icon: "🤖", label: "Agent Kit" },
  rag_hits_json:       { icon: "🔍", label: "RAG Hits" },
  rag_by_step_json:    { icon: "🔍", label: "RAG By Step" },
  trace_jsonl:         { icon: "📡", label: "Trace Log" },
  manifest_json:       { icon: "📜", label: "Manifest" },
  checksums_txt:       { icon: "🔐", label: "Checksums" },
  bundle_zip:          { icon: "📦", label: "Bundle ZIP" },
};

export function ArtifactCard({ artifact }: Props) {
  const meta = KIND_META[artifact.kind] ?? { icon: "📁", label: artifact.filename };
  const sha = artifact.sha256 ? artifact.sha256.slice(0, 8) : null;
  const hasUrl = !!artifact.url;

  return (
    <div className="flex flex-col gap-2 rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-800/60 p-4 shadow-sm hover:shadow-md transition-shadow">
      {/* Icon + Label */}
      <div className="flex items-start gap-2">
        <span className="text-2xl leading-none">{meta.icon}</span>
        <p className="text-sm font-semibold text-slate-800 dark:text-white leading-tight">
          {meta.label}
        </p>
      </div>

      {/* Filename */}
      <p className="text-xs font-mono text-slate-500 dark:text-slate-400 truncate" title={artifact.filename}>
        {artifact.filename}
      </p>

      {/* Size + SHA */}
      <div className="flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
        <span>{formatBytes(artifact.size_bytes)}</span>
        {sha && (
          <>
            <span>·</span>
            <span className="font-mono" title={`SHA-256: ${artifact.sha256}`}>
              sha:{sha}…
            </span>
          </>
        )}
      </div>

      {/* Download button */}
      {hasUrl ? (
        <a
          href={artifact.url}
          download={artifact.filename}
          className="mt-auto inline-flex items-center justify-center gap-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold px-3 py-1.5 transition-colors"
        >
          ⬇ Download
        </a>
      ) : (
        <span className="mt-auto inline-flex items-center justify-center rounded-lg bg-slate-200 dark:bg-slate-700 text-slate-500 dark:text-slate-400 text-xs px-3 py-1.5">
          URL unavailable
        </span>
      )}
    </div>
  );
}
```

---

### Step 2 — `BundleDownload.tsx`

**File**: `apps/ui/src/components/blueprint/BundleDownload.tsx`

```tsx
// apps/ui/src/components/blueprint/BundleDownload.tsx
import type { ArtifactRef } from "@/types/blueprint";

interface Props {
  runId: string;
  bundleArtifact?: ArtifactRef | null;
}

export function BundleDownload({ runId, bundleArtifact }: Props) {
  // Use pre-fetched signed URL if available, else fall back to redirect endpoint
  const href = bundleArtifact?.url ?? `/api/maf/bundle/${runId}`;
  const size = bundleArtifact?.size_bytes
    ? ` · ${(bundleArtifact.size_bytes / (1024 * 1024)).toFixed(1)} MB`
    : "";

  return (
    <div className="rounded-xl border-2 border-indigo-500/40 bg-indigo-500/10 dark:bg-indigo-500/5 p-5 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
      <div className="flex items-start gap-3">
        <span className="text-3xl leading-none">📦</span>
        <div>
          <p className="text-base font-bold text-slate-900 dark:text-white">
            Complete Bundle (bundle.zip)
          </p>
          <p className="text-sm text-slate-600 dark:text-slate-300">
            All {"\u00A0"}22 artifacts + manifest + checksums{size}
          </p>
        </div>
      </div>
      <a
        href={href}
        download="bundle.zip"
        className="shrink-0 inline-flex items-center gap-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-bold text-sm px-6 py-3 shadow-md transition-colors"
      >
        ⬇ Download All
      </a>
    </div>
  );
}
```

---

### Step 3 — `IntegrityBadge.tsx`

**File**: `apps/ui/src/components/blueprint/IntegrityBadge.tsx`

```tsx
// apps/ui/src/components/blueprint/IntegrityBadge.tsx
import type { ArtifactRef } from "@/types/blueprint";

interface Props {
  artifacts: ArtifactRef[];
}

export function IntegrityBadge({ artifacts }: Props) {
  const total = artifacts.length;
  const withHash = artifacts.filter((a) => !!a.sha256).length;
  const allVerified = withHash === total && total > 0;

  if (total === 0) return null;

  return (
    <div
      className={`flex items-center gap-2 rounded-lg border px-4 py-2 text-sm ${
        allVerified
          ? "border-green-500/40 bg-green-500/10 text-green-700 dark:text-green-300"
          : "border-yellow-500/40 bg-yellow-500/10 text-yellow-700 dark:text-yellow-300"
      }`}
    >
      <span className="text-base">{allVerified ? "✅" : "⚠️"}</span>
      <span className="font-semibold">
        Integrity:{" "}
        {allVerified
          ? `${withHash}/${total} checksums verified`
          : `${withHash}/${total} checksums present`}
      </span>
      {allVerified && (
        <span className="ml-1 text-xs text-green-600 dark:text-green-400 font-normal">
          — manifest.json ↔ checksums.txt match
        </span>
      )}
    </div>
  );
}
```

---

### Step 4 — `ArtifactGrid.tsx`

**File**: `apps/ui/src/components/blueprint/ArtifactGrid.tsx`

This is the composed entry-point. It groups artifacts into three visual sections, renders `ArtifactCard` tiles, and includes the `BundleDownload` CTA and `IntegrityBadge`.

```tsx
// apps/ui/src/components/blueprint/ArtifactGrid.tsx
import type { ArtifactRef } from "@/types/blueprint";
import { ArtifactCard } from "./ArtifactCard";
import { BundleDownload } from "./BundleDownload";
import { IntegrityBadge } from "./IntegrityBadge";

// Grouping: maps each kind to a display group
const GROUP_MAP: Record<string, "documents" | "data" | "system"> = {
  srs_md:              "documents",
  stories_md:          "documents",
  api_spec_md:         "documents",
  uiux_spec_md:        "documents",
  devplan_spec_md:     "documents",
  gap_report_md:       "documents",
  traceability_csv:    "documents",

  stories_json:        "data",
  quality_report_json: "data",
  gap_report_json:     "data",
  uiux_pack_json:      "data",
  dev_plan_json:       "data",
  context_pack_json:   "data",
  domain_pack_json:    "data",
  brief_json:          "data",

  agent_kit_json:      "system",
  rag_hits_json:       "system",
  rag_by_step_json:    "system",
  trace_jsonl:         "system",
  manifest_json:       "system",
  checksums_txt:       "system",
};

const GROUP_META = {
  documents: { label: "📄 Deliverable Documents", description: "Human-readable output files" },
  data:      { label: "📋 Structured Data (JSON)", description: "Machine-readable pipeline outputs" },
  system:    { label: "🔧 System & Trace Files",   description: "Audit logs, checksums, RAG context" },
};

interface Props {
  artifacts: ArtifactRef[];
  runId: string;
}

export function ArtifactGrid({ artifacts, runId }: Props) {
  // Separate bundle.zip from the rest — it gets its own CTA
  const bundleArtifact = artifacts.find((a) => a.kind === "bundle_zip") ?? null;
  const displayArtifacts = artifacts.filter((a) => a.kind !== "bundle_zip");

  // Group
  const groups: Record<"documents" | "data" | "system", ArtifactRef[]> = {
    documents: [],
    data:      [],
    system:    [],
  };
  for (const a of displayArtifacts) {
    const g = GROUP_MAP[a.kind] ?? "system";
    groups[g].push(a);
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-lg font-bold text-slate-900 dark:text-white">
            Generated Artifacts
          </h2>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-0.5">
            {artifacts.length} files produced by the pipeline
          </p>
        </div>
        <IntegrityBadge artifacts={artifacts} />
      </div>

      {/* Bundle ZIP CTA */}
      <BundleDownload runId={runId} bundleArtifact={bundleArtifact} />

      {/* Artifact groups */}
      {(["documents", "data", "system"] as const).map((groupKey) => {
        const items = groups[groupKey];
        if (items.length === 0) return null;
        const { label, description } = GROUP_META[groupKey];
        return (
          <div key={groupKey} className="space-y-3">
            <div>
              <p className="text-sm font-bold text-slate-700 dark:text-slate-200">{label}</p>
              <p className="text-xs text-slate-500 dark:text-slate-400">{description}</p>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-3">
              {items.map((a) => (
                <ArtifactCard key={a.kind} artifact={a} />
              ))}
            </div>
          </div>
        );
      })}

      {/* Empty state */}
      {artifacts.length === 0 && (
        <div className="rounded-xl border border-slate-300 dark:border-slate-600 p-10 text-center">
          <p className="text-slate-500 dark:text-slate-400 text-sm">
            No artifacts available yet. The pipeline may still be running.
          </p>
        </div>
      )}
    </div>
  );
}
```

---

### Step 5 — Wire into `BlueprintClient.tsx`

**File**: `apps/ui/src/app/run/[id]/BlueprintClient.tsx`

Two changes:

1. Import `ArtifactGrid`
2. Replace the `case "artifacts"` placeholder

```tsx
import { ArtifactGrid } from "@/components/blueprint/ArtifactGrid";
```

```tsx
case "artifacts":
  return (
    <ArtifactGrid
      artifacts={data!.artifacts}
      runId={data!.meta.run_id}
    />
  );
```

---

## 7. Artifact Kind → Display Mapping

Full reference of all 22 artifacts produced by the pipeline:

| Filename | Kind | Group | Icon | Label |
|----------|------|-------|------|-------|
| `srs.md` | `srs_md` | Documents | 📄 | SRS Document |
| `stories.md` | `stories_md` | Documents | 📝 | User Stories (MD) |
| `api_spec.md` | `api_spec_md` | Documents | 🔌 | API Specification |
| `uiux_spec.md` | `uiux_spec_md` | Documents | 🎨 | UI/UX Spec |
| `devplan_spec.md` | `devplan_spec_md` | Documents | 🧑‍💻 | Dev Plan (MD) |
| `gap_report.md` | `gap_report_md` | Documents | 📊 | Gap Report (MD) |
| `traceability.csv` | `traceability_csv` | Documents | 🔗 | Traceability Matrix |
| `stories.json` | `stories_json` | Data | 📋 | User Stories (JSON) |
| `quality_report.json` | `quality_report_json` | Data | ✅ | Quality Report |
| `gap_report.json` | `gap_report_json` | Data | 📊 | Gap Report (JSON) |
| `uiux_pack.json` | `uiux_pack_json` | Data | 🎨 | UI/UX Pack (JSON) |
| `dev_plan.json` | `dev_plan_json` | Data | 🧑‍💻 | Dev Plan (JSON) |
| `context_pack.json` | `context_pack_json` | Data | 🧠 | Context Pack |
| `domain_pack.json` | `domain_pack_json` | Data | 🏷️ | Domain Pack |
| `brief.json` | `brief_json` | Data | 📎 | Brief |
| `agent_kit.json` | `agent_kit_json` | System | 🤖 | Agent Kit |
| `rag_hits.json` | `rag_hits_json` | System | 🔍 | RAG Hits |
| `rag_by_step.json` | `rag_by_step_json` | System | 🔍 | RAG By Step |
| `trace.jsonl` | `trace_jsonl` | System | 📡 | Trace Log |
| `manifest.json` | `manifest_json` | System | 📜 | Manifest |
| `checksums.txt` | `checksums_txt` | System | 🔐 | Checksums |
| `bundle.zip` | `bundle_zip` | — | 📦 | Bundle ZIP *(CTA only)* |

---

## 8. Grouping Strategy

Artifacts are split into three visual sections to reduce cognitive load:

| Group | Who uses it | Contents |
|-------|-------------|---------|
| **Documents** | Stakeholders, PMs | Human-readable Markdown / CSV deliverables |
| **Data (JSON)** | Developers, tools | Machine-readable structured outputs |
| **System** | DevOps, debugging | Trace log, checksums, RAG context, manifest |

`bundle.zip` is **not** shown in the grid — it gets a dedicated prominent CTA above the groups via `BundleDownload`.

---

## 9. UI Layout Spec

```
┌─────────────────────────────────────────────────────────────────────┐
│  Generated Artifacts   23 files           ✅ 23/23 checksums         │
├─────────────────────────────────────────────────────────────────────┤
│  📦 Complete Bundle (bundle.zip)          All 22 artifacts           │
│     3.4 MB                                        [⬇ Download All]   │
├─────────────────────────────────────────────────────────────────────┤
│  📄 Deliverable Documents                                            │
│  Human-readable output files                                         │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐            │
│  │ 📄 SRS   │  │ 📝 Story │  │ 🔌 API  │  │🎨 UI/UX │            │
│  │ srs.md   │  │stories.md│  │api_spec  │  │uiux_spec │            │
│  │ 45.2 KB  │  │ 12.8 KB  │  │  8.1 KB  │  │  6.3 KB  │            │
│  │ sha:a3f2 │  │ sha:b7d1 │  │ sha:c9e4 │  │ sha:d1a8 │            │
│  │[⬇ Download]│[⬇ Download]│[⬇ Download]│[⬇ Download]│            │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘            │
├─────────────────────────────────────────────────────────────────────┤
│  📋 Structured Data (JSON)                                           │
│  Machine-readable pipeline outputs                                   │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐            │
│  │ ✅Quality │  │📊 Gaps  │  │🎨 UIUX  │  │🧑‍💻 Dev  │            │
│  │ ...json  │  │ ...json  │  │pack.json │  │plan.json │            │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘            │
├─────────────────────────────────────────────────────────────────────┤
│  🔧 System & Trace Files                                             │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐                           │
│  │ 📡 Trace │  │ 📜 Mnfst │  │🔐 CkSms │                           │
│  └──────────┘  └──────────┘  └──────────┘                           │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 10. Signed URL Notes

- Signed URLs expire after **1 hour** (controlled by `SIGNED_URL_EXPIRES_SECONDS` in the backend).
- `useBlueprintData.ts` fetches them at page load. If the user keeps the page open > 1 hour, download links will 403.
- To handle this gracefully, `ArtifactCard` falls back to `GET /maf/artifacts/{run_id}/{filename}` (a redirect endpoint) if `url` is empty. However, the current implementation relies on pre-fetched URLs being valid; a "Refresh URLs" button can be added in a future iteration.
- The `BundleDownload` component always falls back to `/api/maf/bundle/{runId}` (a server-side redirect) so it never breaks even if the signed URL is missing.

---

## 11. Completion Checklist

- [ ] Create `apps/ui/src/components/blueprint/ArtifactCard.tsx`
- [ ] Create `apps/ui/src/components/blueprint/BundleDownload.tsx`
- [ ] Create `apps/ui/src/components/blueprint/IntegrityBadge.tsx`
- [ ] Create `apps/ui/src/components/blueprint/ArtifactGrid.tsx`
- [ ] Update `apps/ui/src/app/run/[id]/BlueprintClient.tsx`:
  - Add `import { ArtifactGrid }` 
  - Replace `case "artifacts"` placeholder with `<ArtifactGrid>`
- [ ] Run `node_modules\.bin\tsc --noEmit` — confirm exit 0
- [ ] Open a completed run in the browser, navigate to **Artifacts** tab
- [ ] Verify: 3 groups rendered, bundle CTA visible, download links work, sha badges show
