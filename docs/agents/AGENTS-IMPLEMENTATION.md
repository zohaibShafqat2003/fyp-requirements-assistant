# Agents — Complete Implementation Documentation

> **Last updated:** 2026-03-04  
> **Codebase:** `apps/api/maf/agents/` (native/deterministic) + `apps/api/af/agents/` (Agent Framework / LLM-backed)
> **Intake contract:** `RichBrief v2` — V2 fields injected into `RunState` and consumed by BA and LeadDev AF agents

---

## Table of Contents

1. [Overview](#1-overview)
2. [Architecture — Dual-Layer Agent System](#2-architecture--dual-layer-agent-system)
3. [Workflow Graph & Orchestration](#3-workflow-graph--orchestration)
4. [Shared State — `RunState`](#4-shared-state--runstate)
5. [Agent Inventory](#5-agent-inventory)
   - 5.1 [System Analyst Agent](#51-system-analyst-agent)
   - 5.2 [Business Analyst Agent](#52-business-analyst-agent)
   - 5.3 [UI/UX Agent](#53-uiux-agent)
   - 5.4 [Lead Developer Agent](#54-lead-developer-agent)
   - 5.5 [Validator Agent](#55-validator-agent)
   - 5.6 [Gap Agent](#56-gap-agent)
6. [Tools & Utilities](#6-tools--utilities)
7. [Inter-Agent Communication](#7-inter-agent-communication)
8. [Quality Loop — Validate → Gap → Re-Validate](#8-quality-loop--validate--gap--re-validate)
9. [AF Runner — Shadow / Active Modes](#9-af-runner--shadow--active-modes)
10. [Middleware & Quality Gate](#10-middleware--quality-gate)
11. [Schema Guard & Canonicalization](#11-schema-guard--canonicalization)
12. [Validate Package — Sub-Modules](#12-validate-package--sub-modules)
13. [Tracing & Observability](#13-tracing--observability)
14. [Checkpointing & Resumability](#14-checkpointing--resumability)
15. [Configuration & Environment](#15-configuration--environment)
16. [Data Flow Diagram](#16-data-flow-diagram)
17. [RichBrief V2 — Intake-to-Agent Pipeline](#17-richbrief-v2--intake-to-agent-pipeline)
18. [Bug Fixes Applied (March 2026)](#18-bug-fixes-applied-march-2026)

---

## 1. Overview

The Requirements Assistant uses a **multi-agent pipeline** to transform a project brief into a complete set of software requirements artifacts. The system is designed to be:

- **Deterministic** — given the same inputs (brief, RAG index, seed), the same outputs are produced every time.
- **Resumable** — every workflow node persists a checkpoint to Postgres; a crashed run can resume from the last successful step.
- **Auditable** — every agent emits structured trace events (`agent_started`, `agent_completed`) with latency, SHA-256 hashes, and data summaries.
- **Dual-mode** — each agent exists in two implementations:
  - **Native/MAF** (`maf/agents/`) — pure-Python, zero-LLM, deterministic logic.
  - **AF (Agent Framework)** (`af/agents/`) — LLM-backed (e.g., Gemini), with schema validation and automatic retry.

The orchestrator runs the **native** implementation by default. When the AF is enabled (via `AF_AGENTS_MODE=shadow|active`), the AF variant runs alongside (shadow) or replaces (active) the native output.

---

## 2. Architecture — Dual-Layer Agent System

```
┌────────────────────────────────────────────────────────────┐
│                      MAF Runner                            │
│  (maf/runner.py — run_with_maf)                            │
│                                                            │
│  For each workflow node:                                   │
│    1. Run native MAF agent  (maf/agents/*)                 │
│    2. Run AF agent via af/runner.py::run_node()            │
│       ├─ native mode  → returns None (no AF call)          │
│       ├─ shadow mode  → runs AF, emits shadow_compare      │
│       └─ active mode  → runs AF, uses AF output            │
│    3. Merge output into RunState                           │
│    4. Save checkpoint                                      │
│    5. Advance to next node                                 │
└────────────────────────────────────────────────────────────┘

┌─────────────────────┐    ┌──────────────────────────────┐
│    maf/agents/      │    │         af/agents/            │
│  (deterministic)    │    │    (LLM-backed + schema)      │
│                     │    │                                │
│  system_analyst.py  │◄──►│  system_analyst.py            │
│  business_analyst.py│◄──►│  business_analyst.py          │
│  uiux_agent.py      │◄──►│  uiux_agent.py                │
│  leaddev_agent.py   │◄──►│  leaddev_agent.py             │
│  validator.py       │◄──►│  validator_agent.py           │
│  gap_agent.py       │◄──►│  gap_agent.py                 │
└─────────────────────┘    └──────────────────────────────┘
```

### Key Design Principles

| Principle | How It Is Implemented |
|---|---|
| **Determinism** | Native agents use no randomness. Stable sort, canonical JSON, SHA-256 hashes everywhere. |
| **Schema Safety** | All outputs use Pydantic models (`ContextPackMaf`, `UIUXPack`, `DevPlan`, etc.) with `extra="forbid"`. |
| **Bounded Output** | BA generates up to `BA_MAX_STORIES=24` stories. UIUX caps: `UIUX_MAX_STORIES=30`, `UIUX_MAX_SCREENS=30`, hard limit 35. ACs capped at 6 per story (`_schema_guard.py`). |
| **Fail-Safe** | Tools and middleware failures are non-fatal; runs continue with warnings. |
| **Coverage Contract** | BA must spread `STORIES_PER_JOURNEY=2` stories across ALL core journeys, round-robin roles. |

---

## 3. Workflow Graph & Orchestration

Defined in `maf/workflow.py`. The workflow is a **directed graph** with a deterministic execution order and a conditional quality loop.

### Node Execution Order

```
NodeA → NodeB → DDA_Prepare → RAG_Search* → System_Analyze → Business_Analyze
  → UIUX_Design → LeadDev_Plan → Validate ─┬─→ Compose (if pass)
                                             └─→ Gap_Apply → Validate (loop)
```

> \* `RAG_Search` as a standalone node is skipped when `MAF_RAG_MODE=per_step` (default). In per-step mode, RAG is injected before each agent node instead.

### Workflow Nodes

| Node | Type | Purpose |
|------|------|---------|
| `NodeA` | Initialization | Appends "hello" to state notes (health check). |
| `NodeB` | Initialization | Appends "hello world" to state notes. |
| `DDA_Prepare` | Tool | Domain Detection & AgentKit preparation. |
| `RAG_Search` | Tool | Standalone RAG retrieval (optional). |
| `System_Analyze` | Agent | Build context pack from brief + RAG. |
| `Business_Analyze` | Agent | Generate user stories. |
| `UIUX_Design` | Agent | Build UI/UX information architecture. |
| `LeadDev_Plan` | Agent | Build development plan (API, data models, tasks). |
| `Validate` | Agent | INVEST + ISO-29148 scoring, coverage analysis. |
| `Gap_Apply` | Agent | Patch stories to close coverage gaps. |
| `Compose` | Tool | Build final artifact bundle (SRS, JSON, CSV, ZIP). |

### Routing Guards (Post-Validate)

After `Validate`, the runner evaluates routing guards deterministically:

```python
def _decide_after_validate(state, settings):
    # Pass → Compose
    if quality_pass and gaps_count == 0:
        return "compose"
    
    # Max iterations reached → Compose (best-effort)
    if iter_no >= max_iters:
        return "compose"  # guard: max_iters
    
    # Regression detected → Compose (best-effort)
    if delta < 0:
        return "compose"  # guard: regression
    
    # Stagnation (no improvement) → Compose (best-effort)
    if delta < min_quality_delta:
        return "compose"  # guard: poison_pill
    
    # Gaps exist → Loop
    return "gap_apply"
```

Settings controlling the loop:

| Setting | Default | Purpose |
|---------|---------|---------|
| `MAF_MAX_ITERS` | 2 | Maximum gap-patch iterations. |
| `MAF_MIN_QUALITY_DELTA` | 0.05 | Minimum score improvement to continue. |
| `MAF_STOP_ON_REGRESSION` | False | Hard-stop if quality regresses. |

---

## 4. Shared State — `RunState`

All agents read from and write to a single `RunState` object (defined in `maf/state/contracts.py`). This is the shared communication backbone.

```python
class RunState(BaseModel):
    run_id: str
    session_id: str
    
    # Inputs (legacy)
    brief: dict | None

    # ── RichBrief V2 fields (injected by runner when schema_version == "v2") ──
    rich_brief_schema_version: str | None    # "v2" when V2 path used
    primary_objective: str | None            # Raw objective text
    rich_roles: list[str] | None             # Sorted, deduped roles
    rich_capabilities: list[dict] | None     # [{module_id, flows, entity_hints}, ...]
    rich_quality_flags: dict | None          # {security:{rbac,mfa,audit_logs,...}, ...}
    output_pack: str | None                  # "stories" | "spec" | "build"
    depth: str | None                        # "quick" | "standard" | "detailed"
    max_stories: int | None                  # 10 | 20 | 30
    
    # DDA outputs
    domain_pack: dict | None       # Domain classification
    agent_kit: dict | None         # Agent roles/personas
    
    # RAG
    rag_hits: RagHits | None       # Latest RAG injection
    rag_by_step: dict[str, RagHits]  # Per-step RAG audit trail
    
    # Agent outputs
    context_pack: dict | None      # System Analyst output
    stories: list[dict] | None     # Business Analyst output
    uiux_pack: UIUXPack | None     # UI/UX Agent output
    dev_plan: DevPlan | None       # Lead Dev output
    quality_report: dict | None    # Validator output
    gap_report: dict | None        # Validator output
    
    # Routing & loop state
    quality_score: float | None
    quality_score_prev: float | None
    iter_no: int = 0
    loop_history: list[LoopRecord]
    routing: RoutingState | None
    
    # Outputs
    artifacts: list[ArtifactRef]
    pins: PinnedVersions           # RAG manifest hash, workflow hash, etc.
    notes: list[str]
```

> `RunState` has `extra="forbid"` — any field not declared above causes a `ValidationError` at construction. All V2 fields are declared as optional to ensure backward compat with runs initiated before V2.

Each agent receives the relevant slices of `RunState` as keyword arguments and returns its output, which the runner merges back via `state.model_copy(update={...})`.

---

## 5. Agent Inventory

### 5.1 System Analyst Agent

| Attribute | Value |
|-----------|-------|
| **MAF File** | `maf/agents/system_analyst.py` |
| **AF File** | `af/agents/system_analyst.py` |
| **Workflow Node** | `System_Analyze` |
| **Input** | `brief`, `domain_pack`, `agent_kit`, `rag_hits`, `rag_manifest_hash` |
| **Output** | `context_pack: dict` (stored in `state.context_pack`) |
| **Pydantic Schema** | `ContextPackMaf` |

#### What It Does

The System Analyst is the **first analytical agent** in the pipeline. It transforms the raw project brief plus domain metadata into a structured **Context Pack** — the foundational document that all downstream agents depend on.

#### How It Works (Native/MAF) — `build_context_pack()`

**Step 1 — Domain & Role extraction**
- Domain taken from `domain_pack.domain` (fallback: `"generic"`).
- Roles extracted from `agent_kit.agents[].role`, deduplicated with stable order.
- `key_personas` capped at **10** entries after deduplication.

**Step 2 — Core Journey inference (5-source pipeline)**

| Source | How |
|--------|-----|
| DDA primary journey | `domain_pack.journey` seed |
| Role-based expansion | `get_role_journeys(domain)` maps each role keyword to canonical journeys |
| Constraint inference | Scans `brief.constraints` for keywords: `audit/tamper`, `encrypt/privacy`, `retain/archiv`, `region`, `offline`, `i18n`, `notification`, `api/integration`, `authenticat`, `concurrent` |
| Scope inference | Scans `brief.scope` for: `transaction`, `search/filter`, `notification`, `report/analytics`, `record` |
| Minimum enforcement | If fewer than 6 journeys, pads with: `core_workflow`, `record_management`, `reporting_analytics`, `identity_and_access_management`, `notifications_and_alerts`, `data_retention_and_archival` |

**Step 3 — Journey canonicalization via `_JOURNEY_SYNONYMS`**

~100 synonym mappings collapse LLM variants to canonical snake_case keys, e.g.:
- `appointment_booking` → `appointment_management`
- `billing` → `transaction_processing`
- `medical_records` → `record_management`
- `scalability`, `high_availability` → `scalability_and_resilience`
- all auth variants → `identity_and_access_management`

`canonicalize_journeys(journeys)` applies: lowercase → snake_case → synonym map → deduplicate → sort. Minimum of **6 journeys guaranteed**.

**Step 4 — Context Pack assembly**

```python
ContextPackMaf(
    domain=domain,
    main_goals=[scope[:220], f"Deliver core requirements for {domain}..."],
    key_personas=sorted(set(roles))[:10],
    core_journeys=canonicalize_journeys(core_journeys),   # ≥ 6 guaranteed
    risks=["Ambiguous requirements...", "Security...", "NFR..."],
    assumptions=["Stories <= 6 ACs", "Constraints: ...", "RAG hash: ..."],
    rag_hit_ids=rag_ids[:20],
    rag_hit_titles=rag_titles[:20],
    rag_manifest_hash=rag_manifest_hash,
    version=1,
)
```

#### How It Works (AF/LLM)

`SystemAnalystAFAgent` sends brief and domain metadata as structured messages with `ContextPackMaf` JSON Schema as the target. Uses `run_with_schema()` with `max_retries=2`.

---

### 5.2 Business Analyst Agent

| Attribute | Value |
|-----------|-------|
| **MAF File** | `maf/agents/business_analyst.py` |
| **AF File** | `af/agents/business_analyst.py` |
| **Workflow Node** | `Business_Analyze` |
| **Input** | `context_pack`, `agent_kit`, `rag_hits`, `rag_manifest_hash` |
| **Output** | `stories: list[dict]` (stored in `state.stories`) |
| **Pydantic Schema** | `StoriesBundle` (AF), canonicalized dicts (MAF) |

#### What It Does

The Business Analyst generates **INVEST-compliant user stories** based on the context pack produced by the System Analyst. This is the core content-generation agent.

#### How It Works (Native/MAF) — `generate_stories()`

**Constants**

| Constant | Value | Purpose |
|----------|-------|---------|
| `STORIES_PER_JOURNEY` | 2 | Exactly two stories per journey |
| `MAX_JOURNEYS` | 12 | Cap on journeys processed (prevents explosion) |
| `BA_MAX_STORIES` | 24 | Hard ceiling (`STORIES_PER_JOURNEY × MAX_JOURNEYS`) |

**Phase 1 — Round-robin primary generation**

```
for j_idx, journey in enumerate(journeys[:12]):
    for slot in range(2):   # slot 0 = "manage", slot 1 = "review"
        role = roles[(j_idx * 2 + slot) % len(roles)]
        emit story for (journey, role, slot)
```

- **Slot 0 (`verb="manage"`)**: 4-step create/update flow, 6 ACs covering validation, status change + timestamp, audit log entry, duplicate detection, RBAC enforcement, P95 response time < 2 s.
- **Slot 1 (`verb="review"`)**: 4-step summary-view flow, 6 ACs covering list filtering, 1 s filter response, detail audit trail, PDF/CSV export, read-only enforcement, paginated P95 performance.

**Phase 2 — Deterministic fill-to-target pass**

If round-robin under-fills the target (e.g., 6 journeys × 2 = 12 but target allows 24), additional stories are generated from untouched `(journey, role)` pairs using verbs `["configure", "audit", "track"]` cycling sequentially. Fill slot index tracks position to avoid repeating verbs.

**Phase 3 — NFR auto-linking**

`auto_link_nfrs(stories, constraints=constraints)` from `validate/nfr_linker.py` enriches each story's `linked_nfr_ids` based on:
- Journey name → NFR journey rules
- Keywords in story text → NFR keyword rules
- Constraint text → NFR constraint rules

**Phase 4 — Canonicalization**

`canonicalize_stories(stories, max_stories=24)` enforces:
- Stable IDs (`story_<sha256[:8]>`)
- Stable sort order `(journey, persona, title, id)`
- Deduplication by canonical hash
- Max 6 ACs per story

#### How It Works (AF/LLM)

`BusinessAnalystAFAgent` uses `StoriesBundle` schema (Pydantic wrapper around `list[StorySchema]`). LLM receives brief, context pack, domain pack, RAG hits, and must return valid JSON array of stories.

**V2 Enhancements (when `state.rich_brief_schema_version == "v2"`):**

`build_messages()` injects additional structured blocks into the LLM system prompt:
- **Roles block:** `"Roles available (use ONLY these as personas): [Admin, Doctor, ...]"` — prevents hallucinated personas.
- **Capabilities block:** `"Selected Capabilities: EHR (flows: create_patient, update_encounter), ..."` — grounds story generation in actual modules.
- **Objective block:** `"Primary objective: {primary_objective}"` — aligns story themes.
- **Story count:** `max_stories` from `state.max_stories` limits LLM output volume.

---

### 5.3 UI/UX Agent

| Attribute | Value |
|-----------|-------|
| **MAF File** | `maf/agents/uiux_agent.py` |
| **AF File** | `af/agents/uiux_agent.py` |
| **Workflow Node** | `UIUX_Design` |
| **Input** | `stories`, `context_pack`, `domain_pack`, `rag_hits` |
| **Output** | `uiux_pack: UIUXPack` (stored in `state.uiux_pack`) |
| **Pydantic Schema** | `UIUXPack` |

#### What It Does

The UI/UX Agent translates user stories into a **UI/UX design pack** containing information architecture, screen specifications, design tokens, and per-story UI acceptance criteria.

#### How It Works (Native/MAF) — `build_uiux_pack()` + `_screens_from_stories()`

**Step 1 — Information Architecture**

- IA sections built from unique journey values in stories, up to 10 journeys → named sections.
- Navigation list mirrors section names prefixed with "Home".

**Step 2 — Screen generation via `_screens_from_stories()`**

One `ScreenSpec` per unique story title (1:1 story → screen mapping):

```
for story in stories:
    ScreenSpec(
        name        = story.title,
        purpose     = story.objective[:200],
        journey     = story.journey,
        components  = ["Header", "Content", "Primary Action"],
        derived_from_story_ids = [story.id],
        permissions_required   = [story.persona],
        ui_acceptance_criteria = 6 base ACs + up to 2 strong lifted ACs,
        states = {loading, empty, error, success},
    )
```

**Base UI Acceptance Criteria (6 per screen):**

1. `Screen layout matches the described flow steps for {title}.`
2. `Only users with {persona} role can access this screen (RBAC enforced).`
3. `All form inputs include client-side validation with inline error messages.`
4. `Empty state displays a descriptive message when no {jn} data exists.`
5. `Loading state shows a skeleton/spinner within 200 ms of navigation.`
6. `Error state shows actionable guidance with a retry option.`

**Strong-AC lifting:** Up to 2 additional ACs are lifted from the story's own ACs if they contain audit/enforcement keywords (`audit`, `log`, `timestamp`, `status`, `validated`, `rejected`, `rbac`, `role`), bringing the per-screen AC total to a maximum of 8.

**4 Screen States per screen:**

| State | Content |
|-------|---------|
| `loading` | Skeleton placeholder shown while data loads |
| `empty` | Informational message when no records exist |
| `error` | Error banner with description and retry action |
| `success` | Confirmation toast with action summary |

**Step 3 — Screen capping**

`select_screens_round_robin(raw, max_screens=UIUX_MAX_SCREENS)` caps the screen list to **30** using round-robin by `screen.journey`, ensuring all journeys stay represented.

**Step 4 — Pack assembly**

```python
UIUXPack(
    information_architecture=InformationArchitecture(sections=..., navigation=...),
    screens=screens,  # max 30
    design_tokens=DesignTokens(
        colors=["neutral", "primary", "danger"],
        typography=["base", "heading"],
        spacing=["xs", "sm", "md", "lg"],
    ),
    ui_acceptance_criteria={screen_name: [ac_list], ...},  # keyed index for consumers
    risks=["Navigation may not cover all journeys...", "Accessibility under-specified..."],
)
```

Output is a `UIUXPack` Pydantic model with `extra="forbid"`.

---

### 5.4 Lead Developer Agent

| Attribute | Value |
|-----------|-------|
| **MAF File** | `maf/agents/leaddev_agent.py` |
| **AF File** | `af/agents/leaddev_agent.py` |
| **Workflow Node** | `LeadDev_Plan` |
| **Input** | `stories`, `uiux_pack`, `context_pack`, `domain_pack`, `rag_hits` |
| **Output** | `dev_plan: DevPlan` (stored in `state.dev_plan`) |
| **Pydantic Schema** | `DevPlan` |

#### What It Does

The Lead Developer Agent produces a **technical development plan** including API endpoints, data models, and implementation tasks, based on user stories and the UI/UX pack.

#### How It Works (Native/MAF) — `build_dev_plan()`

**Step 1 — Resource extraction**

Story title prefixes (before `:`) are slugified to derive API resources.  
Mandatory infrastructure resources are always injected:

```python
_MANDATORY_RESOURCES = {"user", "audit-logs", "notification", "system-setting"}
```

**Domain-specific additions (hospital):**  
If any story text contains `"refill"`, the `"refill-request"` resource is added automatically — ensuring a dedicated `RefillRequest` data model rather than piggybacking on `Prescription`.

**Step 2 — Data models: `_fields_for_resource()`**

Every entity receives 8 standard base fields:

| Field | Type | Notes |
|-------|------|-------|
| `id` | uuid | PRIMARY KEY, NOT NULL |
| `created_at` | timestamp | NOT NULL, DEFAULT now() |
| `updated_at` | timestamp | NOT NULL, DEFAULT now() |
| `status` | varchar(32) | NOT NULL, DEFAULT 'active' |
| `created_by` | uuid | NOT NULL, FK→User |
| `deleted_at` | timestamp | NULLABLE, INDEX (soft-delete, never physical) |
| `version` | integer | NOT NULL, DEFAULT 1 (optimistic concurrency) |
| `owner_role` | varchar(64) | NOT NULL, INDEX (row-level access) |

Domain-specific extra fields loaded from `leaddev_domains.py` keyed by resource slug.

**Step 3 — FK relations: `_infer_relations()`**

- Domain FK hints from `get_fk_hints(domain)` (e.g., `appointment → patient: many-to-one`)
- Keyword-based cross-references from `get_keyword_deps(domain)` (e.g., `"refill" → ["prescription", "patient"]`)
- Every model with no detected relations gets a fallback `AuditLogs (one-to-many)` relation.

**Step 4 — API endpoints (6 per resource + 1 audit verify)**

| Method | Path | Notes |
|--------|------|-------|
| `GET` | `/{r}` | Cursor pagination, sort, filter; `access_reason` added for PHI in hospital domain |
| `POST` | `/{r}` | `idempotency_key` added for payment/appointment/integration resources |
| `GET` | `/{r}/{id}` | Single record |
| `PUT` | `/{r}/{id}` | Full update; requires `version` for optimistic lock |
| `PATCH` | `/{r}/{id}` | Partial update; all fields optional |
| `DELETE` | `/{r}/{id}` | Soft-delete — sets `deleted_at`, never physical |

Special endpoint: `GET /audit-logs/verify` — verifies hash chain integrity, returns `first_broken_index` if tampered.

**Step 5 — 15-Task DAG**

Task IDs are stable (`task_<sha256[:8]>` of `{category, resources_sorted}`).

```
DB (seed)
├── RBAC           (needs DB)
├── Encryption     (needs DB)
├── Secrets        (needs DB)
└── AuditInfra     (needs DB)
    └── API             (needs DB, RBAC, Encryption, Secrets, AuditInfra)
        ├── Pagination      (needs API)
        ├── ErrorMiddleware (needs API)
        ├── APIGateway      (needs API)
        │   └── RateLimiting    (needs APIGateway, Cache)
        ├── Cache           (needs API)
        ├── UI              (needs API)
        └── AuditInfra+Encryption → Compliance
            └── Tests  (needs API, UI, Compliance, RateLimiting, ErrorMiddleware)
                └── Docs (needs Tests)
```

Task scope: `"all"` = feature tasks linked to all user story IDs; `"infra_all"` = cross-cutting NFR tasks (intentionally empty `story_ids`).

**Step 6 — UI Contracts**

`UIContract` per UIUX screen:
- `screen_name`, `derived_from_story_ids`
- `api_calls` — matched API endpoints (up to 6 per screen, matched by journey/resource slug)
- `permissions_required` — from screen personas
- `audit_events_emitted` — 3 standardized: page_view, create/update mutation, permission denied

**Step 7 — NFR Controls (8 categories)**

| Category | Key Controls |
|----------|-------------|
| Security | RBAC, field-level AES-256 encryption, JWT/OAuth2, OWASP Top-10 mitigation |
| Performance | Cursor pagination, Redis caching, ETag, P95 < 2 s target |
| Reliability | Retry + exponential backoff, health checks every 60 s, 99.5% uptime |
| Availability | Multi-AZ, 99.9% uptime SLA, failover < 60 s |
| Audit & Compliance | Append-only log, SHA-256 hash chain, daily block signing (RSA-2048 via Vault), 90-day key rotation |
| Privacy | PII field labeling, data retention scheduler, encrypted cold storage, GDPR/HIPAA |
| Scalability | Auto-scale at 70% CPU, 100+ DB connections, Redis distributed rate-limiting |
| Observability | OpenTelemetry traces, structured JSON logs, Prometheus metrics, correlation IDs |

**Step 8 — Architecture Notes (10+ items)**

Domain bounded contexts, ontology reference, API surface summary, service boundaries, modular-monolith pattern (FastAPI, single deployable), schema-level DB isolation, URL-based API versioning, standardized audit event taxonomy, daily audit block signing + 90-day RSA key rotation, deployment guidance.

#### How It Works (AF/LLM)

`LeadDevAFAgent` uses `DevPlan` schema.

**V2 Enhancements (when `state.rich_brief_schema_version == "v2"`):**

`build_messages()` injects additional blocks:
- **Required NFR Controls:** Built from `state.rich_quality_flags`. If `rbac=True` → "RBAC required: enforce on all endpoints", if `mfa=True` → "MFA required", if `audit_logs=True` → "Append-only audit log required with hash chain". Removes guesswork from the LLM.
- **Capability Entity Hints:** Built from `state.rich_capabilities[*].entity_hints`. Example: `"Payments module → entities: Payment, Invoice, Refund"` — gives the LLM grounded DB/model names without hallucination.

---

### 5.5 Validator Agent

| Attribute | Value |
|-----------|-------|
| **MAF File** | `maf/agents/validator.py` |
| **AF File** | `af/agents/validator_agent.py` |
| **Workflow Node** | `Validate` |
| **Input** | `stories`, `domain`, `ontology_ref`, `rag_hits` |
| **Output** | `(quality_report, gap_report)` tuple |
| **Pydantic Schema** | `QualityReport`, `GapReport` (from `validate/models.py`) |

#### What It Does

The Validator is the **quality gate** of the pipeline. It scores every story against two standards and identifies coverage gaps. Its output determines whether the pipeline proceeds to composition or loops back for gap remediation.

#### How It Works (Native/MAF) — `validate_outputs()`

Orchestrates **eight sub-systems**:

**1. INVEST Scoring** (`validate/rules.py::score_invest`)

Each story scored on 6 dimensions (0–1 each). Total: 0–6 scale.  
Routing threshold: `invest_threshold = 4.3`.

| Dimension | What Is Checked |
|-----------|----------------|
| **I**ndependent | Story doesn't reference other stories by name/ID |
| **N**egotiable | Contains negotiable language, not rigid spec |
| **V**aluable | Has "so that" clause with business value |
| **E**stimable | Has concrete ACs; not too vague |
| **S**mall | Story text + ACs within size bounds |
| **T**estable | ACs contain measurable/testable language |

**2. ISO-29148 Scoring** (`validate/rules.py::score_iso`)

Each story scored on 5 dimensions (0–1 each). Total: 0–5 scale.  
Routing threshold: `iso_threshold = 3.5`.

| Dimension | What Is Checked |
|-----------|----------------|
| **Complete** | Has title, story text, objective, flow, ACs |
| **Correct** | Domain-appropriate language |
| **Feasible** | No impossible requirements keywords |
| **Necessary** | Links to a journey or RAG hit |
| **Unambiguous** | No ambiguity terms (`validate/ambiguity.py`) |

**Quality Score formula:** `(avg_invest + avg_iso) / 11.0` → normalized 0–1.

**3. Persona-Story Alignment** (`validate/rules.py::check_persona_story_alignment`)

Verifies `story.persona` matches the "As a X" actor in `story.story`. Reports `persona_mismatch` issues.

**4. Weak-AC Detection** (`validate/rules.py::check_weak_acs`)

15 weak-AC patterns flagged:

```
"system confirms", "data is displayed", "functionality exists",
"functionality works", "works as expected", "user can view",
"information is shown", "data is presented", "is displayed clearly",
"is shown correctly", "should work", "feature is available",
"system handles", "is updated accordingly", "is processed successfully"
```

ACs with fewer than 6 words are also flagged. Each finding: `{story_id, weak_acs: [str], count, total}`.

**5. Ambiguity Detection** (`validate/ambiguity.py::detect_ambiguities`)

Scans story text and ACs for vague terms from `AMBIGUITY_MAP` (e.g., `fast`, `secure`, `user-friendly`, `easily`, `quickly`, `simple`).

**6. Coverage Analysis** (`validate/coverage.py::compute_coverage`)

| Check | How |
|-------|-----|
| **Journeys covered** | ALL journeys found in stories — `sorted(list(seen_journeys))` (bonus journeys included) |
| **Journeys missing** | Expected catalog journeys not seen in stories |
| **Roles coverage** | Story personas vs. ontology roles |
| **NFR categories** | Story tags vs. `NFR_CATEGORIES = ["performance","security","reliability","availability","usability","scalability"]` |
| **Min journey coverage** | `JOURNEY_COVERAGE_MIN = 6` |
| **Duplicate pairs** | `(journey, persona)` buckets with > 70% title-token overlap |

**7. Cross-Artefact Checks** (`validate/cross_checks.py`)

- `check_empty_story_mapping` — dev tasks must reference at least one story ID.
- `check_over_broad_task_mapping` — warns if a task links to an unusually large fraction of stories.
- `check_role_catalogue_consistency` — story personas must appear in the agent kit's role catalogue.

**8. Global Summary Reconciliation (runner.py post-process patch)**

After the validator returns, the runner reconciles `global_summary` counts from actual `story_scores` (prevents AF LLM hallucinating totals):

```python
quality_report["global_summary"]["total_stories"] = len(state.stories)
quality_report["global_summary"]["passed"]  = sum(1 for sc in story_scores if sc["status"] == "pass")
quality_report["global_summary"]["warned"]  = sum(1 for sc in story_scores if sc["status"] == "warn")
quality_report["global_summary"]["failed"]  = sum(1 for sc in story_scores if sc["status"] == "fail")
```

**Coverage Summary Fallback Extraction (runner.py)**

If the AF LLM uses a flat `coverage` layout (no nested `summary`), the runner falls back:

```python
cov = quality_report.get("coverage") or {}
summary = cov.get("summary") or {}
if not summary:
    summary = {k: cov.get(k) for k in (
        "journeys_covered", "journeys_missing", "roles_covered", ...
    ) if cov.get(k) is not None}
```

**Quality Report** includes:
- Per-story INVEST + ISO scores, notes, persona alignment, weak-AC findings
- `global_summary`: `avg_invest`, `avg_iso`, `status` (pass/warn/fail), `thresholds_met`, counts
- Ambiguity findings, cross-check warnings

**Gap Report** includes:
- Coverage summary (journeys/personas/NFRs covered vs missing)
- Gap items with severity (high/medium/low)
- Duplicate pairs

---

### 5.6 Gap Agent

| Attribute | Value |
|-----------|-------|
| **MAF File** | `maf/agents/gap_agent.py` |
| **AF File** | `af/agents/gap_agent.py` |
| **Workflow Node** | `Gap_Apply` |
| **Input** | `gap_report`, `quality_report`, `stories`, `domain_pack`, `max_patches` |
| **Output** | `(new_stories, patch)` tuple |
| **Pydantic Schema** | `GapPatch` |

#### What It Does

The Gap Agent applies **deterministic remediation patches** to the story set based on coverage gaps identified by the Validator. It adds new stories to fill missing journeys, personas, or NFR categories.

#### How It Works (Native/MAF) — `apply_gap_patches()`

**Step 1 — Dedupe enforcement**

Processes `gap_report.dedupe.merges`; for each `{keep_id, drop_id}` pair removes the `drop_id` story and emits `GapPatchAction(action="dedupe_merge", ...)`.

**Step 2 — Gap sorting & selection**

Gaps sorted by severity rank (`high=0`, `medium=1`, `low=2`), then type, then ID.  
Top `max_patches` (default 5) gaps are selected.

**Step 3 — Gap-type-specific story generation**

Each gap type produces distinct, testable ACs (all ≥ 8 words with measurable thresholds):

| Gap Type | Story Persona | AC Themes |
|----------|--------------|-----------|
| `journey` | `"User"` | Validation, audit log, RBAC, duplicate detection, status change |
| `role` | gap ID as TitleCase persona | RBAC enforcement, audit log, inline validation, 403 on unauthorized, role dashboard |
| `nfr_category` | `"User"` | Category-specific measurable thresholds via `_NFR_ACS` dict |
| Generic fallback | `"User"` | Mandatory fields, audit log, RBAC, P95 response time |

**`_NFR_ACS` dictionary** (NFR-category-specific measurable ACs):

| Category | Threshold Examples |
|----------|--------------------|
| `reliability` | Recovery < 30 s; health checks every 60 s; 99.5% correct responses; failover < 60 s |
| `usability` | Descriptive labels + inline validation; primary actions ≤ 3 clicks; skeleton < 200 ms; keyboard navigation |
| `scalability` | 200 concurrent users P95 < 2 s; CPU auto-scale at 70%; 100 000 records paginated < 1 s |
| `availability` | 99.9% uptime (30-day); maintenance < 4 h/month; health check < 500 ms; multi-AZ |

**Step 4 — Story merge & canonicalization**

New stories appended to existing list.  
`canonicalize_stories(max_stories=max(len(new_stories), 50))` enforces stable IDs and ordering **without discarding existing stories**.

**Step 5 — Patch object**

```python
GapPatch(
    patches=[
        GapPatchAction(action="add_story", story=...),
        GapPatchAction(action="dedupe_merge", target_story_id=drop_id, story={"keep_id": ..., "drop_id": ...}),
    ],
    rationale=["Close gap: journey ...", "Merge duplicate: ..."],
    expected_impact={
        "gaps_targeted": [{type, id, severity}, ...],
        "predicted_score_delta": 0.1,
    }
)
```

After gap application, `state.iter_no` is incremented and routing returns to `Validate`.

---

## 6. Tools & Utilities

Tools are external capabilities that agents and the runner invoke during workflow execution.

### DDA Prepare (`maf/tools/dda.py`)

- **Function:** `tool_dda_prepare(brief) → {domain_pack, agent_kit}`
- **Purpose:** Domain Detection & Analysis — classifies the project brief into a domain (hospital, school, ecommerce, etc.) and builds an `AgentKit` with relevant personas/roles.
- **Uses:** `dda/factory.py::prepare_agentkit()`

### RAG Search (`maf/tools/rag.py`)

- **Function:** `tool_rag_search(domain, query, k) → {hits, pins}`
- **Purpose:** Retrieves relevant knowledge chunks from the RAG vector index.
- **Pinned Index:** Uses `pinned_manifest_hash` for reproducibility — if the index changes, the hash mismatch is detected and raises an error.
- **Returns:** Slim hit objects `{id, score, source, title}` (no raw text for security/size).

### Compose Bundle (`maf/tools/compose.py`)

- **Function:** `tool_compose_bundle(state) → {artifacts}`
- **Purpose:** The final composition step that generates all output artifacts:
  - `stories.json` — Canonical JSON stories
  - `stories.md` — Human-readable markdown
  - `srs.md` — Software Requirements Specification document
  - `traceability.csv` — Requirements traceability matrix
  - `api_spec.json` — API specification
  - `trace.jsonl` — Full trace log
  - `manifest.json` — Bundle manifest with checksums
  - `bundle.zip` — Complete ZIP bundle
- **Provenance:** Includes `run_config` with provider, model, seed, temperature, AF version, and middleware fingerprint.

### Tool Policies (`af/tools/policies.py`)

Per-role tool allowlists enforced as a hard gate:

| Role | Allowed Tools |
|------|---------------|
| `System_Analyze` | `tool_rag_search` |
| `Business_Analyze` | `tool_rag_search` |
| `UIUX_Design` | `tool_rag_search` |
| `LeadDev_Plan` | `tool_rag_search` |
| `Validate` | `tool_validate_quality` |
| `Gap_Apply` | *(none)* |
| `Compose` | `tool_compose_bundle` |
| `DDA_Prepare` | `tool_dda_prepare` |

---

## 7. Inter-Agent Communication

Agents **do not communicate directly** with each other. All communication happens through the **shared `RunState`** object, mediated by the MAF Runner.

### Communication Flow

```
┌──────────────┐     writes context_pack      ┌───────────────────┐
│ System       │ ─────────────────────────────►│                   │
│ Analyst      │                               │    RunState       │
└──────────────┘                               │   (shared state)  │
                                               │                   │
┌──────────────┐   reads context_pack          │                   │
│ Business     │ ◄─────────────────────────────│                   │
│ Analyst      │   writes stories              │                   │
│              │ ─────────────────────────────►│                   │
└──────────────┘                               │                   │
                                               │                   │
┌──────────────┐   reads stories               │                   │
│ UI/UX        │ ◄─────────────────────────────│                   │
│ Agent        │   writes uiux_pack            │                   │
│              │ ─────────────────────────────►│                   │
└──────────────┘                               │                   │
                                               │                   │
┌──────────────┐   reads stories + uiux_pack   │                   │
│ Lead Dev     │ ◄─────────────────────────────│                   │
│ Agent        │   writes dev_plan             │                   │
│              │ ─────────────────────────────►│                   │
└──────────────┘                               │                   │
                                               │                   │
┌──────────────┐   reads stories               │                   │
│ Validator    │ ◄─────────────────────────────│                   │
│              │   writes quality_report,      │                   │
│              │   gap_report, quality_score    │                   │
│              │ ─────────────────────────────►│                   │
└──────────────┘                               │                   │
                                               │                   │
┌──────────────┐   reads gap_report + stories  │                   │
│ Gap Agent    │ ◄─────────────────────────────│                   │
│              │   writes new stories,         │                   │
│              │   increments iter_no          │                   │
│              │ ─────────────────────────────►│                   │
└──────────────┘                               └───────────────────┘
```

### Data Dependencies Between Agents

| Agent | Reads From State | Writes To State |
|-------|-----------------|-----------------|
| System Analyst | `brief`, `domain_pack`, `agent_kit`, `rag_hits` | `context_pack` |
| Business Analyst | `context_pack`, `agent_kit`, `rag_hits` | `stories` |
| UI/UX Agent | `stories`, `context_pack`, `domain_pack` | `uiux_pack` |
| Lead Developer | `stories`, `uiux_pack`, `context_pack`, `domain_pack` | `dev_plan` |
| Validator | `stories`, `domain_pack` | `quality_report`, `gap_report`, `quality_score` |
| Gap Agent | `gap_report`, `quality_report`, `stories`, `domain_pack` | `stories` (updated), `iter_no` |

---

## 8. Quality Loop — Validate → Gap → Re-Validate

The pipeline includes a **bounded feedback loop** between the Validator and Gap Agent:

```
                ┌─────────────────────┐
                │     Validate        │
                │  (INVEST + ISO +    │
                │   coverage scores)  │
                └─────────┬───────────┘
                          │
              ┌───────────▼────────────┐
              │  Routing Decision      │
              │                        │
              │  Pass + no gaps?       │──── YES ──→ Compose
              │  Max iters reached?    │──── YES ──→ Compose (best-effort)
              │  Score regression?     │──── YES ──→ Compose (best-effort)
              │  Stagnation (Δ < min)? │──── YES ──→ Compose (best-effort)
              │                        │
              │  Otherwise:            │──── Gap_Apply
              └───────────┬────────────┘
                          │
                ┌─────────▼───────────┐
                │     Gap_Apply       │
                │  (add stories for   │
                │   missing gaps)     │
                │  iter_no += 1       │
                └─────────┬───────────┘
                          │
                          └──────► back to Validate
```

### Loop History Tracking

Every iteration is recorded in `state.loop_history` as a `LoopRecord`:

```python
class LoopRecord(BaseModel):
    iter_no: int
    decision: str       # "compose" or "gap_apply"
    guard: str | None   # "pass", "max_iters", "regression", "poison_pill"
    reason: str | None
    quality_score: float | None
    quality_score_prev: float | None
    delta: float | None
```

### Best-Effort Mode

When the loop terminates due to guards (not a clean pass), the state is marked:
- `state.best_effort = True`
- `state.run_warnings` gets a warning like `"best_effort_stop:max_iters"`

---

## 9. AF Runner — Shadow / Active Modes

The AF Runner (`af/runner.py`) dispatches LLM-backed agent execution. It operates in three modes:

### Modes

| Mode | `AF_AGENTS_MODE` | Behavior |
|------|-------------------|----------|
| **Native** | `native` (default) | AF runner returns `None`; only MAF native agents run. |
| **Shadow** | `shadow` | Both native and AF agents run. AF output is SHA-256 compared with native but **discarded**. Comparison is logged as `af.shadow_compare` trace event. |
| **Active** | `active` | Both run. If AF produces valid output, it **replaces** the native output. |

### AF Agent Execution Flow

```
af/runner.py::run_node(node_id)
  │
  ├─ Check AF_ENABLED + AF_AGENTS_MODE
  │
  ├─ Look up handler in _AGENT_MAP
  │     System_Analyze → _run_system_analyze
  │     Business_Analyze → _run_business_analyze
  │     UIUX_Design → _run_uiux_design
  │     LeadDev_Plan → _run_leaddev_plan
  │     Validate → _run_validate
  │     Gap_Apply → _run_gap_apply
  │
  ├─ Handler calls af/agents/<name>.py
  │     ├─ AF_MOCK_MODE=1? → Use _forced_response_text (deterministic)
  │     └─ Otherwise → run_with_schema() → LLM call
  │
  └─ Return canonical result:
       { ok, node_id, mode, output, usage, parse_errors }
```

### `run_with_schema()` — Schema-Validated LLM Calls

Central function in `af/agents/base.py` that handles all AF LLM interactions:

1. **Enforce tool allowlist** — Hard gate via `enforce_allowlist()`.
2. **Build AF agent** via runtime (stub or real Gemini/OpenAI provider).
3. **Call LLM** and parse response JSON into the target Pydantic model.
4. **On parse failure** — Append a repair system message and retry (up to `max_retries=2`).
5. **On exhaustion** — Raise `RuntimeError` (or return `None` if `fail_on_schema_error=False`).

---

## 10. Middleware & Quality Gate

### AF Quality Gate (`af/middleware/quality_gate.py`)

A **post-call hook** that runs after every AF agent execution:

1. **Token Usage Logging** — Emits `af.quality_gate` trace with usage stats and latency.
2. **Vague Language Detection** — Scans output for problematic phrases:
   - `"should be"`, `"might"`, `"could be"`, `"as needed"`, `"etc"`, `"or similar"`, `"todo"`, `"tbd"`, `"possibly"`, `"probably"`, `"may be"`
3. **Policy** — Warns only (trace-level); never mutates outputs silently.

### Integration

```python
# In BaseAFAgent.run() after a successful call:
if cfg.AF_MIDDLEWARE_ENABLED:
    await run_post_call_hooks(
        output=output,
        usage=usage,
        latency_ms=latency_ms,
    )
```

Middleware failures are always non-fatal — they must never break a run.

---

## 11. Schema Guard & Canonicalization

`maf/agents/_schema_guard.py` provides the deterministic guardrails:

### Canonical JSON

```python
def canonical_json_bytes(obj):
    """Sort keys, no whitespace, UTF-8 encoded."""
    return json.dumps(obj, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":")).encode("utf-8")
```

### Story Canonicalization

```python
def canonicalize_stories(stories, max_stories=12, max_ac=6):
    # 1. Normalize each story dict
    # 2. Generate stable IDs: story_<sha256[:8]>
    # 3. Deduplicate by canonical hash
    # 4. Stable sort by (journey, persona, title, id)
    # 5. Clamp to max_stories
```

### Key Contracts

| Constant | Value | Location | Purpose |
|----------|-------|----------|---------|
| `BA_MAX_STORIES` | 24 | `business_analyst.py` | BA generation ceiling |
| `STORIES_PER_JOURNEY` | 2 | `business_analyst.py` | Stories per journey |
| `MAX_JOURNEYS` | 12 | `business_analyst.py` | Journey cap for BA |
| `UIUX_MAX_STORIES` | 30 | `story_selector.py` | Stories fed to UIUX/LeadDev |
| `UIUX_MIN_STORIES` | 18 | `story_selector.py` | Soft lower bound |
| `UIUX_MAX_SCREENS` | 30 | `story_selector.py` | Screen soft cap |
| `UIUX_SCREEN_HARD_LIMIT` | 35 | `story_selector.py` | Screen hard cap (raises RuntimeError) |
| `UIUX_UI_AC_HARD_LIMIT` | 300 | `story_selector.py` | Total UI AC items cap |
| `MAX_AC_DEFAULT` | 6 | `_schema_guard.py` | Max ACs per story |
| `JOURNEY_COVERAGE_MIN` | 6 | `validate/coverage.py` | Min journeys required for pass |

### `ContextPackMaf` Schema

```python
class ContextPackMaf(BaseModel):
    domain: str
    main_goals: list[str]
    key_personas: list[str]
    core_journeys: list[str]
    risks: list[str]
    assumptions: list[str]
    rag_hit_ids: list[str]
    rag_hit_titles: list[str]
    rag_manifest_hash: str | None
    version: int = 1
```

---

## 12. Validate Package — Sub-Modules

The `validate/` package contains 6 focused sub-modules consumed by the Validator agent.

### `validate/rules.py`

| Function | Purpose |
|----------|---------|
| `score_invest(story)` | Returns `InvestScores` with 6 dimension scores (0–1 each) + notes |
| `score_iso(story)` | Returns `IsoScores` with 5 dimension scores + notes |
| `check_persona_story_alignment(story)` | Returns mismatch string if persona ≠ "As a X" actor |
| `check_weak_acs(stories)` | Returns per-story weak-AC findings (15 patterns + < 6 words threshold) |
| `check_nfr_over_linking(stories)` | Warns if a story links to an unusually high number of NFR IDs |
| `_is_weak_ac(ac)` | Returns True if AC matches a weak pattern or has < 6 words |

### `validate/coverage.py`

| Function | Purpose |
|----------|---------|
| `compute_coverage(stories, domain, ontology_ref, expected_journeys)` | Main coverage audit — journeys, roles, NFR categories |
| `_collect_story_journeys(stories)` | Returns `Set[str]` of all seen journey values |
| `_collect_story_personas(stories)` | Returns `Set[str]` of normalized persona values |
| `_collect_story_nfr_tags(stories)` | Returns `Set[str]` of NFR category tags |
| `_detect_duplicate_pairs(stories)` | Returns pairs with same (journey, persona) + ≥ 70% title overlap |

**Key behavior:** `journeys_covered = sorted(list(seen_journeys))` — reports ALL journeys found in stories (not an intersection), so bonus journeys like `scalability_and_resilience` always appear in the coverage report.

### `validate/ambiguity.py`

`detect_ambiguities(stories)` scans story text and ACs using `AMBIGUITY_MAP` — a dictionary of ~6+ ambiguous terms mapped to suggested replacements. Returns per-story findings.

### `validate/dedupe.py`

`dedupe_stories(stories)` uses token-overlap heuristics (within `(journey, persona)` buckets, ≥ 70% title overlap) to identify near-duplicate story groups. Returns `{merges: [{keep_id, drop_id, reason}, ...]}`.

### `validate/nfr_linker.py`

`auto_link_nfrs(stories, constraints)` applies journey / keyword / constraint NFR rules **in-place** on `stories[].linked_nfr_ids`. Called by Business Analyst after story generation. Uses `SnakeCaseJourneyId` type for normalized journey ID validation with 6 NFR rule sets.

### `validate/cross_checks.py`

Three cross-artefact consistency validators:

1. `check_empty_story_mapping(dev_plan, stories)` — dev tasks must link to at least one story.
2. `check_over_broad_task_mapping(dev_plan, stories)` — warns if a task links to all stories (catch-all anti-pattern).
3. `check_role_catalogue_consistency(stories, agent_kit)` — story personas must appear in agent kit roles.

---

## 13. Tracing & Observability

Every agent and tool emits structured trace events via `orchestrator/trace.py::emit_trace()`:

### Trace Event Types

| Event Type | Emitter | Payload |
|------------|---------|---------|
| `agent_started` | All agents | `node_id`, domain, hit counts |
| `agent_completed` | All agents | `node_id`, output counts, latency_ms |
| `guard_decision` | Runner | `decision`, `guard`, `reason`, `delta`, scores |
| `af.agent_started` | AF base | `args_sha256`, tool list |
| `af.agent_completed` | AF base | `result_sha256`, usage, output summary |
| `af.agent_failed` | AF base | error details |
| `af.shadow_compare` | Runner | native_sha256 vs af_sha256, `equal` flag |
| `af.schema_invalid` | AF agents | parse error per retry attempt |
| `af.quality_gate` | Middleware | token usage, vague language warnings |
| `rag_search` | RAG provider | query hash, hits count, scores, manifest hash |
| `tool_started` / `tool_completed` | Tool bridge | tool name, input/output summaries |
| `step_started` / `step_completed` | Runner | step name, state SHA-256 |
| `run_started` / `run_completed` / `run_failed` | Runner | run config, status |

### Thread Logging

The runner also maintains per-agent **message threads** (stored in Postgres via `maf/state/threads.py`) for audit:
- System messages (step started/completed)
- Assistant messages (agent outputs)
- Tool messages (tool calls and results)

---

## 14. Checkpointing & Resumability

After each workflow node completes:

1. **State serialization** — `state.model_dump()` → JSON dict
2. **State hash** — `compute_state_sha256(state_json)` → SHA-256
3. **Checkpoint save** — `save_checkpoint(db, run_id, session_id, node_id, state)` → stored in Postgres with incrementing `idx`
4. **AF reference** — Stores `afcp:<run_id>:<node_id>:<idx>` for cross-reference

On resume:
1. Load latest checkpoint from DB
2. Reconstruct `RunState` from stored JSON
3. Determine next step via `_next_step_after(latest_node_id, state)`
4. Continue execution

### Crash Testing

The env var `CRASH_AFTER_NODE=<node_id>` triggers a simulated crash after that node completes — used for testing resume correctness.

---

## 15. Configuration & Environment

### MAF Settings

| Variable | Default | Description |
|----------|---------|-------------|
| `MAF_MAX_ITERS` | 2 | Max gap-patch loop iterations |
| `MAF_MIN_QUALITY_DELTA` | 0.05 | Min score improvement to continue loop |
| `MAF_STOP_ON_REGRESSION` | False | Hard-stop on quality regression |
| `MAF_RAG_K` | 8 | Number of RAG results per query |
| `MAF_RAG_MODE` | `per_step` | RAG injection mode (`per_step`, `per_phase`, `disabled`) |
| `MAF_RAG_MIN_SCORE` | 0.0 | Minimum RAG hit score threshold |
| `MAF_RAG_QUERY_CAP` | 800 | Max chars in RAG query |
| `MAF_STRICT_JSON` | True | Enforce strict JSON schemas |

### AF Settings

| Variable | Default | Description |
|----------|---------|-------------|
| `AF_ENABLED` | False | Enable Agent Framework |
| `AF_AGENTS_MODE` | `native` | `native` / `shadow` / `active` |
| `AF_TOOLS_ENABLED` | False | Use AF tool implementations instead of MAF |
| `AF_MOCK_MODE` | `0` | Force deterministic responses (testing) |
| `AF_MIDDLEWARE_ENABLED` | True | Enable quality gate middleware |
| `AF_FAIL_ON_SCHEMA_ERROR` | True | Raise on schema parse failures |
| `REPLAY_MODE` | `0` | Block live LLM calls for trace replay |

### Compose/Manifest Settings

| Variable | Fallback | Description |
|----------|----------|-------------|
| `AF_MODEL_PROVIDER` | `MODEL_PROVIDER` | LLM provider for manifest |
| `AF_MODEL_ID` | `GEMINI_MODEL_ID` / `OPENAI_MODEL_ID` | Model ID for manifest |
| `AF_SEED` | `ORCHESTRATOR_SEED` | Random seed for manifest |
| `AF_TEMPERATURE` | `LLM_TEMPERATURE` | Temperature for manifest |

---

## 16. Data Flow Diagram

Complete end-to-end data flow from brief to artifacts:

```
USER BRIEF
    │
    ▼
┌──────────────┐
│  DDA_Prepare │──► domain_pack + agent_kit
└──────┬───────┘
       │
       ▼
┌──────────────┐
│  RAG Inject  │──► rag_hits (per-step/per-phase)
└──────┬───────┘
       │
       ▼
┌──────────────────┐
│ System Analyst   │──► context_pack
│ (brief + domain  │    {domain, goals, personas,
│  + RAG → context)│     journeys, risks, assumptions}
└──────┬───────────┘
       │
       ▼
┌──────────────────┐
│ Business Analyst │──► stories[]
│ (context_pack    │    {id, journey, persona, title,
│  + agent_kit     │     story, objective, flow, ac, tags}
│  → stories)      │
└──────┬───────────┘
       │
       ▼
┌──────────────────┐
│ UI/UX Agent      │──► uiux_pack
│ (stories         │    {information_architecture,
│  → IA, screens,  │     screens, design_tokens,
│    design tokens)│     ui_acceptance_criteria}
└──────┬───────────┘
       │
       ▼
┌──────────────────┐
│ Lead Developer   │──► dev_plan
│ (stories + UIUX  │    {api_endpoints, data_models,
│  → API, data,    │     tasks, architecture_notes,
│    tasks)        │     non_functional_plan}
└──────┬───────────┘
       │
       ▼
┌──────────────────┐
│ Validator        │──► quality_report + gap_report
│ (stories →       │    {INVEST scores, ISO scores,
│  scoring +       │     ambiguities, coverage, gaps,
│  coverage)       │     duplicates}
└──────┬───────────┘
       │
       ├── PASS ──► Compose
       │
       └── GAPS ──► Gap Agent ──► patched stories ──► Validate (loop)
                    │
                    └──► gap_patch {actions, rationale, expected_impact}

                              │
                              ▼
                    ┌──────────────────┐
                    │     Compose      │
                    │                  │──► stories.json
                    │  Builds final    │──► stories.md
                    │  artifact bundle │──► srs.md
                    │                  │──► traceability.csv
                    │                  │──► api_spec.json
                    │                  │──► trace.jsonl
                    │                  │──► manifest.json
                    │                  │──► bundle.zip
                    └──────────────────┘
```

---

## 17. RichBrief V2 — Intake-to-Agent Pipeline

This section documents how the V2 intake contract flows end-to-end from the frontend wizard into the backend agents.

### Entry Point (`routers/maf.py`)

```python
class MafHelloRequest(BaseModel):
    brief:      dict[str, Any] | None = None
    rich_brief: dict[str, Any] | None = None   # V2 path (preferred)

@router.post("/hello")
async def maf_hello(req: MafHelloRequest, db: Session = Depends(get_db)):
    if req.rich_brief and req.rich_brief.get("schema_version") == "v2":
        rb = req.rich_brief
        # Derive backward-compat brief internally — UI no longer sends plain brief
        brief = {
            "title":       rb.get("title", "Untitled"),
            "scope":       rb.get("primary_objective", ""),
            "constraints": rb.get("constraints", []),
            "domain_hint": rb.get("domain"),
        }
    else:
        brief = req.brief
```

### Injection into `RunState` (`maf/runner.py`)

After brief derivation, the runner injects V2 fields into the initial `RunState`:

```python
if rich_brief and rich_brief.get("schema_version") == "v2":
    rb_patch = {
        "rich_brief_schema_version": "v2",
        "primary_objective":  rich_brief.get("primary_objective"),
        "rich_roles":         rich_brief.get("roles", []),
        "rich_capabilities":  rich_brief.get("capabilities", []),
        "rich_quality_flags": rich_brief.get("quality_flags", {}),
        "output_pack":        rich_brief.get("output_pack", "stories"),
        "depth":              rich_brief.get("depth", "standard"),
        "max_stories":        rich_brief.get("max_stories", 20),
    }
    state = state.model_copy(update=rb_patch)
```

> **Important:** `RunState` has `extra="forbid"`. No undeclared fields can be injected. All V2 fields are declared as `Optional` in `contracts.py`.

### Consumption by AF Agents

| Agent | Field Read | How Used |
|-------|-----------|----------|
| Business Analyst AF | `rich_roles` | Persona allowlist in system prompt |
| Business Analyst AF | `rich_capabilities` | Capability block (module + flows) in prompt |
| Business Analyst AF | `primary_objective` | Objective grounding in prompt |
| Business Analyst AF | `max_stories` | Story count limit passed to LLM |
| Lead Dev AF | `rich_quality_flags` | NFR Controls block (RBAC, MFA, audit specifics) |
| Lead Dev AF | `rich_capabilities` | Entity Hints block (DB tables/models per module) |

### Phase Roadmap

| Phase | Status | Description |
|-------|--------|-------------|
| **Phase 1** | ✅ Complete | UI sends `rich_brief`, backend derives legacy `brief` internally |
| **Phase 2** | Planned | Deprecate legacy `brief` field — `rich_brief` only |

---

## 18. Bug Fixes Applied (March 2026)

The following bugs were identified across a 9-checkpoint pipeline audit and a focused Validator/Gap debug session:

### Fix 1 — `global_summary` Wrong Story Counts (`maf/runner.py`)

**Problem:** In `AF_AGENTS_MODE=active`, the LLM-backed validator sometimes returned hallucinated counts (e.g., `total_stories=18` when 30 stories existed).

**Fix:** Post-process reconciliation block in `runner.py` after the Validate node:
```python
quality_report["global_summary"]["total_stories"] = len(state.stories)
quality_report["global_summary"]["passed"]  = sum(1 for sc in story_scores if sc["status"]=="pass")
quality_report["global_summary"]["warned"]  = sum(1 for sc in story_scores if sc["status"]=="warn")
quality_report["global_summary"]["failed"]  = sum(1 for sc in story_scores if sc["status"]=="fail")
```

---

### Fix 2 — `journeys_covered` Missing Bonus Journeys (`validate/coverage.py`)

**Problem:** `journeys_covered` was an intersection of `seen_journeys ∩ expected_catalog`. Journeys not in the catalog (e.g., `scalability_and_resilience`) were invisible in coverage reports.

**Fix:**
```python
# Before — intersection (missed bonus journeys):
journeys_covered = sorted(list(seen_journeys & set(_expected_journeys)))

# After — all seen (bonus journeys included):
journeys_covered = sorted(list(seen_journeys))
```

---

### Fix 3 — Staff Role Has No Stories (accepted, no code change)

**Root Cause:** DDA over-generates agents; BA correctly ignores roles unmapped to any journey.

**Decision:** Acceptable behavior — Staff-specific stories are generated by the Gap Agent when a `role` gap is detected. No code change required.

---

### Fix 4 — Validate Message Extraction Empty Arrays (`maf/runner.py`)

**Problem:** When the AF validator returned coverage fields directly under `coverage` (flat layout) instead of `coverage.summary` (nested), the runner extracted empty arrays.

**Fix:** Fallback extraction chain in `runner.py`:
```python
cov = quality_report.get("coverage") or {}
summary = cov.get("summary") or {}
if not summary:
    summary = {k: cov.get(k) for k in (
        "journeys_covered", "journeys_missing", "roles_covered",
        "roles_missing", "nfr_categories_covered", "nfr_categories_missing",
    ) if cov.get(k) is not None}
```

---

### Fix 5 — No `RefillRequest` Data Model (`leaddev_domains.py` + `leaddev_agent.py`)

**Problem:** Prescription refill endpoint piggybacked on `Prescription` model — no dedicated schema, missing FK relationships.

**Fix (leaddev_domains.py):** Added `"refill-request"` to hospital domain resource registry:
- Fields: `prescription_id (FK→Prescription)`, `patient_id (FK→Patient)`, `requested_at`, `approved_by (FK→Doctor)`, `refill_count`, `notes`
- FK hints: `(refill-request, prescription, many-to-one)`, `(refill-request, patient, many-to-one)`
- Keyword deps: `"refill" → ["prescription", "patient"]`

**Fix (leaddev_agent.py):** Keyword detection in `build_dev_plan()`:
```python
if canon_domain == "hospital":
    all_text = " ".join(f"{s.get('title','')} {s.get('story','')} ...".lower() for s in stories)
    if "refill" in all_text:
        resources.add("refill-request")
```

---

### Fix 6 — 6 Stories Lack Screens Due to Caps Too Low (`story_selector.py`)

**Problem:** `UIUX_MAX_STORIES=24` and `UIUX_MAX_SCREENS=20` truncated the 30-story BA output — 6 stories had no UIUX screens or dev contracts.

**Fix:** All caps raised:

| Constant | Before | After |
|----------|--------|-------|
| `UIUX_MAX_STORIES` | 24 | **30** |
| `UIUX_MAX_SCREENS` | 20 | **30** |
| `UIUX_SCREEN_HARD_LIMIT` | 25 | **35** |
| `UIUX_UI_AC_HARD_LIMIT` | 200 | **300** |

---

### Fix 7 — CRITICAL: AF Gap Stories Bypass Canonicalization (`af/agents/gap_agent.py`)

**Problem:** `_apply_af_gap_actions()` returned LLM-generated stories directly without calling `canonicalize_stories()`. Stories added by the AF gap agent could:
- Lack stable IDs (if LLM omitted the `id` field) → `ValidationError` crash in the next `VALIDATE` step because `StoryForValidation.id: str` is required.
- Have un-clamped ACs (> 6 per story) violating the schema contract.
- Have unstable sort order breaking the SHA-256 comparison in shadow mode.

**Fix:** Added `canonicalize_stories()` call before returning:
```python
# af/agents/gap_agent.py
from maf.agents._schema_guard import canonicalize_stories

def _apply_af_gap_actions(actions, current_stories, max_stories):
    result = list(current_stories)
    for action in actions:
        ...
    # ← was: return result
    return canonicalize_stories(result, max_stories=max(len(result), 50))
```

**Severity:** CRITICAL — silently crashes or produces corrupt state on the second validate iteration in `AF_AGENTS_MODE=active`.

---

### Fix 8 — HIGH: `aggregate_scores` Warn Condition Ignores `avg_iso` (`validate/rules.py`)

**Problem:** The `warn` status in `aggregate_scores()` was triggered solely by `avg_invest >= invest_threshold - 0.5`. A story with high `avg_invest` but very low `avg_iso` was incorrectly labeled `"warn"` instead of `"fail"` in the Quality Panel.

**Fix:**
```python
# Before:
elif avg_invest >= invest_threshold - 0.5:
    status = "warn"

# After:
elif avg_invest >= invest_threshold - 0.5 and avg_iso >= iso_threshold - 0.5:
    # Both dimensions close to threshold — borderline quality
    status = "warn"
```

**Severity:** HIGH — misleading quality status labels in UI. A story with quality `fail` in the ISO dimension could appear as `warn`.

---

### Fix 9 — MEDIUM: `StoryQuality.avg_score` Wrong Range Description (`validate/models.py`)

**Problem:** `avg_score` field description stated `"Combined INVEST + ISO score (0-11)"`. The actual computed value is a normalized `0–1` float: `(invest/6 + iso/5) / 2`.

**Fix:**
```python
# Before:
avg_score: Optional[float] = Field(None, description="Combined INVEST + ISO score (0-11)")

# After:
avg_score: Optional[float] = Field(None, description="Normalised combined score 0–1: (invest/6 + iso/5) / 2")
```

**Severity:** MEDIUM — documentation bug; could mislead future developers building UI thresholds or tests on `avg_score`.

---

### Fix 10 — RichBrief `domain_hint` Injection into `RunState` Would Crash (`maf/runner.py`)

**Problem:** An early version of the V2 injection block in `runner.py` attempted to set `domain_hint` on `RunState`. Since `RunState` has `extra="forbid"`, this would raise a Pydantic `ValidationError` on every V2 run, preventing the pipeline from starting.

**Fix:** Removed the erroneous injection line. `domain_hint` is stored in the derived `brief` dict (passed to DDA), not as a top-level `RunState` field.

**Severity:** CRITICAL — would crash 100% of V2 runs before DDA_PREPARE completes.

### Fix 1 — `global_summary` Wrong Story Counts (`maf/runner.py`)

**Problem:** In `AF_AGENTS_MODE=active`, the LLM-backed validator sometimes returned hallucinated counts (e.g., `total_stories=18` when 30 stories existed).

**Fix:** Post-process reconciliation block in `runner.py` after the Validate node:
```python
quality_report["global_summary"]["total_stories"] = len(state.stories)
quality_report["global_summary"]["passed"]  = sum(1 for sc in story_scores if sc["status"]=="pass")
quality_report["global_summary"]["warned"]  = sum(1 for sc in story_scores if sc["status"]=="warn")
quality_report["global_summary"]["failed"]  = sum(1 for sc in story_scores if sc["status"]=="fail")
```

---

### Fix 2 — `journeys_covered` Missing Bonus Journeys (`validate/coverage.py`)

**Problem:** `journeys_covered` was an intersection of `seen_journeys ∩ expected_catalog`. Journeys not in the catalog (e.g., `scalability_and_resilience`) were invisible in coverage reports.

**Fix:**
```python
# Before — intersection (missed bonus journeys):
journeys_covered = sorted(list(seen_journeys & set(_expected_journeys)))

# After — all seen (bonus journeys included):
journeys_covered = sorted(list(seen_journeys))
```

---

### Fix 3 — Staff Role Has No Stories (accepted, no code change)

**Root Cause:** DDA over-generates agents; BA correctly ignores roles unmapped to any journey.

**Decision:** Acceptable behavior — Staff-specific stories are generated by the Gap Agent when a `role` gap is detected. No code change required.

---

### Fix 4 — Validate Message Extraction Empty Arrays (`maf/runner.py`)

**Problem:** When the AF validator returned coverage fields directly under `coverage` (flat layout) instead of `coverage.summary` (nested), the runner extracted empty arrays.

**Fix:** Fallback extraction chain in `runner.py`:
```python
cov = quality_report.get("coverage") or {}
summary = cov.get("summary") or {}
if not summary:
    summary = {k: cov.get(k) for k in (
        "journeys_covered", "journeys_missing", "roles_covered",
        "roles_missing", "nfr_categories_covered", "nfr_categories_missing",
    ) if cov.get(k) is not None}
```

---

### Fix 5 — No `RefillRequest` Data Model (`leaddev_domains.py` + `leaddev_agent.py`)

**Problem:** Prescription refill endpoint piggybacked on `Prescription` model — no dedicated schema, missing FK relationships.

**Fix (leaddev_domains.py):** Added `"refill-request"` to hospital domain resource registry:
- Fields: `prescription_id (FK→Prescription)`, `patient_id (FK→Patient)`, `requested_at`, `approved_by (FK→Doctor)`, `refill_count`, `notes`
- FK hints: `(refill-request, prescription, many-to-one)`, `(refill-request, patient, many-to-one)`
- Keyword deps: `"refill" → ["prescription", "patient"]`

**Fix (leaddev_agent.py):** Keyword detection in `build_dev_plan()`:
```python
if canon_domain == "hospital":
    all_text = " ".join(f"{s.get('title','')} {s.get('story','')} ...".lower() for s in stories)
    if "refill" in all_text:
        resources.add("refill-request")
```

---

### Fix 6 — 6 Stories Lack Screens Due to Caps Too Low (`story_selector.py`)

**Problem:** `UIUX_MAX_STORIES=24` and `UIUX_MAX_SCREENS=20` truncated the 30-story BA output — 6 stories had no UIUX screens or dev contracts.

**Fix:** All caps raised:

| Constant | Before | After |
|----------|--------|-------|
| `UIUX_MAX_STORIES` | 24 | **30** |
| `UIUX_MAX_SCREENS` | 20 | **30** |
| `UIUX_SCREEN_HARD_LIMIT` | 25 | **35** |
| `UIUX_UI_AC_HARD_LIMIT` | 200 | **300** |

---

## Summary

The agent system is a **deterministic, resumable, multi-agent pipeline** with:

- **6 specialized agents** (System Analyst → Business Analyst → UI/UX → Lead Dev → Validator → Gap Agent)
- **Dual implementations** (native/deterministic + LLM-backed/AF) per agent
- **Shared state** via `RunState` — agents never talk directly to each other
- **Quality feedback loop** (Validate ↔ Gap Apply, max 2 iterations) with bounded guards
- **Full traceability** — every step emits trace events, checkpoints, and thread logs
- **Schema enforcement** — Pydantic models with `extra="forbid"`, `BA_MAX_STORIES=24`, `UIUX_MAX_SCREENS=30`, 6 ACs per story cap, canonical JSON, and stable SHA-256 IDs
- **Validate package** — 6 sub-modules (rules, coverage, ambiguity, dedupe, nfr_linker, cross_checks)
- **RichBrief V2 pipeline** — structured intake fields (`rich_roles`, `rich_capabilities`, `rich_quality_flags`) injected into `RunState`, consumed by BA and LeadDev AF agents to eliminate hallucinated roles/entities
- **10 tracked bug fixes** — including critical AF gap canonicalization crash, misleading warn status in quality scoring, and V2 `domain_hint` injection crash
