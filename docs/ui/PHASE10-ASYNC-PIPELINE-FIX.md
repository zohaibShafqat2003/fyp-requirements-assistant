# Phase 10 — Async Pipeline Fix & Live Debug State Stream

> **Problem statement**: UI stays on "Generating…" because `POST /maf/hello`
> does not return until the entire pipeline finishes.  
> **Goal**: Return `run_id + session_id` in < 200 ms, route to the pipeline
> screen immediately, and stream live progress over SSE.

---

## 1 · Root Cause (confirmed in code)

### 1.1 Backend — blocking HTTP handler

`apps/api/routers/maf.py`, handler `maf_phase3_hello`:

```python
result = await run_with_maf(          # ← entire pipeline runs here, THEN
    run_id=run_id, session_id=session_id, brief=brief, settings=settings,
)                                     #   HTTP response is returned
```

`run_with_maf` is an `async` coroutine that runs all nodes sequentially
(NodeA → NodeB → DDA_Prepare → RAG_Search → … → Compose).  
It takes 20–120 s.  The HTTP client (UI `startMafRun`) waits the whole time.

### 1.2 UI — waits for HTTP response before routing

`packages/client/src/api.ts` → `startMafRun`:

```ts
const resp = await request<...>("/maf/hello", { method: "POST", body: ... });
// router.push only fires AFTER the full HTTP response arrives
return resp.data;
```

`RequirementsIntakeWizard.tsx` line 91:

```ts
const { run_id } = await startMafRun(brief);  // blocks here ← spinner shown
router.push(`/run/${run_id}`);               // never reached until done
```

### 1.3 SSE identifier

The trace stream is `GET /trace/{session_id}/stream`.  
The code comment in `apps/api/routers/trace.py` line 17 confirms:
> `session_id == run_id` for MVP

So the UI can connect to the SSE immediately using only the `run_id` returned
by the fast endpoint — no separate poll needed to get `session_id`.

---

## 2 · Fix Plan (priority order)

| # | Where | Change | Effort |
|---|-------|--------|--------|
| 1 | `routers/maf.py` | Move `run_with_maf` to background task | 15 min |
| 2 | `RequirementsIntakeWizard.tsx` | Redirect to `?view=pipeline` immediately | 2 min |
| 3 | `usePipelineSSE.ts` | Allow `sessionId = runId` as fallback | 5 min |
| 4 | `routers/maf.py` | Add debug-state SSE endpoint (optional/pro) | 30 min |

---

## 3 · Fix 1 — Non-blocking `POST /maf/hello` (CRITICAL)

**File**: `apps/api/routers/maf.py`

### What to change

Replace the blocking `await run_with_maf(...)` with `asyncio.create_task()`.
The DB row **must** be created synchronously before returning so the UI's first
`GET /runs/{run_id}` succeeds immediately with `status = "running"`.

```python
# ── top of file: add asyncio import ─────────────────────────────────────────
import asyncio

# ── inside maf_phase3_hello, replace the try/except block ───────────────────

    # ① Create DB row + ensure run exists BEFORE returning HTTP response.
    #    This means GET /runs/{run_id} will return status="running" immediately.
    from db.session import SessionLocal
    from maf.runner import _ensure_session_and_run_exist, new_state
    _db = SessionLocal()
    try:
        _ensure_session_and_run_exist(
            _db, run_id=run_id, session_id=session_id, brief=brief
        )
    finally:
        _db.close()

    # ② Fire pipeline in background — HTTP response returns immediately.
    async def _run_bg() -> None:
        try:
            await run_with_maf(
                run_id=run_id,
                session_id=session_id,
                brief=brief,
                settings=settings,
            )
        except Exception as exc:
            logger.exception("Background run_with_maf failed: run_id=%s err=%s", run_id, exc)

    asyncio.create_task(_run_bg())

    # ③ Return run_id + session_id in < 200 ms.
    return OkEnvelope(data={"run_id": run_id, "session_id": session_id})
```

> **Note**: remove (or keep for abort support) the old `try/except` block
> that wrapped `await run_with_maf(...)`.

### Expected before/after

| Metric | Before | After |
|--------|--------|-------|
| `POST /maf/hello` latency | 20–120 s | < 200 ms |
| UI "Generating…" time | 20–120 s | Instant |
| Pipeline still runs? | Yes (sync) | Yes (background task) |

---

## 4 · Fix 2 — Route directly to pipeline view (UI)

**File**: `apps/ui/src/components/intake/RequirementsIntakeWizard.tsx`

```ts
// Before
router.push(`/run/${run_id}`);

// After — go straight to pipeline screen, no intermediate skeleton
router.push(`/run/${run_id}?view=pipeline`);
```

`BlueprintClient` already handles `?view=pipeline` → renders `<PipelineView>`.
The `isViewMode` guard and `VIEW_MODES` array both include `"pipeline"`.

---

## 5 · Fix 3 — SSE connects using run_id directly (UI)

**File**: `apps/ui/src/hooks/usePipelineSSE.ts`

The hook currently waits for `sessionId` from `useRunStatus` (polls
`GET /runs/{run_id}` for `session_id`).  Since `session_id == run_id` in this
project, we can pass `runId` as a fallback so the SSE connects immediately:

```ts
// apps/ui/src/hooks/usePipelineSSE.ts

// Change the signature to also accept runId as fallback
export function usePipelineSSE(
  sessionId: string | null,
  apiBase: string,
  runId?: string,   // ← add this
) {
  // Use sessionId if available, otherwise fall back to runId
  const effectiveId = sessionId ?? runId ?? null;

  useEffect(() => {
    if (!effectiveId) return;
    const es = new EventSource(`${apiBase}/trace/${effectiveId}/stream`);
    // ... rest unchanged
  }, [effectiveId, apiBase]);
```

And update `PipelineView.tsx` to pass `runId` to the hook:

```tsx
// apps/ui/src/components/pipeline/PipelineView.tsx
const { nodes, events, isConnected, isDone } = usePipelineSSE(
  sessionId,
  apiBase,
  runId,   // ← fallback: connects immediately even before session_id in DB
);
```

---

## 6 · Fix 4 — Debug State SSE endpoint (Pro / optional)

### 6.1 Backend — new streaming endpoint

**File**: `apps/api/routers/maf.py`

```python
from fastapi import Query
from orchestrator.store import get_debug_state_queue   # create this

@router.get("/debug/state/{run_id}/stream")
async def stream_debug_state(
    run_id: str,
    request: Request,
    agent: str = Query(default=None),
) -> StreamingResponse:
    """
    SSE endpoint for live agent debug state.
    Emits an event each time the state of `agent` changes during execution.
    Throttled to max 1 event / 250 ms per agent.

    Event shape:
      event: debug_state
      data: { run_id, node_id, status, progress, inputs_summary,
               working, rag_evidence, latest_partial, schema_valid, ts }
    """
    from fastapi.responses import StreamingResponse
    queue = get_debug_state_queue(run_id, agent)

    async def eventgen():
        last_emit = 0.0
        while True:
            if await request.is_disconnected():
                break
            event = await queue.get()
            now = asyncio.get_event_loop().time()
            if now - last_emit < 0.25:      # 250 ms throttle
                continue
            last_emit = now
            yield f"event: debug_state\ndata: {json.dumps(event)}\n\n"
            if event.get("status") in {"completed", "failed"}:
                break

    return StreamingResponse(eventgen(), media_type="text/event-stream")
```

### 6.2 Backend — emit events from `run_with_maf`

Inside `run_with_maf`, after each agent turn / partial state update:

```python
from orchestrator.store import emit_debug_state_event

await emit_debug_state_event(
    run_id=run_id,
    node_id=current_node_id,
    event={
        "run_id": run_id,
        "node_id": current_node_id,
        "status": "running",
        "progress": progress_pct,
        "inputs_summary": inputs_summary,
        "working": { "current_task": current_task },
        "rag_evidence": rag_hits_count,
        "latest_partial": partial_output,
        "schema_valid": schema_valid,
        "ts": _now_iso(),
    }
)
```

### 6.3 UI — connect Debug State SSE in NodeConsole

**File**: `apps/ui/src/components/pipeline/NodeConsole.tsx`

Add a new `useDebugStateSSE` hook (similar to `usePipelineSSE`) that connects
to `/maf/debug/state/{run_id}/stream?agent={nodeId}` when a node is selected
and running.  Display it in the existing **"Live Debug State"** tab (update
the `ConsoleTab` type to add `"debug"` alongside `"stream" | "json" | "metadata" | "prompt"`).

---

## 7 · Full Flow After All Fixes

```
User clicks Generate
    │
    ▼
POST /maf/hello   ← returns in < 200 ms with { run_id, session_id }
    │
    ├── background: run_with_maf starts (all nodes execute async)
    │       └── emits trace events → asyncio.Queue (get_trace_queue)
    │
    ▼
router.push(`/run/${run_id}?view=pipeline`)
    │
    ▼
BlueprintClient mounts
    ├── useBlueprintData polls GET /runs/{run_id} → status="running"
    │       └── re-polls every 3s until status="complete"
    │
    └── viewMode="pipeline" → <PipelineView> renders immediately
            ├── usePipelineSSE connects GET /trace/{run_id}/stream
            │       └── SSE events feed PipelineTimeline + StreamLog
            ├── useCheckpoints polls GET /maf/checkpoints/{run_id}
            │       └── node cards update as checkpoints land
            └── useRunStatus polls GET /runs/{run_id}
                    └── meta (domain, model, status) updates RunIntelligence

When run completes:
    - SSE stream sends run_completed → isConnected=false, isDone=true
    - useBlueprintData next poll sees status="complete"
    - fetchComposeState fires, blueprint data loads
    - View auto-transitions to BlueprintClient (blueprint tab)
```

---

## 8 · Implementation Checklist

### 8.1 Critical (fixes the blocking issue)

- [ ] **`apps/api/routers/maf.py`** — add `import asyncio` at top
- [ ] **`apps/api/routers/maf.py`** — replace `await run_with_maf(...)` with
      `asyncio.create_task(_run_bg())` pattern (section 3)
- [ ] **`apps/ui/src/components/intake/RequirementsIntakeWizard.tsx`** —
      `router.push` with `?view=pipeline` suffix (section 4)

### 8.2 Reliability (SSE connects faster)

- [ ] **`apps/ui/src/hooks/usePipelineSSE.ts`** — accept `runId` fallback
      (section 5)
- [ ] **`apps/ui/src/components/pipeline/PipelineView.tsx`** — pass `runId`
      to `usePipelineSSE` (section 5)

### 8.3 Pro (live debug state — phase 10b)

- [ ] **`apps/api/orchestrator/store.py`** — add `get_debug_state_queue` +
      `emit_debug_state_event`
- [ ] **`apps/api/routers/maf.py`** — add `GET /debug/state/{run_id}/stream`
      endpoint (section 6.1)
- [ ] **`apps/api/maf/runner.py`** — emit debug state events during agent
      turns (section 6.2)
- [ ] **`apps/ui/src/hooks/useDebugStateSSE.ts`** — new hook (section 6.3)
- [ ] **`apps/ui/src/components/pipeline/NodeConsole.tsx`** — add
      `"debug"` tab using new hook (section 6.3)

---

## 9 · Quick Smoke Test

After applying fixes 1–3:

```bash
# 1. Start backend
uvicorn main:app --reload --port 8000

# 2. POST hello — should return in < 200ms
curl -s -w "\nTime: %{time_total}s\n" \
  -X POST http://localhost:8000/maf/hello \
  -H "Content-Type: application/json" \
  -d '{"title":"Hospital","scope":"test","constraints":[]}'

# 3. Immediately check status — should be "running"
curl -s http://localhost:8000/runs/{run_id} | python -m json.tool

# 4. Open SSE stream in curl — should receive events live
curl -N http://localhost:8000/trace/{run_id}/stream
```

Expected for step 2: `"Time: 0.1xx s"` (not 20+ seconds).
