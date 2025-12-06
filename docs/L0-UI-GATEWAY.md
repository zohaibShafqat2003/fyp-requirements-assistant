# L0 — UI & API Gateway Implementation Guide

> Layer 0 is responsible for:  
> **Submit a brief → observe live trace → download artifacts**,  
> with deterministic JSON contracts and consistent error handling.

---

## 1. Goals

- 📌 **End-to-end happy path:**
  - User submits a brief.
  - System creates a session and (stub) run.
  - UI shows a live trace stream.
  - User can download stub artifacts.

- 🔐 **Basic auth + error envelopes:**
  - Parse demo JWT with roles.
  - All responses use `{ ok: true|false, ... }`.

- 🧭 **Shared contracts:**
  - One source of truth in `/packages/contracts`.
  - Used by both UI (TypeScript) and API (Pydantic).

- 🧪 **Fast acceptance tests:**
  - One automated "happy path" E2E test.
  - A few API smoke tests for SSE and error envelope.

---

## 2. Monorepo Layout (L0 Scope)

```text
/apps
  /ui            # Next.js (App Router)
  /api           # FastAPI

/packages
  /contracts     # Zod schemas + TS types + JSON Schema
  /client        # Typed API client for UI
  /utils         # Shared helpers (fetch, auth, errors)

At L0, only contracts and client are required. utils is optional but nice to have.
```

## 3. Shared Contracts (/packages/contracts)

### 3.1 Principles

- **Zod is the source of truth.**
- From Zod we get:
  - TypeScript types (`z.infer<typeof Schema>`).
  - JSON Schemas (optional, for Pydantic codegen later).
- IDs are:
  - `session_id`, `run_id` → UUID strings (v4).
- Timestamps → ISO-8601 strings.

### 3.2 Must-have Schemas (L0)

```typescript
// Brief
export const BriefSchema = z.object({
  domain_hint: z.string().optional(),
  title: z.string().min(3),
  scope: z.string().min(10),
  constraints: z.array(z.string()).optional(),
});

// Session
export const SessionSchema = z.object({
  session_id: z.string(),
  status: z.enum(["idle", "running", "done", "error"]),
  created_at: z.string(), // ISO-8601
});

// TraceEvent
export const TraceEventSchema = z.object({
  idx: z.number(),
  ts: z.string(), // ISO-8601
  agent: z.string(),
  type: z.enum(["info", "warn", "error"]),
  data: z.unknown(),
});

// BundleLinks
export const BundleLinksSchema = z.object({
  stories_url: z.string(),
  srs_url: z.string(),
  matrix_url: z.string(),
  quality_url: z.string(),
  trace_url: z.string(),
  zip_url: z.string(),
});

// Error envelope
export const ErrorEnvelopeSchema = z.object({
  ok: z.literal(false),
  error: z.object({
    code: z.string(),
    message: z.string(),
    details: z.record(z.unknown()).optional(),
  }),
});

// Success envelope (generic)
export const OkEnvelopeSchema = <T extends z.ZodTypeAny>(inner: T) =>
  z.object({
    ok: z.literal(true),
    data: inner,
  });
```

## 4. FastAPI Gateway (L0 Implementation)

### 4.1 Routers

```
/sessions
  POST /        → create session
  GET /{id}     → get session status

/trace
  GET /{id}/stream  → SSE (TraceEvent)

/crew
  POST /run/{id}    → start (stub) run for a session

/download
  GET /{id}         → return BundleLinks (stub)
```

Each endpoint:
- Parses/returns Pydantic models mirroring Zod contracts.
- Wraps responses in `{ ok: true|false, ... }`.

### 4.2 Error Envelope

Global exception handler:

```python
from fastapi import Request
from fastapi.responses import JSONResponse

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={
            "ok": False,
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "Unexpected server error.",
                "details": {},
            },
        },
    )
```

For validation errors, map to:

```json
{ "ok": false, "error": { "code": "VALIDATION_ERROR", ... } }
```

### 4.3 SSE Endpoint (Stub)

```python
from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
import asyncio, json, datetime as dt

router = APIRouter(prefix="/trace", tags=["trace"])

@router.get("/{sid}/stream")
async def stream(sid: str, request: Request):
    async def eventgen():
        idx = 0
        while True:
            if await request.is_disconnected():
                break
            payload = {
                "idx": idx,
                "ts": dt.datetime.utcnow().isoformat() + "Z",
                "agent": "SystemAnalyst",
                "type": "info",
                "data": {"msg": f"step {idx}"},
            }
            yield f"id: {idx}\nevent: trace\ndata: {json.dumps(payload)}\n\n"
            idx += 1
            await asyncio.sleep(0.75)

    return StreamingResponse(eventgen(), media_type="text/event-stream")
```

### 4.4 /crew/run Stub

```python
@router.post("/run/{session_id}")
async def start_run(session_id: str, brief: BriefModel):
    # L0: Just acknowledge and let SSE stub handle the "progress"
    return {
        "ok": True,
        "data": {
            "run_id": f"run-{session_id}",
            "session_id": session_id,
            "status": "running",
        },
    }
```

### 4.5 /download/{id} Stub

```python
@router.get("/{session_id}")
async def get_bundle_links(session_id: str):
    base = f"/stub/{session_id}"
    return {
        "ok": True,
        "data": {
            "stories_url": f"{base}/stories.md",
            "srs_url": f"{base}/srs.md",
            "matrix_url": f"{base}/matrix.csv",
            "quality_url": f"{base}/quality.json",
            "trace_url": f"{base}/trace.jsonl",
            "zip_url": f"{base}/bundle.zip",
        },
    }
```

## 5. Next.js UI (L0 Implementation)

### 5.1 Screens

**Brief Screen (`/`)**

Fields:
- `domain_hint` (select)
- `title`
- `scope`
- `constraints` (chips)

CTA:
- "Run" button (disabled until Zod validation passes).

**Progress Screen (`/run/[sessionId]`)**

Shows:
- `sessionId`
- Live trace list (idx, agent, data.msg)

Status banner:
- 🟡 while running
- 🟢 when done
- 🔴 on error

"Artifacts" card:
- Disabled until BundleLinks are fetched.

**Results Screen** (can be same as Progress with a section)

Buttons: stories, SRS, matrix, quality, trace, zip.

"Replay trace" → re-renders trace list from stored events.

### 5.2 SSE Hook

```typescript
import { useEffect, useRef, useState } from "react";

export function useEventSource(url?: string) {
  const [events, setEvents] = useState<any[]>([]);
  const esRef = useRef<EventSource | null>(null);

  useEffect(() => {
    if (!url) return;

    const es = new EventSource(url);
    es.addEventListener("trace", (e: MessageEvent) => {
      try {
        const parsed = JSON.parse(e.data);
        setEvents((prev) => [...prev, parsed]);
      } catch {}
    });

    es.onerror = () => {
      es.close();
      // Simple backoff for L0
      setTimeout(() => {
        // Reconnect by resetting URL dependency (caller can re-create hook)
      }, 1500);
    };

    esRef.current = es;
    return () => es.close();
  }, [url]);

  return events;
}
```

### 5.3 Normalized Fetch Client

```typescript
export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(
    `${process.env.NEXT_PUBLIC_API_URL}${path}`,
    {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(init?.headers || {}),
      },
    }
  );

  const json = await res.json();

  if (!res.ok || json?.ok === false) {
    const msg = json?.error?.message || res.statusText;
    throw new Error(msg);
  }

  return json as T;
}
```

This lives in `/packages/client` and is used everywhere instead of raw fetch.

## 6. Tests & Definition of Done (L0)

### 6.1 API Tests (pytest)

✅ Validate `/sessions` POST and GET with Pydantic models.

✅ SSE smoke test:
- Connect to `/trace/{id}/stream`
- Read at least 2 trace events.

✅ Happy path:
- POST `/sessions`
- POST `/crew/run/{id}`
- GET `/download/{id}`
- Assert all URLs exist and are strings.

### 6.2 UI E2E (Playwright)

**Happy path:**
- Go to `/`.
- Fill brief form and click Run.
- Assert redirect to `/run/:id`.
- Within 5 seconds:
  - At least 3 trace events rendered.
- When "Done" banner appears:
  - All download buttons are enabled.
- Clicking each issues a 200 OK (stub).

**Non-happy:**
- Invalid brief → inline red messages.
- SSE disconnect → "Reconnecting…" badge and automatic retry.

### 6.3 Definition of Done (L0)

✅ All endpoints return schema-valid payloads with `ok` envelope.

✅ SSE trace streams reliably; reconnect works at least in simple form.

✅ Brief → Trace → Downloads happy path passes in CI.

✅ Filenames versioned and stable; no broken links in UI.

