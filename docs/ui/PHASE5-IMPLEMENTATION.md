# Phase 5 — Quality Layer (Section D): Step-by-Step Implementation Guide

> **Date**: March 2, 2026  
> **Branch**: `maf`  
> **Target app**: `apps/ui` (Next.js 16, React 19, Tailwind v4)  
> **Prerequisite**: Phase 1 + 2 + 3 + 4 complete, `tsc --noEmit` clean  
> **Reference**: `docs/ui/BLUEPRINT-EXPERIENCE-IMPLEMENTATION.md` § 8

---

## Overview

Phase 5 enhances the existing `case "quality"` panel in `BlueprintClient.tsx`. The two existing panels (`QualityPanel`, `GapPanel`) already work but are rendered as a raw scrollable div. This phase **wraps them** in a `QualitySection` that adds:

- **Quality Score Gauge** — circular SVG arc showing the pipeline's normalized 0–1 score from `data.qualityScore`
- **Loop History Timeline** — one card per iteration showing `iter_no`, decision, `quality_score_prev → quality_score`, delta, and stop reason
- **Routing Banner** — "Passed on iteration N" or "Max iterations reached" derived from `data.iterNo` + `data.loopHistory`
- **Existing panels below** — `QualityPanel` (INVEST/ISO scores) + `GapPanel` (coverage/gaps) unchanged

**All data is already loaded** — `data.qualityScore`, `data.iterNo`, `data.loopHistory`, `data.qualityReport`, `data.gapReport` all come from the Compose checkpoint via `useBlueprintData`. No new API calls.

---

## What This Phase Creates / Updates

| File | Type | Purpose |
|------|------|---------|
| `types/blueprint.ts` | Update | Fix `LoopRecord` fields to match actual backend `contracts.py` |
| `components/blueprint/QualityGauge.tsx` | New | Circular SVG arc quality score indicator |
| `components/blueprint/LoopTimeline.tsx` | New | Validation loop history (iter 0 → iter N) |
| `components/blueprint/QualitySection.tsx` | New | Main composed quality panel |
| `app/run/[id]/BlueprintClient.tsx` | Update | Replace raw div with `<QualitySection />` |

---

## Step 5.1 — Fix `LoopRecord` Type

> **Critical first step.** The current `LoopRecord` in `blueprint.ts` was written with guessed fields. The actual backend `LoopRecord` (in `maf/state/contracts.py`) has completely different fields.

**File**: `apps/ui/src/types/blueprint.ts`

```typescript
// BEFORE (wrong — these fields do not exist in backend)
export interface LoopRecord {
  iter_no: number;
  decision: "pass" | "loop" | "fix";
  quality_score_before: number;
  quality_score_after: number | null;
  gap_count: number;
}

// AFTER — exact match to maf/state/contracts.py LoopRecord
export interface LoopRecord {
  iter_no: number;
  decision: string;               // "pass" | "loop" | "route_to_compose" | etc.
  guard: string | null;           // guard expression that triggered decision
  reason: string | null;          // human-readable reason
  quality_score: float | null;    // score AFTER this iteration
  quality_score_prev: float | null; // score BEFORE this iteration
  delta: float | null;            // quality_score - quality_score_prev
}
```

> **Note:** Use `number` not `float` in TypeScript — `float` is a Python-only type.

---

## Step 5.2 — Create `QualityGauge.tsx`

**File**: `apps/ui/src/components/blueprint/QualityGauge.tsx`

A pure SVG circular arc gauge. No external library needed.

- Score 0–1 maps to 0°–270° arc (three-quarter circle)
- Color: red < 0.5, amber 0.5–0.75, green ≥ 0.75
- Shows percentage in center + label below

```tsx
// apps/ui/src/components/blueprint/QualityGauge.tsx
"use client";

interface Props {
  score: number;       // 0.0 – 1.0
  size?: number;       // SVG width/height in px, default 120
}

function getColor(score: number): string {
  if (score >= 0.75) return "#22c55e";   // green-500
  if (score >= 0.5)  return "#f59e0b";   // amber-500
  return "#ef4444";                       // red-500
}

export function QualityGauge({ score, size = 120 }: Props) {
  const pct = Math.round(Math.max(0, Math.min(1, score)) * 100);
  const color = getColor(score);

  // SVG arc parameters — 270° sweep starting at 135° (bottom-left)
  const radius = 44;
  const cx = size / 2;
  const cy = size / 2;
  const startAngle = 135;   // degrees
  const sweepAngle = 270;   // total sweep
  const filledSweep = sweepAngle * Math.max(0, Math.min(1, score));

  function polarToCart(angleDeg: number, r: number) {
    const rad = ((angleDeg - 90) * Math.PI) / 180;
    return {
      x: cx + r * Math.cos(rad),
      y: cy + r * Math.sin(rad),
    };
  }

  function describeArc(startDeg: number, endDeg: number, r: number): string {
    const s = polarToCart(startDeg, r);
    const e = polarToCart(endDeg, r);
    const largeArc = endDeg - startDeg > 180 ? 1 : 0;
    return `M ${s.x} ${s.y} A ${r} ${r} 0 ${largeArc} 1 ${e.x} ${e.y}`;
  }

  const trackPath  = describeArc(startAngle, startAngle + sweepAngle, radius);
  const filledPath = filledSweep > 0
    ? describeArc(startAngle, startAngle + filledSweep, radius)
    : null;

  return (
    <div className="flex flex-col items-center gap-1">
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
        {/* Track */}
        <path
          d={trackPath}
          fill="none"
          stroke="#334155"      /* slate-700 */
          strokeWidth="8"
          strokeLinecap="round"
        />
        {/* Filled arc */}
        {filledPath && (
          <path
            d={filledPath}
            fill="none"
            stroke={color}
            strokeWidth="8"
            strokeLinecap="round"
          />
        )}
        {/* Center percentage */}
        <text
          x={cx}
          y={cy + 6}
          textAnchor="middle"
          fontSize="20"
          fontWeight="bold"
          fill={color}
          fontFamily="monospace"
        >
          {pct}%
        </text>
      </svg>
      <p className="text-xs text-slate-400 font-medium">Quality Score</p>
    </div>
  );
}
```

---

## Step 5.3 — Create `LoopTimeline.tsx`

**File**: `apps/ui/src/components/blueprint/LoopTimeline.tsx`

Renders `loopHistory: LoopRecord[]` as a vertical timeline. Each entry shows:
- Iteration number badge
- Decision badge (green=pass, amber=loop, blue=fix/route)
- Score arrow: `quality_score_prev → quality_score` with delta
- Guard expression (if any)
- Reason text (if any)

```tsx
// apps/ui/src/components/blueprint/LoopTimeline.tsx
"use client";

import { ArrowRight, CheckCircle2, RefreshCw, Wrench } from "lucide-react";
import type { LoopRecord } from "@/types/blueprint";

function DecisionBadge({ decision }: { decision: string }) {
  const lower = decision.toLowerCase();
  if (lower === "pass" || lower.includes("compose")) {
    return (
      <span className="flex items-center gap-1 rounded px-2 py-0.5 text-xs font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
        <CheckCircle2 className="h-3 w-3" />
        {decision}
      </span>
    );
  }
  if (lower === "loop") {
    return (
      <span className="flex items-center gap-1 rounded px-2 py-0.5 text-xs font-bold bg-amber-500/20 text-amber-300 border border-amber-500/30">
        <RefreshCw className="h-3 w-3" />
        loop
      </span>
    );
  }
  return (
    <span className="flex items-center gap-1 rounded px-2 py-0.5 text-xs font-bold bg-sky-500/20 text-sky-300 border border-sky-500/30">
      <Wrench className="h-3 w-3" />
      {decision}
    </span>
  );
}

function ScoreArrow({
  prev,
  curr,
  delta,
}: {
  prev: number | null;
  curr: number | null;
  delta: number | null;
}) {
  const fmt = (n: number | null) =>
    n !== null ? `${Math.round(n * 100)}%` : "—";

  const deltaColor =
    delta === null
      ? "text-slate-500"
      : delta > 0
      ? "text-emerald-400"
      : delta < 0
      ? "text-red-400"
      : "text-slate-400";

  return (
    <div className="flex items-center gap-1.5 text-xs font-mono">
      <span className="text-slate-400">{fmt(prev)}</span>
      <ArrowRight className="h-3 w-3 text-slate-600" />
      <span className="text-slate-200 font-bold">{fmt(curr)}</span>
      {delta !== null && (
        <span className={`${deltaColor} text-xs`}>
          ({delta > 0 ? "+" : ""}
          {Math.round(delta * 100)}%)
        </span>
      )}
    </div>
  );
}

export function LoopTimeline({ records }: { records: LoopRecord[] }) {
  if (!records?.length) {
    return (
      <p className="text-xs text-slate-500 italic">No loop history recorded.</p>
    );
  }

  return (
    <div className="relative space-y-3">
      {/* Vertical connecting line */}
      {records.length > 1 && (
        <div className="absolute left-[15px] top-8 bottom-4 w-px bg-slate-700" />
      )}

      {records.map((rec: LoopRecord, i: number) => (
        <div key={i} className="flex gap-3">
          {/* Iteration circle */}
          <div className="shrink-0 h-8 w-8 rounded-full border-2 border-slate-600 bg-slate-800 flex items-center justify-center z-10">
            <span className="text-xs font-bold text-slate-300">{rec.iter_no}</span>
          </div>

          {/* Content card */}
          <div className="flex-1 rounded-lg border border-slate-700/50 bg-slate-800/40 px-3 py-2 space-y-1.5">
            <div className="flex items-center gap-2 flex-wrap">
              <DecisionBadge decision={rec.decision} />
              <ScoreArrow
                prev={rec.quality_score_prev}
                curr={rec.quality_score}
                delta={rec.delta}
              />
            </div>
            {rec.guard && (
              <p className="text-xs font-mono text-slate-500">
                guard: <span className="text-slate-400">{rec.guard}</span>
              </p>
            )}
            {rec.reason && (
              <p className="text-xs text-slate-400 leading-relaxed">{rec.reason}</p>
            )}
          </div>
        </div>
      ))}
    </div>
  );
}
```

---

## Step 5.4 — Create `QualitySection.tsx`

**File**: `apps/ui/src/components/blueprint/QualitySection.tsx`

Main composed panel. Layout:
1. **Header row** — gauge (left) + routing banner (right) + iter count
2. **Loop Timeline** — collapsible
3. **Divider**
4. **Existing `QualityPanel`** (INVEST/ISO per-story scores)
5. **Existing `GapPanel`** (coverage / gaps / duplicates)

```tsx
// apps/ui/src/components/blueprint/QualitySection.tsx
"use client";

import { useState } from "react";
import { ShieldCheck, ChevronDown, ChevronRight, CheckCircle2, AlertTriangle, XCircle } from "lucide-react";
import type { QualityReport } from "@/types/quality";
import type { GapReport } from "@/types/gaps";
import type { LoopRecord } from "@/types/blueprint";
import { QualityGauge } from "./QualityGauge";
import { LoopTimeline } from "./LoopTimeline";
import { QualityPanel } from "@/components/QualityPanel";
import { GapPanel } from "@/components/GapPanel";

interface Props {
  qualityScore:   number | null;
  iterNo:         number;
  loopHistory:    LoopRecord[];
  qualityReport:  QualityReport | null;
  gapReport:      GapReport | null;
}

function RoutingBanner({
  score,
  iterNo,
  loopHistory,
}: {
  score: number | null;
  iterNo: number;
  loopHistory: LoopRecord[];
}) {
  // Determine final decision from last loop record
  const lastRecord = loopHistory.length > 0
    ? loopHistory[loopHistory.length - 1]
    : null;
  const finalDecision = lastRecord?.decision?.toLowerCase() ?? "pass";
  const passed = finalDecision === "pass" || finalDecision.includes("compose");

  // Build stop reason from last record
  const stopReason = lastRecord?.reason ?? null;

  if (passed) {
    return (
      <div className="flex-1 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 flex items-start gap-3">
        <CheckCircle2 className="h-5 w-5 text-emerald-400 shrink-0 mt-0.5" />
        <div>
          <p className="text-sm font-bold text-emerald-300">
            Passed on iteration {iterNo}
          </p>
          {stopReason && (
            <p className="text-xs text-emerald-400/70 mt-0.5">{stopReason}</p>
          )}
        </div>
      </div>
    );
  }

  // Check if it hit max iterations
  const hitMaxIter = finalDecision.includes("max") || iterNo >= 2;
  if (hitMaxIter) {
    return (
      <div className="flex-1 rounded-lg border border-amber-500/30 bg-amber-500/10 px-4 py-3 flex items-start gap-3">
        <AlertTriangle className="h-5 w-5 text-amber-400 shrink-0 mt-0.5" />
        <div>
          <p className="text-sm font-bold text-amber-300">
            Max iterations reached ({iterNo})
          </p>
          {stopReason && (
            <p className="text-xs text-amber-400/70 mt-0.5">{stopReason}</p>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="flex-1 rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-3 flex items-start gap-3">
      <XCircle className="h-5 w-5 text-red-400 shrink-0 mt-0.5" />
      <div>
        <p className="text-sm font-bold text-red-300">
          Quality check did not pass
        </p>
        {stopReason && (
          <p className="text-xs text-red-400/70 mt-0.5">{stopReason}</p>
        )}
      </div>
    </div>
  );
}

export function QualitySection({
  qualityScore,
  iterNo,
  loopHistory,
  qualityReport,
  gapReport,
}: Props) {
  const [timelineOpen, setTimelineOpen] = useState(false);

  const score = qualityScore ?? 0;

  return (
    <div className="h-full overflow-y-auto px-6 py-5 space-y-6">
      {/* Panel header */}
      <div className="flex items-center gap-3">
        <ShieldCheck className="h-5 w-5 text-emerald-400 shrink-0" />
        <div>
          <h2 className="text-base font-bold text-slate-100">Quality Report</h2>
          <p className="text-xs text-slate-500">
            {iterNo} iteration{iterNo !== 1 ? "s" : ""} · {loopHistory.length} loop record{loopHistory.length !== 1 ? "s" : ""}
          </p>
        </div>
      </div>

      {/* Gauge + Routing Banner row */}
      {qualityScore !== null && (
        <div className="flex items-center gap-6">
          <QualityGauge score={score} size={120} />
          <RoutingBanner
            score={qualityScore}
            iterNo={iterNo}
            loopHistory={loopHistory}
          />
        </div>
      )}

      {/* Loop Timeline (collapsible) */}
      {loopHistory.length > 0 && (
        <div>
          <button
            onClick={() => setTimelineOpen((o) => !o)}
            className="w-full flex items-center gap-2 text-left py-1.5 group"
          >
            <span className="text-slate-400 group-hover:text-slate-300 transition-colors">
              {timelineOpen ? (
                <ChevronDown className="h-4 w-4" />
              ) : (
                <ChevronRight className="h-4 w-4" />
              )}
            </span>
            <span className="font-semibold text-sm text-slate-300">
              Validation Loop History
            </span>
            <span className="rounded-full bg-slate-700 text-slate-400 text-xs px-2 py-0.5">
              {loopHistory.length}
            </span>
          </button>
          {timelineOpen && (
            <div className="mt-3">
              <LoopTimeline records={loopHistory} />
            </div>
          )}
        </div>
      )}

      <div className="border-t border-slate-800" />

      {/* Existing Quality + Gap panels */}
      {qualityReport && <QualityPanel report={qualityReport} />}
      {gapReport && <GapPanel report={gapReport} />}
      {!qualityReport && !gapReport && (
        <p className="text-xs text-slate-500 italic py-4 text-center">
          No quality data available for this run.
        </p>
      )}

      <div className="h-8" />
    </div>
  );
}
```

---

## Step 5.5 — Wire `QualitySection` into `BlueprintClient.tsx`

**File**: `apps/ui/src/app/run/[id]/BlueprintClient.tsx`

### 5.5a — Add import

```typescript
// Add after the TechnicalPanel import line:
import { QualitySection } from "@/components/blueprint/QualitySection";
```

### 5.5b — Replace the `case "quality"` block

```typescript
// BEFORE
case "quality":
  // Use existing QualityPanel + GapPanel; Phase 5 will enhance
  return (
    <div className="p-6 space-y-6 overflow-y-auto h-full">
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

// AFTER
case "quality":
  return (
    <QualitySection
      qualityScore={data!.qualityScore}
      iterNo={data!.iterNo}
      loopHistory={data!.loopHistory}
      qualityReport={data!.qualityReport}
      gapReport={data!.gapReport}
    />
  );
```

> You can also **remove** the now-unused `QualityPanel` and `GapPanel` imports from `BlueprintClient.tsx` since `QualitySection` imports them internally.

---

## Step 5.6 — Verify with `tsc --noEmit`

```powershell
cd apps/ui
.\node_modules\.bin\tsc.cmd --noEmit 2>&1 | Select-Object -First 40
```

**Expected**: zero output.

### Common errors and fixes

| Error | Cause | Fix |
|-------|-------|-----|
| `Property 'quality_score_before' does not exist` | Old `LoopRecord` type still referenced | Check Step 5.1 — replace with `quality_score` + `quality_score_prev` + `delta` |
| `Property 'gap_count' does not exist` | Old `LoopRecord` type | Step 5.1 — remove `gap_count`, use `delta` |
| `Type 'float' does not exist` | Wrote Python `float` in TS | Use `number` — Step 5.1 note |
| `Cannot find module '@/types/quality'` | Wrong import path | Check existing `QualityPanel` import — use same path it uses |
| `Cannot find module '@/types/gaps'` | Wrong import path | Check existing `GapPanel` import — use same path |
| `Parameter 'rec' implicitly has 'any' type` | `loopHistory.map(rec => ...)` | Add `: LoopRecord` type annotation on the `rec` parameter |

---

## Verification Checklist

After completing all 6 steps:

- [ ] `tsc --noEmit` → zero errors
- [ ] Navigate to a run page → click **Quality** in sidebar
- [ ] Circular gauge renders with correct color (green ≥ 75%, amber 50–75%, red < 50%)
- [ ] Gauge percentage matches `data.qualityScore × 100`
- [ ] Routing banner shows "Passed on iteration N" or "Max iterations reached"
- [ ] Loop Timeline section appears when `loopHistory.length > 0`
- [ ] Expand Loop Timeline → cards show iter number, decision badge, score arrow, reason
- [ ] Decision badge: pass = green, loop = amber, other = blue
- [ ] Score arrow: `prev% → curr%` with colored delta (+N% or -N%)
- [ ] Existing INVEST/ISO per-story table still renders below
- [ ] Existing Gap coverage / gaps / duplicates section still renders
- [ ] If `qualityScore` is `null` (run still in progress) — gauge hidden, no crash

---

## File Map After Phase 5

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
├── ApiEndpointCard.tsx        ✅ Phase 4
├── DataModelCard.tsx          ✅ Phase 4
├── UIContractCard.tsx         ✅ Phase 4
├── NfrControlList.tsx         ✅ Phase 4
├── TechnicalPanel.tsx         ✅ Phase 4
├── QualityGauge.tsx           ← Phase 5 (this phase)
├── LoopTimeline.tsx           ← Phase 5 (this phase)
└── QualitySection.tsx         ← Phase 5 (this phase)
```
