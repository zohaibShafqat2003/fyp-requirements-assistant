# AIMARES Interactive Blueprint Experience — Implementation Guide

> **Date**: March 2, 2026  
> **Target**: Next.js UI (`apps/ui`) consuming FastAPI backend (`apps/api`)  
> **Branch**: `maf`

---

## Table of Contents

1. [Vision Summary](#1-vision-summary)
2. [Backend Data Inventory](#2-backend-data-inventory)
3. [New API Endpoints Required](#3-new-api-endpoints-required)
4. [Phase 1 — Layered Output Dashboard (View 1)](#4-phase-1--layered-output-dashboard-view-1)
5. [Phase 2 — Requirements Layer (Section A)](#5-phase-2--requirements-layer-section-a)
6. [Phase 3 — UI/UX Layer (Section B)](#6-phase-3--uiux-layer-section-b)
7. [Phase 4 — Technical Layer (Section C)](#7-phase-4--technical-layer-section-c)
8. [Phase 5 — Quality Layer (Section D)](#8-phase-5--quality-layer-section-d)
9. [Phase 6 — Artifact Summary (Section E)](#9-phase-6--artifact-summary-section-e)
10. [Phase 7 — Traceability Blueprint Visualizer](#10-phase-7--traceability-blueprint-visualizer)
11. [Phase 8 — Toggle View Modes (Advanced)](#11-phase-8--toggle-view-modes-advanced)
12. [Component Architecture & File Map](#12-component-architecture--file-map)
13. [TypeScript Contracts Required](#13-typescript-contracts-required)
14. [Backend-to-Frontend Data Mapping Matrix](#14-backend-to-frontend-data-mapping-matrix)

---

## 1. Vision Summary

Replace the current `RunClient.tsx` (L3 Orchestrator Run) page with a **multi-layered engineering blueprint dashboard** that reveals the full pipeline output as an interactive, layered system—not just a list of trace events.

**Two major views:**

| View | Current | Target |
|------|---------|--------|
| **View 1** — Layered Output Dashboard | Trace events list + Quality tab + Gaps tab + Artifact cards | 5-section layered dashboard (Requirements → UIUX → Technical → Quality → Artifacts) |
| **View 2** — Traceability Blueprint | Does not exist | Interactive graph: Story → UI → API → Data Model → NFR flow |

---

## 2. Backend Data Inventory

Everything below already exists in the backend. No LLM changes needed.

### 2.1 Existing API Endpoints

| Endpoint | Method | What It Returns | Used For |
|----------|--------|-----------------|----------|
| `GET /runs/{run_id}` | GET | Run metadata: `run_id`, `session_id`, `status`, `domain`, `summary`, `config_json`, `stats_json`, `bundle_version`, `bundle_checksum` | Header Section |
| `GET /runs/{run_id}/trace` | GET | All trace events ordered by `idx` | Trace timeline (secondary) |
| `GET /runs/{run_id}/artifacts` | GET | All artifact signed URLs + metadata (kind, sha256, bytes) | Section E (Artifacts) |
| `GET /download/{session_id}/info` | GET | Extended run info: `bundle`, `quality_report`, `gap_report`, `artifacts`, `artifact_urls` | Sections A, D |
| `GET /maf/debug/state/{run_id}/{node_id}` | GET | Full `RunState` JSON at any checkpoint node | **Primary data source for Sections A–D** |
| `GET /maf/checkpoints/{run_id}` | GET | List of all checkpoint nodes + idx + timestamps | Pipeline progress indicator |
| `GET /maf/threads/{run_id}` | GET | List of agent names that have messages | Agent trace source |
| `GET /maf/threads/{run_id}/{agent_name}` | GET | Full ordered thread for a run + agent | Trace source per story |
| `GET /maf/download/{run_id}` | GET | All artifact signed URLs for completed run | Section E download buttons |
| `GET /maf/bundle/{run_id}` | GET | Redirect to bundle.zip signed URL | Section E bundle download |
| `GET /maf/artifacts/{run_id}/{filename}` | GET | Redirect to signed URL for single artifact | Per-file download |
| `POST /validate/requirements` | POST | INVEST + ISO scores per story, ambiguities, recommendations | Section D (already used) |
| `POST /validate/coverage` | POST | Journey/persona/NFR coverage, gaps | Section D (already used) |
| `POST /validate/dedupe` | POST | Duplicate story pairs | Section D (already used) |
| `GET /trace/{session_id}/stream` | SSE | Real-time trace events | Live pipeline progress |
| `GET /version` | GET | API version, git SHA, rules version, RAG manifest hash | Header determinism badge |

### 2.2 Key State Objects (from `GET /maf/debug/state/{run_id}/Compose`)

The **Compose checkpoint** contains the full pipeline output:

| State Key | Type | Maps To Section |
|-----------|------|----------------|
| `state.brief` | `JsonObj` | Header (project name, scope) |
| `state.domain_pack` | `JsonObj` | Header (domain detected, confidence) |
| `state.context_pack` | `JsonObj` | Header (main_goals, key_personas, core_journeys) |
| `state.stories[]` | `list[JsonObj]` | **Section A** — stories grouped by journey |
| `state.uiux_pack` | `UIUXPack` | **Section B** — screens, IA, design tokens |
| `state.dev_plan` | `DevPlan` | **Section C** — APIs, data models, tasks, NFR controls |
| `state.quality_report` | `JsonObj` | **Section D** — INVEST/ISO scores, ambiguities |
| `state.gap_report` | `JsonObj` | **Section D** — coverage, gaps, duplicates |
| `state.artifacts[]` | `list[ArtifactRef]` | **Section E** — all bundle files |
| `state.pins` | `PinnedVersions` | Header determinism badge |
| `state.quality_score` | `float` | Section D quality gauge |
| `state.iter_no` | `int` | Section D loop indicator |
| `state.loop_history[]` | `list[LoopRecord]` | Section D validation history |
| `state.routing` | `RoutingState` | Section D pass/loop status |
| `state.run_warnings[]` | `list[str]` | Section D warnings |
| `state.agent_kit` | `JsonObj` | Agent trace (roles, IDs) |

### 2.3 Story Object Shape (from `state.stories[]`)

```json
{
  "id": "US-101",
  "journey": "appointment_management",
  "persona": "New Patient",
  "title": "Account Authentication",
  "story": "As a registered user, I want to securely log into the portal...",
  "objective": "Authenticate to access personalized workspace",
  "flow": ["Navigate to login", "Enter credentials", "Verify 2FA", "Access dashboard"],
  "ac": ["Email validation required", "2FA integration", "Session timeout after 30min"],
  "tags": ["security", "authentication"],
  "links": {},
  "linked_nfr_ids": ["nfr-sec-001", "nfr-perf-002"]
}
```

### 2.4 UIUXPack Shape (from `state.uiux_pack`)

```json
{
  "information_architecture": {
    "sections": [{"name": "Auth", "purpose": "User authentication flows"}],
    "navigation": ["Dashboard", "Appointments", "Billing"]
  },
  "screens": [
    {
      "name": "Login_Screen",
      "purpose": "User authentication via credentials + 2FA",
      "journey": "authentication",
      "components": ["EmailInput", "PasswordInput", "2FAVerifier", "SubmitButton"],
      "derived_from_story_ids": ["US-101"],
      "ui_acceptance_criteria": ["Must show error on invalid credentials", "WCAG 2.1 AA compliant"],
      "states": {"loading": "Spinner on submit", "error": "Red banner with message", "success": "Redirect to dashboard"},
      "permissions_required": ["public"]
    }
  ],
  "design_tokens": {"colors": ["#6366f1"], "typography": ["Inter 14px"], "spacing": ["8px grid"]},
  "ui_acceptance_criteria": {"Login_Screen": ["Accessible", "Responsive"]},
  "risks": ["Mobile viewport may truncate 2FA step"]
}
```

### 2.5 DevPlan Shape (from `state.dev_plan`)

```json
{
  "architecture_notes": ["Monolithic API with modular service layer"],
  "api_endpoints": [
    {
      "resource": "auth",
      "method": "POST",
      "path": "/v1/auth/login",
      "purpose": "Authenticate user with credentials",
      "authz": ["public"],
      "request_schema": {"email": "string", "password": "string"},
      "response_schema": {"token": "string", "expiry": "integer"}
    }
  ],
  "data_models": [
    {
      "name": "UserModel",
      "key_fields": ["id"],
      "fields": [
        {"name": "id", "type": "UUID", "constraints": ["PRIMARY KEY"]},
        {"name": "email", "type": "String", "constraints": ["UNIQUE", "NOT NULL"]},
        {"name": "hash", "type": "String", "constraints": ["NOT NULL"]}
      ],
      "relations": [{"target": "SessionModel", "type": "one-to-many", "foreign_key": "user_id"}]
    }
  ],
  "tasks": [{"id": "task-001", "title": "Implement auth endpoint", "category": "backend", "depends_on": [], "story_ids": ["US-101"]}],
  "non_functional_plan": ["All endpoints must respond < 200ms p95"],
  "nfr_controls": [
    {"category": "security", "requirement": "All passwords must be hashed with bcrypt", "controls": ["bcrypt", "salt rounds ≥ 12"]}
  ],
  "ui_contracts": [
    {
      "screen_name": "Login_Screen",
      "derived_from_story_ids": ["US-101"],
      "api_calls": [{"method": "POST", "path": "/v1/auth/login", "purpose": "Authenticate"}],
      "permissions_required": ["public"],
      "audit_events_emitted": ["user.login.success", "user.login.failed"]
    }
  ],
  "error_envelope": {"ok": false, "error": {"code": "string", "message": "string"}},
  "deployment_notes": ["Docker Compose for local dev", "PostgreSQL 15+ required"]
}
```

---

## 3. New API Endpoints Required

### 3.1 Blueprint Data Endpoint (Required — Phase 1)

The current `/download/{session_id}/info` returns quality/gap reports, but **not** the full `uiux_pack`, `dev_plan`, or structured stories. We need a single endpoint that returns all blueprint data.

**Option A: New dedicated endpoint** (recommended)

```
GET /runs/{run_id}/blueprint
```

**Implementation** (new file `apps/api/routers/blueprint.py`):

```python
@router.get("/{run_id}/blueprint")
async def get_blueprint(run_id: str):
    """
    Return the full layered blueprint data for the Blueprint Experience UI.
    Sources data from the Compose checkpoint state.
    """
    db = _get_db()
    try:
        # Load Compose checkpoint (contains full pipeline state)
        row = db.execute(
            sa_text("""
                SELECT state_json FROM run_checkpoints
                WHERE run_id = :run_id AND node_id = 'Compose'
                ORDER BY idx DESC LIMIT 1
            """),
            {"run_id": run_id},
        ).mappings().first()

        if not row:
            raise HTTPException(404, "Compose checkpoint not found")

        state = json.loads(row["state_json"]) if isinstance(row["state_json"], str) else row["state_json"]

        # Also fetch run metadata
        run = db.get(RunDB, run_id)

        return OkEnvelope(data={
            "run_id": run_id,
            "session_id": state.get("session_id"),
            "status": run.status if run else "unknown",
            "domain": (state.get("domain_pack") or {}).get("domain"),
            "domain_confidence": (state.get("domain_pack") or {}).get("confidence"),

            # Header
            "brief": state.get("brief"),
            "context_pack": state.get("context_pack"),
            "pins": state.get("pins"),
            "config": run.config_json if run else None,

            # Section A: Requirements
            "stories": state.get("stories") or [],

            # Section B: UI/UX
            "uiux_pack": (
                state["uiux_pack"].model_dump()
                if hasattr(state.get("uiux_pack"), "model_dump")
                else state.get("uiux_pack")
            ),

            # Section C: Technical
            "dev_plan": (
                state["dev_plan"].model_dump()
                if hasattr(state.get("dev_plan"), "model_dump")
                else state.get("dev_plan")
            ),

            # Section D: Quality
            "quality_report": state.get("quality_report"),
            "gap_report": state.get("gap_report"),
            "quality_score": state.get("quality_score"),
            "iter_no": state.get("iter_no"),
            "loop_history": state.get("loop_history"),
            "routing": state.get("routing"),
            "run_warnings": state.get("run_warnings"),

            # Section E: Artifacts
            "artifacts": [
                a.model_dump() if hasattr(a, "model_dump") else a
                for a in (state.get("artifacts") or [])
            ],
        })
    finally:
        db.close()
```

Register in `main.py`:

```python
from routers import blueprint
app.include_router(blueprint.router, prefix="/blueprint", tags=["blueprint"])
```

**Option B: Use **existing** debug endpoint**

`GET /maf/debug/state/{run_id}/Compose` already returns the full state. The UI can consume this directly during development. However, it's behind a `DEBUG` flag and returns the raw state (not curated).

> **Recommendation**: Start with Option B for rapid prototyping, then ship Option A for production.

### 3.2 Version/Config Endpoint (Already Exists)

`GET /version` — returns `api_version`, `git_sha`, `rules_version`, `rag_manifest_hash`.  
`GET /runs/{run_id}` — returns `config_json` with seed, temperature, model_id.

No new endpoint needed for the determinism badge.

---

## 4. Phase 1 — Layered Output Dashboard (View 1) ✅ COMPLETE

### 4.1 Goal

Replace the current `RunClient.tsx` with a new **Blueprint Dashboard** page that loads after "Generate Requirements" completes.

### 4.2 Route

Keep: `/run/[id]` → but render a **completely new component**.

### 4.3 Header Section Implementation

**What to display:**

| Field | Source | Backend Path |
|-------|--------|-------------|
| Project Name | `brief.title` | `state.brief.title` |
| Run ID | URL param | `run_id` |
| Domain Detected | `domain_pack.domain` | `state.domain_pack.domain` |
| Pipeline Status | `run.status` | `GET /runs/{run_id}` → `.data.status` |
| Determinism Badge (Seed) | `config_json.seed` | `GET /runs/{run_id}` → `.data.config.seed` |
| Determinism Badge (Temp) | `config_json.temperature` | `GET /runs/{run_id}` → `.data.config.temperature` |
| Determinism Badge (Model) | `config_json.model_id` | `GET /runs/{run_id}` → `.data.config.model_id` |

**UI Component:**

```
┌─────────────────────────────────────────────────────────────────┐
│  AIMARES │ Project Blueprint                                    │
│  Hospital Management System │ Run ID: 550e8400                  │
│                                    ● GENERATION COMPLETE  ⬇    │
├─────────────────────────────────────────────────────────────────┤
│  BLUEPRINT MODULES        │                                     │
│                           │  [Active Section Content]           │
│  ▸ User Stories           │                                     │
│  ▸ UI/UX Specs            │                                     │
│  ▸ API & Technical        │                                     │
│  ▸ Traceability           │                                     │
│                           │                                     │
├─────────────────────────────────────────────────────────────────┤
│  BUILD STATS              │                                     │
│  Total Specs: 1,402       │                                     │
└─────────────────────────────────────────────────────────────────┘
```

### 4.4 Steps

1. **Create `apps/ui/src/app/run/[id]/BlueprintClient.tsx`** — new main component
2. **Create `apps/ui/src/hooks/useBlueprintData.ts`** — data fetching hook
3. **Create `apps/ui/src/types/blueprint.ts`** — TypeScript contracts
4. **Update `apps/ui/src/app/run/[id]/page.tsx`** — render `BlueprintClient` instead of `RunClient`
5. Keep `RunClient.tsx` as a fallback (feature flag or route param `?view=trace`)

> ⚠️ **Critical ID model (root bug, now fixed):**
> `POST /maf/hello` returns both `run_id` and `session_id`. They are **different UUIDs**:
> 
> | Field | Table | Used for |
> |-------|-------|----------|
> | `run_id` | `RunDB.id` (PK) | All `/runs/{id}`, `/maf/debug/state/{id}/*`, `/maf/checkpoints/{id}` lookups |
> | `session_id` | `SessionDB.id` (FK in RunDB) | SSE trace stream, `/download/{session_id}/info` |
> 
> The wizard must navigate to `/run/${run_id}`. The URL `[id]` param in `page.tsx` **is** `run_id` and must be passed as `runId` (not `sessionId`) to both `BlueprintClient` and `useBlueprintData`.
> 
> **Fixed files:**
> - `RequirementsIntakeWizard.tsx:91` — `{ session_id }` → `{ run_id }`, navigate `/run/${run_id}`
> - `useBlueprintData.ts` — param `sessionId` → `runId`; removed two-step resolution
> - `BlueprintClient.tsx` — prop `sessionId` → `runId`
> - `page.tsx` — `sessionId={id}` → `runId={id}`

### 4.5 Data Fetching Strategy

```typescript
// hooks/useBlueprintData.ts
export function useBlueprintData(runId: string) {
  // 1. GET /runs/{run_id} → header metadata + config
  // 2. GET /maf/debug/state/{run_id}/Compose → full pipeline state
  //    (or GET /blueprint/{run_id} once the new endpoint exists)
  // 3. GET /maf/download/{run_id} → signed artifact URLs
  // Returns: { header, stories, uiuxPack, devPlan, qualityReport, gapReport, artifacts }
}
```

### 4.6 Sidebar Navigation

Left sidebar with module links. Each section is rendered in the main content area.

```typescript
const MODULES = [
  { id: "stories",       label: "User Stories",     icon: "📝", section: "A" },
  { id: "uiux",          label: "UI/UX Specs",      icon: "🎨", section: "B" },
  { id: "technical",     label: "API & Technical",  icon: "🧑‍💻", section: "C" },
  { id: "quality",       label: "Quality",          icon: "📊", section: "D" },
  { id: "artifacts",     label: "Artifacts",        icon: "📦", section: "E" },
  { id: "traceability",  label: "Traceability",     icon: "🌐", section: "graph" },
];
```

---

## 5. Phase 2 — Requirements Layer (Section A)

### 5.1 Goal

Display all user stories grouped by journey, with expandable details.

### 5.2 Data Source

`state.stories[]` from the Compose checkpoint.

### 5.3 UI Design

```
┌──────────────────────────────────────────────────────────────────┐
│  User Stories                          🔍 Filter stories...      │
├──────────────────────────────────────────────────────────────────┤
│  JOURNEY: APPOINTMENT MANAGEMENT                                 │
│  ┌──────────────────────────────────────────────────────────────┐│
│  │ ID       │ PERSONA          │ STORY TITLE       │ PRIORITY  ││
│  │ US-101   │ New Patient      │ As a new patient...│ P1-CRIT   ││
│  │ US-102   │ Returning Patient│ As a patient, I...│ P1-CRIT   ││
│  │ US-204   │ Staff            │ As a clinic admin..│ P2-HIGH   ││
│  └──────────────────────────────────────────────────────────────┘│
│  JOURNEY: BILLING & PAYMENTS                                     │
│  ┌──────────────────────────────────────────────────────────────┐│
│  │ US-301   │ Patient          │ As a patient, I...│ P2-HIGH   ││
│  └──────────────────────────────────────────────────────────────┘│
└──────────────────────────────────────────────────────────────────┘
```

### 5.4 Expandable Story Card

When a story row is clicked, expand to show:

| Field | Source Key |
|-------|-----------|
| Full Story Text | `story.story` |
| Objective | `story.objective` |
| User Flow | `story.flow[]` — render as numbered steps |
| Acceptance Criteria | `story.ac[]` — render as bullet list (max 6) |
| Tags | `story.tags[]` — render as colored chips |
| Linked NFRs | `story.linked_nfr_ids[]` — cross-link to Section D |
| Linked APIs | Look up from `dev_plan.api_endpoints` where `story.id` appears in any `ui_contracts[].derived_from_story_ids` |
| Trace Source | Look up from `dev_plan.tasks[]` where `story.id` in `task.story_ids[]` — shows which agent created it |

### 5.5 Components to Create

| File | Purpose |
|------|---------|
| `components/blueprint/StoryTable.tsx` | Table with grouping by journey |
| `components/blueprint/StoryRow.tsx` | Expandable row for single story |
| `components/blueprint/StoryDetail.tsx` | Full expanded story view |
| `components/blueprint/StoryFilter.tsx` | Search/filter input |

### 5.6 Priority Badge Mapping

Map `story.tags[]` to priority badges:

```typescript
function getPriority(tags: string[]): { label: string; color: string } {
  if (tags.includes("critical") || tags.includes("security")) return { label: "P1 - CRITICAL", color: "red" };
  if (tags.includes("core") || tags.includes("billing")) return { label: "P2 - HIGH", color: "orange" };
  return { label: "P3 - MEDIUM", color: "blue" };
}
```

> **Note**: The current story schema has `tags[]` but no explicit `priority` field. The BA agent assigns tags like `"security"`, `"core"`, `"optional"` which can be mapped to priority tiers. If you want explicit priority, add a `priority` field to the Story model in `maf/state/contracts.py`.

---

## 6. Phase 3 — UI/UX Layer (Section B)

### 6.1 Goal

For each story, show wireframe reference, screen name, components, validation rules, WCAG notes.

### 6.2 Data Source

`state.uiux_pack` (of type `UIUXPack`) from the Compose checkpoint.

### 6.3 UI Design

```
┌──────────────────────────────────────────────────────────────────┐
│  UI/UX Specifications                                            │
├──────────────────────────────────────────────────────────────────┤
│  INFORMATION ARCHITECTURE                                        │
│  Sections: Auth → Dashboard → Appointments → Billing → Admin     │
│  Navigation: [Dashboard] [Appointments] [Billing] [Settings]     │
├──────────────────────────────────────────────────────────────────┤
│  SCREENS (12)                                                    │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │  LOGIN_SCREEN                                              │  │
│  │  Purpose: User authentication via credentials + 2FA        │  │
│  │  Journey: authentication                                   │  │
│  │  Derived From: US-101                                      │  │
│  │  ┌──────────────────────────────────┐                      │  │
│  │  │ [Visual Wireframe Block]         │                      │  │
│  │  │  ┌─────────────────────┐         │                      │  │
│  │  │  │ EmailInput          │         │                      │  │
│  │  │  │ PasswordInput       │         │                      │  │
│  │  │  │ 2FAVerifier         │         │                      │  │
│  │  │  │ [SIGN IN]           │         │                      │  │
│  │  │  └─────────────────────┘         │                      │  │
│  │  └──────────────────────────────────┘                      │  │
│  │  UI Acceptance Criteria:                                   │  │
│  │  • Must show error on invalid credentials                  │  │
│  │  • WCAG 2.1 AA compliant                                   │  │
│  │  States: loading → Spinner | error → Red banner | success  │  │
│  │  Permissions: public                                       │  │
│  └────────────────────────────────────────────────────────────┘  │
│  DESIGN TOKENS                                                   │
│  primary: #6366f1 │ radius: 8px │ font: Inter 14px              │
└──────────────────────────────────────────────────────────────────┘
```

### 6.4 Wireframe Block

Since the pipeline generates component names (not actual wireframes), render a **stylized component diagram**:

```typescript
// Render screen.components[] as stacked form-field blocks
function WireframeBlock({ components }: { components: string[] }) {
  return (
    <div className="bg-slate-800 rounded-lg p-4 space-y-2">
      {components.map(c => (
        <div key={c} className="bg-slate-600/50 rounded px-3 py-2 text-xs text-slate-300">
          {c}
        </div>
      ))}
    </div>
  );
}
```

### 6.5 Components to Create

| File | Purpose |
|------|---------|
| `components/blueprint/UIUXPanel.tsx` | Main UI/UX section panel |
| `components/blueprint/ScreenCard.tsx` | Individual screen specification card |
| `components/blueprint/WireframeBlock.tsx` | Visual component diagram per screen |
| `components/blueprint/DesignTokens.tsx` | Design token display row |
| `components/blueprint/InfoArchitecture.tsx` | IA sections + navigation display |

### 6.6 Story → UX Cross-Reference

Each `ScreenSpec.derived_from_story_ids[]` links back to Section A stories. Render as clickable badges:

```typescript
// In ScreenCard.tsx
{screen.derived_from_story_ids.map(sid => (
  <Badge key={sid} className="cursor-pointer" onClick={() => scrollToStory(sid)}>
    {sid}
  </Badge>
))}
```

---

## 7. Phase 4 — Technical Layer (Section C)

### 7.1 Goal

For each story, show suggested API endpoints, request/response schemas, auth requirements, audit logs, DB models.

### 7.2 Data Source

`state.dev_plan` (of type `DevPlan`) from the Compose checkpoint.

### 7.3 UI Design

```
┌──────────────────────────────────────────────────────────────────┐
│  API & Technical Specifications                                  │
├──────────────────────────────────────────────────────────────────┤
│  API ENDPOINTS (24)                                              │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │  POST /v1/auth/login                                       │  │
│  │  Purpose: Authenticate user with credentials                │  │
│  │  Auth: public                                               │  │
│  │  Request:  { "email": "string", "password": "string" }     │  │
│  │  Response: { "status": "success", "token": "JWT_0x921..." }│  │
│  └────────────────────────────────────────────────────────────┘  │
│                                                                  │
│  DATA MODELS (8)                                                 │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │  DATA MODEL: USER                              PostgreSQL   │  │
│  │  ┌────────────────────────────────────────────────────────┐│  │
│  │  │ class UserModel(Base):                                 ││  │
│  │  │   id = Column(UUID, primary_key=True)                  ││  │
│  │  │   email = Column(String, unique=True) // PII: ENCRYPTED││  │
│  │  │   hash = Column(String) // HASHED                      ││  │
│  │  │   mfa_enabled = Column(Boolean)                        ││  │
│  │  └────────────────────────────────────────────────────────┘│  │
│  │  Relations: → SessionModel (one-to-many)                   │  │
│  └────────────────────────────────────────────────────────────┘  │
│                                                                  │
│  UI CONTRACTS (screen → API mapping)                             │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │  Login_Screen                                              │  │
│  │  Stories: US-101                                           │  │
│  │  Calls: POST /v1/auth/login                                │  │
│  │  Audit: user.login.success, user.login.failed              │  │
│  └────────────────────────────────────────────────────────────┘  │
│                                                                  │
│  NFR CONTROLS                                                    │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │  🔐 Security: All passwords hashed with bcrypt (≥12 rounds)│  │
│  │  ⚡ Performance: All endpoints < 200ms p95                  │  │
│  │  📋 Audit: All state changes logged with actor + timestamp  │  │
│  └────────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────┘
```

### 7.4 Data Model Code Block

Render `DataModelEntity` as a pseudo-Python class:

```typescript
function DataModelBlock({ model }: { model: DataModelEntity }) {
  return (
    <pre className="bg-slate-900 text-slate-100 p-4 rounded font-mono text-xs">
      <span className="text-purple-400">class</span>{" "}
      <span className="text-green-400">{model.name}</span>(Base):
      {model.fields.map(f => (
        `\n    ${f.name} = Column(${f.type}${f.constraints.includes("PRIMARY KEY") ? ", primary_key=True" : ""})`
      ))}
    </pre>
  );
}
```

### 7.5 Components to Create

| File | Purpose |
|------|---------|
| `components/blueprint/TechnicalPanel.tsx` | Main technical section panel |
| `components/blueprint/ApiEndpointCard.tsx` | Single API endpoint card with method badge |
| `components/blueprint/DataModelCard.tsx` | Data model with code block rendering |
| `components/blueprint/UIContractCard.tsx` | Screen → API → Audit mapping |
| `components/blueprint/NfrControlList.tsx` | NFR controls with category icons |

---

## 8. Phase 5 — Quality Layer (Section D)

### 8.1 Goal

Show INVEST/ISO scores, ambiguity flags, coverage gaps, duplicates, pass/warn/fixed indicators.

### 8.2 Data Source

- `state.quality_report` → INVEST + ISO scores, story_scores, global_summary
- `state.gap_report` → coverage, gaps, duplicates
- `state.quality_score` → normalized 0–1 score
- `state.loop_history[]` → validation iteration history
- `state.routing` → max_iters, stop_reason

### 8.3 UI Design

Reuse and enhance the existing `QualityPanel.tsx` and `GapPanel.tsx` components. Add:

1. **Quality Score Gauge** — circular progress showing `quality_score` (0–1)
2. **Loop History Timeline** — show validation iterations (iter_no, decision, quality_score_prev → quality_score)
3. **Visual Status Indicator** — per story: PASS / WARN / FIXED badge
4. **Routing Decision** — "Passed on iter 1" or "Fixed after 2 gap-apply loops"

### 8.4 New Sub-Components

| File | Purpose |
|------|---------|
| `components/blueprint/QualityGauge.tsx` | Circular quality score indicator |
| `components/blueprint/LoopTimeline.tsx` | Validation loop history (iter 1 → iter 2) |
| `components/blueprint/QualitySection.tsx` | Composed quality + gaps view |

### 8.5 Quality Score Gauge

```typescript
function QualityGauge({ score }: { score: number }) {
  const pct = Math.round(score * 100);
  const color = pct >= 70 ? "text-green-400" : pct >= 50 ? "text-yellow-400" : "text-red-400";
  return (
    <div className="relative w-24 h-24">
      <svg viewBox="0 0 36 36" className="w-24 h-24">
        <path d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
          fill="none" stroke="#334155" strokeWidth="3" />
        <path d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
          fill="none" stroke="currentColor" strokeWidth="3"
          strokeDasharray={`${pct}, 100`} className={color} />
      </svg>
      <div className="absolute inset-0 flex items-center justify-center">
        <span className={`text-xl font-bold ${color}`}>{pct}%</span>
      </div>
    </div>
  );
}
```

---

## 9. Phase 6 — Artifact Summary (Section E)

### 9.1 Goal

Show all generated artifacts with download buttons and checksum badges.

### 9.2 Data Source

- `GET /maf/download/{run_id}` → signed URLs for all artifacts
- `state.artifacts[]` → ArtifactRef with kind, filename, sha256, size_bytes
- `GET /maf/bundle/{run_id}` → redirect to bundle.zip

### 9.3 UI Design

```
┌──────────────────────────────────────────────────────────────────┐
│  Generated Artifacts                                             │
├──────────────────────────────────────────────────────────────────┤
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐             │
│  │ 📄 SRS.md   │  │ 📝 Stories  │  │ 🔌 API Spec │             │
│  │ 45.2 KB     │  │ 12.8 KB     │  │ 8.1 KB      │             │
│  │ sha: a3f2…  │  │ sha: b7d1…  │  │ sha: c9e4…  │             │
│  │ [Download]  │  │ [Download]  │  │ [Download]  │             │
│  └─────────────┘  └─────────────┘  └─────────────┘             │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐             │
│  │ 🎨 UIUX Spec│  │ 🧑‍💻 DevPlan │  │ 📊 Quality  │             │
│  │ 6.3 KB      │  │ 15.4 KB     │  │ 22.1 KB     │             │
│  │ sha: d1a8…  │  │ sha: e5c3…  │  │ sha: f2b7…  │             │
│  │ [Download]  │  │ [Download]  │  │ [Download]  │             │
│  └─────────────┘  └─────────────┘  └─────────────┘             │
│                                                                  │
│  ┌──────────────────────────────────────────────┐               │
│  │  📦 BUNDLE ZIP        │  Checksum: a5d2f1…  │               │
│  │  All artifacts + manifest │  [DOWNLOAD ALL]  │               │
│  └──────────────────────────────────────────────┘               │
│                                                                  │
│  ✅ Integrity verified: manifest.json ↔ checksums.txt match     │
└──────────────────────────────────────────────────────────────────┘
```

### 9.4 Artifact Cards

Enhance existing artifact grid from `RunClient.tsx`. Add:
- SHA-256 badge (truncated to 8 chars)
- File size in KB
- Integrity status from `GET /download/{session_id}/verify`

### 9.5 Full Artifact Map

| Filename | Kind | Description |
|----------|------|-------------|
| `stories.md` | `stories_md` | User stories in Markdown |
| `stories.json` | `stories_json` | Structured stories JSON |
| `srs.md` | `srs_md` | IEEE-style SRS document |
| `traceability.csv` | `traceability_csv` | Story → Journey → Persona matrix |
| `api_spec.md` | `api_spec_md` | REST API specification |
| `uiux_spec.md` | `uiux_spec_md` | UI/UX wireframe specification |
| `devplan_spec.md` | `devplan_spec_md` | Development plan specification |
| `gap_report.md` | `gap_report_md` | Gap analysis report |
| `quality_report.json` | `quality_report_json` | Quality scores JSON |
| `gap_report.json` | `gap_report_json` | Gap/coverage JSON |
| `uiux_pack.json` | `uiux_pack_json` | Structured UI/UX JSON |
| `dev_plan.json` | `dev_plan_json` | Structured dev plan JSON |
| `context_pack.json` | `context_pack_json` | Domain context JSON |
| `domain_pack.json` | `domain_pack_json` | DDA domain pack JSON |
| `brief.json` | `brief_json` | Original brief JSON |
| `agent_kit.json` | `agent_kit_json` | DDA agent definitions JSON |
| `rag_hits.json` | `rag_hits_json` | RAG retrieval results JSON |
| `rag_by_step.json` | `rag_by_step_json` | Per-step RAG context JSON |
| `trace.jsonl` | `trace_jsonl` | Full trace log (JSON Lines) |
| `manifest.json` | `manifest_json` | Bundle manifest + checksums |
| `checksums.txt` | `checksums_txt` | SHA-256 checksums |
| `bundle.zip` | `bundle_zip` | All artifacts zipped |

### 9.6 Components to Create

| File | Purpose |
|------|---------|
| `components/blueprint/ArtifactGrid.tsx` | Grid of artifact download cards |
| `components/blueprint/ArtifactCard.tsx` | Single artifact with sha badge + download |
| `components/blueprint/BundleDownload.tsx` | Prominent bundle.zip download |
| `components/blueprint/IntegrityBadge.tsx` | Checksum verification status |

---

## 10. Phase 7 — Traceability Blueprint Visualizer

### 10.1 Goal

Interactive graph showing how Story → UI → API → Data Model → NFR are linked.

### 10.2 Data Sources

All data comes from the Compose checkpoint state (single fetch):

| Graph Layer | Color | Source | Node Data |
|-------------|-------|--------|-----------|
| **Layer 1 — Requirements** | 🟦 Blue | `state.stories[]` | `id`, `persona`, `priority` (from tags) |
| **Layer 2 — UI/UX** | 🟩 Green | `state.uiux_pack.screens[]` | `name`, `journey`, `derived_from_story_ids` |
| **Layer 3 — APIs** | 🟨 Yellow | `state.dev_plan.api_endpoints[]` | `method`, `path`, `purpose` |
| **Layer 4 — Data Models** | 🟪 Purple | `state.dev_plan.data_models[]` | `name`, `fields`, `relations` |
| **Layer 5 — NFR/Quality** | 🟥 Red | `state.dev_plan.nfr_controls[]` | `category`, `requirement`, `controls` |

### 10.3 Edge (Link) Derivation

All edges are **deterministically derivable** from existing cross-references in the backend data:

| Edge | How to Derive |
|------|--------------|
| Story → Screen | `screen.derived_from_story_ids` contains `story.id` |
| Screen → API | `ui_contracts[].screen_name == screen.name` → `ui_contracts[].api_calls[].path` |
| API → Data Model | Match `api_endpoint.resource` to `data_model.name` (fuzzy: same domain entity) |
| API → NFR | Match `api_endpoint.authz[]` to `nfr_controls[].category == "security"` |
| Story → NFR | `story.linked_nfr_ids[]` → match to `nfr_controls[].category` |

### 10.4 Recommended Library

**React Flow** (`@xyflow/react`, formerly `reactflow`) — the most popular React graph library.

```bash
pnpm add @xyflow/react --filter @aimares/ui
```

### 10.5 Graph Building Algorithm

```typescript
function buildTraceabilityGraph(stories, uiuxPack, devPlan) {
  const nodes = [];
  const edges = [];

  // Layer 1: Stories
  stories.forEach((story, i) => {
    nodes.push({
      id: story.id,
      type: "storyNode",
      position: { x: 0, y: i * 120 },
      data: { label: story.id, persona: story.persona, journey: story.journey },
    });
  });

  // Layer 2: Screens
  uiuxPack.screens.forEach((screen, i) => {
    const nodeId = `screen-${screen.name}`;
    nodes.push({
      id: nodeId,
      type: "screenNode",
      position: { x: 350, y: i * 120 },
      data: { label: screen.name, purpose: screen.purpose },
    });
    // Edges: Story → Screen
    screen.derived_from_story_ids.forEach(sid => {
      edges.push({ id: `${sid}-${nodeId}`, source: sid, target: nodeId });
    });
  });

  // Layer 3: APIs
  devPlan.api_endpoints.forEach((api, i) => {
    const nodeId = `api-${api.method}-${api.path}`;
    nodes.push({
      id: nodeId,
      type: "apiNode",
      position: { x: 700, y: i * 80 },
      data: { label: `${api.method} ${api.path}`, purpose: api.purpose },
    });
  });

  // Layer 3 edges: Screen → API (via ui_contracts)
  devPlan.ui_contracts.forEach(contract => {
    const screenNodeId = `screen-${contract.screen_name}`;
    contract.api_calls.forEach(call => {
      const apiNodeId = `api-${call.method}-${call.path}`;
      edges.push({ id: `${screenNodeId}-${apiNodeId}`, source: screenNodeId, target: apiNodeId });
    });
  });

  // Layer 4: Data Models
  devPlan.data_models.forEach((model, i) => {
    const nodeId = `model-${model.name}`;
    nodes.push({
      id: nodeId,
      type: "modelNode",
      position: { x: 1050, y: i * 120 },
      data: { label: model.name, fields: model.fields },
    });
  });

  // Layer 5: NFR Controls
  devPlan.nfr_controls.forEach((nfr, i) => {
    const nodeId = `nfr-${nfr.category}-${i}`;
    nodes.push({
      id: nodeId,
      type: "nfrNode",
      position: { x: 1400, y: i * 100 },
      data: { label: nfr.category, requirement: nfr.requirement },
    });
  });

  return { nodes, edges };
}
```

### 10.6 Interaction: Click to Highlight Connected

When a user clicks any node, highlight all connected nodes and edges:

```typescript
const onNodeClick = (event, node) => {
  const connectedEdges = edges.filter(e => e.source === node.id || e.target === node.id);
  const connectedNodeIds = new Set(connectedEdges.flatMap(e => [e.source, e.target]));
  setHighlightedNodes(connectedNodeIds);
  setHighlightedEdges(new Set(connectedEdges.map(e => e.id)));
};
```

### 10.7 Components to Create

| File | Purpose |
|------|---------|
| `components/blueprint/TraceabilityGraph.tsx` | Main React Flow graph container |
| `components/blueprint/nodes/StoryNode.tsx` | Custom node: blue, shows ID + persona |
| `components/blueprint/nodes/ScreenNode.tsx` | Custom node: green, shows screen name |
| `components/blueprint/nodes/ApiNode.tsx` | Custom node: yellow, shows method + path |
| `components/blueprint/nodes/ModelNode.tsx` | Custom node: purple, shows model name |
| `components/blueprint/nodes/NfrNode.tsx` | Custom node: red, shows category |
| `components/blueprint/TraceabilityLegend.tsx` | Color legend for layers |

### 10.8 Bottom Status Bar

```
┌────────────────────────────────────────────────────────────────┐
│ AF AGENT TRACE: SA ▸ BA ▸ UIUX ▸ DEV │ HEALTH: ██████ 84% │
│                                        │ SYNC               │
│                                        │ [EXPORT BLUEPRINT]  │
└────────────────────────────────────────────────────────────────┘
```

Data for agent trace: `GET /maf/checkpoints/{run_id}` → list of completed node_ids.  
Health: `quality_score * 100`.  
Export: Triggers `GET /maf/bundle/{run_id}`.

---

## 11. Phase 8 — Toggle View Modes (Advanced)

### 11.1 Four View Modes

| Mode | Icon | Description |
|------|------|-------------|
| 📄 Document View | `FileText` | SRS-style document (render `srs.md` artifact) |
| 🗂 Story Board View | `LayoutGrid` | Agile board: columns per journey, story cards |
| 🌐 Graph View | `Network` | Engineering traceability graph (Phase 7) |
| 🧪 Quality Heatmap | `Grid3x3` | Grid of stories colored by quality score |

### 11.2 Toggle UI

Add a view mode selector in the header:

```typescript
const VIEW_MODES = [
  { id: "document",  icon: FileText,   label: "Document" },
  { id: "board",     icon: LayoutGrid,  label: "Story Board" },
  { id: "graph",     icon: Network,     label: "Graph" },
  { id: "heatmap",   icon: Grid3x3,     label: "Heatmap" },
];
```

### 11.3 Heatmap View

Grid where each cell is a story, colored by `quality_score`:

```typescript
function QualityHeatmap({ stories, qualityReport }) {
  return (
    <div className="grid grid-cols-6 gap-2">
      {stories.map(story => {
        const sq = qualityReport.story_scores.find(s => s.story_id === story.id);
        const score = sq ? (sq.invest.total_invest + sq.iso.total_iso) / 11 : 0;
        const color = score > 0.7 ? "bg-green-500" : score > 0.5 ? "bg-yellow-500" : "bg-red-500";
        return (
          <div key={story.id} className={`${color} rounded p-2 text-xs text-white`}>
            {story.id}
          </div>
        );
      })}
    </div>
  );
}
```

### 11.4 Components to Create

| File | Purpose |
|------|---------|
| `components/blueprint/ViewModeToggle.tsx` | Mode selector buttons |
| `components/blueprint/DocumentView.tsx` | Render SRS markdown |
| `components/blueprint/StoryBoardView.tsx` | Agile-style kanban |
| `components/blueprint/HeatmapView.tsx` | Quality heatmap grid |

---

## 12. Component Architecture & File Map

### 12.1 Complete New File List

```
apps/ui/src/
├── app/run/[id]/
│   ├── page.tsx                          # (update: render BlueprintClient)
│   ├── RunClient.tsx                     # (keep as legacy fallback)
│   └── BlueprintClient.tsx               # NEW: main blueprint page
│
├── components/blueprint/
│   ├── BlueprintHeader.tsx               # Header: project name, status, determinism
│   ├── BlueprintSidebar.tsx              # Left nav: module links
│   ├── BlueprintLayout.tsx               # Sidebar + content layout wrapper
│   │
│   ├── StoryTable.tsx                    # Section A: stories grouped by journey
│   ├── StoryRow.tsx                      # Expandable story row
│   ├── StoryDetail.tsx                   # Full story expansion
│   ├── StoryFilter.tsx                   # Search/filter input
│   │
│   ├── UIUXPanel.tsx                     # Section B: UIUX overview
│   ├── ScreenCard.tsx                    # Individual screen card
│   ├── WireframeBlock.tsx                # Component diagram per screen
│   ├── DesignTokens.tsx                  # Token display row
│   ├── InfoArchitecture.tsx              # IA + navigation display
│   │
│   ├── TechnicalPanel.tsx               # Section C: API & dev plan
│   ├── ApiEndpointCard.tsx              # Single API endpoint
│   ├── DataModelCard.tsx                # Data model with code block
│   ├── UIContractCard.tsx               # Screen → API mapping
│   ├── NfrControlList.tsx               # NFR controls list
│   │
│   ├── QualitySection.tsx               # Section D: composed quality view
│   ├── QualityGauge.tsx                 # Circular score gauge
│   ├── LoopTimeline.tsx                 # Validation loop history
│   │
│   ├── ArtifactGrid.tsx                 # Section E: artifact download grid
│   ├── ArtifactCard.tsx                 # Single artifact card
│   ├── BundleDownload.tsx               # Bundle ZIP download
│   ├── IntegrityBadge.tsx               # Checksum verification badge
│   │
│   ├── TraceabilityGraph.tsx            # Phase 7: React Flow graph
│   ├── TraceabilityLegend.tsx           # Graph color legend
│   ├── nodes/
│   │   ├── StoryNode.tsx                # Blue story node
│   │   ├── ScreenNode.tsx               # Green screen node
│   │   ├── ApiNode.tsx                  # Yellow API node
│   │   ├── ModelNode.tsx                # Purple data model node
│   │   └── NfrNode.tsx                  # Red NFR node
│   │
│   ├── ViewModeToggle.tsx               # Phase 8: view mode buttons
│   ├── DocumentView.tsx                 # SRS markdown renderer
│   ├── StoryBoardView.tsx               # Agile board view
│   └── HeatmapView.tsx                  # Quality heatmap view
│
├── hooks/
│   └── useBlueprintData.ts              # Data fetching hook
│
└── types/
    └── blueprint.ts                      # TypeScript types for blueprint data
```

### 12.2 Estimated File Count

- **New files**: ~35 components + 1 hook + 1 type file = **~37 new files**
- **Modified files**: 2 (`page.tsx`, possibly `NavBar.tsx` for adding Blueprint link)
- **New backend file**: 1 (`routers/blueprint.py`) — optional, can use debug endpoint initially

---

## 13. TypeScript Contracts Required

### 13.1 `apps/ui/src/types/blueprint.ts`

```typescript
// types/blueprint.ts — Blueprint Experience data contracts

// ============================================================
// Header
// ============================================================
export interface BlueprintHeader {
  run_id: string;
  session_id: string;
  status: string;
  domain: string;
  domain_confidence: number;
  brief: {
    title: string;
    scope: string;
    constraints?: string[];
    domain_hint?: string;
  };
  config: {
    provider: string;
    model_id: string;
    seed: number;
    temperature: number;
  } | null;
  pins: {
    rag_manifest_hash?: string;
    workflow_version?: string;
    prompts_version?: string;
    rules_version?: string;
  };
}

// ============================================================
// Section A: Requirements
// ============================================================
export interface Story {
  id: string;
  journey: string;
  persona: string;
  title: string;
  story: string;
  objective: string;
  flow: string[];
  ac: string[];
  tags: string[];
  links: Record<string, unknown>;
  linked_nfr_ids: string[];
}

// ============================================================
// Section B: UI/UX
// ============================================================
export interface ScreenSpec {
  name: string;
  purpose: string;
  journey: string | null;
  components: string[];
  derived_from_story_ids: string[];
  ui_acceptance_criteria: string[];
  states: Record<string, string>;
  permissions_required: string[];
}

export interface UIUXPack {
  information_architecture: {
    sections: { name: string; purpose?: string }[];
    navigation: string[];
  };
  screens: ScreenSpec[];
  design_tokens: {
    colors: string[];
    typography: string[];
    spacing: string[];
  };
  ui_acceptance_criteria: Record<string, string[]>;
  risks: string[];
}

// ============================================================
// Section C: Technical
// ============================================================
export interface ApiEndpoint {
  resource: string;
  method: string;
  path: string;
  purpose: string;
  authz: string[];
  request_schema: Record<string, unknown>;
  response_schema: Record<string, unknown>;
}

export interface DataModelField {
  name: string;
  type: string;
  constraints: string[];
}

export interface DataModelRelation {
  target: string;
  type: string;
  foreign_key?: string;
}

export interface DataModelEntity {
  name: string;
  key_fields: string[];
  fields: DataModelField[];
  relations: DataModelRelation[];
}

export interface UIContract {
  screen_name: string;
  derived_from_story_ids: string[];
  api_calls: { method: string; path: string; purpose: string }[];
  permissions_required: string[];
  audit_events_emitted: string[];
}

export interface NfrControl {
  category: string;
  requirement: string;
  controls: string[];
}

export interface DevPlan {
  architecture_notes: string[];
  api_endpoints: ApiEndpoint[];
  data_models: DataModelEntity[];
  tasks: { id: string; title: string; category: string; depends_on: string[]; story_ids: string[] }[];
  non_functional_plan: string[];
  nfr_controls: NfrControl[];
  ui_contracts: UIContract[];
  error_envelope: Record<string, unknown>;
  deployment_notes: string[];
}

// ============================================================
// Section D: Quality (reuse existing types + extensions)
// ============================================================
export interface LoopRecord {
  iter_no: number;
  decision: string;
  guard?: string;
  reason?: string;
  quality_score?: number;
  quality_score_prev?: number;
  delta?: number;
}

export interface RoutingState {
  max_iters: number;
  min_quality_delta: number;
  last_decision?: string;
  last_guard?: string;
  stop_reason?: string;
}

// ============================================================
// Section E: Artifacts
// ============================================================
export interface ArtifactRef {
  kind: string;
  filename: string;
  storage_key?: string;
  sha256?: string;
  content_type?: string;
  size_bytes?: number;
}

export interface ArtifactDownload extends ArtifactRef {
  url: string;  // signed download URL
}

// ============================================================
// Full Blueprint Data (single fetch result)
// ============================================================
export interface BlueprintData {
  // Header
  header: BlueprintHeader;

  // Section A
  stories: Story[];

  // Section B
  uiux_pack: UIUXPack | null;

  // Section C
  dev_plan: DevPlan | null;

  // Section D
  quality_report: Record<string, unknown> | null;
  gap_report: Record<string, unknown> | null;
  quality_score: number | null;
  iter_no: number;
  loop_history: LoopRecord[];
  routing: RoutingState | null;
  run_warnings: string[];

  // Section E
  artifacts: ArtifactDownload[];
}
```

---

## 14. Backend-to-Frontend Data Mapping Matrix

Complete mapping of every UI element to its backend source:

| UI Element | Section | Backend Endpoint | Response Path | Backend File |
|-----------|---------|-----------------|---------------|-------------|
| Project Name | Header | `GET /maf/debug/state/{id}/Compose` | `.data.state.brief.title` | `routers/maf.py` L441 |
| Run ID | Header | URL param | — | — |
| Domain Detected | Header | `GET /maf/debug/state/{id}/Compose` | `.data.state.domain_pack.domain` | `routers/maf.py` L441 |
| Pipeline Status badge | Header | `GET /runs/{id}` | `.data.status` | `routers/runs.py` L16 |
| Seed badge | Header | `GET /runs/{id}` | `.data.config.seed` | `routers/runs.py` L16 |
| Temperature badge | Header | `GET /runs/{id}` | `.data.config.temperature` | `routers/runs.py` L16 |
| Model ID badge | Header | `GET /runs/{id}` | `.data.config.model_id` | `routers/runs.py` L16 |
| Stories list | A | `GET /maf/debug/state/{id}/Compose` | `.data.state.stories[]` | `routers/maf.py` L441 |
| Story persona | A | same | `.stories[].persona` | `maf/state/contracts.py` L589+ |
| Story journey | A | same | `.stories[].journey` | `maf/state/contracts.py` L589+ |
| Story AC | A | same | `.stories[].ac[]` | `maf/state/contracts.py` L589+ |
| Story linked NFRs | A | same | `.stories[].linked_nfr_ids[]` | `maf/state/contracts.py` L589+ |
| Screen specs | B | same | `.data.state.uiux_pack.screens[]` | `maf/state/contracts.py` L465 |
| Screen components | B | same | `.uiux_pack.screens[].components[]` | `maf/state/contracts.py` L410 |
| Screen states | B | same | `.uiux_pack.screens[].states` | `maf/state/contracts.py` L410 |
| Design tokens | B | same | `.uiux_pack.design_tokens` | `maf/state/contracts.py` L465 |
| IA navigation | B | same | `.uiux_pack.information_architecture.navigation[]` | `maf/state/contracts.py` L465 |
| API endpoints | C | same | `.data.state.dev_plan.api_endpoints[]` | `maf/state/contracts.py` L488 |
| API request schema | C | same | `.dev_plan.api_endpoints[].request_schema` | `maf/state/contracts.py` L488 |
| API response schema | C | same | `.dev_plan.api_endpoints[].response_schema` | `maf/state/contracts.py` L488 |
| Data models | C | same | `.dev_plan.data_models[]` | `maf/state/contracts.py` L488 |
| Model fields | C | same | `.dev_plan.data_models[].fields[]` | `maf/state/contracts.py` L488 |
| Model relations | C | same | `.dev_plan.data_models[].relations[]` | `maf/state/contracts.py` L488 |
| UI contracts | C | same | `.dev_plan.ui_contracts[]` | `maf/state/contracts.py` L488 |
| NFR controls | C | same | `.dev_plan.nfr_controls[]` | `maf/state/contracts.py` L488 |
| Audit events | C | same | `.dev_plan.ui_contracts[].audit_events_emitted[]` | `maf/state/contracts.py` L488 |
| INVEST scores | D | same | `.data.state.quality_report.story_scores[].invest` | `maf/state/contracts.py` L511 |
| ISO scores | D | same | `.data.state.quality_report.story_scores[].iso` | `maf/state/contracts.py` L511 |
| Global summary | D | same | `.quality_report.global_summary` | `maf/state/contracts.py` L511 |
| Ambiguity flags | D | same | `.quality_report.ambiguity_findings[]` | `maf/state/contracts.py` L511 |
| Coverage gaps | D | same | `.data.state.gap_report.coverage.gaps[]` | `maf/state/contracts.py` L511 |
| Duplicates | D | same | `.gap_report.dedupe.merges[]` | `maf/state/contracts.py` L511 |
| Quality score | D | same | `.data.state.quality_score` | `maf/state/contracts.py` L589 |
| Loop history | D | same | `.data.state.loop_history[]` | `maf/state/contracts.py` L589 |
| Routing decision | D | same | `.data.state.routing` | `maf/state/contracts.py` L589 |
| Artifact URLs | E | `GET /maf/download/{id}` | `.data.files[]` | `routers/maf.py` L330 |
| Artifact SHA | E | same | `.data.files[].sha256` | `routers/maf.py` L330 |
| Bundle ZIP | E | `GET /maf/bundle/{id}` | redirect → signed URL | `routers/maf.py` L396 |
| Integrity check | E | `GET /download/{sid}/verify` | `.data.verified` | `routers/download.py` L295 |
| Agent trace | Footer | `GET /maf/checkpoints/{id}` | `.data.checkpoints[].node_id` | `routers/maf.py` L510 |
| Live events | Footer | `GET /trace/{sid}/stream` | SSE `data.type` | `routers/trace.py` L10 |

---

## Implementation Order Summary

| Phase | Effort | What | Depends On | Status |
|-------|--------|------|------------|--------|
| **Phase 1** | 2–3 days | Header + Sidebar + Layout + Data hook | — | ✅ Complete (March 2, 2026) |
| **Phase 2** | 2–3 days | Requirements Layer (stories table) | Phase 1 | 🔲 Not started |
| **Phase 3** | 2–3 days | UI/UX Layer (screen cards, wireframes) | Phase 1 | 🔲 Not started |
| **Phase 4** | 2–3 days | Technical Layer (APIs, data models) | Phase 1 | 🔲 Not started |
| **Phase 5** | 1–2 days | Quality Layer (gauge, loop timeline) | Phase 1, existing panels | 🔲 Not started |
| **Phase 6** | 1–2 days | Artifact Summary (download grid, integrity) | Phase 1, existing cards | 🔲 Not started |
| **Phase 7** | 3–4 days | Traceability Graph (React Flow) | Phases 2–4 (data) | 🔲 Not started |
| **Phase 8** | 2–3 days | Toggle view modes (future) | All above | 🔲 Not started |

**Total estimated effort: 15–23 days (single developer)**

> **Quick win**: Phases 1 + 2 give you the screenshot-matching "User Stories" view in ~5 days.
> Adding Phase 7 (graph) is the "wow factor" for viva — budget 3–4 extra days for it.

---

*Generated: March 2, 2026 — aligned with MAF branch backend data contracts*  
*Last updated: March 2, 2026 — Phase 1 complete*
