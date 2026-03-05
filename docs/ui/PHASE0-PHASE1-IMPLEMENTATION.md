# Phase 0 + Phase 1 — Blueprint Dashboard: Step-by-Step Implementation Guide

> **Date**: March 2, 2026  
> **Branch**: `maf`  
> **Target app**: `apps/ui` (Next.js 16, React 19, Tailwind v4)  
> **Prerequisite**: Read `docs/ui/BLUEPRINT-EXPERIENCE-IMPLEMENTATION.md` for full vision context

---

## Overview

| Phase | Name | Output | Est. Time |
|-------|------|--------|-----------|
| **Phase 0** | Scaffold & Contracts | Folder structure, TypeScript types, API helper | ~1 hour |
| **Phase 1** | Shell Layout + Data Hook | BlueprintClient, sidebar, header, data fetching | ~3 hours |

After completing both phases you will have a **working page shell** at `/run/[id]` that:
- Loads all blueprint data from the backend in one hook
- Shows a 2-column layout (sidebar + content area)
- Renders a project header with run status
- Has 5 sidebar module tabs (Stories, UI/UX, Technical, Quality, Artifacts)
- Shows a loading skeleton and error state
- Keeps the old `RunClient` accessible via `?view=trace`

---

## Phase 0 — Scaffold & Contracts

### Step 0.1 — Install Missing shadcn Components

The layout needs `Tabs`, `Separator`, and `Skeleton`. Check if they already exist:

```powershell
# Run from workspace root
ls apps/ui/src/components/ui/
```

If `tabs.tsx`, `separator.tsx`, or `skeleton.tsx` are missing, add them via shadcn CLI or create them manually (see Step 0.1a below).

**Step 0.1a — Add components via shadcn CLI** (run from `apps/ui`):

```bash
cd apps/ui
npx shadcn@latest add tabs separator skeleton
```

> **If shadcn CLI is not set up**: Create the files manually in Step 0.1b.

**Step 0.1b — Manual fallback** — create these three files if CLI is unavailable:

**File: `apps/ui/src/components/ui/separator.tsx`**
```tsx
import * as React from "react"
import { cn } from "@/lib/utils"

const Separator = React.forwardRef<
  HTMLDivElement,
  React.HTMLAttributes<HTMLDivElement> & { orientation?: "horizontal" | "vertical" }
>(({ className, orientation = "horizontal", ...props }, ref) => (
  <div
    ref={ref}
    className={cn(
      "shrink-0 bg-border",
      orientation === "horizontal" ? "h-px w-full" : "w-px h-full",
      className
    )}
    {...props}
  />
))
Separator.displayName = "Separator"

export { Separator }
```

**File: `apps/ui/src/components/ui/skeleton.tsx`**
```tsx
import { cn } from "@/lib/utils"

function Skeleton({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn("animate-pulse rounded-md bg-muted", className)}
      {...props}
    />
  )
}

export { Skeleton }
```

**File: `apps/ui/src/components/ui/tabs.tsx`**  
> This one is complex — use the shadcn CLI or copy from the official shadcn/ui Radix source. Install the Radix peer first:
```bash
pnpm add @radix-ui/react-tabs --filter ui
```
Then create `apps/ui/src/components/ui/tabs.tsx` with the standard shadcn Tabs wrapper around `@radix-ui/react-tabs`.

---

### Step 0.2 — Create the Blueprint Folder Structure

Create the following empty directories. The files will be created in subsequent steps.

```
apps/ui/src/
├── components/
│   └── blueprint/           ← NEW: all blueprint section components
│       └── nodes/            ← NEW: (used in Phase 7, create now)
├── hooks/
│   └── useBlueprintData.ts   ← NEW: main data hook (Phase 1)
├── types/
│   └── blueprint.ts          ← NEW: TypeScript contracts (this phase)
└── lib/
    └── api/
        ├── dda.ts            ← EXISTS
        └── blueprint.ts      ← NEW: API fetch functions (this phase)
```

Run in terminal from workspace root:

```powershell
New-Item -ItemType Directory -Force -Path "apps/ui/src/components/blueprint/nodes"
```

---

### Step 0.3 — Create TypeScript Contracts (`types/blueprint.ts`)

Create **`apps/ui/src/types/blueprint.ts`** with the following content.  
These types mirror the MAF backend `RunState` Pydantic models exactly.

```typescript
// apps/ui/src/types/blueprint.ts
// Mirrors MAF RunState shape returned by:
//   GET /maf/debug/state/{run_id}/Compose
// and GET /runs/{run_id}

// ─── Run Metadata (from GET /runs/{run_id}) ───────────────────────────────────

export interface RunMeta {
  run_id: string;
  session_id: string;
  status: "pending" | "running" | "complete" | "error";
  domain: string | null;
  summary: string | null;
  config_json: RunConfig | null;
  stats_json: Record<string, unknown> | null;
  bundle_version: number | null;
  bundle_checksum: string | null;
}

export interface RunConfig {
  seed: number;
  temperature: number;
  model_id: string;
}

// ─── Story (from state.stories[]) ─────────────────────────────────────────────

export interface Story {
  id: string;
  persona: string;
  journey: string;
  story: string;
  objective: string;
  flow: string[];
  ac: string[];
  tags: string[];
  linked_nfr_ids: string[];
}

// ─── UIUXPack (from state.uiux_pack) ──────────────────────────────────────────

export interface ScreenSpec {
  name: string;
  purpose: string;
  journey: string;
  derived_from_story_ids: string[];
  components: string[];
  ui_ac: string[];
  states: string[];
  permissions: string;
  wcag_notes: string[];
}

export interface IANode {
  name: string;
  children?: IANode[];
}

export interface DesignTokens {
  primary_color: string;
  border_radius: string;
  font_size_base: string;
  spacing_unit: string;
}

export interface InformationArchitecture {
  sections: string[];
  nav_items: string[];
  tree?: IANode[];
}

export interface UIUXPack {
  information_architecture: InformationArchitecture;
  screens: ScreenSpec[];
  design_tokens: DesignTokens;
  risks: string[];
  version: number;
}

// ─── DevPlan (from state.dev_plan) ────────────────────────────────────────────

export interface ApiEndpoint {
  method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  path: string;
  purpose: string;
  authz: string[];
  request_schema: Record<string, string>;
  response_schema: Record<string, string>;
  resource: string;
}

export interface DataField {
  name: string;
  type: string;
  constraints: string[];
  pii: boolean;
}

export interface DataModelEntity {
  name: string;
  fields: DataField[];
  relations: string[];
  storage: string;
}

export interface UIContract {
  screen_name: string;
  derived_from_story_ids: string[];
  api_calls: Array<{ method: string; path: string }>;
  audit_events: string[];
}

export interface NfrControl {
  category: string;
  requirement: string;
  controls: string[];
}

export interface DevTask {
  task_id: string;
  title: string;
  story_ids: string[];
  effort_days: number;
  category: string;
}

export interface DevPlan {
  architecture_notes: string[];
  api_endpoints: ApiEndpoint[];
  data_models: DataModelEntity[];
  ui_contracts: UIContract[];
  nfr_controls: NfrControl[];
  tasks: DevTask[];
  deployment_notes: string[];
}

// ─── ArtifactRef (from state.artifacts[]) ─────────────────────────────────────

export interface ArtifactRef {
  kind: string;
  filename: string;
  sha256: string;
  size_bytes: number;
  url?: string;
}

// ─── LoopRecord (from state.loop_history[]) ───────────────────────────────────

export interface LoopRecord {
  iter_no: number;
  decision: "pass" | "loop" | "fix";
  quality_score_before: number;
  quality_score_after: number | null;
  gap_count: number;
}

// ─── Full Blueprint Data (assembled by useBlueprintData hook) ─────────────────

export interface BlueprintData {
  meta: RunMeta;
  stories: Story[];
  uiuxPack: UIUXPack | null;
  devPlan: DevPlan | null;
  qualityReport: import("./quality").QualityReport | null;
  gapReport: import("./gaps").GapReport | null;
  artifacts: ArtifactRef[];
  loopHistory: LoopRecord[];
  qualityScore: number | null;
  iterNo: number;
  brief: Record<string, unknown> | null;
}

// ─── Sidebar Module IDs ────────────────────────────────────────────────────────

export type ModuleId =
  | "stories"
  | "uiux"
  | "technical"
  | "quality"
  | "artifacts";
```

---

### Step 0.4 — Create API Helper (`lib/api/blueprint.ts`)

Create **`apps/ui/src/lib/api/blueprint.ts`**.  
This file contains all fetch functions used by the `useBlueprintData` hook.

```typescript
// apps/ui/src/lib/api/blueprint.ts

import type { RunMeta } from "@/types/blueprint";

/**
 * Fetch basic run metadata.
 * Endpoint: GET /runs/{run_id}
 * Returns: RunMeta
 */
export async function fetchRunMeta(
  apiBase: string,
  runId: string
): Promise<RunMeta> {
  const res = await fetch(`${apiBase}/runs/${runId}`);
  if (!res.ok) throw new Error(`fetchRunMeta failed: ${res.status}`);
  return res.json();
}

/**
 * Fetch full pipeline state at the Compose checkpoint.
 * Endpoint: GET /maf/debug/state/{run_id}/Compose
 * Returns: raw RunState JSON — we extract what we need in the hook.
 */
export async function fetchComposeState(
  apiBase: string,
  runId: string
): Promise<Record<string, unknown>> {
  const res = await fetch(`${apiBase}/maf/debug/state/${runId}/Compose`);
  if (!res.ok) throw new Error(`fetchComposeState failed: ${res.status}`);
  // The endpoint returns { state: RunState } or the RunState directly
  const data = await res.json();
  // Handle both shapes: { state: {...} } or raw state
  return (data?.state ?? data) as Record<string, unknown>;
}

/**
 * Fetch signed artifact URLs for a completed run.
 * Endpoint: GET /maf/download/{run_id}
 * Returns: { [filename]: signed_url }
 */
export async function fetchArtifactUrls(
  apiBase: string,
  runId: string
): Promise<Record<string, string>> {
  const res = await fetch(`${apiBase}/maf/download/${runId}`);
  if (!res.ok) return {};
  return res.json();
}
```

---

## Phase 1 — Shell Layout + Data Hook

### Step 1.1 — Create the Data Hook (`hooks/useBlueprintData.ts`)

Create **`apps/ui/src/hooks/useBlueprintData.ts`**.  
This hook:
1. Fires 2 requests in parallel (run meta + Compose state)
2. Assembles the `BlueprintData` object
3. Returns `{ data, isLoading, error, refetch }`

```typescript
// apps/ui/src/hooks/useBlueprintData.ts
"use client";

import { useEffect, useState, useCallback } from "react";
import type { BlueprintData } from "@/types/blueprint";
import {
  fetchRunMeta,
  fetchComposeState,
  fetchArtifactUrls,
} from "@/lib/api/blueprint";

interface UseBlueprintDataReturn {
  data: BlueprintData | null;
  isLoading: boolean;
  error: string | null;
  refetch: () => void;
}

export function useBlueprintData(
  runId: string,
  apiBase: string
): UseBlueprintDataReturn {
  const [data, setData] = useState<BlueprintData | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      // Fire run meta + compose state in parallel
      const [meta, state] = await Promise.all([
        fetchRunMeta(apiBase, runId),
        fetchComposeState(apiBase, runId),
      ]);

      // Fetch artifact URLs separately (non-critical — fail silently)
      const artifactUrls = await fetchArtifactUrls(apiBase, runId).catch(
        () => ({} as Record<string, string>)
      );

      // Extract stories and attach any signed URL
      const rawArtifacts = (state.artifacts as Record<string, unknown>[] | undefined) ?? [];
      const artifacts = rawArtifacts.map((a) => ({
        ...(a as object),
        url: artifactUrls[(a as { filename: string }).filename],
      }));

      setData({
        meta,
        stories: (state.stories as BlueprintData["stories"]) ?? [],
        uiuxPack: (state.uiux_pack as BlueprintData["uiuxPack"]) ?? null,
        devPlan: (state.dev_plan as BlueprintData["devPlan"]) ?? null,
        qualityReport:
          (state.quality_report as BlueprintData["qualityReport"]) ?? null,
        gapReport:
          (state.gap_report as BlueprintData["gapReport"]) ?? null,
        artifacts: artifacts as BlueprintData["artifacts"],
        loopHistory:
          (state.loop_history as BlueprintData["loopHistory"]) ?? [],
        qualityScore:
          typeof state.quality_score === "number"
            ? state.quality_score
            : null,
        iterNo: typeof state.iter_no === "number" ? state.iter_no : 1,
        brief: (state.brief as Record<string, unknown> | null) ?? null,
      } satisfies BlueprintData);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unknown error loading blueprint");
    } finally {
      setIsLoading(false);
    }
  }, [runId, apiBase]);

  useEffect(() => {
    load();
  }, [load]);

  return { data, isLoading, error, refetch: load };
}
```

---

### Step 1.2 — Create the Blueprint Header Component

Create **`apps/ui/src/components/blueprint/BlueprintHeader.tsx`**.  
Displays: project title, run ID, domain, status badge, and determinism info.

```tsx
// apps/ui/src/components/blueprint/BlueprintHeader.tsx
import type { RunMeta } from "@/types/blueprint";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import { CheckCircle2, Clock, AlertCircle, Loader2 } from "lucide-react";

interface BlueprintHeaderProps {
  meta: RunMeta;
  projectTitle: string | null;
  storyCount: number;
}

function StatusBadge({ status }: { status: RunMeta["status"] }) {
  switch (status) {
    case "complete":
      return (
        <Badge className="gap-1 bg-emerald-600 text-white">
          <CheckCircle2 className="w-3 h-3" />
          Generation Complete
        </Badge>
      );
    case "running":
      return (
        <Badge className="gap-1 bg-blue-600 text-white">
          <Loader2 className="w-3 h-3 animate-spin" />
          Running
        </Badge>
      );
    case "error":
      return (
        <Badge className="gap-1 bg-red-600 text-white">
          <AlertCircle className="w-3 h-3" />
          Error
        </Badge>
      );
    default:
      return (
        <Badge className="gap-1 bg-zinc-600 text-white">
          <Clock className="w-3 h-3" />
          Pending
        </Badge>
      );
  }
}

export function BlueprintHeader({
  meta,
  projectTitle,
  storyCount,
}: BlueprintHeaderProps) {
  const shortRunId = meta.run_id.slice(0, 8);
  const seed = meta.config_json?.seed;
  const model = meta.config_json?.model_id;

  return (
    <header className="border-b border-border bg-card px-6 py-4">
      {/* Top row: branding + status */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <span className="text-xs font-semibold tracking-widest text-muted-foreground uppercase">
            AIMARES
          </span>
          <Separator orientation="vertical" className="h-4" />
          <h1 className="text-base font-semibold">
            {projectTitle ?? "Project Blueprint"}
          </h1>
        </div>
        <StatusBadge status={meta.status} />
      </div>

      {/* Bottom row: metadata pills */}
      <div className="mt-2 flex flex-wrap items-center gap-3 text-xs text-muted-foreground">
        <span>
          Run ID:{" "}
          <code className="font-mono text-foreground">{shortRunId}</code>
        </span>
        {meta.domain && (
          <>
            <Separator orientation="vertical" className="h-3" />
            <span>
              Domain: <strong className="text-foreground">{meta.domain}</strong>
            </span>
          </>
        )}
        {storyCount > 0 && (
          <>
            <Separator orientation="vertical" className="h-3" />
            <span>
              Stories:{" "}
              <strong className="text-foreground">{storyCount}</strong>
            </span>
          </>
        )}
        {seed !== undefined && (
          <>
            <Separator orientation="vertical" className="h-3" />
            <span title="Determinism seed">Seed: {seed}</span>
          </>
        )}
        {model && (
          <>
            <Separator orientation="vertical" className="h-3" />
            <span title="Model used">{model}</span>
          </>
        )}
      </div>
    </header>
  );
}
```

---

### Step 1.3 — Create the Blueprint Sidebar Component

Create **`apps/ui/src/components/blueprint/BlueprintSidebar.tsx`**.  
Left-side navigation with module buttons + build stats at the bottom.

```tsx
// apps/ui/src/components/blueprint/BlueprintSidebar.tsx
import type { ModuleId, BlueprintData } from "@/types/blueprint";
import { cn } from "@/lib/utils";
import {
  ClipboardList,
  Monitor,
  Code2,
  ShieldCheck,
  Package,
  Network,
} from "lucide-react";

interface Module {
  id: ModuleId;
  label: string;
  description: string;
  icon: React.ReactNode;
  section: string;
}

const MODULES: Module[] = [
  {
    id: "stories",
    label: "User Stories",
    description: "Requirements Layer",
    icon: <ClipboardList className="w-4 h-4" />,
    section: "A",
  },
  {
    id: "uiux",
    label: "UI/UX Specs",
    description: "Interface Layer",
    icon: <Monitor className="w-4 h-4" />,
    section: "B",
  },
  {
    id: "technical",
    label: "API & Technical",
    description: "Implementation Layer",
    icon: <Code2 className="w-4 h-4" />,
    section: "C",
  },
  {
    id: "quality",
    label: "Quality Report",
    description: "Validation Layer",
    icon: <ShieldCheck className="w-4 h-4" />,
    section: "D",
  },
  {
    id: "artifacts",
    label: "Artifacts",
    description: "Output Layer",
    icon: <Package className="w-4 h-4" />,
    section: "E",
  },
];

interface BlueprintSidebarProps {
  active: ModuleId;
  onSelect: (id: ModuleId) => void;
  data: BlueprintData | null;
}

export function BlueprintSidebar({
  active,
  onSelect,
  data,
}: BlueprintSidebarProps) {
  // Compute quick stats
  const storyCount = data?.stories?.length ?? 0;
  const screenCount = data?.uiuxPack?.screens?.length ?? 0;
  const apiCount = data?.devPlan?.api_endpoints?.length ?? 0;
  const artifactCount = data?.artifacts?.length ?? 0;
  const totalSpecs = storyCount + screenCount + apiCount;

  return (
    <aside className="flex h-full w-56 flex-col border-r border-border bg-card">
      {/* Module list */}
      <nav className="flex-1 px-2 py-3 space-y-1">
        <p className="px-3 py-1 text-[10px] font-semibold uppercase tracking-widest text-muted-foreground">
          Blueprint Modules
        </p>

        {MODULES.map((mod) => (
          <button
            key={mod.id}
            onClick={() => onSelect(mod.id)}
            className={cn(
              "w-full flex items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors",
              active === mod.id
                ? "bg-primary/10 text-primary font-medium"
                : "text-muted-foreground hover:bg-muted hover:text-foreground"
            )}
          >
            {mod.icon}
            <span className="flex-1 text-left leading-tight">
              {mod.label}
              <span className="block text-[10px] font-normal text-muted-foreground/70">
                {mod.description}
              </span>
            </span>
            <span className="text-[10px] text-muted-foreground">
              {mod.section}
            </span>
          </button>
        ))}
      </nav>

      {/* Bottom stats */}
      {data && (
        <div className="border-t border-border px-4 py-3 space-y-1 text-[11px] text-muted-foreground">
          <p className="font-semibold text-foreground text-xs">BUILD STATS</p>
          {storyCount > 0 && <p>Stories: {storyCount}</p>}
          {screenCount > 0 && <p>Screens: {screenCount}</p>}
          {apiCount > 0 && <p>API Endpoints: {apiCount}</p>}
          {artifactCount > 0 && <p>Artifacts: {artifactCount}</p>}
          {totalSpecs > 0 && (
            <p className="pt-1 font-medium text-foreground">
              Total Specs: {totalSpecs.toLocaleString()}
            </p>
          )}
        </div>
      )}
    </aside>
  );
}
```

---

### Step 1.4 — Create the Loading Skeleton

Create **`apps/ui/src/components/blueprint/BlueprintSkeleton.tsx`**.  
Shown while `useBlueprintData` is loading.

```tsx
// apps/ui/src/components/blueprint/BlueprintSkeleton.tsx
import { Skeleton } from "@/components/ui/skeleton";

export function BlueprintSkeleton() {
  return (
    <div className="flex h-screen flex-col">
      {/* Header skeleton */}
      <div className="border-b border-border px-6 py-4 space-y-2">
        <Skeleton className="h-5 w-64" />
        <Skeleton className="h-3 w-96" />
      </div>

      <div className="flex flex-1 overflow-hidden">
        {/* Sidebar skeleton */}
        <div className="w-56 border-r border-border p-3 space-y-2">
          {Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} className="h-10 w-full rounded-md" />
          ))}
        </div>

        {/* Content skeleton */}
        <div className="flex-1 p-6 space-y-4">
          <Skeleton className="h-8 w-48" />
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-5/6" />
          <Skeleton className="h-32 w-full rounded-lg" />
          <Skeleton className="h-32 w-full rounded-lg" />
        </div>
      </div>
    </div>
  );
}
```

---

### Step 1.5 — Create the Content Placeholder Components

For each module panel, create a minimal placeholder that will be replaced in Phases 2–6.

Create **`apps/ui/src/components/blueprint/PlaceholderPanel.tsx`**:

```tsx
// apps/ui/src/components/blueprint/PlaceholderPanel.tsx
import type { ModuleId } from "@/types/blueprint";

const MODULE_DESCRIPTIONS: Record<ModuleId, { title: string; subtitle: string; phase: string }> = {
  stories:    { title: "User Stories", subtitle: "Requirements grouped by journey and persona", phase: "Phase 2" },
  uiux:       { title: "UI/UX Specifications", subtitle: "Screen cards, wireframe blocks, design tokens", phase: "Phase 3" },
  technical:  { title: "API & Technical Specs", subtitle: "Endpoints, data models, UI contracts, NFR controls", phase: "Phase 4" },
  quality:    { title: "Quality Report", subtitle: "INVEST/ISO scores, gaps, coverage, loop history", phase: "Phase 5" },
  artifacts:  { title: "Generated Artifacts", subtitle: "Download grid with checksums and bundle", phase: "Phase 6" },
};

interface PlaceholderPanelProps {
  moduleId: ModuleId;
  count?: number;
}

export function PlaceholderPanel({ moduleId, count }: PlaceholderPanelProps) {
  const info = MODULE_DESCRIPTIONS[moduleId];
  return (
    <div className="flex h-full flex-col items-center justify-center gap-3 text-center p-12">
      <p className="text-lg font-semibold">{info.title}</p>
      <p className="text-sm text-muted-foreground max-w-md">{info.subtitle}</p>
      {count !== undefined && count > 0 && (
        <p className="mt-1 text-2xl font-bold tabular-nums">{count}</p>
      )}
      <span className="mt-2 rounded-full border border-border px-3 py-1 text-xs text-muted-foreground">
        Implementation: {info.phase}
      </span>
    </div>
  );
}
```

---

### Step 1.6 — Create the Main BlueprintClient Component

Create **`apps/ui/src/app/run/[id]/BlueprintClient.tsx`**.  
This is the top-level component that wires everything together.

```tsx
// apps/ui/src/app/run/[id]/BlueprintClient.tsx
"use client";

import { useState } from "react";
import { AlertCircle, RefreshCw } from "lucide-react";
import { useBlueprintData } from "@/hooks/useBlueprintData";
import { BlueprintHeader } from "@/components/blueprint/BlueprintHeader";
import { BlueprintSidebar } from "@/components/blueprint/BlueprintSidebar";
import { BlueprintSkeleton } from "@/components/blueprint/BlueprintSkeleton";
import { PlaceholderPanel } from "@/components/blueprint/PlaceholderPanel";
import { QualityPanel } from "@/components/QualityPanel";
import { GapPanel } from "@/components/GapPanel";
import { Button } from "@/components/ui/button";
import type { ModuleId } from "@/types/blueprint";

type Props = {
  runId: string;
  apiBase: string;
};

export function BlueprintClient({ runId, apiBase }: Props) {
  const { data, isLoading, error, refetch } = useBlueprintData(runId, apiBase);
  const [activeModule, setActiveModule] = useState<ModuleId>("stories");

  // ── Loading state ──────────────────────────────────────────────────
  if (isLoading) return <BlueprintSkeleton />;

  // ── Error state ────────────────────────────────────────────────────
  if (error || !data) {
    return (
      <div className="flex h-screen items-center justify-center gap-4 text-center">
        <div className="space-y-3">
          <AlertCircle className="mx-auto h-10 w-10 text-destructive" />
          <p className="text-sm font-medium">Failed to load blueprint</p>
          <p className="text-xs text-muted-foreground max-w-xs">{error}</p>
          <Button size="sm" variant="outline" onClick={refetch}>
            <RefreshCw className="mr-2 h-3 w-3" />
            Retry
          </Button>
        </div>
      </div>
    );
  }

  // ── Derive project title ───────────────────────────────────────────
  const projectTitle =
    (data.brief?.title as string | undefined) ??
    (data.meta.domain ? `${data.meta.domain} System` : null);

  // ── Render active module content ───────────────────────────────────
  function renderContent() {
    switch (activeModule) {
      case "stories":
        // Phase 2 will replace this placeholder with <StoryTable />
        return (
          <PlaceholderPanel
            moduleId="stories"
            count={data!.stories.length}
          />
        );
      case "uiux":
        // Phase 3 will replace with <UIUXPanel />
        return (
          <PlaceholderPanel
            moduleId="uiux"
            count={data!.uiuxPack?.screens?.length}
          />
        );
      case "technical":
        // Phase 4 will replace with <TechnicalPanel />
        return (
          <PlaceholderPanel
            moduleId="technical"
            count={data!.devPlan?.api_endpoints?.length}
          />
        );
      case "quality":
        // Use existing QualityPanel + GapPanel while Phase 5 is pending
        return (
          <div className="p-6 space-y-6 overflow-y-auto">
            {data!.qualityReport && (
              <QualityPanel report={data!.qualityReport} />
            )}
            {data!.gapReport && (
              <GapPanel report={data!.gapReport} />
            )}
            {!data!.qualityReport && !data!.gapReport && (
              <PlaceholderPanel moduleId="quality" />
            )}
          </div>
        );
      case "artifacts":
        // Phase 6 will replace with <ArtifactGrid />
        return (
          <PlaceholderPanel
            moduleId="artifacts"
            count={data!.artifacts.length}
          />
        );
    }
  }

  // ── Full layout ────────────────────────────────────────────────────
  return (
    <div className="flex h-screen flex-col overflow-hidden bg-background">
      <BlueprintHeader
        meta={data.meta}
        projectTitle={projectTitle}
        storyCount={data.stories.length}
      />

      <div className="flex flex-1 overflow-hidden">
        <BlueprintSidebar
          active={activeModule}
          onSelect={setActiveModule}
          data={data}
        />

        <main className="flex-1 overflow-y-auto">
          {renderContent()}
        </main>
      </div>
    </div>
  );
}
```

---

### Step 1.7 — Update `page.tsx` to Use BlueprintClient

Open **`apps/ui/src/app/run/[id]/page.tsx`** and update it to swap the renderer.  
The old `RunClient` is preserved and accessible via `?view=trace`.

**Before** (current content):
```tsx
// apps/ui/src/app/run/[id]/page.tsx
import { RunClient } from "./RunClient";

type Props = { params: Promise<{ id: string }> };

export default async function RunPage({ params }: Props) {
  const { id } = await params;
  const apiBase =
    process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
  return <RunClient sessionId={id} apiBase={apiBase} />;
}
```

**After** (replace the full file content):
```tsx
// apps/ui/src/app/run/[id]/page.tsx
import { RunClient } from "./RunClient";
import { BlueprintClient } from "./BlueprintClient";

type Props = {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ view?: string }>;
};

export default async function RunPage({ params, searchParams }: Props) {
  const { id } = await params;
  const { view } = await searchParams;
  const apiBase =
    process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

  // ?view=trace → legacy trace view (RunClient)
  // default     → new Blueprint dashboard
  if (view === "trace") {
    return <RunClient sessionId={id} apiBase={apiBase} />;
  }

  return <BlueprintClient runId={id} apiBase={apiBase} />;
}
```

---

## Verification Checklist

After completing all steps, run through this checklist:

### File Creation Checklist

| File | Status |
|------|--------|
| `apps/ui/src/types/blueprint.ts` | ☐ Created |
| `apps/ui/src/lib/api/blueprint.ts` | ☐ Created |
| `apps/ui/src/hooks/useBlueprintData.ts` | ☐ Created |
| `apps/ui/src/components/blueprint/BlueprintHeader.tsx` | ☐ Created |
| `apps/ui/src/components/blueprint/BlueprintSidebar.tsx` | ☐ Created |
| `apps/ui/src/components/blueprint/BlueprintSkeleton.tsx` | ☐ Created |
| `apps/ui/src/components/blueprint/PlaceholderPanel.tsx` | ☐ Created |
| `apps/ui/src/app/run/[id]/BlueprintClient.tsx` | ☐ Created |
| `apps/ui/src/app/run/[id]/page.tsx` | ☐ Updated |
| `apps/ui/src/components/ui/separator.tsx` | ☐ Exists or created |
| `apps/ui/src/components/ui/skeleton.tsx` | ☐ Exists or created |

### Runtime Verification

1. **Start the dev server**:
   ```bash
   cd apps/ui && pnpm dev
   ```

2. **Navigate to a completed run**:
   ```
   http://localhost:3000/run/<run_id>
   ```
   > ⚠️ Use the **`run_id`** from the `POST /maf/hello` response (`.data.run_id`), **not** `session_id`. The wizard already navigates with `run_id` — they are different UUIDs. `GET /runs/{id}` does a primary-key lookup on `RunDB.id` which equals `run_id`.

   Expected: Blueprint dashboard with header, sidebar, placeholder panels.

3. **Check legacy trace view**:
   ```
   http://localhost:3000/run/<some-run-id>?view=trace
   ```
   Expected: Old `RunClient` (trace events + quality/gap tabs).

4. **Check sidebar navigation** — click each module button, verify `active` highlight switches correctly.

5. **Check stats panel** — bottom of sidebar should show story/screen/API counts if data loaded.

6. **Check TypeScript** — run `pnpm tsc --noEmit` in `apps/ui`; should have zero errors.

---

## Common Issues & Fixes

| Problem | Cause | Fix |
|---------|-------|-----|
| `GET /runs/{id}` returns `RUN_NOT_FOUND` | URL contains `session_id` instead of `run_id` | Use the `run_id` field from `/maf/hello` response. `RunDB.id` is the `run_id`, not `session_id`. The wizard was fixed to navigate with `run_id`. |
| `fetchComposeState` returns 404 | Wrong ID passed to debug endpoint, or run not yet at Compose checkpoint, or `DEBUG=False` in `.env` | Confirm `run_id` (not `session_id`) is in the URL and backend has `DEBUG=True` and run is complete |
| `Separator` not found | Component not in `components/ui/` | Create it from Step 0.1b |
| `Skeleton` not found | Component not in `components/ui/` | Create it from Step 0.1b |
| `Cannot find module '@/types/blueprint'` | File not created yet | Complete Step 0.3 |
| `QualityPanel` props mismatch | `data.qualityReport` shape differs | The type is `QualityReport` from `@/types/quality` — already aligned |
| White screen, no error  | `useBlueprintData` threw async error | Open browser DevTools → Console; check the `error` string |
| Sidebar shows 0 for all counts | Compose state didn't populate | Check if `state.stories` & `state.uiux_pack` exist via DevTools → Network |

---

## What Phase 2 Will Build Next

When Phase 1 is working, Phase 2 replaces the `stories` `PlaceholderPanel` with a real `<StoryTable />` component that:
- Groups stories by `story.journey` heading
- Renders each story as a clickable row with ID, persona, title, priority badge
- Expands to show full story text, acceptance criteria, flow steps, linked NFRs

**Key files that Phase 2 will create:**
```
apps/ui/src/components/blueprint/
├── StoryTable.tsx       ← groups stories by journey
├── StoryRow.tsx         ← single expandable row
├── StoryDetail.tsx      ← expanded detail view
└── StoryFilter.tsx      ← search/filter input
```

All story data is already available in `data.stories[]` after Phase 1 completes.

---

*Guide created: March 2, 2026 — AIMARES Requirements Engineering Project*
