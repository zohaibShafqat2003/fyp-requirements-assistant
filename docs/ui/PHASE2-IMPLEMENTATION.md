# Phase 2 — Requirements Layer (Section A): Step-by-Step Implementation Guide

> **Date**: March 2, 2026  
> **Branch**: `maf`  
> **Target app**: `apps/ui` (Next.js 16, React 19, Tailwind v4)  
> **Prerequisite**: Phase 1 complete — `BlueprintClient.tsx`, `useBlueprintData.ts`, `types/blueprint.ts` all exist  
> **Reference**: `docs/ui/BLUEPRINT-EXPERIENCE-IMPLEMENTATION.md` § 5

---

## Overview

Phase 2 replaces the `stories` `PlaceholderPanel` in `BlueprintClient.tsx` with a real interactive **Story Table** that:

- Groups all user stories by journey (collapsible sections)
- Renders each story as a clickable row with ID, persona, story title, and priority badge
- Expands inline to show full story text, acceptance criteria, flow steps, linked NFRs, and linked tasks
- Supports live search/filter by ID, persona, journey, or story text

**Data is already available** — `data.stories[]` loads from `GET /maf/debug/state/{run_id}/Compose` via the existing `useBlueprintData` hook. No new API calls needed.

---

## What This Phase Creates

| File | Type | Purpose |
|------|------|---------|
| `components/blueprint/StoryTable.tsx` | New | Outer container — groups stories by journey |
| `components/blueprint/StoryRow.tsx` | New | Single expandable row in the table |
| `components/blueprint/StoryDetail.tsx` | New | Expanded detail panel per story |
| `components/blueprint/StoryFilter.tsx` | New | Search/filter input with count |
| `app/run/[id]/BlueprintClient.tsx` | Update | Import + wire `StoryTable` for `case "stories"` |
| `types/blueprint.ts` | Update | Add optional `title?: string` to `Story` interface |

---

## Step 2.1 — Update `Story` Type

The backend shape includes an optional `title` field (a short label separate from the full `story` text). Add it to the interface in **`apps/ui/src/types/blueprint.ts`**:

```typescript
// BEFORE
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

// AFTER
export interface Story {
  id: string;
  persona: string;
  journey: string;
  title?: string;               // ← add: short label e.g. "Account Authentication"
  story: string;                // full "As a..." text
  objective: string;
  flow: string[];
  ac: string[];
  tags: string[];
  linked_nfr_ids: string[];
}
```

---

## Step 2.2 — Create `StoryFilter.tsx`

Create **`apps/ui/src/components/blueprint/StoryFilter.tsx`**.

```tsx
// apps/ui/src/components/blueprint/StoryFilter.tsx
"use client";

import { Search, X } from "lucide-react";

interface StoryFilterProps {
  value: string;
  onChange: (value: string) => void;
  totalCount: number;
  filteredCount: number;
}

export function StoryFilter({
  value,
  onChange,
  totalCount,
  filteredCount,
}: StoryFilterProps) {
  return (
    <div className="flex items-center gap-3">
      <div className="relative flex-1 max-w-sm">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-slate-400" />
        <input
          type="text"
          placeholder="Filter by ID, persona, journey, or story text..."
          value={value}
          onChange={(e) => onChange(e.target.value)}
          className="w-full rounded-md border border-slate-700/60 bg-slate-800/60 pl-9 pr-8 py-2 text-xs text-slate-200 placeholder:text-slate-500 focus:border-indigo-500/60 focus:outline-none focus:ring-1 focus:ring-indigo-500/30"
        />
        {value && (
          <button
            onClick={() => onChange("")}
            className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-200"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        )}
      </div>
      <span className="text-xs text-slate-400 whitespace-nowrap">
        {value ? (
          <>
            <span className="text-slate-200 font-medium">{filteredCount}</span>
            {" / "}
            <span>{totalCount}</span>
            {" stories"}
          </>
        ) : (
          <>
            <span className="text-slate-200 font-medium">{totalCount}</span>
            {" stories"}
          </>
        )}
      </span>
    </div>
  );
}
```

---

## Step 2.3 — Create `StoryDetail.tsx`

Create **`apps/ui/src/components/blueprint/StoryDetail.tsx`**.  
This is the expanded view shown below a row when a story is clicked.

```tsx
// apps/ui/src/components/blueprint/StoryDetail.tsx
import { Badge } from "@/components/ui/badge";
import type { Story, DevPlan } from "@/types/blueprint";

interface StoryDetailProps {
  story: Story;
  devPlan: DevPlan | null;
}

// ── Priority badge from tags ─────────────────────────────────────────────────
function getPriority(tags: string[]): { label: string; className: string } {
  if (tags.includes("critical") || tags.includes("security"))
    return { label: "P1 — CRITICAL", className: "bg-red-500/20 text-red-300 border-red-500/30" };
  if (tags.includes("core") || tags.includes("billing") || tags.includes("payment"))
    return { label: "P2 — HIGH", className: "bg-orange-500/20 text-orange-300 border-orange-500/30" };
  if (tags.includes("optional") || tags.includes("enhancement"))
    return { label: "P3 — LOW", className: "bg-slate-500/20 text-slate-400 border-slate-600/30" };
  return { label: "P2 — MEDIUM", className: "bg-blue-500/20 text-blue-300 border-blue-500/30" };
}

// ── Tag color ────────────────────────────────────────────────────────────────
function tagColor(tag: string): string {
  if (["security", "critical", "auth"].includes(tag))
    return "bg-red-500/15 text-red-300 border-red-500/25";
  if (["core", "billing", "payment"].includes(tag))
    return "bg-orange-500/15 text-orange-300 border-orange-500/25";
  if (["optional", "enhancement"].includes(tag))
    return "bg-slate-500/15 text-slate-400 border-slate-600/25";
  return "bg-indigo-500/15 text-indigo-300 border-indigo-500/25";
}

export function StoryDetail({ story, devPlan }: StoryDetailProps) {
  // Linked tasks from dev_plan.tasks[] where story.id ∈ task.story_ids
  const linkedTasks =
    devPlan?.tasks?.filter((t) => t.story_ids?.includes(story.id)) ?? [];

  // Linked API paths from dev_plan.ui_contracts[] where story.id ∈ derived_from_story_ids
  const linkedApis =
    devPlan?.ui_contracts
      ?.filter((c) => c.derived_from_story_ids?.includes(story.id))
      .flatMap((c) => c.api_calls ?? []) ?? [];

  const priority = getPriority(story.tags);

  return (
    <div className="border-t border-slate-700/40 bg-slate-900/50 px-4 py-5 space-y-5">

      {/* Row 1: Full story text + priority */}
      <div className="flex items-start justify-between gap-4">
        <p className="text-sm text-slate-200 leading-relaxed italic">
          &ldquo;{story.story}&rdquo;
        </p>
        <span
          className={`shrink-0 text-[10px] font-semibold px-2 py-0.5 rounded border ${priority.className}`}
        >
          {priority.label}
        </span>
      </div>

      {/* Row 2: Objective */}
      {story.objective && (
        <div>
          <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500 mb-1">
            Objective
          </p>
          <p className="text-xs text-slate-300">{story.objective}</p>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">

        {/* User Flow */}
        {story.flow?.length > 0 && (
          <div>
            <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500 mb-2">
              User Flow ({story.flow.length} steps)
            </p>
            <ol className="space-y-1">
              {story.flow.map((step, i) => (
                <li key={i} className="flex gap-2 text-xs text-slate-300">
                  <span className="shrink-0 w-4 h-4 rounded-full bg-indigo-500/20 text-indigo-300 flex items-center justify-center text-[9px] font-bold">
                    {i + 1}
                  </span>
                  {step}
                </li>
              ))}
            </ol>
          </div>
        )}

        {/* Acceptance Criteria */}
        {story.ac?.length > 0 && (
          <div>
            <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500 mb-2">
              Acceptance Criteria ({story.ac.length})
            </p>
            <ul className="space-y-1">
              {story.ac.slice(0, 6).map((criterion, i) => (
                <li key={i} className="flex gap-2 text-xs text-slate-300">
                  <span className="shrink-0 text-emerald-400 mt-0.5">✓</span>
                  {criterion}
                </li>
              ))}
              {story.ac.length > 6 && (
                <li className="text-xs text-slate-500 italic">
                  +{story.ac.length - 6} more criteria
                </li>
              )}
            </ul>
          </div>
        )}
      </div>

      {/* Tags row */}
      {story.tags?.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {story.tags.map((tag) => (
            <span
              key={tag}
              className={`text-[10px] px-2 py-0.5 rounded border font-medium ${tagColor(tag)}`}
            >
              {tag}
            </span>
          ))}
        </div>
      )}

      {/* Bottom row: Linked NFRs, APIs, Tasks */}
      <div className="flex flex-wrap gap-4 pt-2 border-t border-slate-700/30">

        {story.linked_nfr_ids?.length > 0 && (
          <div>
            <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500 mb-1.5">
              Linked NFRs
            </p>
            <div className="flex flex-wrap gap-1">
              {story.linked_nfr_ids.map((nfr) => (
                <Badge
                  key={nfr}
                  variant="outline"
                  className="text-[10px] border-purple-500/30 text-purple-300 bg-purple-500/10"
                >
                  {nfr}
                </Badge>
              ))}
            </div>
          </div>
        )}

        {linkedApis.length > 0 && (
          <div>
            <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500 mb-1.5">
              API Calls
            </p>
            <div className="flex flex-wrap gap-1">
              {linkedApis.map((api, i) => (
                <Badge
                  key={i}
                  variant="outline"
                  className="text-[10px] border-yellow-500/30 text-yellow-300 bg-yellow-500/10 font-mono"
                >
                  {api.method} {api.path}
                </Badge>
              ))}
            </div>
          </div>
        )}

        {linkedTasks.length > 0 && (
          <div>
            <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500 mb-1.5">
              Dev Tasks
            </p>
            <div className="flex flex-wrap gap-1">
              {linkedTasks.map((task) => (
                <Badge
                  key={task.task_id}
                  variant="outline"
                  className="text-[10px] border-slate-500/30 text-slate-400 bg-slate-700/30"
                >
                  {task.title}
                </Badge>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
```

---

## Step 2.4 — Create `StoryRow.tsx`

Create **`apps/ui/src/components/blueprint/StoryRow.tsx`**.  
A single row in the table — click to expand/collapse `StoryDetail`.

```tsx
// apps/ui/src/components/blueprint/StoryRow.tsx
"use client";

import { useState } from "react";
import { ChevronRight } from "lucide-react";
import { StoryDetail } from "./StoryDetail";
import type { Story, DevPlan } from "@/types/blueprint";

interface StoryRowProps {
  story: Story;
  devPlan: DevPlan | null;
}

// Re-export helper so StoryTable can also use it for the journey header count
export function getPriorityBadge(tags: string[]): { label: string; className: string } {
  if (tags.includes("critical") || tags.includes("security"))
    return { label: "P1", className: "bg-red-500/20 text-red-300 border-red-500/30" };
  if (tags.includes("core") || tags.includes("billing") || tags.includes("payment"))
    return { label: "P2", className: "bg-orange-500/20 text-orange-300 border-orange-500/30" };
  if (tags.includes("optional") || tags.includes("enhancement"))
    return { label: "P3", className: "bg-slate-600/30 text-slate-400 border-slate-600/30" };
  return { label: "P2", className: "bg-blue-500/20 text-blue-300 border-blue-500/30" };
}

export function StoryRow({ story, devPlan }: StoryRowProps) {
  const [expanded, setExpanded] = useState(false);
  const priority = getPriorityBadge(story.tags);

  // Derive a display title: use title field if present, else truncate story text
  const displayTitle =
    story.title ??
    (story.story
      ? story.story.replace(/^As an? [^,]+,?\s*/i, "").slice(0, 72) + "…"
      : story.id);

  return (
    <div className="border-b border-slate-700/30 last:border-0">
      <button
        onClick={() => setExpanded((v) => !v)}
        className="w-full text-left px-4 py-3 hover:bg-slate-800/40 transition-colors grid grid-cols-[80px_140px_1fr_56px_24px] items-center gap-3"
      >
        {/* ID */}
        <span className="text-xs font-mono text-indigo-300 truncate">
          {story.id}
        </span>

        {/* Persona */}
        <span className="text-xs text-slate-400 truncate">{story.persona}</span>

        {/* Story title */}
        <span className="text-xs text-slate-200 truncate">{displayTitle}</span>

        {/* Priority badge */}
        <span
          className={`text-[10px] font-semibold px-1.5 py-0.5 rounded border text-center ${priority.className}`}
        >
          {priority.label}
        </span>

        {/* Chevron */}
        <ChevronRight
          className={`h-3.5 w-3.5 text-slate-500 transition-transform ${
            expanded ? "rotate-90" : ""
          }`}
        />
      </button>

      {expanded && <StoryDetail story={story} devPlan={devPlan} />}
    </div>
  );
}
```

---

## Step 2.5 — Create `StoryTable.tsx`

Create **`apps/ui/src/components/blueprint/StoryTable.tsx`**.  
This is the main panel component that `BlueprintClient` will render.

```tsx
// apps/ui/src/components/blueprint/StoryTable.tsx
"use client";

import { useState, useMemo } from "react";
import { ClipboardList, ChevronDown, ChevronRight } from "lucide-react";
import { StoryFilter } from "./StoryFilter";
import { StoryRow } from "./StoryRow";
import type { Story, DevPlan } from "@/types/blueprint";

interface StoryTableProps {
  stories: Story[];
  devPlan: DevPlan | null;
}

export function StoryTable({ stories, devPlan }: StoryTableProps) {
  const [filter, setFilter] = useState("");
  const [collapsedJourneys, setCollapsedJourneys] = useState<Set<string>>(
    new Set()
  );

  // ── Filter logic ────────────────────────────────────────────────────
  const q = filter.toLowerCase().trim();

  const filteredStories = useMemo(() => {
    if (!q) return stories;
    return stories.filter(
      (s) =>
        s.id.toLowerCase().includes(q) ||
        s.persona.toLowerCase().includes(q) ||
        s.journey.toLowerCase().includes(q) ||
        s.story.toLowerCase().includes(q) ||
        s.title?.toLowerCase().includes(q) ||
        s.tags.some((t) => t.toLowerCase().includes(q))
    );
  }, [stories, q]);

  // ── Group by journey ────────────────────────────────────────────────
  const journeyGroups = useMemo(() => {
    const map = new Map<string, Story[]>();
    for (const story of filteredStories) {
      const key = story.journey || "uncategorised";
      if (!map.has(key)) map.set(key, []);
      map.get(key)!.push(story);
    }
    return Array.from(map.entries()).sort(([a], [b]) => a.localeCompare(b));
  }, [filteredStories]);

  const toggleJourney = (journey: string) => {
    setCollapsedJourneys((prev) => {
      const next = new Set(prev);
      if (next.has(journey)) next.delete(journey);
      else next.add(journey);
      return next;
    });
  };

  // ── Format journey key as readable string ───────────────────────────
  const formatJourney = (key: string) =>
    key.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());

  return (
    <div className="h-full flex flex-col overflow-hidden">

      {/* ── Header bar ─────────────────────────────────────────────── */}
      <div className="shrink-0 px-6 py-4 border-b border-slate-700/50 flex items-center justify-between gap-4">
        <div className="flex items-center gap-2">
          <ClipboardList className="h-4 w-4 text-blue-400" />
          <h2 className="text-sm font-semibold text-slate-100">User Stories</h2>
          <span className="text-xs text-slate-500">
            {journeyGroups.length} journey{journeyGroups.length !== 1 ? "s" : ""}
          </span>
        </div>
        <StoryFilter
          value={filter}
          onChange={setFilter}
          totalCount={stories.length}
          filteredCount={filteredStories.length}
        />
      </div>

      {/* ── Table column headers ────────────────────────────────────── */}
      <div className="shrink-0 px-4 py-2 border-b border-slate-700/30 grid grid-cols-[80px_140px_1fr_56px_24px] gap-3">
        {["ID", "PERSONA", "STORY", "PRI", ""].map((h) => (
          <span key={h} className="text-[10px] font-semibold tracking-wider text-slate-500">
            {h}
          </span>
        ))}
      </div>

      {/* ── Scrollable journey groups ───────────────────────────────── */}
      <div className="flex-1 overflow-y-auto">
        {journeyGroups.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-48 text-slate-500 text-sm gap-2">
            <ClipboardList className="h-8 w-8 opacity-30" />
            <p>No stories match &ldquo;{filter}&rdquo;</p>
          </div>
        ) : (
          journeyGroups.map(([journey, journeyStories]) => {
            const isCollapsed = collapsedJourneys.has(journey);
            return (
              <div key={journey} className="border-b border-slate-700/20 last:border-0">

                {/* Journey heading row */}
                <button
                  onClick={() => toggleJourney(journey)}
                  className="w-full flex items-center gap-2 px-4 py-2.5 bg-slate-800/30 hover:bg-slate-800/50 transition-colors text-left"
                >
                  {isCollapsed ? (
                    <ChevronRight className="h-3 w-3 text-slate-400 shrink-0" />
                  ) : (
                    <ChevronDown className="h-3 w-3 text-slate-400 shrink-0" />
                  )}
                  <span className="text-[11px] font-semibold tracking-wider text-slate-300 uppercase">
                    {formatJourney(journey)}
                  </span>
                  <span className="ml-auto text-[10px] text-slate-500">
                    {journeyStories.length} stor{journeyStories.length !== 1 ? "ies" : "y"}
                  </span>
                </button>

                {/* Story rows */}
                {!isCollapsed && (
                  <div>
                    {journeyStories.map((story) => (
                      <StoryRow key={story.id} story={story} devPlan={devPlan} />
                    ))}
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
```

---

## Step 2.6 — Update `BlueprintClient.tsx`

Replace the `case "stories"` placeholder with the real `StoryTable` component.

**In `apps/ui/src/app/run/[id]/BlueprintClient.tsx`:**

1. Add the import at the top of the file (alongside existing imports):
```tsx
import { StoryTable } from "@/components/blueprint/StoryTable";
```

2. Replace the `case "stories"` block in `renderContent()`:
```tsx
// BEFORE
case "stories":
  // Phase 2 replaces this with <StoryTable />
  return (
    <PlaceholderPanel
      moduleId="stories"
      count={data!.stories.length}
    />
  );

// AFTER
case "stories":
  return (
    <StoryTable
      stories={data!.stories}
      devPlan={data!.devPlan}
    />
  );
```

---

## Step 2.7 — Verify TypeScript

Run from `apps/ui`:

```powershell
.\node_modules\.bin\tsc.cmd --noEmit 2>&1 | Select-Object -First 40
```

Expected: zero errors in new files. Pre-existing Tailwind lint warnings in `RunClient.tsx`, `NavBar.tsx`, `RequirementsIntakeWizard.tsx` are not regressions.

---

## Verification Checklist

| Item | Check |
|------|-------|
| `StoryFilter.tsx` created | ☐ |
| `StoryDetail.tsx` created | ☐ |
| `StoryRow.tsx` created | ☐ |
| `StoryTable.tsx` created | ☐ |
| `BlueprintClient.tsx` updated (import + case) | ☐ |
| `Story` type has `title?: string` | ☐ |
| `pnpm tsc --noEmit` → zero errors | ☐ |
| Navigate to `/run/<run_id>` → Stories tab shows grouped table | ☐ |
| Click a story row → expands with AC, flow, tags | ☐ |
| Type in filter → rows narrow in real-time | ☐ |
| Click journey heading → collapses/expands that group | ☐ |

---

## Runtime Behaviour

### Filter
- Matches on: `id`, `persona`, `journey`, `story` text, `title`, `tags`
- Case-insensitive, live (no debounce needed at this scale)
- Shows `{filtered} / {total} stories` count when active

### Priority Derivation

Since the story schema has `tags[]` but no explicit `priority` field, priority is derived:

| Tags contain | Priority |
|---|---|
| `"critical"` or `"security"` | P1 — CRITICAL (red) |
| `"core"`, `"billing"`, or `"payment"` | P2 — HIGH (orange) |
| `"optional"` or `"enhancement"` | P3 — LOW (slate) |
| anything else | P2 — MEDIUM (blue) |

> To add an explicit priority field, add `priority?: "p1" | "p2" | "p3"` to the `Story` interface in `types/blueprint.ts` and update the BA agent's output schema in `maf/state/contracts.py`.

### Cross-references in StoryDetail

`StoryDetail` receives `devPlan` and performs local lookups:
- **API Calls**: filters `devPlan.ui_contracts` where `derived_from_story_ids` includes `story.id`, then flattens `api_calls`
- **Dev Tasks**: filters `devPlan.tasks` where `story_ids` includes `story.id`
- Both degrade gracefully to empty when `devPlan` is null

---

## Common Issues & Fixes

| Problem | Cause | Fix |
|---------|-------|-----|
| Stories grouped under `"uncategorised"` | `story.journey` is null/empty in data | Backend BA agent should always set `journey`; check `state.stories[].journey` in DevTools Network |
| `story.title` always undefined | Field not returned by backend | Fall back is already handled: display text extracted from `story.story` |
| `getPriorityBadge` not exported | Forgot to export from StoryRow | Ensure `export function getPriorityBadge` (not just `function`) |
| `StoryTable` shows blank | `data.stories` is empty array | Check `GET /maf/debug/state/{run_id}/Compose` response in Network — confirm `state.stories` is populated |
| `devPlan` null → linked APIs missing | Pipeline didn't reach DevPlan node | Normal for partial runs; linked API section simply renders empty |
| Type error on `story.title` | `title` not in Story interface | Complete Step 2.1 to add `title?: string` |

---

## File Map After Phase 2

```
apps/ui/src/components/blueprint/
├── BlueprintHeader.tsx        ✅ Phase 1
├── BlueprintSidebar.tsx       ✅ Phase 1
├── BlueprintSkeleton.tsx      ✅ Phase 1
├── PlaceholderPanel.tsx       ✅ Phase 1
├── StoryFilter.tsx            ✅ Phase 2  ← NEW
├── StoryDetail.tsx            ✅ Phase 2  ← NEW
├── StoryRow.tsx               ✅ Phase 2  ← NEW
├── StoryTable.tsx             ✅ Phase 2  ← NEW
└── nodes/                     (empty — reserved for Phase 7)
```

---

## What Phase 3 Will Build Next

Phase 3 replaces the `uiux` `PlaceholderPanel` with a real **UI/UX Panel** showing:
- Information Architecture (sections + navigation)
- Screen cards with component wireframe blocks
- Design token row
- WCAG notes + UI acceptance criteria per screen

**Key files Phase 3 will create:**
```
components/blueprint/
├── UIUXPanel.tsx         ← main panel
├── ScreenCard.tsx        ← individual screen spec card
├── WireframeBlock.tsx    ← component list visualized as stacked blocks
├── DesignTokens.tsx      ← design token display row
└── InfoArchitecture.tsx  ← IA sections + navigation
```

Data is already available in `data.uiuxPack` (type `UIUXPack | null`).

---

*Guide created: March 2, 2026 — AIMARES Requirements Engineering Project*
