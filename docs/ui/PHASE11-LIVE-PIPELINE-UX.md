# Phase 11 — Make the Pipeline Feel Truly Live

> **Status**: ✅ **Fully Implemented** — all 7 items below are live in production code.  
> **Branch**: `agent-completion`  
> **Last updated**: March 3, 2026

---

## Summary of What Was Built

| # | Feature | Files | Status |
|---|---|---|---|
| 1 | Active Agent Spotlight | `ActiveAgentSpotlight.tsx`, `PipelineView.tsx` | ✅ Done |
| 2 | Now + Next Banner | `PipelineView.tsx` (inline JSX), `pipeline.ts` | ✅ Done |
| 3 | Per-Agent Task Hint Map | `pipeline.ts`, `NodeCard.tsx`, `ActiveAgentSpotlight.tsx` | ✅ Done |
| 4 | Output Growth Counters + Quality Signals | `RunIntelligence.tsx` (live Cards) | ✅ Done |
| 5 | Completion CTA | `CompletionCTA.tsx`, `PipelineView.tsx` | ✅ Done |
| 6 | Backend: Richer `inputs_summary` | `maf/runner.py` | ✅ Done |
| 7 | `ui.node.progress` SSE event | `maf/runner.py`, `usePipelineSSE.ts` | ✅ Done |

---

## 1 — Active Agent Spotlight ✅

**File**: `apps/ui/src/components/pipeline/ActiveAgentSpotlight.tsx`

Rendered **above** `<NodeConsole>` in the centre column of `PipelineView`.

### What it does

- **Pulsing LIVE dot** (`animate-ping`) + agent label + `RUNNING` / `Completed` badge.
- **Per-agent task sentence** from `NODE_TASK_HINT[activeNode.id]`, overridable by `uiMessage` (from the `ui.node.progress` SSE event).
- **Elapsed timer** — starts from `activeNode.startedAt` if available, otherwise `Date.now()`. Resets when the running node changes. Renders as `MM:SS`.
- Returns `null` when no node is running (nothing rendered).
- Props: `activeNode: NodeState | null`, `label: string | null`, `uiMessage?: string | null`.

### Integration in `PipelineView.tsx`

```tsx
<ActiveAgentSpotlight
  activeNode={activeNode}
  label={runningNodeLabel}
  uiMessage={uiProgress?.message}
/>
```

`uiProgress` is the latest `UiProgressEvent` from `usePipelineSSE` (populated by `ui.node.progress` trace events).

---

## 2 — Now + Next Two-Line Banner ✅

**File**: `apps/ui/src/components/pipeline/PipelineView.tsx` (inline, between `<header>` and the 3-column body)

### What it renders

```
▶ Now:   Business Analyst  →  Mapping business journeys, actors, and acceptance rules…
⏭ Next:  UI/UX Agent       →  Building navigation map + screen acceptance contracts…
```

### Implementation details

- Hidden when `isDone === true` or when no node is running.
- **Now** — `nodes.find(n => n.status === "running")`.
- **Next** — `PIPELINE_NODES[activeIdx + 1]`, looked up in `NODE_META` for label.
- Description lines use `uiProgress?.message` (live SSE) with `NODE_TASK_HINT[id]` as fallback.

```tsx
{!isDone && activeNode && (
  <div className="shrink-0 border-b border-slate-700/30 bg-slate-900/50 px-6 py-2">
    <div className="flex flex-col gap-0.5 text-[11px]">
      <span>
        <span className="text-emerald-400 font-semibold mr-2">▶ Now:</span>
        <span className="text-slate-200 font-medium">{runningNodeLabel}</span>
        <span className="text-slate-600 mx-2">→</span>
        <span className="text-slate-400 italic">
          {uiProgress?.message ?? NODE_TASK_HINT[activeNode.id] ?? "Processing…"}
        </span>
      </span>
      {nextNodeMeta && (
        <span>
          <span className="text-slate-600 font-semibold mr-2">⏭ Next:</span>
          <span className="text-slate-500 font-medium">{nextNodeMeta.label}</span>
          <span className="text-slate-700 mx-2">→</span>
          <span className="text-slate-600 italic">
            {nextNodeId ? (NODE_TASK_HINT[nextNodeId] ?? "Queued") : "Queued"}
          </span>
        </span>
      )}
    </div>
  </div>
)}
```

---

## 3 — Per-Agent Friendly Task Hint Map ✅

**File**: `apps/ui/src/types/pipeline.ts`

```ts
export const NODE_TASK_HINT: Record<string, string> = {
  Node_A:            "Parsing brief and extracting structured intent…",
  Node_B:            "Resolving domain context and setting scope…",
  DDA_Prepare:       "Running domain-driven analysis and story extraction…",
  RAG_Search:        "Grounding requirements with 14+ regulatory patterns…",
  System_Analyze:    "Deriving system constraints, NFRs, and data models…",
  Business_Analyze:  "Mapping business journeys, actors, and acceptance rules…",
  UIUX_Design:       "Building navigation map + screen acceptance contracts…",
  LeadDev_Plan:      "Inferring API endpoints, auth roles, and validations…",
  Validate:          "Scoring stories against INVEST + ISO 25010 criteria…",
  Gap_Apply:         "Applying gap corrections from validation feedback…",
  Compose:           "Assembling final requirements bundle and artefacts…",
};
```

Used in:
- `NodeCard.tsx` — replaces the old hardcoded `"Processing…"` for running nodes.
- `ActiveAgentSpotlight.tsx` — task sentence below the agent name.
- `PipelineView.tsx` — Now/Next banner fallback text.
- `RunIntelligence.tsx` — task hint line inside the **Active Agent** card.

---

## 4 — Output Growth Counters + Quality Signals ✅

Implemented inside `apps/ui/src/components/pipeline/RunIntelligence.tsx` (right sidebar, `w-80`).

### Live Counters — "Requirements Built" card (from `liveEvent.inputs_summary`)

All 6 counters update in real time as `useDebugStateSSE` emits events:

| Counter | Source field | Icon |
|---|---|---|
| Stories | `inputs_summary.stories` | 📖 |
| RAG Hits | `inputs_summary.rag_hits` | 🔍 |
| Screens | `inputs_summary.screens` | 🖥️ |
| Endpoints | `inputs_summary.endpoints` | 🔗 |
| NFRs | `inputs_summary.nfrs` | ⚙️ |
| Iteration | `inputs_summary.iter_no` | 🔁 |

Rendered as a 2-column grid of `Counter` cards.

### Quality Signals — "Quality Score" card (from `quality: QualitySnapshot`)

Visible once the Validator checkpoint exists:

| Signal | Display |
|---|---|
| Global score | `text-3xl` percentage: `(avgInvest + avgIso) / 11 * 100` |
| Status badge | `PASS` / `WARN` / `FAIL` coloured pill |
| INVEST average | Animated progress bar, blue, 0–6 scale |
| ISO 25010 average | Animated progress bar, purple, 0–5 scale |
| Iteration # | Amber row when `quality.iteration > 0` |
| Gap reason | Italic amber quote when present |

Quality is derived in `PipelineView.tsx` from `debugState.data.state.quality_report`:
```ts
const invest = gs.avg_invest;
const iso    = gs.avg_iso;
return { avgInvest: invest, avgIso: iso, globalScore: (invest + iso) / 11, ... };
```

### All RunIntelligence panels

| Panel | Content |
|---|---|
| **Active Agent** | Pulsing LIVE dot + agent label + task hint. Shows "✅ All 11 nodes done" when `isDone` |
| **Pipeline Progress** | `nodesCompleted / 11` bar + last checkpoint node/hash |
| **Domain** | `liveEvent.inputs_summary.domain` → fallback `meta.domain` |
| **Requirements Built** | 6 live counters (see above) |
| **Quality Score** | INVEST/ISO bars + global % (see above) |
| **Config** | Model ID, seed, temperature from `meta.config_json` |
| **Download Bundle** | Shown when `meta.status === "complete"` |

New props on `RunIntelligenceProps`:
```ts
liveEvent?:      DebugStateEvent | null;  // drives live counters
activeNodeId?:   string | null;           // active agent card
nodesCompleted?: number;                  // pipeline progress bar
isDone?:         boolean;                 // "All done" state
```

---

## 5 — Completion CTA ✅

**File**: `apps/ui/src/components/pipeline/CompletionCTA.tsx`

Sticky bottom bar in `PipelineView` when `isDone === true`:

```tsx
{isDone && <CompletionCTA runId={runId} apiBase={apiBase} />}
```

### Features

- **15-second auto-redirect** countdown (`AUTO_REDIRECT_SECONDS = 15`) to `/run/[id]?view=blueprint`.
- **Cancel button** (styled `text-emerald-400 font-semibold`) stops the countdown cleanly.
- **Four action buttons**:

| Button | Destination |
|---|---|
| View Artefacts | `/run/[id]?view=blueprint` |
| View SRS | `/run/[id]?view=srs` |
| Traceability | `/run/[id]?view=traceability` |
| Download Bundle | `GET {apiBase}/maf/runs/{runId}/bundle` |

### BlueprintClient fix (companion)

`PipelineView` now stays mounted after completion. The early-return guard in `BlueprintClient.tsx` includes `|| viewMode === "pipeline"`:

```tsx
if (runStatus === "running" || runStatus === "pending" || viewMode === "pipeline") {
  return <div className="h-screen"><PipelineView runId={runId} apiBase={apiBase} /></div>;
}
```

---

## 6 — Backend: Richer `inputs_summary` ✅

**File**: `apps/api/maf/runner.py`

Both the **step-start** and **post-BA-complete** `emit_debug_state_event` calls now include all 7 counters:

```python
"inputs_summary": {
    "stories":   len(state.stories or []),
    "rag_hits":  len(state.rag_hits.hits) if state.rag_hits else 0,
    "domain":    str((state.context_pack or {}).get("domain")
                     or (state.domain_pack or {}).get("domain") or ""),
    "iter_no":   int(state.iter_no or 0),
    "screens":   len(state.uiux_pack.screens) if state.uiux_pack else 0,
    "endpoints": len(state.dev_plan.api_endpoints) if state.dev_plan else 0,
    "nfrs":      len(state.dev_plan.nfr_controls) if state.dev_plan else 0,
},
```

### Post-BA flush (story counter fix)

A second `emit_debug_state_event` fires immediately after `Business_Analyze` stores stories, so the UI counter updates as soon as BA finishes — not when UIUX starts:

```python
await emit_debug_state_event(run_id, BUSINESS_ANALYZE, {
    "status": "completed",
    "inputs_summary": { "stories": len(state.stories or []), ... },
    ...
})
```

### BA story cap raised

`apps/api/af/agents/business_analyst.py`:
```python
# Was: min(max(_n_journeys * 2, 12), 20)
_target_stories = min(max(_n_journeys * 2, 12), 30)
```

---

## 7 — `ui.node.progress` SSE Event Channel ✅

### Backend — `apps/api/maf/runner.py`

Emitted on the existing trace SSE channel after each `emit_debug_state_event` in the step loop:

```python
await emit_trace(
    db=db, session_id=session_id, run_id=run_id,
    agent=str(step),
    type="ui.node.progress",
    data={
        "node_id":  str(step),
        "agent":    str(step),
        "message":  _UI_NODE_MESSAGES.get(step, f"Executing {step}…"),
        "progress": { "done": _ui_idx, "total": _TOTAL_STEPS },
        "next":     { "node_id": str(_ui_next), "agent": str(_ui_next) }
                    if _ui_next else None,
    },
    node_id=str(step),
)
```

### Frontend — `apps/ui/src/hooks/usePipelineSSE.ts`

Exposes `uiProgress: UiProgressEvent | null`:

```ts
export interface UiProgressEvent {
  node_id: string;
  agent:   string;
  message: string;
  progress: { done: number; total: number };
  next: { node_id: string; agent: string } | null;
}
```

`PipelineView` uses `uiProgress?.message` for both the Now/Next banner and `ActiveAgentSpotlight`.

### SSE event shape fix (root cause fix)

Backend SSE events are shaped `{ type, agent, data: { step_name, ... } }` with a **nested** `data` object. `usePipelineSSE` now flattens `ev.data` into the top level after parsing — this was the root cause of nodes never transitioning:

```ts
const raw = JSON.parse(e.data) as Record<string, unknown>;
const nested = (raw.data && typeof raw.data === "object" && !Array.isArray(raw.data))
  ? (raw.data as Record<string, unknown>)
  : {};
const ev: TraceEvent = { ...nested, ...raw } as TraceEvent;
```

---

## Bug Fixes Applied During This Phase

| Bug | Root Cause | Fix |
|---|---|---|
| `runs.py` 500 on new runs | `r.updated_at.isoformat()` called on `None` | Null-guard: `r.updated_at.isoformat() if r.updated_at else None` |
| Nodes never updating status | `ev.step_name` undefined — SSE `data` was nested | Flatten `ev.data` into top-level in `usePipelineSSE` |
| PipelineView unmounts before CTA shows | `BlueprintClient` cleared `PipelineView` on `runStatus === "complete"` | Keep when `viewMode === "pipeline"` |
| Story counter shows 0 during BA run | Counter only updated at *start* of next step | Post-BA `emit_debug_state_event` with `status: "completed"` |

---

## Sidebar Sizes (Final)

| Sidebar | Width | Notes |
|---|---|---|
| Left — `PipelineTimeline` | `w-80` (320px) | Node label `text-sm`, task hint `text-xs`, latency `text-xs` |
| Right — `RunIntelligence` | `w-80` (320px) | Counter value `text-base`, quality score `text-3xl`, labels `text-[10px]` |

---

## Files Changed

| File | Change |
|---|---|
| `apps/ui/src/types/pipeline.ts` | Added `NODE_TASK_HINT`, `UiProgressEvent`, `taskHint` on `NodeMeta` |
| `apps/ui/src/hooks/usePipelineSSE.ts` | SSE `data` flatten fix; `uiProgress` field; `runId` fallback param |
| `apps/ui/src/hooks/useDebugStateSSE.ts` | `inputs_summary` type extended with `screens`, `endpoints`, `nfrs` |
| `apps/ui/src/components/pipeline/ActiveAgentSpotlight.tsx` | **New** — elapsed timer, pulsing dot, task hint |
| `apps/ui/src/components/pipeline/CompletionCTA.tsx` | **New** — 15s countdown, Cancel, 4 action buttons |
| `apps/ui/src/components/pipeline/RunIntelligence.tsx` | **Full rewrite** — 6 live counters, quality bars, active agent, progress bar |
| `apps/ui/src/components/pipeline/PipelineView.tsx` | Now/Next banner + wires all new components + new props |
| `apps/ui/src/components/pipeline/NodeCard.tsx` | `text-sm` label; uses `NODE_TASK_HINT` |
| `apps/ui/src/components/pipeline/PipelineTimeline.tsx` | Width `w-80`; larger fonts |
| `apps/ui/src/components/pipeline/StreamLog.tsx` | Card-based rows per event-type; `af.shadow_compare` filtered |
| `apps/ui/src/components/pipeline/NodeConsole.tsx` | Removed Prompt Hash tab; improved header |
| `apps/ui/src/app/run/[id]/BlueprintClient.tsx` | PipelineView stays mounted until user navigates |
| `apps/api/maf/runner.py` | Richer `inputs_summary`; `ui.node.progress` emit; post-BA counter flush |
| `apps/api/af/agents/business_analyst.py` | Story cap 20 → 30 |
| `apps/api/routers/runs.py` | Null-guard on `created_at` / `updated_at` |
