# Phase 8 — Toggle View Modes: Step-by-Step Implementation Guide

> **Date**: March 3, 2026  
> **Branch**: `agent-completion`  
> **Target app**: `apps/ui` (Next.js 16, React 19, Tailwind v4)  
> **Prerequisite**: Phases 1–7 complete, `tsc --noEmit` clean  
> **Reference**: `docs/ui/BLUEPRINT-EXPERIENCE-IMPLEMENTATION.md` § 11

---

## Table of Contents

1. [Overview](#1-overview)
2. [What This Phase Creates / Updates](#2-what-this-phase-creates--updates)
3. [Step 8.1 — Extend Types](#step-81--extend-types)
4. [Step 8.2 — `ViewModeToggle.tsx`](#step-82--viewmodetoggletsx)
5. [Step 8.3 — `DocumentView.tsx`](#step-83--documentviewtsx)
6. [Step 8.4 — `StoryBoardView.tsx`](#step-84--storyboardviewtsx)
7. [Step 8.5 — `HeatmapView.tsx`](#step-85--heatmapviewtsx)
8. [Step 8.6 — Wire into `BlueprintClient.tsx`](#step-86--wire-into-blueprintclienttsx)
9. [Step 8.7 — URL State Persistence](#step-87--url-state-persistence)
10. [Completion Checklist](#10-completion-checklist)

---

## 1. Overview

Phases 1–7 built a **sidebar-driven Blueprint Dashboard** where the user navigates between fixed sections (Stories, UI/UX, Technical, Quality, Artifacts, Traceability). Phase 8 adds a **global view-mode selector** in the Blueprint Header that provides alternative top-level rendering of the same data.

### The Four View Modes

| Mode ID | Icon | Label | Description |
|---------|------|-------|-------------|
| `"blueprint"` | `LayoutDashboard` | Blueprint | **Default** — the existing sidebar+panel layout (Phases 1–7) |
| `"document"` | `FileText` | Document | Renders the `srs.md` artifact as a styled Markdown document |
| `"board"` | `LayoutGrid` | Story Board | Agile-style kanban: one column per journey, story cards inside |
| `"heatmap"` | `Grid3x3` | Heatmap | Story grid colored by INVEST+ISO quality score |

The `"blueprint"` mode is the **default** — no change to existing behavior when it is active. Switching modes replaces only the **main content area**; the header and build stats strip stay fixed.

### Data Sources

All four modes use data already fetched by `useBlueprintData`. No new API calls needed for this phase.

| Mode | Primary Data |
|------|-------------|
| `"blueprint"` | all (existing) |
| `"document"` | `data.artifacts` — find kind `"srs_md"` → fetch raw Markdown text from its signed URL |
| `"board"` | `data.stories` — grouped by `story.journey` |
| `"heatmap"` | `data.stories` + `data.qualityReport.story_scores` |

---

## 2. What This Phase Creates / Updates

| File | Type | Purpose |
|------|------|---------|
| `types/blueprint.ts` | Update | Add `ViewMode` union type |
| `components/blueprint/ViewModeToggle.tsx` | New | Segmented button group in the header |
| `components/blueprint/DocumentView.tsx` | New | Markdown SRS renderer |
| `components/blueprint/StoryBoardView.tsx` | New | Kanban board grouped by journey |
| `components/blueprint/HeatmapView.tsx` | New | Quality score heat-grid |
| `app/run/[id]/BlueprintClient.tsx` | Update | Wire toggle + conditional rendering |

---

## Step 8.1 — Extend Types

**File**: `apps/ui/src/types/blueprint.ts`

Add the `ViewMode` union at the top of the file, near `ModuleId`:

```typescript
// In blueprint.ts — add alongside ModuleId
export type ViewMode = "blueprint" | "document" | "board" | "heatmap";
```

No other type changes are needed for this phase.

---

## Step 8.2 — `ViewModeToggle.tsx`

**File**: `apps/ui/src/components/blueprint/ViewModeToggle.tsx`

A segmented control that shows four equally-sized buttons. The active mode gets a highlighted background.

```tsx
// apps/ui/src/components/blueprint/ViewModeToggle.tsx
"use client";

import {
  LayoutDashboard,
  FileText,
  LayoutGrid,
  Grid3x3,
} from "lucide-react";
import type { ViewMode } from "@/types/blueprint";

interface Props {
  current: ViewMode;
  onChange: (mode: ViewMode) => void;
}

const MODES: { id: ViewMode; icon: React.ElementType; label: string }[] = [
  { id: "blueprint", icon: LayoutDashboard, label: "Blueprint" },
  { id: "document",  icon: FileText,        label: "Document"  },
  { id: "board",     icon: LayoutGrid,      label: "Board"     },
  { id: "heatmap",   icon: Grid3x3,         label: "Heatmap"   },
];

export function ViewModeToggle({ current, onChange }: Props) {
  return (
    <div className="inline-flex rounded-lg border border-white/10 bg-white/5 p-0.5 gap-0.5">
      {MODES.map(({ id, icon: Icon, label }) => {
        const active = current === id;
        return (
          <button
            key={id}
            onClick={() => onChange(id)}
            title={label}
            className={[
              "flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition-colors",
              active
                ? "bg-indigo-600 text-white shadow"
                : "text-slate-400 hover:text-slate-200 hover:bg-white/5",
            ].join(" ")}
          >
            <Icon size={13} />
            <span className="hidden sm:inline">{label}</span>
          </button>
        );
      })}
    </div>
  );
}
```

**Where it goes in the header**: Right-aligned in `BlueprintHeader.tsx`, next to the status badge. See step 8.6 for the wiring.

---

## Step 8.3 — `DocumentView.tsx`

**File**: `apps/ui/src/components/blueprint/DocumentView.tsx`

Renders the `srs.md` artifact as a styled Markdown document. Finds the artifact by `kind === "srs_md"` in `data.artifacts`, fetches the signed URL, and renders the raw text.

### 8.3.1 Install `react-markdown`

```bash
cd apps/ui
pnpm add react-markdown
```

### 8.3.2 Component

```tsx
// apps/ui/src/components/blueprint/DocumentView.tsx
"use client";

import { useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import { FileText, Loader2, AlertTriangle } from "lucide-react";
import type { ArtifactRef } from "@/types/blueprint";

interface Props {
  artifacts: ArtifactRef[];
}

export function DocumentView({ artifacts }: Props) {
  const [content, setContent] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError]   = useState<string | null>(null);

  useEffect(() => {
    const srs = artifacts.find(a => a.kind === "srs_md");
    if (!srs?.url) {
      setError("SRS document not found in artifacts. Re-run the pipeline to generate it.");
      setLoading(false);
      return;
    }

    fetch(srs.url)
      .then(r => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.text();
      })
      .then(text => { setContent(text); setLoading(false); })
      .catch(err => { setError(String(err)); setLoading(false); });
  }, [artifacts]);

  if (loading) {
    return (
      <div className="flex items-center justify-center py-24 text-slate-500">
        <Loader2 className="animate-spin mr-2" size={18} />
        Loading SRS document…
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex items-center gap-2 rounded-lg border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-sm text-amber-400">
        <AlertTriangle size={16} />
        {error}
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto">
      {/* Header bar */}
      <div className="flex items-center gap-2 mb-6 pb-4 border-b border-white/10">
        <FileText size={18} className="text-indigo-400" />
        <h2 className="text-lg font-semibold text-white">Software Requirements Specification</h2>
        <span className="ml-auto text-xs text-slate-500">
          {content ? `${Math.round(content.length / 1024)} KB` : ""}
        </span>
      </div>

      {/* Prose markdown */}
      <div className="prose prose-invert prose-sm max-w-none
                      prose-headings:text-white prose-headings:font-semibold
                      prose-p:text-slate-300 prose-li:text-slate-300
                      prose-code:text-indigo-300 prose-code:bg-white/5
                      prose-code:px-1 prose-code:rounded
                      prose-pre:bg-slate-800 prose-pre:rounded-lg
                      prose-blockquote:border-indigo-500 prose-blockquote:text-slate-400
                      prose-table:text-sm prose-th:text-slate-200 prose-td:text-slate-300
                      prose-hr:border-white/10">
        <ReactMarkdown>{content!}</ReactMarkdown>
      </div>
    </div>
  );
}
```

> **Tailwind prose classes** require `@tailwindcss/typography`. If it is not already installed:
> ```bash
> pnpm add -D @tailwindcss/typography
> ```
> And add it to `tailwind.config.ts` plugins.

---

## Step 8.4 — `StoryBoardView.tsx`

**File**: `apps/ui/src/components/blueprint/StoryBoardView.tsx`

An agile-style kanban board: one **column per journey**, story cards stacked inside. Horizontally scrollable when there are many journeys.

```tsx
// apps/ui/src/components/blueprint/StoryBoardView.tsx
"use client";

import { useMemo } from "react";
import { Tag, User, Link2 } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import type { UserStory } from "@/types/blueprint";

interface Props {
  stories: UserStory[];
}

/** Group stories into an ordered map of journey → stories[]. */
function groupByJourney(stories: UserStory[]): Map<string, UserStory[]> {
  const map = new Map<string, UserStory[]>();
  for (const s of stories) {
    const j = s.journey || "Uncategorised";
    if (!map.has(j)) map.set(j, []);
    map.get(j)!.push(s);
  }
  return map;
}

/** Readable label from snake_case journey IDs. */
function journeyLabel(id: string): string {
  return id.replace(/_/g, " ").replace(/\b\w/g, c => c.toUpperCase());
}

/** Priority colour derived from story tags. */
function priorityColor(tags: string[]): string {
  const t = tags.map(x => x.toLowerCase());
  if (t.some(x => ["critical", "security"].includes(x))) return "bg-rose-500/20 text-rose-300 border-rose-500/40";
  if (t.some(x => ["core", "compliance", "audit"].includes(x)))  return "bg-amber-500/20 text-amber-300 border-amber-500/40";
  return "bg-sky-500/20 text-sky-300 border-sky-500/40";
}

function StoryCard({ story }: { story: UserStory }) {
  return (
    <div className="rounded-lg border border-white/10 bg-white/5 p-3 space-y-2 hover:border-indigo-500/40 transition-colors">
      {/* ID + persona */}
      <div className="flex items-center gap-2">
        <span className="text-[10px] font-mono text-slate-500">{story.id}</span>
        <span className="ml-auto flex items-center gap-1 text-[10px] text-slate-400">
          <User size={10} />
          {story.persona}
        </span>
      </div>

      {/* Title */}
      <p className="text-xs font-medium text-slate-200 leading-snug line-clamp-2">
        {story.title}
      </p>

      {/* Tags */}
      {story.tags && story.tags.length > 0 && (
        <div className="flex flex-wrap gap-1">
          {story.tags.slice(0, 3).map(tag => (
            <Badge
              key={tag}
              variant="outline"
              className={`text-[10px] border px-1.5 py-0 ${priorityColor(story.tags ?? [])}`}
            >
              {tag}
            </Badge>
          ))}
        </div>
      )}

      {/* NFR count */}
      {story.linked_nfr_ids && story.linked_nfr_ids.length > 0 && (
        <div className="flex items-center gap-1 text-[10px] text-slate-500">
          <Link2 size={10} />
          {story.linked_nfr_ids.length} NFR{story.linked_nfr_ids.length !== 1 ? "s" : ""}
        </div>
      )}
    </div>
  );
}

export function StoryBoardView({ stories }: Props) {
  const grouped = useMemo(() => groupByJourney(stories), [stories]);
  const journeys = Array.from(grouped.keys()).sort();

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex items-center gap-3">
        <h2 className="text-lg font-semibold text-white">Story Board</h2>
        <span className="text-sm text-slate-400">
          {stories.length} stories · {journeys.length} journeys
        </span>
      </div>

      {/* Scrollable columns */}
      <div className="overflow-x-auto pb-4">
        <div
          className="flex gap-4"
          style={{ minWidth: `${journeys.length * 260}px` }}
        >
          {journeys.map(journey => {
            const cols = grouped.get(journey)!;
            return (
              <div key={journey} className="w-60 flex-shrink-0 space-y-2">
                {/* Column header */}
                <div className="flex items-center justify-between px-1">
                  <span className="text-xs font-semibold text-slate-300 truncate" title={journeyLabel(journey)}>
                    {journeyLabel(journey)}
                  </span>
                  <span className="flex-shrink-0 ml-2 rounded-full bg-white/10 px-2 py-0.5 text-[10px] text-slate-400">
                    {cols.length}
                  </span>
                </div>

                {/* Story cards */}
                <div className="space-y-2">
                  {cols.map(s => (
                    <StoryCard key={s.id} story={s} />
                  ))}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
```

---

## Step 8.5 — `HeatmapView.tsx`

**File**: `apps/ui/src/components/blueprint/HeatmapView.tsx`

A dense grid where each cell is a story. Each cell is colored by its combined INVEST+ISO quality score.

### 8.5.1 Score Derivation

The quality report's `story_scores` array (when present) has this shape (from `contracts.py`):
```ts
{
  story_id: string;
  invest: { total_invest: number };   // 0–7 (7 INVEST criteria)
  iso: { total_iso: number };          // 0–4 (4 ISO criteria)
}
```

Normalize: `score = (invest.total_invest + iso.total_iso) / 11` → 0.0–1.0.

If `quality_report` is null or story is not in `story_scores`, use score = `null` (render as grey).

### 8.5.2 Component

```tsx
// apps/ui/src/components/blueprint/HeatmapView.tsx
"use client";

import { useMemo, useState } from "react";
import type { UserStory, QualityReport } from "@/types/blueprint";

interface Props {
  stories: UserStory[];
  qualityReport: QualityReport | null;
}

interface CellData {
  story: UserStory;
  score: number | null;
}

function scoreColor(score: number | null): string {
  if (score === null) return "bg-slate-700 text-slate-500";
  if (score >= 0.75)  return "bg-emerald-600 hover:bg-emerald-500 text-white";
  if (score >= 0.5)   return "bg-amber-500  hover:bg-amber-400  text-white";
  return               "bg-rose-600    hover:bg-rose-500    text-white";
}

function scoreLabel(score: number | null): string {
  if (score === null) return "N/A";
  return `${Math.round(score * 100)}%`;
}

export function HeatmapView({ stories, qualityReport }: Props) {
  const [hovered, setHovered] = useState<string | null>(null);

  const cells: CellData[] = useMemo(() => {
    const scoreMap = new Map<string, number>();
    for (const ss of qualityReport?.story_scores ?? []) {
      const raw = (ss.invest?.total_invest ?? 0) + (ss.iso?.total_iso ?? 0);
      scoreMap.set(ss.story_id, raw / 11);
    }
    return stories.map(s => ({
      story: s,
      score: scoreMap.has(s.id) ? scoreMap.get(s.id)! : null,
    }));
  }, [stories, qualityReport]);

  // Score distribution counts
  const green  = cells.filter(c => c.score !== null && c.score >= 0.75).length;
  const amber  = cells.filter(c => c.score !== null && c.score >= 0.5 && c.score < 0.75).length;
  const red    = cells.filter(c => c.score !== null && c.score < 0.5).length;
  const noData = cells.filter(c => c.score === null).length;

  const active = hovered ? cells.find(c => c.story.id === hovered) : null;

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-wrap items-center gap-4">
        <h2 className="text-lg font-semibold text-white">Quality Heatmap</h2>
        <span className="text-sm text-slate-400">{stories.length} stories</span>

        {/* Legend */}
        <div className="ml-auto flex items-center gap-3 text-xs text-slate-400">
          <span className="flex items-center gap-1"><span className="h-3 w-3 rounded bg-emerald-600 inline-block"/> Pass ({green})</span>
          <span className="flex items-center gap-1"><span className="h-3 w-3 rounded bg-amber-500 inline-block"/> Warn ({amber})</span>
          <span className="flex items-center gap-1"><span className="h-3 w-3 rounded bg-rose-600 inline-block"/> Fail ({red})</span>
          {noData > 0 && (
            <span className="flex items-center gap-1"><span className="h-3 w-3 rounded bg-slate-700 inline-block"/> No data ({noData})</span>
          )}
        </div>
      </div>

      {/* Grid */}
      <div className="grid grid-cols-4 sm:grid-cols-6 md:grid-cols-8 lg:grid-cols-10 gap-2">
        {cells.map(({ story, score }) => (
          <button
            key={story.id}
            onMouseEnter={() => setHovered(story.id)}
            onMouseLeave={() => setHovered(null)}
            className={[
              "relative rounded-lg p-2 text-left transition-all cursor-pointer",
              scoreColor(score),
              hovered === story.id ? "ring-2 ring-white/50 scale-105 z-10" : "",
            ].join(" ")}
          >
            <div className="text-[10px] font-mono font-semibold truncate">
              {story.id}
            </div>
            <div className="text-[10px] mt-0.5 font-medium">
              {scoreLabel(score)}
            </div>
          </button>
        ))}
      </div>

      {/* Tooltip card for hovered story */}
      {active && (
        <div className="rounded-lg border border-white/10 bg-slate-800 p-4 space-y-1 text-sm">
          <div className="flex items-center gap-2">
            <span className="font-mono text-xs text-slate-400">{active.story.id}</span>
            <span className={`ml-auto text-xs font-semibold px-2 py-0.5 rounded ${scoreColor(active.score)}`}>
              {scoreLabel(active.score)}
            </span>
          </div>
          <p className="font-semibold text-white">{active.story.title}</p>
          <p className="text-slate-400 text-xs">{active.story.persona} · {active.story.journey}</p>
          {active.story.tags && active.story.tags.length > 0 && (
            <div className="flex flex-wrap gap-1 pt-1">
              {active.story.tags.map(t => (
                <span key={t} className="rounded bg-white/10 px-1.5 py-0.5 text-[10px] text-slate-300">{t}</span>
              ))}
            </div>
          )}
          {active.score === null && (
            <p className="text-xs text-slate-500 pt-1">
              Quality score not available — run the validation loop to compute INVEST/ISO scores.
            </p>
          )}
        </div>
      )}
    </div>
  );
}
```

---

## Step 8.6 — Wire into `BlueprintClient.tsx`

**File**: `apps/ui/src/app/run/[id]/BlueprintClient.tsx`

Four changes are needed:

### 8.6.1 Add imports

```tsx
// Add to existing import block
import { ViewModeToggle }  from "@/components/blueprint/ViewModeToggle";
import { DocumentView }    from "@/components/blueprint/DocumentView";
import { StoryBoardView }  from "@/components/blueprint/StoryBoardView";
import { HeatmapView }     from "@/components/blueprint/HeatmapView";
import type { ViewMode }   from "@/types/blueprint";
```

### 8.6.2 Add `viewMode` state

Inside `BlueprintClient`, alongside the existing `activeModule` state:

```tsx
const [viewMode, setViewMode] = useState<ViewMode>("blueprint");
```

### 8.6.3 Pass toggle to header

Find the `<BlueprintHeader />` render call and add the toggle as a slot:

```tsx
<BlueprintHeader
  runId={runId}
  data={data}
  viewModeSlot={
    <ViewModeToggle current={viewMode} onChange={setViewMode} />
  }
/>
```

Update `BlueprintHeader.tsx` to accept and render the `viewModeSlot` prop:

```tsx
// In BlueprintHeader.tsx — add to Props interface
interface BlueprintHeaderProps {
  runId: string;
  data: BlueprintData | null;
  viewModeSlot?: React.ReactNode;   // ← add
}

// In the JSX — place in the top-right controls area, e.g. next to the status badge
<div className="flex items-center gap-3">
  {props.viewModeSlot}
  {/* ...existing status badge / download button... */}
</div>
```

### 8.6.4 Conditional main content

Wrap the existing sidebar+panel layout in a check. Replace the current outer `<div>` that wraps sidebar + content with:

```tsx
{viewMode === "blueprint" ? (
  // ── Existing sidebar + panel layout (unchanged) ──────────────────────────
  <div className="flex flex-1 overflow-hidden">
    <BlueprintSidebar
      activeModule={activeModule}
      onSelect={setActiveModule}
      data={data}
    />
    <main className="flex-1 overflow-y-auto p-6">
      {renderPanel()}
    </main>
  </div>
) : viewMode === "document" ? (
  <main className="flex-1 overflow-y-auto p-6">
    <DocumentView artifacts={data?.artifacts ?? []} />
  </main>
) : viewMode === "board" ? (
  <main className="flex-1 overflow-y-auto p-6">
    <StoryBoardView stories={data?.stories ?? []} />
  </main>
) : (
  <main className="flex-1 overflow-y-auto p-6">
    <HeatmapView
      stories={data?.stories ?? []}
      qualityReport={data?.qualityReport ?? null}
    />
  </main>
)}
```

---

## Step 8.7 — URL State Persistence

To allow sharing the exact view mode via URL (e.g. `/run/abc?view=heatmap`), replace the `useState` with a URL-search-param approach using Next.js `useRouter` + `useSearchParams`:

```tsx
"use client";

import { useRouter, useSearchParams } from "next/navigation";
import type { ViewMode } from "@/types/blueprint";

const VALID_MODES: ViewMode[] = ["blueprint", "document", "board", "heatmap"];
function isValidMode(v: string | null): v is ViewMode {
  return VALID_MODES.includes(v as ViewMode);
}

// Inside BlueprintClient:
const searchParams = useSearchParams();
const router = useRouter();

const rawMode = searchParams.get("view");
const viewMode: ViewMode = isValidMode(rawMode) ? rawMode : "blueprint";

function setViewMode(mode: ViewMode) {
  const params = new URLSearchParams(searchParams.toString());
  if (mode === "blueprint") {
    params.delete("view");
  } else {
    params.set("view", mode);
  }
  router.replace(`?${params.toString()}`, { scroll: false });
}
```

> **Note**: `useSearchParams()` requires the component to be wrapped in a `<Suspense>` boundary if used in a Server Component tree. Since `BlueprintClient.tsx` is already a `"use client"` component this is fine, but `page.tsx` must wrap it:
>
> ```tsx
> // apps/ui/src/app/run/[id]/page.tsx
> import { Suspense } from "react";
> import { BlueprintSkeleton } from "@/components/blueprint/BlueprintSkeleton";
>
> export default function Page({ params }: { params: { id: string } }) {
>   return (
>     <Suspense fallback={<BlueprintSkeleton />}>
>       <BlueprintClient runId={params.id} />
>     </Suspense>
>   );
> }
> ```

---

## 10. Completion Checklist

Work through these items in order. Run `tsc --noEmit` after each step.

### Types
- [ ] `ViewMode` union added to `types/blueprint.ts`

### New Components
- [ ] `ViewModeToggle.tsx` created — renders 4 mode buttons, active mode highlighted
- [ ] `DocumentView.tsx` created — fetches `srs_md` artifact, renders with `ReactMarkdown`
- [ ] `StoryBoardView.tsx` created — kanban columns per journey, `StoryCard` per story
- [ ] `HeatmapView.tsx` created — 10-column grid, cells colored by INVEST+ISO score, hover tooltip

### Dependencies
- [ ] `react-markdown` installed (`pnpm add react-markdown`)
- [ ] `@tailwindcss/typography` installed and added to `tailwind.config.ts` (for `DocumentView` prose styles)

### Integration
- [ ] `BlueprintHeader.tsx` accepts `viewModeSlot?: React.ReactNode`
- [ ] `ViewModeToggle` rendered inside `BlueprintHeader` via `viewModeSlot`
- [ ] `BlueprintClient.tsx` imports all 4 new components + `ViewModeToggle`
- [ ] `viewMode` state (or URL param) controlling conditional render
- [ ] All 4 branches render without errors
- [ ] `"blueprint"` mode looks identical to Phases 1–7 (no regression)

### URL State (optional but recommended)
- [ ] `?view=` query param drives `viewMode`
- [ ] `setViewMode` updates URL without full navigation (`router.replace`)
- [ ] `page.tsx` wraps `BlueprintClient` in `<Suspense>` if not already

### TypeScript
- [ ] `tsc --noEmit` passes with zero errors

### Manual QA

| Test | Expected |
|------|---------|
| Default load (no `?view=`) | Blueprint mode, sidebar visible |
| Click "Document" | SRS markdown loads; sidebar hidden |
| Click "Board" | Kanban columns per journey appear |
| Click "Heatmap" | Grid of story cells, colored by score |
| Hover a heatmap cell | Tooltip card shows story title + score |
| Copy URL with `?view=heatmap`, open in new tab | Loads directly in heatmap mode |
| No quality report available | Heatmap shows all grey "N/A" cells |
| SRS artifact not in run | DocumentView shows amber warning message |
| `tsc --noEmit` | Zero errors |

---

## Implementation Notes

### `react-markdown` vs plain `innerHTML`

Use `react-markdown` — it is safe (no raw `dangerouslySetInnerHTML`), handles all CommonMark, and produces native React elements that Tailwind `prose` classes can style. It is already a common dependency in Next.js projects.

### Quality score when `quality_report` is null

The quality validation loop is only run when the pipeline completes all iterations. If a run was halted early, `quality_report` may be null. `HeatmapView` handles this gracefully by showing grey cells and a "No data" legend entry.

### `StoryBoardView` column width

Each column is fixed at `w-60` (240 px) with a `min-width` set on the flex container so horizontal scrolling works on narrow viewports. On wide screens all columns fit without scroll.

### Avoiding sidebar flash on mode switch

When switching away from `"blueprint"` mode and back, the `activeModule` state is preserved (it is not reset). Next time the user returns to blueprint mode the same panel is shown.
