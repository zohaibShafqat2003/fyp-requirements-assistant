# Stitch MCP Integration — High-Fidelity UI Mockup Generation

This document describes how FYP Blueprint integrates with the **Google Stitch remote MCP server** to generate high-fidelity UI mockups from the pipeline's generated UI/UX specifications.

---

## Overview

After the Blueprint pipeline completes, users can manually trigger AI-powered mockup generation for any screen contract inside the **UI/UX Specs** panel. The generated images are full-resolution, pixel-realistic desktop UI screenshots produced by Google Stitch.

```
User clicks "Generate High Fidelity Mockup"
       │
       ▼
POST /api/stitch/generate-screen   ← Returns job_id immediately
       │
       ▼
FastAPI BackgroundTask runs         ← Calls Stitch MCP (3–5 minutes)
       │
       ▼
GET  /api/stitch/screen-status      ← Frontend polls every 10s
       │
       ▼
GET  /api/stitch/proxy-image        ← Screenshot streamed to browser
```

---

## Architecture

### Why BackgroundTasks?

The Stitch `generate_screen_from_text` MCP tool takes **3–5 minutes** to complete. A synchronous HTTP request would timeout (504 Gateway Timeout). We use FastAPI's `BackgroundTasks` to dispatch the blocking call off the request thread and immediately return a `job_id` to the client.

### Why a Proxy Endpoint?

Stitch returns `lh3.googleusercontent.com` signed image URLs. These URLs require the Google API key to be passed as a header — a standard browser `<img>` tag cannot do this. Our `/proxy-image` endpoint downloads the image server-side and streams it back, bypassing the restriction entirely.

---

## Backend (`apps/api/routers/stitch.py`)

### Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/stitch/generate-screen` | Triggers background generation. Returns `{ job_id, status }` |
| `GET` | `/api/stitch/screen-status?job_id=...` | Polls the in-memory job registry |
| `GET` | `/api/stitch/proxy-image?url=...` | Server-side image proxy |

### In-Memory Job Registry

```python
_jobs: dict[str, Any] = {}
# { "job_id": { "status": "IN_PROGRESS|COMPLETE|FAILED", "screenshot_url": "...", "html_url": "..." } }
```

> **Note:** The registry resets on server restart. Restarts clear any running jobs — the frontend will receive a 404 on its next poll and surface a failure state.

### JSON-RPC Protocol

Stitch uses JSON-RPC 2.0 over HTTP POST:

```python
payload = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "tools/call",
    "params": { "name": tool_name, "arguments": {...} }
}
```

The response wraps the result under `result.structuredContent` (preferred) or `result.content[0].text` (fallback).

### Tools Used

| Tool | Purpose |
|------|---------|
| `list_projects` | Find the FYP-Blueprint project |
| `create_project` | Create project if missing |
| `generate_screen_from_text` | Generate the UI from a prompt (3–5 min) |

> **Important:** Do NOT pass `modelId` to `generate_screen_from_text` — it is not a supported argument and causes an `invalid argument` error.

### Result Extraction Path

```
result.outputComponents[n].design.screens[0].screenshot.downloadUrl
result.outputComponents[n].design.screens[0].htmlCode.downloadUrl
```

---

## Prompt Builder (`_build_prompt`)

The prompt is constructed from the full Blueprint data passed in the request:

```
screen_name     → Screen name (e.g. "PatientRecordAuditScreen")
purpose         → ScreenSpec.purpose
components      → ScreenSpec.components  
journey         → ScreenSpec.journey
states          → ScreenSpec.states
domain          → BlueprintData.metadata.domain
permissions     → UIContract.permissions_required
design_tokens   → UIUXPack.design_tokens (colors, typography, spacing)
ui_ac           → UIUXPack.ui_acceptance_criteria[screen_name]
linked_stories  → Stories resolved from contract.derived_from_story_ids
```

All sections are context-aware — user stories include persona, acceptance criteria, flow, preconditions. Missing fields degrade gracefully to defaults.

---

## Frontend

### Data Flow

```
BlueprintClient
  └── UIUXPanel (receives full `data: BlueprintData`)
        └── UIContractCard (receives `blueprintData`, `screenSpec`, `contract`)
              ├── handleGenerate() → POST /api/stitch/generate-screen
              ├── useEffect() → polls GET /api/stitch/screen-status every 10s
              └── renders <img> via /api/stitch/proxy-image
```

### Global State (`useStitchStore.ts`)

A Zustand store synchronises generation state across components:

```ts
interface StitchJobState {
  status: "idle" | "generating" | "complete" | "failed";
  jobId: string | null;
  imgUrl: string | null;
}
```

`DEFAULT_JOB_STATE` is a stable constant (not an inline object) to prevent React infinite render loops caused by unstable reference returns from `getJobState`.

---

## Environment

| Variable | Description |
|----------|-------------|
| `STITCH_API_KEY` | Google API key. Set in `apps/api/.env`. |

---

## Known Limitations

- **In-memory state only.** Server restart clears all job state.
- **~3–5 minute generation time.** Each screen takes significant Stitch processing time.
- **Signed URL TTL.** Proxy URLs are cached for 1 hour (`Cache-Control: public, max-age=3600`). They may expire if Stitch rotates the underlying signed URL.
- **Project persistence.** The `FYP-Blueprint` Stitch project is reused across sessions via `list_projects` lookup.

---

## Example Generated Output

The `PatientRecordAuditScreen` generation from a healthcare Blueprint produced a pixel-realistic audit log interface including:
- Patient header with MRN, Ward, and DOB
- Timestamped audit trail table (Actor, Action, IP/Terminal, Status)
- Role-based access indicators (Doctor, Nurse)
- Compliance panel (Audit Integrity Protocol, AI Compliance Assistant)

All clinical context was derived entirely from the enriched Blueprint data — no manual prompt engineering was required.
