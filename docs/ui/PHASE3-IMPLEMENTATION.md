# Phase 3 — UI/UX Layer (Section B): Step-by-Step Implementation Guide

> **Date**: March 2, 2026  
> **Branch**: `maf`  
> **Target app**: `apps/ui` (Next.js 16, React 19, Tailwind v4)  
> **Prerequisite**: Phase 1 + 2 complete  
> **Reference**: `docs/ui/BLUEPRINT-EXPERIENCE-IMPLEMENTATION.md` § 6

---

## Overview

Phase 3 replaces the `uiux` `PlaceholderPanel` in `BlueprintClient.tsx` with a real interactive **UI/UX Panel** showing:

- **Information Architecture** — sections (name + purpose) and navigation items
- **Screen Cards** — one card per screen: purpose, journey, derived stories, component list as a visual wireframe block, UI acceptance criteria, UI states (loading/error/success/empty), permission requirements
- **Design Tokens** — colors, typography, spacing tokens in a visual row
- **Global Risks** — risk warnings from the UIUX agent

**Data is already loaded** — `data.uiuxPack` is populated from `GET /maf/debug/state/{run_id}/Compose` → `state.uiux_pack` by the existing `useBlueprintData` hook. No new API calls needed.

---

## What This Phase Creates

| File | Type | Purpose |
|------|------|---------|
| `components/blueprint/InfoArchitecture.tsx` | New | IA sections + navigation strip |
| `components/blueprint/WireframeBlock.tsx` | New | Stacked component diagram for a screen |
| `components/blueprint/DesignTokens.tsx` | New | Design token display row (colors, typography, spacing) |
| `components/blueprint/ScreenCard.tsx` | New | Full screen spec card |
| `components/blueprint/UIUXPanel.tsx` | New | Main panel — composes all four above |
| `types/blueprint.ts` | Update | Fix type mismatches vs. actual backend shape |
| `app/run/[id]/BlueprintClient.tsx` | Update | Import + wire `UIUXPanel` for `case "uiux"` |

---

## Step 3.1 — Fix TypeScript Types

> **Critical first step.** The current `blueprint.ts` types were written before inspecting the actual backend Pydantic models. The real shapes differ. Fix them now so the panel code compiles cleanly.

**In `apps/ui/src/types/blueprint.ts`** make these replacements:

### 3.1a — Fix `ScreenSpec`

```typescript
// BEFORE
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

// AFTER — exact match to maf/state/contracts.py ScreenSpec
export interface ScreenSpec {
  name: string;
  purpose: string;
  journey: string | null;
  components: string[];
  derived_from_story_ids: string[];
  ui_acceptance_criteria: string[];        // was ui_ac
  states: Record<string, string>;          // dict[str,str] — e.g. {loading:"Spinner..."}
  permissions_required: string[];          // was permissions (string)
}
```

### 3.1b — Fix `IANode` → `IASection`

```typescript
// REMOVE (IANode is not used by backend)
export interface IANode {
  name: string;
  children?: IANode[];
}

// REPLACE with the actual backend IASection
export interface IASection {
  name: string;
  purpose?: string | null;
}
```

### 3.1c — Fix `InformationArchitecture`

```typescript
// BEFORE
export interface InformationArchitecture {
  sections: string[];
  nav_items: string[];
  tree?: IANode[];
}

// AFTER — exact match to maf/state/contracts.py InformationArchitecture
export interface InformationArchitecture {
  sections: IASection[];           // list[IASection] — objects with name + purpose
  navigation: string[];            // was nav_items
}
```

### 3.1d — Fix `DesignTokens`

```typescript
// BEFORE
export interface DesignTokens {
  primary_color: string;
  border_radius: string;
  font_size_base: string;
  spacing_unit: string;
}

// AFTER — exact match to maf/state/contracts.py DesignTokens
export interface DesignTokens {
  colors: string[];       // list of color values/names
  typography: string[];   // list of font/size descriptors
  spacing: string[];      // list of spacing values
}
```

### 3.1e — Fix `UIUXPack`

```typescript
// BEFORE
export interface UIUXPack {
  information_architecture: InformationArchitecture;
  screens: ScreenSpec[];
  design_tokens: DesignTokens;
  risks: string[];
  version: number;
}

// AFTER — exact match to maf/state/contracts.py UIUXPack
export interface UIUXPack {
  information_architecture: InformationArchitecture;
  screens: ScreenSpec[];
  design_tokens: DesignTokens;
  ui_acceptance_criteria: Record<string, string[]>;  // global dict keyed by screen name
  risks: string[];
}
```

---

## Step 3.2 — Create `InfoArchitecture.tsx`

Create **`apps/ui/src/components/blueprint/InfoArchitecture.tsx`**.

```tsx
// apps/ui/src/components/blueprint/InfoArchitecture.tsx
import { Network, Navigation } from "lucide-react";
import type { InformationArchitecture } from "@/types/blueprint";

interface InfoArchitectureProps {
  ia: InformationArchitecture;
}

export function InfoArchitecture({ ia }: InfoArchitectureProps) {
  return (
    <div className="rounded-xl border border-slate-700/40 bg-slate-900/40 overflow-hidden">
      {/* Header */}
      <div className="flex items-center gap-3 px-5 py-3.5 bg-slate-800/40 border-b border-slate-700/30">
        <div className="flex items-center justify-center w-7 h-7 rounded-md bg-violet-500/10 border border-violet-500/20">
          <Network className="h-3.5 w-3.5 text-violet-400" />
        </div>
        <h3 className="text-sm font-semibold text-slate-100">Information Architecture</h3>
        <span className="ml-auto text-xs text-slate-500">
          {ia.sections.length} section{ia.sections.length !== 1 ? "s" : ""}
        </span>
      </div>

      <div className="p-5 space-y-5">
        {/* IA Sections */}
        {ia.sections.length > 0 && (
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-3">
              Sections
            </p>
            <div className="flex flex-wrap gap-2">
              {ia.sections.map((section, i) => (
                <div
                  key={section.name ?? i}
                  className="flex items-start gap-2.5 rounded-lg bg-slate-800/50 border border-slate-700/30 px-3.5 py-2.5 max-w-xs"
                >
                  <div className="shrink-0 w-5 h-5 rounded-full bg-violet-500/15 flex items-center justify-center mt-0.5">
                    <span className="text-[9px] font-bold text-violet-400">{i + 1}</span>
                  </div>
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-slate-200 leading-snug">
                      {section.name}
                    </p>
                    {section.purpose && (
                      <p className="text-xs text-slate-500 mt-0.5 leading-snug">
                        {section.purpose}
                      </p>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Navigation */}
        {ia.navigation.length > 0 && (
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-3 flex items-center gap-1.5">
              <Navigation className="h-3 w-3" />
              Navigation Items
            </p>
            <div className="flex flex-wrap gap-2">
              {ia.navigation.map((item, i) => (
                <div
                  key={item + i}
                  className="flex items-center gap-1.5 rounded-md border border-slate-700/40 bg-slate-800/30 px-3 py-1.5"
                >
                  {i > 0 && (
                    <span className="text-slate-600 text-xs select-none">›</span>
                  )}
                  <span className="text-sm text-slate-300">{item}</span>
                </div>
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

## Step 3.3 — Create `WireframeBlock.tsx`

Create **`apps/ui/src/components/blueprint/WireframeBlock.tsx`**.  
Renders the screen's `components[]` array as a visual stacked form-field diagram.

```tsx
// apps/ui/src/components/blueprint/WireframeBlock.tsx
import { Square, Type, ToggleLeft, MousePointerClick, List, Table2 } from "lucide-react";

interface WireframeBlockProps {
  components: string[];
  screenName: string;
}

// Map common component name patterns to an icon
function componentIcon(name: string) {
  const n = name.toLowerCase();
  if (n.includes("button") || n.includes("submit") || n.includes("cta"))
    return <MousePointerClick className="h-3.5 w-3.5 text-indigo-400" />;
  if (n.includes("input") || n.includes("field") || n.includes("text"))
    return <Type className="h-3.5 w-3.5 text-blue-400" />;
  if (n.includes("toggle") || n.includes("switch") || n.includes("checkbox"))
    return <ToggleLeft className="h-3.5 w-3.5 text-emerald-400" />;
  if (n.includes("table") || n.includes("grid") || n.includes("list"))
    return <Table2 className="h-3.5 w-3.5 text-amber-400" />;
  if (n.includes("select") || n.includes("dropdown") || n.includes("menu"))
    return <List className="h-3.5 w-3.5 text-orange-400" />;
  return <Square className="h-3.5 w-3.5 text-slate-500" />;
}

export function WireframeBlock({ components, screenName }: WireframeBlockProps) {
  if (components.length === 0) {
    return (
      <div className="rounded-lg border border-dashed border-slate-700/40 px-4 py-6 text-center">
        <p className="text-xs text-slate-600">No components defined</p>
      </div>
    );
  }

  return (
    <div className="rounded-lg border border-slate-700/30 bg-slate-950/40 p-3 space-y-1.5">
      {/* Mock browser chrome */}
      <div className="flex items-center gap-1.5 pb-2 border-b border-slate-700/30 mb-2">
        <div className="w-2 h-2 rounded-full bg-red-500/40" />
        <div className="w-2 h-2 rounded-full bg-yellow-500/40" />
        <div className="w-2 h-2 rounded-full bg-emerald-500/40" />
        <div className="flex-1 h-3.5 rounded bg-slate-800/80 ml-1" />
      </div>
      {components.map((comp, i) => (
        <div
          key={`${screenName}-comp-${i}`}
          className="flex items-center gap-2.5 rounded-md bg-slate-800/60 border border-slate-700/20 px-3 py-2 hover:border-slate-600/40 transition-colors"
        >
          {componentIcon(comp)}
          <span className="text-xs text-slate-300 font-medium truncate flex-1">
            {comp}
          </span>
          <div className="w-8 h-2 rounded-full bg-slate-700/60 shrink-0" />
        </div>
      ))}
    </div>
  );
}
```

---

## Step 3.4 — Create `DesignTokens.tsx`

Create **`apps/ui/src/components/blueprint/DesignTokens.tsx`**.

```tsx
// apps/ui/src/components/blueprint/DesignTokens.tsx
import { Palette, Type, Ruler } from "lucide-react";
import type { DesignTokens as DesignTokensType } from "@/types/blueprint";

interface DesignTokensProps {
  tokens: DesignTokensType;
}

// Try to parse a hex/rgb color from the token string and return it, else null
function extractColor(token: string): string | null {
  const hex = token.match(/#[0-9a-fA-F]{3,8}/);
  if (hex) return hex[0];
  const rgb = token.match(/rgb[a]?\([^)]+\)/);
  if (rgb) return rgb[0];
  return null;
}

export function DesignTokens({ tokens }: DesignTokensProps) {
  const hasContent =
    tokens.colors.length > 0 ||
    tokens.typography.length > 0 ||
    tokens.spacing.length > 0;

  if (!hasContent) return null;

  return (
    <div className="rounded-xl border border-slate-700/40 bg-slate-900/40 overflow-hidden">
      <div className="flex items-center gap-3 px-5 py-3.5 bg-slate-800/40 border-b border-slate-700/30">
        <div className="flex items-center justify-center w-7 h-7 rounded-md bg-pink-500/10 border border-pink-500/20">
          <Palette className="h-3.5 w-3.5 text-pink-400" />
        </div>
        <h3 className="text-sm font-semibold text-slate-100">Design Tokens</h3>
      </div>

      <div className="p-5 grid grid-cols-1 md:grid-cols-3 gap-5">

        {/* Colors */}
        {tokens.colors.length > 0 && (
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-3 flex items-center gap-1.5">
              <Palette className="h-3 w-3" />
              Colors ({tokens.colors.length})
            </p>
            <div className="space-y-2">
              {tokens.colors.map((token, i) => {
                const color = extractColor(token);
                return (
                  <div
                    key={i}
                    className="flex items-center gap-2.5 rounded-md bg-slate-800/50 border border-slate-700/30 px-3 py-2"
                  >
                    {color ? (
                      <div
                        className="w-5 h-5 rounded-md border border-slate-600/40 shrink-0"
                        style={{ backgroundColor: color }}
                      />
                    ) : (
                      <div className="w-5 h-5 rounded-md border border-slate-700/40 bg-slate-700/40 shrink-0" />
                    )}
                    <span className="text-xs text-slate-300 truncate">{token}</span>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* Typography */}
        {tokens.typography.length > 0 && (
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-3 flex items-center gap-1.5">
              <Type className="h-3 w-3" />
              Typography ({tokens.typography.length})
            </p>
            <div className="space-y-2">
              {tokens.typography.map((token, i) => (
                <div
                  key={i}
                  className="flex items-center gap-2 rounded-md bg-slate-800/50 border border-slate-700/30 px-3 py-2"
                >
                  <Type className="h-3.5 w-3.5 text-blue-400 shrink-0" />
                  <span className="text-xs text-slate-300 truncate">{token}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Spacing */}
        {tokens.spacing.length > 0 && (
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-3 flex items-center gap-1.5">
              <Ruler className="h-3 w-3" />
              Spacing ({tokens.spacing.length})
            </p>
            <div className="space-y-2">
              {tokens.spacing.map((token, i) => (
                <div
                  key={i}
                  className="flex items-center gap-2 rounded-md bg-slate-800/50 border border-slate-700/30 px-3 py-2"
                >
                  <Ruler className="h-3.5 w-3.5 text-amber-400 shrink-0" />
                  <span className="text-xs text-slate-300 truncate">{token}</span>
                </div>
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

## Step 3.5 — Create `ScreenCard.tsx`

Create **`apps/ui/src/components/blueprint/ScreenCard.tsx`**.

```tsx
// apps/ui/src/components/blueprint/ScreenCard.tsx
"use client";

import { useState } from "react";
import {
  Monitor, ChevronDown, ChevronRight, BookOpen,
  CheckSquare, Lock, AlertTriangle, Link
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { WireframeBlock } from "./WireframeBlock";
import type { ScreenSpec } from "@/types/blueprint";

interface ScreenCardProps {
  screen: ScreenSpec;
  globalUiAc?: string[];    // from uiux_pack.ui_acceptance_criteria[screen.name]
  index: number;
}

// Format screen name: "Login_Screen" → "Login Screen"
function formatScreenName(name: string): string {
  return name.replace(/[_-]/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

// Journey label colors
function journeyColor(journey: string | null): string {
  if (!journey) return "bg-slate-700/30 text-slate-400 border-slate-600/30";
  const colors = [
    "bg-blue-500/10 text-blue-300 border-blue-500/20",
    "bg-violet-500/10 text-violet-300 border-violet-500/20",
    "bg-emerald-500/10 text-emerald-300 border-emerald-500/20",
    "bg-orange-500/10 text-orange-300 border-orange-500/20",
    "bg-pink-500/10 text-pink-300 border-pink-500/20",
    "bg-cyan-500/10 text-cyan-300 border-cyan-500/20",
  ];
  // Stable color per journey name
  let hash = 0;
  for (let i = 0; i < journey.length; i++) hash = journey.charCodeAt(i) + ((hash << 5) - hash);
  return colors[Math.abs(hash) % colors.length];
}

export function ScreenCard({ screen, globalUiAc, index }: ScreenCardProps) {
  const [expanded, setExpanded] = useState(false);

  // Merge per-screen AC with any global AC passed from uiux_pack.ui_acceptance_criteria
  const allAC = [
    ...(screen.ui_acceptance_criteria ?? []),
    ...(globalUiAc ?? []),
  ];

  // Collect all UI states for display
  const stateEntries = Object.entries(screen.states ?? {});

  return (
    <div className="rounded-xl border border-slate-700/40 bg-slate-900/40 overflow-hidden">

      {/* ── Card header — always visible ─────────────────────────── */}
      <button
        onClick={() => setExpanded((v) => !v)}
        className="w-full text-left group"
      >
        <div className="flex items-start gap-4 px-5 py-4 hover:bg-slate-800/30 transition-colors">
          {/* Screen number badge */}
          <div className="shrink-0 w-8 h-8 rounded-lg bg-green-500/10 border border-green-500/20 flex items-center justify-center mt-0.5">
            <Monitor className="h-4 w-4 text-green-400" />
          </div>

          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-3 flex-wrap">
              <h4 className="text-base font-semibold text-slate-100">
                {formatScreenName(screen.name)}
              </h4>
              {screen.journey && (
                <span
                  className={`text-xs px-2 py-0.5 rounded-md border font-medium ${journeyColor(screen.journey)}`}
                >
                  {screen.journey.replace(/_/g, " ")}
                </span>
              )}
              {screen.permissions_required?.length > 0 && (
                <span className="flex items-center gap-1 text-xs text-slate-500">
                  <Lock className="h-3 w-3" />
                  {screen.permissions_required.join(", ")}
                </span>
              )}
            </div>
            <p className="text-sm text-slate-400 mt-1 leading-snug">{screen.purpose}</p>

            {/* Derived story chips — always visible */}
            {screen.derived_from_story_ids?.length > 0 && (
              <div className="flex items-center gap-1.5 mt-2 flex-wrap">
                <Link className="h-3 w-3 text-slate-600" />
                {screen.derived_from_story_ids.map((sid) => (
                  <Badge
                    key={sid}
                    variant="outline"
                    className="text-[11px] border-indigo-500/25 text-indigo-300 bg-indigo-500/8 py-0"
                  >
                    {sid}
                  </Badge>
                ))}
              </div>
            )}
          </div>

          {/* Component count pill + expand arrow */}
          <div className="shrink-0 flex items-center gap-2">
            <span className="text-xs text-slate-500 bg-slate-800/60 px-2 py-0.5 rounded-full">
              {screen.components?.length ?? 0} components
            </span>
            {expanded ? (
              <ChevronDown className="h-4 w-4 text-slate-500 group-hover:text-slate-300 transition-colors" />
            ) : (
              <ChevronRight className="h-4 w-4 text-slate-500 group-hover:text-slate-300 transition-colors" />
            )}
          </div>
        </div>
      </button>

      {/* ── Expanded detail ───────────────────────────────────────── */}
      {expanded && (
        <div className="border-t border-slate-700/30 px-5 py-5 space-y-5">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">

            {/* Wireframe diagram */}
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-3">
                Component Layout
              </p>
              <WireframeBlock
                components={screen.components ?? []}
                screenName={screen.name}
              />
            </div>

            {/* UI Acceptance Criteria */}
            {allAC.length > 0 && (
              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-3 flex items-center gap-1.5">
                  <CheckSquare className="h-3.5 w-3.5 text-emerald-400" />
                  UI Acceptance Criteria ({allAC.length})
                </p>
                <ul className="space-y-2">
                  {allAC.map((ac, i) => (
                    <li key={i} className="flex gap-2.5 text-sm text-slate-200 leading-snug">
                      <span className="shrink-0 w-5 h-5 rounded-full bg-emerald-500/12 text-emerald-400 flex items-center justify-center text-xs border border-emerald-500/20 mt-0.5">
                        ✓
                      </span>
                      {ac}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>

          {/* UI States */}
          {stateEntries.length > 0 && (
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-3 flex items-center gap-1.5">
                <BookOpen className="h-3.5 w-3.5 text-blue-400" />
                UI States
              </p>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
                {stateEntries.map(([state, description]) => (
                  <div
                    key={state}
                    className="rounded-lg border border-slate-700/30 bg-slate-800/30 px-3 py-2.5"
                  >
                    <p className="text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-1">
                      {state}
                    </p>
                    <p className="text-xs text-slate-300 leading-snug">{description}</p>
                  </div>
                ))}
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

## Step 3.6 — Create `UIUXPanel.tsx`

Create **`apps/ui/src/components/blueprint/UIUXPanel.tsx`**.  
This is the main panel component that `BlueprintClient` will render for `case "uiux"`.

```tsx
// apps/ui/src/components/blueprint/UIUXPanel.tsx
import { Paintbrush, AlertTriangle, Monitor } from "lucide-react";
import { InfoArchitecture } from "./InfoArchitecture";
import { DesignTokens } from "./DesignTokens";
import { ScreenCard } from "./ScreenCard";
import type { UIUXPack } from "@/types/blueprint";

interface UIUXPanelProps {
  uiuxPack: UIUXPack;
}

export function UIUXPanel({ uiuxPack }: UIUXPanelProps) {
  return (
    <div className="h-full flex flex-col overflow-hidden">

      {/* ── Header ─────────────────────────────────────────────── */}
      <div className="shrink-0 px-6 py-5 border-b border-slate-700/50 bg-slate-900/30">
        <div className="flex items-center gap-3">
          <div className="flex items-center justify-center w-9 h-9 rounded-lg bg-green-500/12 border border-green-500/20">
            <Paintbrush className="h-4.5 w-4.5 text-green-400" />
          </div>
          <div>
            <h2 className="text-base font-semibold text-slate-50">UI/UX Specifications</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              {uiuxPack.screens.length} screen{uiuxPack.screens.length !== 1 ? "s" : ""}
              {uiuxPack.information_architecture.sections.length > 0 &&
                ` · ${uiuxPack.information_architecture.sections.length} IA sections`}
            </p>
          </div>
        </div>
      </div>

      {/* ── Scrollable content ──────────────────────────────────── */}
      <div className="flex-1 overflow-y-auto px-4 py-5 space-y-5">

        {/* Information Architecture */}
        {(uiuxPack.information_architecture.sections.length > 0 ||
          uiuxPack.information_architecture.navigation.length > 0) && (
          <InfoArchitecture ia={uiuxPack.information_architecture} />
        )}

        {/* Design Tokens */}
        <DesignTokens tokens={uiuxPack.design_tokens} />

        {/* Screen Cards */}
        {uiuxPack.screens.length > 0 && (
          <div>
            <div className="flex items-center gap-2 mb-4">
              <Monitor className="h-4 w-4 text-slate-400" />
              <h3 className="text-sm font-semibold text-slate-300">
                Screens ({uiuxPack.screens.length})
              </h3>
            </div>
            <div className="space-y-3">
              {uiuxPack.screens.map((screen, i) => (
                <ScreenCard
                  key={screen.name}
                  screen={screen}
                  globalUiAc={uiuxPack.ui_acceptance_criteria?.[screen.name]}
                  index={i}
                />
              ))}
            </div>
          </div>
        )}

        {/* Risks */}
        {uiuxPack.risks?.length > 0 && (
          <div className="rounded-xl border border-amber-500/20 bg-amber-500/5 overflow-hidden">
            <div className="flex items-center gap-3 px-5 py-3.5 border-b border-amber-500/15">
              <AlertTriangle className="h-4 w-4 text-amber-400" />
              <h3 className="text-sm font-semibold text-amber-300">
                Design Risks ({uiuxPack.risks.length})
              </h3>
            </div>
            <ul className="px-5 py-4 space-y-2.5">
              {uiuxPack.risks.map((risk, i) => (
                <li key={i} className="flex gap-3 text-sm text-amber-200/80 leading-snug">
                  <span className="shrink-0 text-amber-500 mt-0.5">⚠</span>
                  {risk}
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* Empty state */}
        {uiuxPack.screens.length === 0 && (
          <div className="flex flex-col items-center justify-center h-56 text-slate-500 gap-3">
            <Paintbrush className="h-10 w-10 opacity-20" />
            <p className="text-sm">No screen specs available for this run.</p>
          </div>
        )}
      </div>
    </div>
  );
}
```

---

## Step 3.7 — Update `BlueprintClient.tsx`

**In `apps/ui/src/app/run/[id]/BlueprintClient.tsx`:**

1. Add the import (alongside existing imports at the top):

```tsx
import { UIUXPanel } from "@/components/blueprint/UIUXPanel";
```

2. Replace the `case "uiux"` block in `renderContent()`:

```tsx
// BEFORE
case "uiux":
  // Phase 3 replaces this with <UIUXPanel />
  return (
    <PlaceholderPanel
      moduleId="uiux"
      count={data!.uiuxPack?.screens?.length}
    />
  );

// AFTER
case "uiux":
  return data!.uiuxPack ? (
    <UIUXPanel uiuxPack={data!.uiuxPack} />
  ) : (
    <PlaceholderPanel moduleId="uiux" />
  );
```

---

## Step 3.8 — Verify TypeScript

Run from `apps/ui`:

```powershell
.\node_modules\.bin\tsc.cmd --noEmit 2>&1 | Select-Object -First 40
```

Expected: zero errors. If there are errors from the type changes, they will be in other components that referenced the old `IANode`, `InformationArchitecture.nav_items`, or `DesignTokens.primary_color` fields. Fix any usages to match the updated types.

---

## Verification Checklist

| Item | Check |
|------|-------|
| `ScreenSpec` type updated (ui_acceptance_criteria, states, permissions_required) | ☐ |
| `IASection` type created (replaces IANode) | ☐ |
| `InformationArchitecture` type updated (sections: IASection[], navigation) | ☐ |
| `DesignTokens` type updated (colors, typography, spacing arrays) | ☐ |
| `UIUXPack` type updated (ui_acceptance_criteria dict added, version removed) | ☐ |
| `InfoArchitecture.tsx` created | ☐ |
| `WireframeBlock.tsx` created | ☐ |
| `DesignTokens.tsx` created | ☐ |
| `ScreenCard.tsx` created | ☐ |
| `UIUXPanel.tsx` created | ☐ |
| `BlueprintClient.tsx` updated (import + case) | ☐ |
| `pnpm tsc --noEmit` → zero errors | ☐ |
| Navigate to `/run/<run_id>` → UI/UX Specs tab shows IA + screens | ☐ |
| Click a screen card → expands with wireframe, AC, states | ☐ |
| Design tokens row renders colors with swatches | ☐ |
| Risks section shows amber warning card | ☐ |

---

## Runtime Behaviour

### Screen Card Expand/Collapse
- All screen cards start collapsed — click to expand
- Expanded state shows: wireframe block, UI acceptance criteria, UI states grid
- Derived story IDs shown as indigo badges always visible in collapsed header

### WireframeBlock Icons
Component names are pattern-matched to icons:
- Contains `button`/`submit`/`cta` → `MousePointerClick` (indigo)
- Contains `input`/`field`/`text` → `Type` (blue)
- Contains `toggle`/`switch`/`checkbox` → `ToggleLeft` (emerald)
- Contains `table`/`grid`/`list` → `Table2` (amber)
- Contains `select`/`dropdown`/`menu` → `List` (orange)
- Anything else → `Square` (slate)

### DesignTokens Color Swatches
Hex codes (`#6366f1`) and `rgb(...)` values are extracted with a regex and rendered as inline color swatches. Non-parseable token strings (like `"indigo-500"`) show a grey placeholder swatch.

### Journey Color Assignment
Each screen card's journey label gets a stable color (hash of the journey string → one of 6 color classes).

---

## Common Issues & Fixes

| Problem | Cause | Fix |
|---------|-------|-----|
| TS error: `Property 'nav_items' does not exist` | Old type used in another file | Update Step 3.1c — `nav_items` → `navigation` |
| TS error: `Property 'primary_color' does not exist` | Old DesignTokens shape | Update Step 3.1d |
| TS error: `'IANode' is not defined` | Removed IANode, forgotten import elsewhere | Replace all `IANode` references with `IASection` |
| Screens tab shows empty | `data.uiuxPack` is null | Pipeline didn't reach UIUX_Design node; check `GET /maf/checkpoints/{run_id}` |
| All AC empty | `ui_acceptance_criteria` name mismatch | Confirm `ScreenSpec.ui_acceptance_criteria` (not `ui_ac`) after type fix |
| Color swatches all grey | Token format like `"indigo-500"` — no hex in string | Expected — falls back to grey swatch; backend can be updated to emit hex values |

---

## File Map After Phase 3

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
├── InfoArchitecture.tsx       ✅ Phase 3  ← NEW
├── WireframeBlock.tsx         ✅ Phase 3  ← NEW
├── DesignTokens.tsx           ✅ Phase 3  ← NEW
├── ScreenCard.tsx             ✅ Phase 3  ← NEW
└── UIUXPanel.tsx              ✅ Phase 3  ← NEW
```

---

## What Phase 4 Will Build Next

Phase 4 replaces the `technical` `PlaceholderPanel` with a real **Technical Panel** showing:
- API endpoint cards (method badge, path, request/response schemas in a collapsible code block)
- Data model cards (pseudo-code class representation, field list, relations)
- UI contracts (screen → API → audit event mapping)
- NFR controls list (per category with icons)

**Key files Phase 4 will create:**
```
components/blueprint/
├── TechnicalPanel.tsx        ← main panel
├── ApiEndpointCard.tsx       ← single API endpoint with method badge + schemas
├── DataModelCard.tsx         ← data model with field table + relations
├── UIContractCard.tsx        ← screen → API mapping card
└── NfrControlList.tsx        ← NFR controls grouped by category
```

Data is already available in `data.devPlan` (type `DevPlan | null`).

---

*Guide created: March 2, 2026 — AIMARES Requirements Engineering Project*
