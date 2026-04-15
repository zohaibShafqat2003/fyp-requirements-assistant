# AIMARES — Master Reference Document

> **AI-Assisted Multi-Agent Requirements Engineering System**  
> **Final Year Project (FYP)**  
> **Last Updated:** 2026-04-13  
> **Status:** ✅ **COMPLETE** — All layers L0–L6 + Microsoft Agentic Framework Integration (Phases A–G)

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Problem Statement & Solution](#2-problem-statement--solution)
3. [System Architecture](#3-system-architecture)
4. [Microsoft Agentic Framework Integration (Phases A–G)](#4-microsoft-agentic-framework-integration-phases-ag)
5. [Full Pipeline — Step by Step](#5-full-pipeline--step-by-step)
6. [AI Agents](#6-ai-agents)
7. [Generated Artifacts](#7-generated-artifacts)
8. [API Endpoint Reference](#8-api-endpoint-reference)
9. [Database & Storage](#9-database--storage)
10. [Observability & Golden Run](#10-observability--golden-run)
11. [Implementation Status](#11-implementation-status)
12. [Technology Stack](#12-technology-stack)
13. [Testing & Quality Assurance](#13-testing--quality-assurance)
14. [Challenges & Solutions](#14-challenges--solutions)
15. [Determinism Guarantees](#15-determinism-guarantees)
16. [Appendices](#appendices)

---

## 1. Executive Summary

AIMARES is a **production-ready, deterministic multi-agent AI pipeline** that transforms high-level project briefs into complete software requirements artifacts. Running on **Microsoft Agentic Framework (AF)** with Google Gemini as the LLM, it generates user stories, SRS documents, NFRs, API specifications, traceability matrices, and quality reports through a structured, checkpoint-backed, replayable workflow.

### Key Achievements

| Area | Detail |
|------|--------|
| **Layers** | All 7 layers (L0–L6) fully implemented and operational |
| **AF Integration** | Phases A–G complete — all 6 agents run via AF `ChatAgent` |
| **Test Suite** | 57 + 72 automated tests (Phase 10 + layer unit tests) |
| **Codebase** | ~18,000+ lines of production code (Python + TypeScript) |
| **Infrastructure** | PostgreSQL (Supabase) + Supabase Storage + FAISS |
| **Observability** | Prometheus metrics, structured JSON logging, health checks |
| **Determinism** | Same input → same output, fully reproducible (`seed=42`, `temp=0.0`) |
| **Crash Recovery** | Checkpoint-backed runs resumable via `POST /maf/resume/{run_id}` |
| **Bundle Provenance** | Every bundle carries AF version, middleware fingerprint, 4 pinned hashes |

---

## 2. Problem Statement & Solution

### Problem

Traditional requirements engineering is:
- Time-consuming and error-prone
- Lacks consistency across projects
- Difficult to trace requirements to implementation
- Requires deep domain expertise for quality output

### Solution

AIMARES addresses these challenges by:

| Approach | How |
|----------|-----|
| **Automated Generation** | 6 specialized AI agents generate requirements from a plain-text brief |
| **Deterministic Outputs** | Fixed seed (42) + temperature (0.0) + JSON-only schemas = same output every time |
| **Multi-Agent Architecture** | Sequential pipeline: SA → BA → UIUX → LeadDev → Validate → GapApply → Compose |
| **Domain-Driven Design** | Rules-based detection selects Hospital/School/E-commerce domain automatically |
| **Quality Assurance** | Built-in INVEST (6-dim) and ISO-29148 (5-dim) validation with gap remediation loop |
| **Full Traceability** | Complete audit trail from brief → checkpoint → trace event → artifact |
| **Crash Recovery** | PostgreSQL-backed checkpoints at every node; resume from last node after crash |

### Use Cases (v1)

1. **Hospital Management System** — patient management, appointments, billing
2. **School Management System** — student enrollment, academics, fees
3. **E-commerce Platform** — browsing, checkout, post-purchase flows

---

## 3. System Architecture

### High-Level Diagram

```
┌──────────────────────────────────────────────────────────────┐
│                    Frontend (Next.js)                        │
│         POST /maf/hello  ←→  SSE /trace/{id}/stream         │
└──────────────────────────┬───────────────────────────────────┘
                           │ HTTP / SSE
┌──────────────────────────▼───────────────────────────────────┐
│                   FastAPI Backend (Python)                    │
│                                                              │
│  ┌─────────────────────────────────────────────────────┐    │
│  │          MAF Runner (Outer Orchestrator)             │    │
│  │  NodeA → NodeB → DDA → RAG → SA → BA → UIUX →      │    │
│  │  LeadDev → Validate ──→ Gap_Apply (loop) → Compose  │    │
│  └────────────────┬────────────────────────────────────┘    │
│                   │  (per node)                              │
│  ┌────────────────▼────────────────────────────────────┐    │
│  │  AF Layer (af/runner.py + af/runtime.py)            │    │
│  │  ChatAgent + GeminiChatClient + tool allowlist      │    │
│  │  + quality gate middleware + history cap            │    │
│  └────────────────┬────────────────────────────────────┘    │
│                   │                                          │
│  ┌────────────────▼────────────────────────────────────┐    │
│  │  Postgres (Supabase) + Supabase Storage              │    │
│  │  Sessions │ Runs │ Stories │ Trace Events            │    │
│  │  Checkpoints │ Artifacts (Signed URLs)               │    │
│  └─────────────────────────────────────────────────────┘    │
└──────────────────────────────────────────────────────────────┘
```

### Layered Architecture Status

| Layer | Component | Status |
|-------|-----------|--------|
| **L0** | UI & API Gateway | ✅ Complete |
| **L1** | DDA Subsystem | ✅ Complete |
| **L2** | RAG Subsystem | ✅ Complete |
| **L3** | MAF Orchestrator | ✅ Complete |
| **L4** | Quality & Governance | ✅ Complete |
| **L5** | Artifact Composer | ✅ Complete |
| **L6** | Storage & Ops | ✅ Complete |
| **AF** | Microsoft Agentic Framework | ✅ Phases A–G Complete |

---

## 4. Microsoft Agentic Framework Integration (Phases A–G)

### Phase Summary

| Phase | Deliverable | Status |
|-------|-------------|--------|
| **A** | AF package installed, `GeminiChatClient` extends `BaseChatClient`, `af/runtime.py` with `get_agent()`/`run_agent()` | ✅ Done |
| **B** | AF tool declarations (rag, dda, validate, compose), `ROLE_ALLOWLISTS` per agent | ✅ Done |
| **C** | Quality gate middleware — vague language detection, token/latency trace events | ✅ Done |
| **D** | SystemAnalyst pilot via AF `ChatAgent`, schema guard + JSON retry loop | ✅ Done |
| **E** | All 6 agents via AF (`AF_AGENTS_MODE=active`) | ✅ Done |
| **F** | `REPLAY_MODE=1` guard, `/maf/resume`, AF session/thread IDs persisted to DB | ✅ Done |
| **G** | `run_config` fail-fast (6 fields), manifest↔checksum consistency, 57 tests pass | ✅ Done |

### Post-Phase-G Fixes (2026-02-25)

| Fix | Root Cause | Solution |
|-----|------------|----------|
| **Replay/Resume `UniqueViolation idx=0`** | `TRACE_IDX` resets on server restart; collision with existing DB rows | Added `seed_trace_idx_from_db()` in `orchestrator/store.py`; called at top of replay + resume endpoints |
| **`/maf/hello` lost `run_id` on crash** | `HTTPException(500)` went through FastAPI generic handler, discarding `run_id` | Now returns `JSONResponse(500)` with `run_id` + `session_id` in body |
| **`run_config.agent_framework_version = "unknown"`** | `compose.py` only tried one dist name; `agent-framework-core` found instead | Multi-dist loop (`agent-framework` → `agent-framework-core` → `agent-framework-runtime`) |
| **Unbounded message history** | `msgs` list grows with each retry/validation loop, can hit Gemini token limits | Added `_cap_message_history()` in `af/runtime.py` (default 18 msgs, env-configurable) |

### AF Components

| File | Purpose |
|------|---------|
| `af/runtime.py` | `get_agent()` builds `ChatAgent`; `run_agent()` executes and normalizes; `_cap_message_history()` hard-caps message list |
| `af/gemini.py` | `GeminiChatClient` — extends AF `BaseChatClient` for Google Gemini with retry on 429 |
| `af/session.py` | Deterministic `af_session_id`/`af_thread_id` persisted to `sessions` DB table |
| `af/runner.py` | `run_node(node_id)` dispatcher; `REPLAY_MODE` guard blocks LLM calls |
| `af/agents/` | 6 agent wrappers: `system_analyst`, `business_analyst`, `uiux`, `leaddev`, `validator`, `gap` |
| `af/tools/` | AF tool declarations + `policies.py` with `ROLE_ALLOWLISTS` |
| `af/middleware/quality_gate.py` | Post-call hook: vague language detection + `af.quality_gate` trace events |

### Phase G — Bundle Provenance

Every bundle `manifest.json` now includes a full `run_config`:

```json
{
  "run_config": {
    "provider": "gemini",
    "model_id": "gemini-2.5-flash-lite",
    "seed": 42,
    "temperature": 0.0,
    "agent_framework_version": "1.0.0b260130",
    "middleware_version": "a3f9c12de7b84f01"
  },
  "pinned_versions": {
    "rag_manifest_hash": "ac7db3bcb7f597d2...",
    "workflow_version": "v1",
    "prompts_version": "ed9a3d34...",
    "rules_version": "v1.0"
  }
}
```

`checksums.txt` is verified to be exactly symmetric with `manifest.files[]` via `assert_manifest_checksums_consistent()`.

---

## 5. Full Pipeline — Step by Step

`POST /maf/hello` triggers the MAF runner. Each node is **checkpointed to PostgreSQL** so the run is resumable from the last completed node.

```
POST /maf/hello
      │
      ▼
┌─────────────┐
│   NodeA     │  Initialise run state, store brief
└─────┬───────┘
      ▼
┌─────────────┐
│   NodeB     │  Validate brief, set defaults
└─────┬───────┘
      ▼
┌─────────────┐
│ DDA_Prepare │  Domain Detection — keyword scoring → domain_pack + agent_kit
└─────┬───────┘  Detects: "hospital" | "ecommerce" | "school"
      ▼
┌─────────────┐
│ RAG_Search  │  FAISS semantic search → top-k domain-relevant chunks (rag_hits)
└─────┬───────┘
      ▼
┌─────────────────┐
│ System_Analyze  │  AF Agent: Gemini → context_pack
└─────┬───────────┘  (domain, goals, personas, journeys, risks, assumptions)
      ▼
┌──────────────────┐
│ Business_Analyze │  AF Agent: Gemini → user stories list
└─────┬────────────┘  id, title, story, persona, journey, flow, ac, tags
      ▼
┌─────────────┐
│ UIUX_Design │  AF Agent: Gemini → uiux_pack
└─────┬───────┘  (information_architecture, user_flows, design_tokens,
      │           wireframe_notes, accessibility_notes)
      ▼
┌───────────────┐
│ LeadDev_Plan  │  AF Agent: Gemini → dev_plan
└─────┬─────────┘  (sprints, milestones, tasks, tech_stack, risks)
      ▼
┌─────────────┐
│  Validate   │  AF Agent: Gemini → quality_report + gap_report
└─────┬───────┘  INVEST (6-dim) + ISO-29148 (5-dim) per story
      │
      │  avg_invest < 4.3 AND iters < MAF_MAX_ITERS (2)?
      ├──── YES ──→ Gap_Apply → patch stories → loop back to Validate
      │
      └──── NO ───→
┌─────────────┐
│  Gap_Apply  │  AF Agent: apply story patches, fill coverage gaps
└─────┬───────┘
      ▼
┌─────────────┐
│   Compose   │  Assemble all outputs → upload Supabase Storage → signed URLs
└─────────────┘  Emits: manifest.json, checksums.txt, bundle.zip
```

### Pipeline Config Knobs

| Env Var | Default | Effect |
|---------|---------|--------|
| `MAF_MAX_ITERS` | `2` | Max Validate → Gap_Apply loops |
| `MAF_MIN_QUALITY_DELTA` | `0.05` | Min improvement to continue looping |
| `MAF_RAG_K` | `8` | RAG hits per node |
| `AF_AGENTS_MODE` | `active` | `active` = AF drives output; `shadow` = compare only |
| `REPLAY_MODE` | `0` | Set `1` to block LLM calls and replay from checkpoint |
| `CRASH_AFTER_NODE` | *(unset)* | Simulate crash at named node (e.g. `Business_Analyze`) |
| `AF_MAX_HISTORY_MESSAGES` | `18` | Hard cap on message history sent to Gemini |
| `AF_HISTORY_KEEP_TAIL` | `8` | Always keep last N messages even if not pinned |

---

## 6. AI Agents

All 6 agents call **Google Gemini 2.5 Flash Lite** via AF `ChatAgent`. Each agent receives a structured system prompt containing the JSON Schema of its expected output, enforcing structured data.

### 6.1 System Analyst — `System_Analyze`

**Input**: Brief + domain_pack + RAG hits  
**Output**: `context_pack`

```json
{
  "domain": "Hospital Management",
  "main_goals": ["Patient registration", "Appointment scheduling"],
  "key_personas": ["Patient", "Doctor", "Receptionist"],
  "core_journeys": ["Book appointment", "View medical records"],
  "risks": ["Data privacy compliance", "System downtime"],
  "assumptions": ["Internet connectivity available"],
  "version": 1
}
```

### 6.2 Business Analyst — `Business_Analyze`

**Input**: Brief + context_pack + RAG hits  
**Output**: List of stories (canonical v1 contract)

```json
{
  "id": "MAF-HOSP-001",
  "journey": "Book appointment",
  "persona": "Patient",
  "title": "Book an appointment online",
  "story": "As a Patient, I want to book an appointment online, so that I can see a doctor without visiting the clinic.",
  "objective": "Enable online appointment booking.",
  "flow": ["Patient logs in", "Patient selects doctor and time slot", "System confirms booking"],
  "ac": ["Patient can view available slots", "Booking confirmed within 30 seconds"],
  "tags": ["appointment", "patient", "core"],
  "links": {},
  "linked_nfr_ids": []
}
```

### 6.3 UIUX Designer — `UIUX_Design`

**Input**: Stories + context_pack + RAG hits  
**Output**: `uiux_pack`

```json
{
  "information_architecture": { "sections": ["Dashboard", "Appointments", "Patient Records"] },
  "user_flows": [{ "journey": "Book appointment", "steps": ["Login", "Select Doctor", "Pick Slot", "Confirm"] }],
  "design_tokens": { "primary_color": "#0066CC", "font_family": "Inter", "border_radius": "8px" },
  "wireframe_notes": "Use a calendar widget for slot selection.",
  "accessibility_notes": "All form fields must have ARIA labels."
}
```

### 6.4 Lead Developer — `LeadDev_Plan`

**Input**: Stories + uiux_pack + context_pack + RAG hits  
**Output**: `dev_plan`

```json
{
  "tech_stack": { "frontend": "Next.js 15", "backend": "FastAPI", "database": "PostgreSQL" },
  "sprints": [{ "sprint": 1, "goals": ["Setup project", "User auth"], "stories": ["MAF-HOSP-001"] }],
  "milestones": ["MVP (Sprint 2)", "Beta (Sprint 4)"],
  "risks": ["Third-party API delays"]
}
```

### 6.5 Validator — `Validate`

**Input**: Stories + domain + ontology_ref  
**Output**: `quality_report` + `gap_report`

```json
{
  "quality_report": {
    "story_scores": [{ "story_id": "MAF-HOSP-001", "invest": { "total_invest": 5.2 }, "iso": { "total_iso": 4.1 } }],
    "global_summary": { "avg_invest": 5.2, "avg_iso": 4.1, "status": "pass", "thresholds_met": true }
  },
  "gap_report": { "missing_journeys": [], "coverage_gaps": [], "patches_suggested": [] }
}
```

**Thresholds**: INVEST average ≥ 4.3 → pass | ISO average ≥ 3.5 → pass

### 6.6 Gap Agent — `Gap_Apply`

**Input**: gap_report + quality_report + stories  
**Output**: Patched stories list  
Applies up to 5 story patches per iteration to fill coverage gaps.

---

## 7. Generated Artifacts

Every run produces 9 artifact types:

| # | Artifact | Format | Typical Size |
|---|----------|--------|-------------|
| 1 | `stories.json` | JSON array, sorted journey→title→id | 5–10 KB |
| 2 | `stories.md` | Markdown, journey-grouped | 10–20 KB |
| 3 | `srs.md` | IEEE-830 7-section document | 20–50 KB |
| 4 | `traceability.csv` | story_id, persona, journey, nfr_tags, ACs | 2–5 KB |
| 5 | `api_spec.md` | REST endpoints inferred from stories | 5–10 KB |
| 6 | `quality.json` | INVEST + ISO scores per story + global | 10–20 KB |
| 7 | `gaps.json` | New stories, duplicates merged, coverage | 5–15 KB |
| 8 | `trace.jsonl` | 1 trace event per line (JSONL) | 5–10 KB |
| 9 | `bundle.zip` | All the above + manifest.json + checksums.txt | 50–100 KB |

### Manifest (Phase G)

```
bundle.zip
├── manifest.json     ← run_config (provider, model, seed, temp, AF version, middleware hash)
│                       pinned_versions (rag, workflow, prompts, rules)
│                       files[] with SHA-256 + size per artifact
├── checksums.txt     ← SHA-256 per file (enforced == manifest.files)
├── stories.json
├── stories.md
├── srs.md
├── traceability.csv
├── api_spec.md
├── quality.json
├── gaps.json
└── trace.jsonl
```

---

## 8. API Endpoint Reference

**Base URL:** `http://localhost:8000`

### MAF Pipeline

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/maf/hello` | **Main entrypoint** — runs the full pipeline. Returns `run_id` even on crash |
| POST | `/maf/resume/{run_id}` | Resume from last checkpoint after crash |
| POST | `/maf/replay/{run_id}` | Re-compose bundle without re-running AI (signed URL refresh) |
| GET | `/maf/threads/{run_id}` | List agents with conversation threads |
| GET | `/maf/threads/{run_id}/{agent}` | Full message thread for one agent |
| GET | `/maf/checkpoints/{run_id}` | All checkpoints ordered by idx |
| GET | `/maf/download/{run_id}` | Signed artifact URLs |
| GET | `/maf/bundle/{run_id}` | Redirect to bundle.zip signed URL |

**`POST /maf/hello` — Request:**
```json
{
  "run_id": "optional-uuid-to-resume",
  "session_id": "optional-uuid",
  "brief": {
    "title": "Hospital Management System",
    "scope": "Web-based system for patient appointments, records, and billing.",
    "constraints": ["Must be HIPAA compliant", "Mobile responsive"],
    "domain_hint": "hospital"
  }
}
```

**`POST /maf/hello` — `200 OK` Response:**
```json
{
  "ok": true,
  "data": {
    "run_id": "550e8400-e29b-41d4-a716-446655440000",
    "session_id": "660e8400-e29b-41d4-a716-446655440001",
    "latest_checkpoint_node_id": "Compose",
    "final_notes": null
  }
}
```

**`POST /maf/hello` — `500` (crash) — `run_id` is always present:**
```json
{
  "ok": false,
  "run_id": "550e8400-...",
  "session_id": "660e8400-...",
  "error": "Simulated crash at Business_Analyze (CRASH_AFTER_NODE)"
}
```

### Download & Artifacts

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/download/{session_id}` | Signed URLs for all artifacts (1-hr expiry) |
| GET | `/download/{session_id}/info` | Extended run info (domain, score, story count) |
| GET | `/download/{session_id}/stories` | Raw story JSON array |
| GET | `/download/{session_id}/quality` | Quality report JSON |
| GET | `/download/{session_id}/gap` | Gap report JSON |
| GET | `/download/{session_id}/trace` | Full JSONL trace download |

### Sessions & Runs

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/sessions/` | Create session |
| GET | `/sessions/` | List sessions |
| GET | `/sessions/{id}` | Get session |
| POST | `/sessions/{id}/run` | Trigger old-style crew pipeline |
| GET | `/sessions/{id}/status` | Poll status |
| POST | `/sessions/{id}/preview-dda` | Domain detection preview (no pipeline) |
| GET | `/runs/{run_id}` | Run metadata + status |
| GET | `/runs/{run_id}/artifacts` | Artifacts with signed URLs |
| GET | `/runs/{run_id}/trace` | Trace events list |

### Domain Detection (DDA)

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/dda/detect` | Rules-based domain detection (no AI) |
| POST | `/dda/prepare` | Full DDA: domain + agent kit |
| GET | `/dda/ontology?domain=hospital` | Domain ontology (entities, roles, journeys) |

**Supported domains:** `hospital` | `school` | `ecommerce`

### RAG

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/rag/ready` | Index loaded? Returns manifest hash + identity |
| POST | `/rag/search` | Semantic search (k, domain filter) |
| GET | `/rag/glossary/{domain}` | Domain glossary (canonicals, verbs, stop terms) |

### Health & Metrics

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/live` | Process liveness (always 200) |
| GET | `/ready` | Dependency readiness (Postgres, RAG, Storage) |
| GET | `/metrics` | Prometheus text (`?format=prometheus`) or JSON |
| GET | `/metrics/summary` | Quick dashboard (runs started/completed, success rate) |
| GET | `/version` | API + RAG + rules version info |

### Real-Time Trace Stream (SSE)

```
GET /trace/{session_id}/stream

event: trace
data: {"type":"step_started","agent":"System_Analyze","ts":"..."}

event: trace
data: {"type":"step_completed","agent":"System_Analyze","latency_ms":4200}

event: trace
data: {"type":"run_completed","run_id":"..."}
```

Stream closes automatically on `run_completed` or `run_failed`.

### Error Envelope

Every error response follows:
```json
{
  "ok": false,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Human-readable reason",
    "details": {}
  }
}
```

---

## 9. Database & Storage

### PostgreSQL Schema (9 core tables + MAF tables)

| Table | Key Columns | Purpose |
|-------|-------------|---------|
| `sessions` | id, status, brief, domain, af_session_id, af_thread_id, af_version | Session metadata |
| `runs` | id, session_id, status, rag_manifest_hash, rules_version, bundle_checksum | Run lifecycle |
| `trace_events` | id, run_id, idx, agent, type, data, timestamp | Execution trace (unique on `run_id, idx`) |
| `artifacts` | id, run_id, kind, storage_key, size_bytes, sha256 | Artifact metadata |
| `stories` | id, run_id, story_id, journey, persona, title, ac | Structured story storage |
| `nfrs` | id, run_id, nfr_id, category, text, metric | Non-functional requirements |
| `quality_reports` | id, run_id, global_summary JSONB, per_story_scores JSONB | INVEST/ISO scores |
| `gap_reports` | id, run_id, new_stories JSONB, coverage JSONB | Gap analysis |
| `run_checkpoints` | id, run_id, idx, node_id, state_sha256, state JSONB | MAF checkpoints |
| `agent_messages` | id, run_id, agent, role, content, seq | AF message threads |

**Conventions**: Soft-delete via `deleted_at`, `created_at`/`updated_at` on all tables, FK with `ON DELETE RESTRICT`.

### Supabase Object Storage

```
exports/
└── {run_id}/
    ├── bundle.zip
    ├── stories.md
    ├── srs.md
    ├── quality.json
    ├── gaps.json
    ├── trace.jsonl
    ├── manifest.json
    └── checksums.txt
```

**Features**: Signed URLs (1-hr expiry), SHA-256 checksums, graceful degradation, 3-attempt retry.

### FAISS Versioned Index

```
rag/build/faiss/
└── hospital/
    └── 1.0.0/                   # Glossary version
        └── 20260127-223309/     # Index version (timestamp)
            ├── vectors.faiss
            ├── meta.parquet
            ├── manifest.json
            └── manifest.sha256
```

**Pin policy**: `runs.rag_manifest_hash` stores the SHA-256 of the manifest used; loader verifies integrity before loading. Same RAG version used for replay as for original run.

---

## 10. Observability & Golden Run

### Metrics (Prometheus-Compatible)

```
http_requests_total{method,path,status}
http_request_duration_ms{path}
runs_started_total / runs_completed_total / runs_failed_total
llm_tokens_input_total / llm_tokens_output_total
storage_bytes_uploaded_total
rag_searches_total
```

Exposed at `GET /metrics?format=prometheus` (also `format=json`) and `GET /metrics/summary`.

### Structured Logging

JSON lines per request, including `session_id`, `run_id`, `agent`, `latency_ms`, `request_id` (correlation). No request bodies, tokens, or signed URLs logged (privacy-safe).

### Golden Run Acceptance Tests

28 tests (7 groups: A–D) verifying:
- **A** — RAG manifest pin (same RAG version for historical runs)
- **B** — Trace ordering (exact node sequence)
- **C** — Artifact hash stability (same input → same SHA-256)
- **D** — Content stability (story IDs, INVEST scores within 0.05 tolerance)

### Phase 10 Integration Tests

**57 tests pass** (3 skipped — live-server only):
- 40 base tests (Phases 1–5)
- 17 Phase G tests (`test_phaseG_run_config_manifest.py`)

```bash
cd apps/api
.venv\Scripts\python.exe -m pytest tests/phase10/ -v
# 57 passed, 3 skipped
```

---

## 11. Implementation Status

| Phase | Component | Status | Tests | Date |
|-------|-----------|--------|-------|------|
| Foundation | Monorepo, contracts, Docker | ✅ | — | Dec 2025 |
| L0 | Next.js UI + FastAPI gateway | ✅ | — | Dec 2025 |
| L1 | DDA (3 domains, 10 roles) | ✅ | 24 | Dec 2025 |
| L2 | RAG (FAISS + sentence-transformers) | ✅ | — | Dec 2025 |
| L3 | 2-agent orchestrator MVP | ✅ | — | Dec 2025 |
| L4 | INVEST/ISO quality + dedup/coverage | ✅ | 29 | Dec 2025 |
| L5 | 9-artifact composer | ✅ | 23 | Dec 2025 |
| L6 | PostgreSQL, Supabase storage, observability, golden run | ✅ | 7+ | Jan 2026 |
| MAF Phase 0 | Foundations freeze, 21 schemas, prompts | ✅ | — | Feb 1 2026 |
| MAF Phases 1–4 | Runner, RunState, checkpoints, thread audit | ✅ | — | Feb 1 2026 |
| MAF Phase 5 | 8-node workflow, all agents producing output | ✅ | 40 | Feb 15 2026 |
| AF Phase A | GeminiChatClient, runtime wrapper | ✅ | — | Feb 20 2026 |
| AF Phase B | Tool declarations, ROLE_ALLOWLISTS | ✅ | — | Feb 20 2026 |
| AF Phase C | Quality gate middleware | ✅ | — | Feb 21 2026 |
| AF Phase D | SystemAnalyst pilot, schema guard | ✅ | — | Feb 21 2026 |
| AF Phase E | All 6 agents via AF mode=active | ✅ | — | Feb 22 2026 |
| AF Phase F | Replay guard, crash recovery, session DB | ✅ | — | Feb 22 2026 |
| AF Phase G | run_config fail-fast, checksums verify, 57 tests | ✅ | 57 | Feb 22 2026 |
| Post-G Fixes | idx fix, run_id on crash, AF ver fix, history cap | ✅ | — | Feb 25 2026 |
| Docs Reorganization | Root markdown moved under docs/*, links corrected, architecture doc cleaned | ✅ | — | Apr 13 2026 |

---

## 12. Technology Stack

### Backend

| Technology | Version | Purpose |
|------------|---------|---------|
| FastAPI | 0.115.5 | Async Python web framework |
| Python | 3.10+ | Backend language |
| Pydantic | 2.9.2 | Data validation and serialization |
| Uvicorn | 0.32.1 | ASGI server |
| SQLAlchemy | 2.0+ | ORM |
| Alembic | Latest | DB migrations |
| psycopg2 | Latest | PostgreSQL adapter |
| agent-framework | 1.0.0b260130 | Microsoft Agentic Framework |
| google-generativeai | Latest | Gemini API |
| FAISS | 1.8.0 | Vector similarity search |
| sentence-transformers | 3.2.1 | Embeddings (all-MiniLM-L6-v2) |

### Frontend

| Technology | Version | Purpose |
|------------|---------|---------|
| Next.js | 16 | React framework with App Router |
| React | 19 | UI library |
| TypeScript | Latest | Type safety |
| Tailwind CSS | 4 | Styling |
| Zod | 4.1.13 | Schema validation |

### Infrastructure

| Technology | Purpose |
|------------|---------|
| PostgreSQL 17.6 | Primary database (Supabase-hosted) |
| Supabase Storage | Object storage with signed URLs |
| Docker & Docker Compose | Containerization |
| pnpm | Monorepo package manager |

---

## 13. Testing & Quality Assurance

### Test Summary

| Suite | Tests | Status |
|-------|-------|--------|
| L1 DDA | 24 | ✅ Passing |
| L4 Quality | 29 | ✅ Passing |
| L5 Composer | 23 | ✅ Passing |
| L6 / Golden Run | 7+ | ✅ Passing |
| Phase 10 Integration (base) | 40 | ✅ Passing |
| Phase G (`test_phaseG_run_config_manifest.py`) | 17 | ✅ Passing |
| **Phase 10 Total** | **57** (+ 3 skipped) | ✅ |

### Run Tests

```bash
cd apps/api
.venv\Scripts\python.exe -m pytest tests/phase10/ -v
```

### Test Types

1. **Unit tests** — Individual component testing
2. **Integration tests** — API endpoint testing  
3. **Determinism tests** — Same input → same output verified
4. **Schema validation** — Pydantic model round-trips
5. **Consistency checks** — `manifest.files[]` == `checksums.txt` symmetric diff

---

## 14. Challenges & Solutions

| Challenge | Problem | Solution |
|-----------|---------|----------|
| **LLM Non-determinism** | Gemini outputs vary between calls | Fixed seed (42), temperature (0.0), JSON-only output schemas, stable prompts |
| **Multi-Agent Coordination** | Passing state across 8+ sequential nodes | MAF `RunState` Pydantic model, PostgreSQL checkpoints at every node |
| **Domain Adaptability** | Supporting Hospital/School/E-commerce | Rules-based DDA with YAML ontologies, role-specific knowledge packs |
| **Real-Time Updates** | Browser needs live pipeline progress | SSE `/trace/{id}/stream`, triple-write trace (DB + JSONL + SSE queue) |
| **Crash Recovery** | Server restarts lose in-memory state | Checkpoint-backed nodes; `TRACE_IDX` seeded from DB (`seed_trace_idx_from_db`) |
| **Replay Fidelity** | Replaying a run after restart collided on `idx=0` | `seed_trace_idx_from_db()` called before emitting new events in replay/resume |
| **AF Provider Mismatch** | Gemini not in AF's built-in providers | Built `GeminiChatClient` extending `BaseChatClient` with role-mapped messages |
| **Token Limits** | Unbounded message history on long runs | `_cap_message_history()` hard-caps at 18 messages, pins system + latest user/assistant |

---

## 15. Determinism Guarantees

| Setting | Value | Purpose |
|---------|-------|---------|
| `AF_TEMPERATURE` | `0.0` | Eliminate LLM randomness |
| `AF_SEED` | `42` | Reproducible operations |
| `response_mime_type` | `application/json` | Forces clean JSON (no markdown fences) |
| `ORCHESTRATOR_SEED` | `42` | Deterministic sorting and selection |

**Guarantee**: Same `(brief, provider, model_id, seed, temperature, rag_manifest_hash)` → same outputs, same SHA-256 checksums.

**4 Pinned Versions Per Run** (in `run_config`):
1. `rag_manifest_hash` — exact FAISS index used
2. `workflow_version` — runner code version
3. `prompts_version` — SHA-256 prefix of all agent prompts
4. `rules_version` — validation rules version

---

## Appendices

### Appendix A — Supported Domains

| Domain | DDAs | Journeys |
|--------|------|----------|
| Hospital | 4 (Patient, Doctor, Clerk, Staff) | OPD, Labs, IPD, Billing |
| School | 3 (Student, Teacher, SchoolAdmin) | Admissions, Academics, Fees |
| E-commerce | 3 (Customer, Seller, Support) | Browsing, Checkout, Post-purchase |

### Appendix B — Key Data Contracts

**Story (v1 canonical)**:
```json
{
  "id": "story-001",
  "journey": "opd",
  "persona": "patient",
  "title": "Patient books appointment online",
  "story": "As a patient, I want to...",
  "objective": "Enable online booking",
  "flow": ["Login", "Select doctor", "Choose slot", "Confirm"],
  "ac": ["Slots visible", "Booking confirmed in 30s"],
  "tags": ["appointment", "opd"],
  "links": {},
  "linked_nfr_ids": []
}
```

**NFR (v1)**:
```json
{
  "id": "nfr-001",
  "category": "performance",
  "text": "95% of API calls complete within 200ms",
  "metric": "p95_api_latency_ms <= 200"
}
```

**Trace Event**:
```json
{
  "idx": 7,
  "ts": "2026-02-25T14:01:00Z",
  "agent": "Business_Analyze",
  "type": "step_completed",
  "data": { "story_count": 10, "latency_ms": 4200 },
  "run_id": "...",
  "session_id": "..."
}
```

### Appendix C — Environment Variables

```env
# LLM & Provider
GEMINI_API_KEY=...
GEMINI_MODEL_ID=gemini-2.5-flash-lite

# Database
DATABASE_URL=postgresql://...
SUPABASE_URL=...
SUPABASE_SERVICE_KEY=...
SUPABASE_BUCKET=exports

# MAF Pipeline
USE_MAF=1
MAF_MAX_ITERS=2
MAF_MIN_QUALITY_DELTA=0.05
MAF_RAG_K=8
MAF_STRICT_JSON=1

# AF (Agentic Framework)
AF_ENABLED=1
AF_TOOLS_ENABLED=1
AF_AGENTS_MODE=active        # shadow | active
AF_MOCK_MODE=0
AF_MODEL_PROVIDER=gemini
AF_MODEL_ID=gemini-2.5-flash-lite
AF_SEED=42
AF_TEMPERATURE=0.0
AF_MAX_HISTORY_MESSAGES=18
AF_HISTORY_KEEP_TAIL=8

# Determinism
LLM_TEMPERATURE=0.0
ORCHESTRATOR_SEED=42

# Modes
REPLAY_MODE=0                # 1 = block LLM, replay from checkpoint
# CRASH_AFTER_NODE=Business_Analyze   # simulate crash for testing
```

### Appendix D — Documentation Map

| Document | Description |
|----------|-------------|
| [README.md](../../README.md) | Project overview, quick start, MAF endpoint table |
| [ARCHITECTURE.md](../architecture/ARCHITECTURE.md) | System design L0–L6 + AF integration architecture |
| [PROGRESS.md](../progress/PROGRESS.md) | Phase checklist, full decision log (2025-12 → 2026-02) |
| [MASTER_REFERENCE.md](MASTER_REFERENCE.md) | This document — single combined reference |
| [docs/maf/PHASE-G-IMPLEMENTATION.md](../maf/PHASE-G-IMPLEMENTATION.md) | Phase G detail + 2026-02-25 bug fixes |
| [docs/maf/AF_INTEGRATION_PLAN_FULL.md](../maf/AF_INTEGRATION_PLAN_FULL.md) | Full AF plan (Phases A–G) |

---

*AIMARES — Final Year Project. Last updated 2026-04-13.*
