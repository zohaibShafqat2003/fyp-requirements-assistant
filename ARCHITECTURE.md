# AIMARES — System Architecture

> **AI-Assisted Multi-Agent Requirements Engineering System**

AIMARES takes a high-level brief (e.g., "Hospital Management System") and produces:

- User stories (INVEST, ISO-29148 inspired)
- SRS sections (IEEE-830 compliant)
- NFRs with measurable SLAs
- Suggested APIs and data schemas
- Gap analysis (missing flows, edge cases)
- A full SRS bundle with traceability and quality metadata

All of this runs through a **deterministic, traceable, multi-agent pipeline** built with:

- **Microsoft Agentic Framework (MAF)** for orchestration
- **Gemini API** as the LLM (abstracted behind a client)
- **RAG (FAISS + embeddings)** for domain grounding

**Determinism**: Same brief + same config → same outputs, traces, and artifacts.

---

## Table of Contents

1. [Overview](#overview)
2. [Logical Layers (L0–L6)](#logical-layers-l0l6)
3. [LLM Client Abstraction](#llm-client-abstraction)
4. [MAF Mapping](#maf-mapping)
5. [Runtime Sequence](#runtime-sequence)
6. [Request Lifecycle](#request-lifecycle)
7. [Data Contracts](#data-contracts)
8. [Tech Stack & Guardrails](#tech-stack--guardrails)
9. [Cross-Cutting Concerns](#cross-cutting-concerns)
10. [Extensibility Points](#extensibility-points)
11. [MVP Scope (Hospital v1)](#mvp-scope-hospital-v1)

---

## Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                                  AIMARES                                     │
│          AI-Assisted Multi-Agent Requirements Engineering System             │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│   ┌─────────────┐     ┌─────────────────────────────────────────────────┐   │
│   │  Next.js UI │────▶│              FastAPI Gateway                    │   │
│   │  (L0)       │     │  /sessions /crew/run /dda/* /rag/* /validate/*  │   │
│   └─────────────┘     │  /compose/* /trace/* /download/*                │   │
│                       └────────────────────┬────────────────────────────┘   │
│                                            │                                │
│   ┌────────────────────────────────────────┼────────────────────────────┐   │
│   │                   Microsoft Agent Framework (MAF)                    │   │
│   │  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐       │   │
│   │  │   SA    │ │   BA    │ │  UIUX   │ │ LeadDev │ │Validator│       │   │
│   │  └─────────┘ └─────────┘ └─────────┘ └─────────┘ └─────────┘       │   │
│   │       + Dynamic Domain Agents (Patient/Clerk/Doctor/Staff)          │   │
│   └────────────────────────────────────────┬────────────────────────────┘   │
│                                            │                                │
│   ┌────────────┐  ┌────────────┐  ┌────────┴───────┐  ┌────────────────┐   │
│   │ DDA (L1)   │  │ RAG (L2)   │  │ Quality (L4)   │  │ Composer (L5)  │   │
│   │ Domain     │  │ FAISS      │  │ INVEST/ISO     │  │ SRS/Stories    │   │
│   │ Detection  │  │ Retrieval  │  │ Dedupe/Coverage│  │ Traceability   │   │
│   └────────────┘  └────────────┘  └────────────────┘  └────────────────┘   │
│                                            │                                │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │                         Storage & Ops (L6)                          │   │
│   │   Postgres │ FAISS Index │ Object Storage │ Config │ Auth │ Metrics │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Runtime Core

- **Microsoft Agent Framework (MAF)**: Agents + Tools + Workflow Graph + Middleware

### Surrounding Services

| Service         | Purpose                                    |
|-----------------|--------------------------------------------|
| FastAPI Gateway | Single entry point for all API routes      |
| FAISS RAG       | Vector similarity search for domain knowledge |
| Postgres        | Persistent storage for sessions, stories, traces |
| Object Storage  | Exported artifacts (SRS, bundles, etc.)    |
| Next.js UI      | Brief input → Progress → Results           |

---

## AF Integration Architecture (Phases A–G) ✅ COMPLETE

All 6 pipeline agents now run through Microsoft Agentic Framework `ChatAgent`. The outer MAF deterministic runner is unchanged; the AF layer sits **inside** each workflow node.

```
POST /maf/hello
      │
      ▼
MAF Runner (maf/runner.py)                    ← outer deterministic loop
  11-node workflow: NodeA → NodeB → DDA → RAG
  → SA → BA → UIUX → LeadDev
  → Validate ⇄ Gap_Apply → Compose
      │ (per AI agent node)
      ▼
inject_rag()  (maf/providers/rag_provider.py) ← pre-node RAG injection
      │
      ▼
af/runner.py → run_node(node_id)              ← AF dispatcher
      │
      ▼
  ┌─────────────────────────────────────────┐
  │  AF ChatAgent (agent_framework package)  │
  │  + GeminiChatClient (af/gemini.py)       │
  │  + tool allowlist (policies.py)          │
  │  + quality_gate middleware               │
  │  + _cap_message_history guard            │
  └─────────────────────────────────────────┘
```

### AF Components

| File | Purpose |
|------|--------|
| `af/runtime.py` | `get_agent()` factory; `run_agent()` executes + normalizes; `_cap_message_history()` hard-caps message list |
| `af/gemini.py` | `GeminiChatClient` extends AF `BaseChatClient` for Google Gemini |
| `af/session.py` | Deterministic `af_session_id` / `af_thread_id` persisted to `sessions` DB table |
| `af/runner.py` | `run_node(node_id)` dispatcher routing to per-agent handlers; `REPLAY_MODE` guard |
| `af/agents/` | 6 AF agent wrappers: `system_analyst`, `business_analyst`, `uiux`, `leaddev`, `validator`, `gap` |
| `af/tools/` | AF `@ai_function` tool declarations + `policies.py` with `ROLE_ALLOWLISTS` |
| `af/middleware/quality_gate.py` | Post-call hook: vague language detection, token + latency trace events |

### MAF Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/maf/hello` | POST | Start run; returns `run_id` even on crash |
| `/maf/replay/{run_id}` | POST | Re-compose from checkpoint, no LLM calls (`REPLAY_MODE=1`) |
| `/maf/resume/{run_id}` | POST | Crash recovery from last checkpoint |
| `/maf/threads/{run_id}` | GET | List agent message threads |
| `/maf/threads/{run_id}/{agent}` | GET | Full ordered message thread |
| `/maf/checkpoints/{run_id}` | GET | All checkpoints ordered by idx |
| `/maf/download/{run_id}` | GET | Signed artifact URLs |
| `/maf/bundle/{run_id}` | GET | Redirect to bundle.zip signed URL |

### Phase G — Bundle Provenance

Every bundle `manifest.json` includes:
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
  "files": [...],
  "pinned_versions": {
    "rag_manifest_hash": "ac7db3bc...",
    "workflow_version": "b2f1e9...",
    "prompts_version": "d4a7c8...",
    "rules_version": "f1b3e5..."
  }
}
```
`checksums.txt` is enforced to be exactly consistent with `manifest.files[]` via `assert_manifest_checksums_consistent()`.

```
┌───────────────────────────────────────────────────┐
POST /maf/hello
        │
┌───────┴───────────────────────────────────┐
│  MAF Runner (maf/runner.py)                      │
│  8-node deterministic workflow                   │
│  NodeA → DDA → RAG → SA → BA → UIUX             │
│       → LeadDev → Validate → GapApply → Compose  │
└───────────────────┴────────────────────┘
                  │ per agent node
┌───────────────┴────────────────────┐
│  af/runner.py (run_node dispatcher)             │
│  ┌─────────────────────────────────┐  │
│  │  AF ChatAgent (agent_framework)         │  │
│  │  + GeminiChatClient (af/gemini.py)      │  │
│  │  + tool allowlist (policies.py)         │  │
│  │  + quality gate middleware               │  │
│  │  + history cap (_cap_message_history)   │  │
│  └─────────────────────────────────┘  │
└───────────────────────────────────┘
```

### AF Components

| File | Purpose |
|------|---------|
| `af/runtime.py` | `get_agent()` builds `ChatAgent`; `run_agent()` executes and normalizes; `_cap_message_history()` hard-caps message list |
| `af/gemini.py` | `GeminiChatClient` extends AF `BaseChatClient` for Google Gemini |
| `af/session.py` | Deterministic `af_session_id`/`af_thread_id` persisted to `sessions` DB table |
| `af/runner.py` | `run_node(node_id)` dispatcher routing to per-agent handlers; `REPLAY_MODE` guard |
| `af/agents/` | 6 AF agent wrappers: `system_analyst`, `business_analyst`, `uiux`, `leaddev`, `validator`, `gap` |
| `af/tools/` | AF tool declarations + `policies.py` with `ROLE_ALLOWLISTS` |
| `af/middleware/quality_gate.py` | Post-call hook: vague language detection, token/latency trace events |

### MAF Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/maf/hello` | POST | Start run; returns `run_id` even on crash |
| `/maf/replay/{run_id}` | POST | Re-compose from checkpoint, no LLM calls (`REPLAY_MODE=1`) |
| `/maf/resume/{run_id}` | POST | Crash recovery from last checkpoint |
| `/maf/threads/{run_id}` | GET | List agent message threads |
| `/maf/threads/{run_id}/{agent}` | GET | Full ordered message thread |
| `/maf/checkpoints/{run_id}` | GET | All checkpoints ordered by idx |
| `/maf/download/{run_id}` | GET | Signed artifact URLs |
| `/maf/bundle/{run_id}` | GET | Redirect to bundle.zip signed URL |

### Phase G — Bundle Provenance

Every bundle `manifest.json` includes:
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
  "files": [...],
  "pinned_versions": {...}
}
---

## MAF Architecture — Deep Dive

### Directory Structure

```
apps/api/maf/
├── runner.py               # Main execution loop, crash recovery, replay
├── workflow.py             # 11-node DAG: node names, edges, guards (graph v6)
├── agents/                 # Per-node AF agent invocation wrappers
│   ├── system_analyst.py
│   ├── business_analyst.py
│   ├── uiux_agent.py
│   ├── leaddev_agent.py
│   ├── validator_agent.py
│   └── gap_agent.py
├── providers/              # Pre-node service injection
│   ├── rag_provider.py     # inject_rag(): query build, hit inject, pin, trace
│   └── rag_query.py        # build_query_for_step() + per-node query hints table
├── tools/                  # MAF tool implementations
│   ├── rag.py              # tool_rag_search() + _rag_search_impl()
│   └── trace_bridge.py     # tool_trace() for trace emission
└── state/                  # All Pydantic state contracts
    ├── contracts.py        # 25+ models (RunState, Brief, Story, QualityReport…)
    ├── run_config.py       # ManifestRunConfig + build_run_config()
    ├── checkpoints.py      # save/load checkpoint to DB (run_checkpoints)
    ├── hashing.py          # Deterministic SHA-256 of RunState
    ├── threads.py          # Message thread persistence (af_threads)
    ├── patch.py            # Deterministic state patching (Gap_Apply)
    └── canonical.py        # Canonical field ordering for hashing
```

---

### MAF Workflow Graph (v6)

**Canonical 11-node execution order** (determines checkpoint `idx`):

```
NodeA → NodeB → DDA_Prepare → RAG_Search
     → System_Analyze → Business_Analyze → UIUX_Design
     → LeadDev_Plan → Validate ⇄ Gap_Apply → Compose
```

**Full edge and guard table** (`maf/workflow.py`::`get_workflow_descriptor()`):

| From | To | Guard Condition | Guard Name |
|------|----|-----------------|------------|
| `NodeA` | `NodeB` | — | — |
| `NodeB` | `DDA_Prepare` | — | — |
| `DDA_Prepare` | `RAG_Search` | — | — |
| `RAG_Search` | `System_Analyze` | — | — |
| `System_Analyze` | `Business_Analyze` | — | — |
| `Business_Analyze` | `UIUX_Design` | — | — |
| `UIUX_Design` | `LeadDev_Plan` | — | — |
| `LeadDev_Plan` | `Validate` | — | — |
| `Validate` | `Compose` | `quality_pass && gaps_count==0` | `route_to_compose` |
| `Validate` | `Gap_Apply` | `!pass && iter_no < max_iters && !stagnant && !regression` | `route_to_gap_apply` |
| `Gap_Apply` | `Validate` | — | loop-back |

**Node responsibilities:**

| Node | Type | RAG? | Agent Output |
|------|------|------|-------------|
| `NodeA` | Setup | No | Appends "hello" note |
| `NodeB` | Setup | No | Appends "hello world" note |
| `DDA_Prepare` | Service | No | `state.domain_pack` + `state.agent_kit` |
| `RAG_Search` | Service | Yes | Pins `state.pins.rag_manifest_hash` |
| `System_Analyze` | **AF Agent** | Yes | `ContextPack` (goals, personas, journeys, assumptions, risks) |
| `Business_Analyze` | **AF Agent** | Yes | `StorySet` (INVEST stories, max 6 ACs each) |
| `UIUX_Design` | **AF Agent** | Yes | `UIUXPack` (screens, IA, design tokens, UI ACs) |
| `LeadDev_Plan` | **AF Agent** | Yes | `DevPlan` (API endpoints, data models, tasks) |
| `Validate` | **AF Agent** | Yes | `QualityReport` + routing decision |
| `Gap_Apply` | **AF Agent** | Yes | `list[GapPatchAction]` → patched `StorySet` |
| `Compose` | Service | No | `bundle.zip` + `manifest.json` |

---

### MAF `RunState` — Immutable Pipeline State

`RunState` (Pydantic `BaseModel`) flows through all 11 nodes. All updates use `state.model_copy(update={...})` — never mutated in-place.

```python
class RunState(BaseModel):
    # Identity
    run_id: str
    session_id: str

    # Input
    brief: Brief | None           # title, scope, domain_hint, constraints (sorted), target_tech
    notes: list[str]              # NodeA/NodeB debug notes

    # L1 Domain
    domain_pack: DomainPack | None    # domain, confidence, journeys[], personas[], policies[]
    agent_kit: AgentKit | None        # agent_ids[], agent_roles{}

    # L2 RAG
    rag_hits: RagHits | None          # Latest injection (per-node, overwritten)
    rag_by_step: dict[str, RagHits]   # Audit log per node_id (preserved for replay)

    # L3 Agent Outputs
    context_pack: ContextPack | None  # SA output
    story_set: StorySet | None        # BA output (sorted by journey+title+id)
    uiux_pack: UIUXPack | None        # UIUX output
    dev_plan: DevPlan | None          # LeadDev output

    # L4 Quality
    quality_report: QualityReport | None
    gap_report: GapReport | None
    gap_patches: list[GapPatchAction]     # Pending gap remediation actions
    gap_iter: int                          # Current Validate⇄Gap loop iteration
    gap_stagnant: bool                     # True if no delta between iterations

    # L5 Artifacts
    artifacts: list[ArtifactRef]           # Produced artifact references

    # Pins (SHA-256 hashes, all become required in PinnedVersionsFrozen at bundle time)
    pins: PinnedVersions    # rag_manifest_hash, workflow_version, prompts_version, rules_version

    # Run Config
    run_config: RunConfig | None   # provider, model_id, temperature (≤0.2), seed, top_p, max_tokens
```

**State hash** (`maf/state/hashing.py`): SHA-256 of `RunState` serialized JSON, with `ts` and `created_at` excluded per `PHASE0_HASHING_RULES.md`. Stored in `run_checkpoints.state_hash`.

---

### Pydantic State Contracts — Complete Reference

All in `maf/state/contracts.py`:

| Model | Key Fields | Purpose |
|-------|-----------|---------|
| `Brief` | title, scope, domain_hint, constraints (sorted), target_tech | Normalized brief input |
| `DomainPack` | domain, confidence, journeys[], personas[], policies[] | Domain classification |
| `AgentKit` | agent_ids[], agent_roles{} | Dynamic agent configs for domain |
| `ContextPack` | goals[], personas[], journeys[], assumptions[], risks[] | SA output |
| `Story` | id (story-NNN), journey, persona, title, story (As a…), objective, flow[], ac[] (≤6), tags[] | INVEST story |
| `StorySet` | stories[] | Sorted list of Story — by (journey, title, id) |
| `InvestScores` | I/N/V/E/S/T (0.0–1.0 each), total (0–6) | 6-dim INVEST score |
| `IsoScores` | complete/correct/feasible/necessary/unambiguous (0–1), total (0–5) | ISO-29148 score |
| `StoryQuality` | story_id, invest, iso, avg_score, status (pass/warn/fail) | Per-story quality |
| `AmbiguityFinding` | story_id, term, suggestion | Vague language detection result |
| `QualityReport` | story_qualities[], ambiguities[], global_summary{} | Full L4 report |
| `DuplicatePair` | keep_id, drop_id, similarity, strength (candidate/strong) | Duplicate pair |
| `CoverageSummary` | journeys/personas/nfr_categories: covered[] + missing[] | Coverage audit |
| `GapItem` | gap_type (journey/persona/nfr_category), severity (high/med/low), message | Single gap |
| `GapReport` | coverage: CoverageSummary, gaps[], duplicates[] | Full gap analysis |
| `GapPatchAction` | action (add_story/edit_story/add_nfr_tag/skip) | Gap remediation action |
| `UIUXPack` | information_architecture, screens[], design_tokens, ui_acceptance_criteria{} | UIUX output |
| `DevPlan` | architecture_notes[], api_endpoints[], data_models[], tasks[], non_functional_plan[] | Dev output |
| `RagHitMaf` | id, score, title, domain, source | Slim RAG hit (checkpoint-size optimized) |
| `RagHits` | query, k, hits[]: list[RagHitMaf] | Per-step RAG context stored in rag_by_step |
| `TraceEvent` | idx (monotonic), agent, type, data{}, ts (excluded from hash) | Single trace event |
| `RunConfig` | provider, model_id, temperature (≤0.2), seed, top_p, max_tokens | LLM determinism config |
| `PinnedVersions` | rag_manifest_hash, workflow_version, prompts_version, rules_version (optional mid-run) | Version pins |
| `PinnedVersionsFrozen` | Same fields but all required — used for exported bundles | Strict version pins |
| `ArtifactChecksum` | kind, filename, sha256, size_bytes | File checksum |
| `RunManifest` | run_id, session_id, domain, config, pins: PinnedVersionsFrozen, artifacts[] | Full bundle manifest |
| `ArtifactRef` | kind, filename, storage_key, sha256, content_type, size_bytes | Artifact reference |

---

### ManifestRunConfig & Provenance — `maf/state/run_config.py`

```python
class ManifestRunConfig(BaseModel):
    provider: str                    # e.g. "gemini"  (min_length=1 fail-fast gate G1.3)
    model_id: str                    # e.g. "gemini-2.5-flash-lite"
    seed: int                        # e.g. 42
    temperature: float               # e.g. 0.0
    agent_framework_version: str     # e.g. "1.0.0b260212" (from pip metadata)
    middleware_version: str          # SHA-256[:16] of af/middleware/*.py sources
```

**`build_run_config()` resolution order:**

1. `AF_MODEL_PROVIDER` / `AF_MODEL_ID` / `AF_SEED` / `AF_TEMPERATURE`
2. `MODEL_PROVIDER` / `GEMINI_MODEL_ID` / `ORCHESTRATOR_SEED` / `LLM_TEMPERATURE`
3. `config_json` from DB (`runs.config_json`)
4. Hard fallbacks: `"local"` / `"local-stub"` / `0` / `0.0`

**Fail-fast gate**: Pydantic `min_length=1` on `provider` and `model_id` — raises `ValidationError` if empty, preventing an unverifiable bundle from being written.

**`middleware_version`** = SHA-256[:16] of all `af/middleware/*.py` files concatenated in sorted order. Any middleware code change produces a different fingerprint in every bundle.

---

## AF Architecture — Deep Dive

### Directory Structure

```
apps/api/af/
├── runtime.py          # get_agent() factory; run_agent(); _cap_message_history()
├── gemini.py           # GeminiChatClient — wraps Gemini API in AF BaseChatClient
├── session.py          # Deterministic af_session_id / af_thread_id generation
├── runner.py           # run_node() dispatcher → routes to per-agent handlers
├── config.py           # AF config: provider, model_id, temperature, seed
├── agents/
│   ├── base.py               # BaseAgentHandler: prompt build, output parse, state update
│   ├── system_analyst.py     # → ContextPack
│   ├── business_analyst.py   # → StorySet
│   ├── uiux_agent.py         # → UIUXPack
│   ├── leaddev_agent.py      # → DevPlan
│   ├── validator_agent.py    # → QualityReport
│   └── gap_agent.py          # → list[GapPatchAction]
├── tools/
│   ├── rag_tools.py          # @ai_function tool_rag_search — AF wrapper + policy check
│   ├── policies.py           # assert_tool_allowed() + ROLE_ALLOWLISTS dict
│   ├── _decorators.py        # @ai_function decorator → registers in AF tool registry
│   └── _trace.py             # af_tool_trace() — AF-namespaced trace emission
└── middleware/
    └── quality_gate.py       # Post-call: vague language, token usage, latency trace
```

---

### `get_agent()` — AF ChatAgent Factory (`af/runtime.py`)

```python
def get_agent(
    name: str,
    tools: list | None = None,
    middleware: list | None = None,
    model_config: dict | None = None,
    instructions: str | None = None,
    forced_response_text: str | None = None,   # Replay / test stub
)
```

**Resolution chain:**
1. `forced_response_text` set → `_FixedClient` stub (replay mode or unit tests)
2. `provider == "gemini"` → `GeminiChatClient(model_id=...)`
3. `provider == "openai"` → `OpenAIChatClient(model_id=...)`
4. Neither → `_StubAgent` (no LLM call, safe for CI)

Resolved client is passed to `ChatAgent(name, client, tools, middleware, system_prompt=instructions)`.

---

### `GeminiChatClient` — `af/gemini.py`

Extends `agent_framework.BaseChatClient`:

- **Auth**: `GEMINI_API_KEY` or `GOOGLE_API_KEY`
- **Model**: `AF_MODEL_ID` → `GEMINI_MODEL_ID` → `"gemini-2.0-flash"`
- **Determinism**: `temperature=0.0`, `top_p ≤ 0.3`
- Implements both `_inner_get_response` (sync) and `_inner_get_streaming_response` (chunked)
- Calls `google.generativeai.GenerativeModel.generate_content_async()`

---

### AF Agents — All 6

Each agent follows the `base.py` pattern: build structured prompt from `RunState` → call AF ChatAgent → parse JSON output into Pydantic model → return updated `RunState`.

**Prompt composition per agent:**
1. Static system prompt (role description, guardrails, required JSON schema)
2. Domain context from `state.domain_pack`
3. Up to k=8 RAG hit titles + snippets from `state.rag_hits`
4. Previous agent outputs serialized from `state`
5. Brief + task instruction

| Agent | Output Model | Allowed AF Tools |
|-------|-------------|-----------------|
| `system_analyst` | `ContextPack` | `tool_rag_search`, `tool_dda_prepare` |
| `business_analyst` | `StorySet` | `tool_rag_search` |
| `uiux_agent` | `UIUXPack` | `tool_rag_search` |
| `leaddev_agent` | `DevPlan` | `tool_rag_search` |
| `validator_agent` | `QualityReport` | `tool_rag_search`, `tool_validate` |
| `gap_agent` | `list[GapPatchAction]` | `tool_rag_search`, `tool_gap_apply` |

---

### AF Tool Policy — `af/tools/policies.py`

```python
ROLE_ALLOWLISTS = {
    "system_analyst":   ["tool_rag_search", "tool_dda_prepare"],
    "business_analyst": ["tool_rag_search"],
    "uiux":             ["tool_rag_search"],
    "leaddev":          ["tool_rag_search"],
    "validator":        ["tool_rag_search", "tool_validate"],
    "gap":              ["tool_rag_search", "tool_gap_apply"],
}
```

`assert_tool_allowed(tool_name)` is called at the top of every `@ai_function`. Raises `PermissionError` if the current agent's role is not listed — no tool IO happens without an explicit allowlist entry.

---

### AF Middleware — `quality_gate.py`

Post-call hook attached to every ChatAgent. Fires after each LLM response:

| Check | Action |
|-------|--------|
| Vague language terms (`"fast"`, `"secure"`, `"scalable"`, etc.) in output | Emits `af.quality_gate` trace warning with term list |
| Token usage | Emits trace with prompt + completion + total token counts |
| LLM call latency | Emits trace with `latency_ms` |

`middleware_version` in `ManifestRunConfig` = SHA-256[:16] of this file — any code change produces a different bundle fingerprint.

---

### MAF Runner — `maf/runner.py`

```
POST /maf/hello
 1. Create session + run record in Postgres
 2. Build RunState(run_id, session_id, brief)
 3. For each node in WORKFLOW_NODES (canonical order):
    a. Checkpoint exists? → RESUME: load state from checkpoint, skip to next
    b. inject_rag(state, node_id)         [AI agent nodes only]
    c. Execute node (service or AF agent)
    d. save_checkpoint(node_id, idx, state, state_hash)
    e. Emit trace: node_completed { node_id, latency_ms, state_hash }
    f. Evaluate routing guards (Validate → Compose or Gap_Apply)
 4. Upload artifacts to Supabase Storage
 5. Return { run_id, status, artifact_urls }

Crash recovery  (POST /maf/resume/{run_id}):
  → Load MAX(idx) checkpoint → Resume from idx+1

Replay mode     (POST /maf/replay/{run_id}, REPLAY_MODE=1):
  → Load final checkpoint → Skip LLM calls → Re-run Compose only → Same artifacts
```

---

### MAF Checkpoint System — `maf/state/checkpoints.py`

Saved to `run_checkpoints` DB table after every node:

```json
{
  "run_id":     "uuid",
  "node_id":    "Business_Analyze",
  "idx":        5,
  "state":      { "...RunState JSONB..." },
  "state_hash": "a3f9c12d...",
  "created_at": "2026-01-27T22:33:09Z"
}
```

---

### Trace — Three-Write Strategy

| Sink | Purpose |
|------|---------|
| `trace_events` Postgres | Persistent, queryable, indexed by `session_id` |
| `trace.jsonl` file | Bundled into `bundle.zip` for offline inspection |
| SSE stream | Real-time UI push via `GET /trace/{session_id}/stream` |

**Trace event types:**

| Type | Emitted by | Key Fields |
|------|-----------|-----------|
| `node_started` | MAF runner | node_id, idx |
| `node_completed` | MAF runner | node_id, latency_ms, state_hash |
| `rag_search` | `inject_rag()` | query_hash, hits_count, top_scores, manifest_hash |
| `tool.rag_search` | `tool_trace()` | domain, k, query_len, hits_count |
| `af.tool_call` | `af_tool_trace()` | tool_name, input_summary, output_summary, latency_ms |
| `af.quality_gate` | AF middleware | vague_terms, token_usage, latency_ms |
| `checkpoint_saved` | MAF runner | node_id, idx, state_hash |
| `run_completed` | MAF runner | total_latency_ms, artifact_count |
| `run_failed` | MAF runner | error, node_id |

---

### Determinism Guarantees

| Guarantee | Mechanism |
|-----------|-----------|
| Same brief → same domain | Rules-based keyword scoring, deterministic sort |
| Same RAG results | `pinned_manifest_hash` in `RunState.pins`, enforced by `inject_rag()` |
| Same story ordering | `StorySet.normalize()` sorts by (journey, title, id) |
| Same agent query | `build_query_for_step()` uses only stable fields — no timestamps |
| Same LLM outputs | temperature=0.0, top_p ≤ 0.3, same seed |
| Same checkpoint hash | SHA-256(RunState) excluding `ts`/`created_at` fields |
| Same artifacts | Composer uses stable sort + fixed CSV headers |
| Verifiable bundle | `build_run_config()` + `PinnedVersionsFrozen` capture all versions |
| Tamper detection | `middleware_version` = SHA-256[:16] of `af/middleware/*.py` sources |

---

### Environment Variables — MAF/AF Reference

| Variable | Default | Effect |
|----------|---------|--------|
| `AF_MODEL_PROVIDER` | — | LLM provider override (`gemini` / `openai`) |
| `AF_MODEL_ID` | — | Model ID override (e.g. `gemini-2.5-flash-lite`) |
| `AF_SEED` | `42` | LLM random seed |
| `AF_TEMPERATURE` | `0.0` | LLM temperature (must be ≤ 0.2 per `RunConfig` constraint) |
| `GEMINI_API_KEY` | — | Google Gemini API key |
| `GEMINI_MODEL_ID` | `gemini-2.0-flash` | Secondary model ID alias |
| `MAF_RAG_K` | `8` | RAG hits per node injection |
| `MAF_RAG_MODE` | `per_step` | `per_step` / `per_phase` / `disabled` |
| `MAF_RAG_MIN_SCORE` | `0.0` | Min cosine score for RAG hit inclusion |
| `MAF_RAG_QUERY_CAP` | `800` | Max chars in RAG query string |
| `REPLAY_MODE` | `0` | Set `1` to skip LLM calls, replay from checkpoint |
| `DATABASE_URL` | — | PostgreSQL connection string |
| `SUPABASE_URL` | — | Supabase project URL |
| `SUPABASE_KEY` | — | Supabase service role key |

---

### L0 — Input & Presentation

**Purpose**: Submit brief → observe live trace → download artifacts.

#### Next.js UI (TypeScript)

| Screen       | Components                          | Description                           |
|--------------|-------------------------------------|---------------------------------------|
| Brief Input  | `BriefForm`, `RunButton`            | Domain, title, scope, target tech, options |
| DDA Preview  | `DDAViewer`                         | Roles/entities detected from brief    |
| Live Trace   | `TraceViewer`                       | Real-time SSE event stream            |
| Results      | `ExportList`, `BundleViewer`        | Bundle view + download links          |

**UI State**:
- `session_id`, `run_id`
- `run_status`: `pending` | `running` | `completed` | `failed`
- List of trace events (JSON)

#### FastAPI Gateway (Actual Routes)

| Router           | Endpoints                                              | Status |
|------------------|--------------------------------------------------------|--------|
| `/sessions`      | `POST /` create, `GET /{id}` get                       | ✅     |
| `/crew`          | `POST /run/{session_id}` start run                     | ✅     |
| `/trace`         | `GET /{session_id}/stream` SSE trace                   | ✅     |
| `/dda/*`         | `/detect`, `/ontology`, `/prepare`                     | ✅ L1  |
| `/rag/*`         | `/search`, `/glossary/{domain}`, `/ready`              | ✅ L2  |
| `/download/*`    | `GET /{session_id}` returns bundle links               | ✅     |
| `/validate/*`    | `/requirements`, `/dedupe`, `/coverage`                | 📦     |
| `/compose/*`     | `/stories`, `/srs`, `/traceability`                    | 📦     |

**Gateway Duties**:
- Validate inputs (Pydantic)
- Call orchestrator (L3)
- Return structured JSON (including errors)

**Middleware**: JWT auth, request logging, error normalizer, CORS.

#### Monorepo Layout

```
/apps
  /ui            # Next.js
  /api           # FastAPI

/packages
  /contracts     # Zod + Pydantic models, OpenAPI fragments
  /client        # TS API client generated from OpenAPI
  /utils         # Shared helpers (error, auth, fetch)
```

#### Shared Contracts

```
Session, AgentConfig, Story, NFR, API, QualityReport, GapReport, SRS, TraceEvent
```

**Error Envelope** (always):
```json
{ "ok": false, "error": { "code": "VALIDATION_ERROR", "message": "...", "details": {...} } }
```

---

### L1 — DDA Subsystem (Domain-Driven Agent Builder) ✅ IMPLEMENTED

**Purpose**: Interpret the brief and extract domain, key roles, main journeys. Construct Dynamic Domain Agent (DDA) definitions per role.

**Status**: ✅ **v1 COMPLETE** (rules-based detection, agent factory, knowledge packs, ontology catalog)

**Implementation Date**: December 2025  
**Test Coverage**: 20+ unit & integration tests passing

See `docs/layers/L1-DDA.md` for full specification.

#### Components

| Component          | Input                     | Output                                   | Status |
|--------------------|---------------------------|------------------------------------------|--------|
| Domain Detector    | `BriefInput`              | `DomainPack` (domain, journey, confidence) | ✅ |
| Ontology Catalog   | `domain`                  | `entities[], journeys[], roles[]` (YAML) | ✅ |
| Knowledge Packs    | `domain`, `role`          | Role-specific markdown (capabilities, restrictions) | ✅ |
| Agent Factory      | `DomainPack`              | `AgentKit` with `AgentConfig[]`          | ✅ |

#### Supported Domains (v1)

| Domain      | DDAs Generated                              | Journeys                     |
|-------------|---------------------------------------------|------------------------------|
| Hospital    | Patient, Doctor, Clerk, Staff (4 agents)    | OPD, Labs, IPD, Billing      |
| School      | Student, Teacher, SchoolAdmin (3 agents)    | Admissions, Academics, Fees  |
| E-commerce  | Customer, Seller, Support (3 agents)        | Browsing, Checkout, Post-purchase |

#### Detection Strategy (v1 — Rules-Only)

1. **Keyword matching**: Score domains by `strong_keywords` hits in brief
2. **Domain hint**: If `domain_hint` provided, use with high confidence
3. **Journey detection**: Match verbs against journey catalog
4. **Ontology binding**: Derive `ontology_ref` from domain ID

**Note**: Embedding-based detection and LLM fallback deferred to v1.1.

#### DDA Builder Output

```json
{
  "id": "dda:hospital:patient:v1",
  "role": "Patient",
  "persona": "Represents a patient using the hospital system...",
  "goals": ["Book appointments", "View prescriptions", "Track bills"],
  "guardrails": ["Cannot modify clinical notes", "Cannot override payments"],
  "kp_ids": ["kp:hospital:roles:patient"],
  "tools": ["rag.search"],
  "triggers": ["after_domain_detection"],
  "version": 1
}
```

#### API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/dda/detect` | POST | Detect domain + journey from brief |
| `/dda/prepare` | POST | Full L1 pipeline → `AgentKit` |
| `/dda/ontology` | GET | Get ontology for domain |
| `/sessions/{id}/preview-dda` | POST | Session-bound preview |

#### Data Flow

- **IN**: `BriefInput` (title, scope, constraints, domain_hint)
- **OUT**: `DomainPack` + `AgentKit` → used by RAG (L2) + Orchestrator (L3)

#### Acceptance Criteria (v1 — All Met)

- ✅ Hospital brief → 4 DDAs with personas, goals, guardrails, KP bindings
- ✅ School brief → 3 DDAs
- ✅ E-commerce brief → 3 DDAs
- ✅ Same input → identical output (determinism verified)
- ✅ All outputs include `version` field
- ✅ Trace events emitted for key decisions
- ✅ 20 unit + integration tests passing

---

### L2 — RAG Subsystem (Shared Retrieval) ✅ IMPLEMENTED

**Purpose**: Provide contextual knowledge to agents — requirements templates, domain samples, RE guidelines.

**Status**: ✅ **COMPLETE** (FAISS index, glossary, ingest pipeline, search endpoint)

**Implementation Details:**
- FAISS FlatIP index with sentence-transformers embeddings
- Domain-filtered semantic search
- Glossary-based query normalization  
- Manifest-tracked deterministic builds
- `/rag/search`, `/rag/glossary/{domain}`, `/rag/ready` endpoints operational

#### Document Ingestion

**Input Sources**:
- SRS templates
- RE guidelines
- Domain PDFs/notes (e.g., hospital SRS snippets, booking system examples)

**Chunking Strategy**:
- Per section or per logical block
- Maintain metadata (domain, doc, section)

#### Corpora

| File                 | Format                                                    |
|----------------------|-----------------------------------------------------------|
| `stories.jsonl`      | One complete story per line (id, title, domain, journey, persona, tags, body) |
| `domain-glossary.yaml` | Canonicals, synonyms, verbs, entities, stop_terms       |

#### Ingestor Pipeline

```
Normalize → Dedupe (SHA256) → Embed (sentence-transformers) → FAISS Index
```

**Artifacts produced**:
- `chunks.parquet` — metadata per story + embedding checksum
- `vectors.faiss` — FAISS index
- `manifest.json` — dataset stats, model/version, build params, determinism flag

#### Retriever Contract

**Endpoint**: `POST /rag/search`

Exposed as a **tool to agents** in MAF.

```json
{
  "query": "string",
  "k": 10,
  "filters": {
    "domain": "required",
    "journey": "optional",
    "persona": "optional",
    "tags": "optional"
  }
}
```

**Behavior**:
- Domain hard filter (mandatory)
- Cosine similarity, k=10 default
- Query normalization via glossary
- Optional MMR reranking for diversity

#### ContextPack Output

```json
{
  "chunks": [
    {
      "id": "chunk-123",
      "source": "hospital_srs.pdf",
      "text": "...",
      "score": 0.89
    }
  ]
}
```

#### Glossary Store

**Endpoint**: `GET /rag/glossary/:domain`

Returns canonicals, synonyms, normalization rules.

#### Data Flow

- **IN**: Documents, domain hints
- **OUT**: Context packs for SystemAnalyst and other agents

#### Performance Targets

| Metric | Target                          |
|--------|---------------------------------|
| p50    | ≤ 15 ms                         |
| p95    | ≤ 50 ms (FlatIP, ≤50k stories)  |

---

### L3 — Orchestration (MAF Workflow Runner) ✅ IMPLEMENTED MVP

**Purpose**: Turn a brief into a structured SRS bundle through a deterministic, replayable multi-agent pipeline.

**Status**: ✅ **MVP COMPLETE** (2-agent pipeline with real LLM integration)

**Current Implementation (December 2025):**
- SystemAnalystAgent: Brief → ContextPack (with RAG integration)
- BusinessAnalystAgent: ContextPack → User Stories
- Real Gemini 2.5 Flash API calls
- Deterministic configuration (temperature=0.0, seed=42)
- Trace event emission
- Background task execution
- SSE streaming

**Framework**: Microsoft Agentic Framework (MAF)
**Mode**: Sequential workflow (no parallel branching)

#### State Objects

| Object           | Description                                          |
|------------------|------------------------------------------------------|
| `context_pack`   | Inputs from L0/L1/L2: brief, DomainPack, DDAs, glossary, top-k RAG |
| `draft_set`      | Evolving artifacts: stories[], SRS sections, matrices |
| `ui_rules`       | UX constraints & patterns (from UIUX agent)          |
| `tech_spec`      | APIs, data models, sequence notes (from LeadDev)     |
| `quality_report` | Scores, violations, rationales                       |
| `gap_report`     | Missing NFRs, coverage holes, recommendations        |
| `final_set`      | Frozen exports (SRS, stories, trace, bundle manifest)|

#### Core Agents (MAF Agents)

Each agent has: a **role**, a **goal**, optional **tools** (RAG, validator), and a **strict JSON output schema**.

| Agent               | Status | Input                              | Output                                   |
|---------------------|--------|------------------------------------| -----------------------------------------|
| **SystemAnalystAgent** | ✅ Done (AF)  | brief, DDAs, domain             | ContextPack, refined requirement understanding |
| **BusinessAnalystAgent** | ✅ Done (AF)  | brief, DDAs, ContextPack      | User stories (title, description, persona, objective, flow, ACs), SRS skeleton |
| **UIUXAnalystAgent** | ✅ Done (AF)  | BA output, domain, DDAs           | Screen list, UI flows, UI-related ACs    |
| **LeadDeveloperAgent** | ✅ Done (AF)  | stories, UI flows, domain, tech stack | API endpoints, schemas (req/res), major components |
| **ValidatorAgent**  | ✅ Done (AF)  | stories, APIs, NFRs candidate      | Validated stories (INVEST-scored), quality issues, improvements |
| **GapFinderAgent**  | ✅ Done (AF)  | validated stories, domain, ContextPack | Missing flows, additional stories, edge cases |
| **GapApplyAgent**   | ✅ Done (AF)  | gap report                          | Patched story set with gap stories applied |

**Legend**: ✅ Done (AF) = implemented and running through AF ChatAgent

**Tools available to agents**: RAG retriever, quality checker, trace manager

#### Dynamic Agents (from DDA)

- Instantiated per detected role (e.g., `PatientAgent`, `ClerkAgent`, `DoctorAgent`, `StaffAgent`)
- Persona probes that challenge flows; add scenario-specific ACs

#### Workflow Graph

```
SystemAnalyst → BusinessAnalyst → UIUXAnalyst → LeadDeveloper → Validator → GapFinder → Composer
```

**With optional persona rounds**:
```
1) SA → 2) BA → Round-A (domain) → 3) UIUX → Round-B → 4) LeadDev → Round-C → 5) Validator → 6) Gap → 7) Composer
```

**Round Mechanics**:
- Round-A/B/C are persona injection points (0..N personas)
- Merge-and-rank: keep top-3 suggestions by coverage gain
- Early stop if no-delta in 2 consecutive rounds

#### L3 Deterministic Runner

Located at `workflows/l3_runner.py`:

1. Create agents in MAF with injections: `GeminiClient` instance, tools (RAG, validators, trace manager)
2. Define fixed workflow order
3. For each agent:
   - Build structured prompt
   - Call `llm_client.complete(...)`
   - Validate JSON output
   - Emit trace event
   - Pass output to next agent

#### Guards (Hard Limits)

| Guard                           | Value           |
|---------------------------------|-----------------|
| Max suggestions/agent/round     | ≤ 3             |
| Max ACs per story               | ≤ 6             |
| Max turns                       | ≤ 25            |
| Stop condition                  | No-delta × 2    |
| Temperature                     | 0.0–0.2         |
| top_p                           | ≤ 0.3           |
| Output format                   | JSON-only       |

#### Determinism

- Shared `SEED` across all agents
- Low temperature (0.0–0.2)
- Stable prompts & JSON schemas
- Ordered, fixed agent chain
- Same seed + inputs = same outputs
- All decisions logged as `TraceEvent` with rationale

#### Persona Rounds (A / B / C) — Sequencing Constraints

Persona rounds MUST follow deterministic merge rules:

| Rule | Description |
|------|-------------|
| Max suggestions | Each persona may add max 3 suggestions per round |
| Merge order | Sorted alphabetically by `persona_id` |
| Acceptance criteria | Suggestion accepted only if it improves INVEST score OR NFR coverage |
| Conflict resolution | If multiple suggestions conflict → keep highest `coverage_gain` |
| Logging | All merges must be logged as `TraceEvent` entries |

**Merge Priority Formula:**
```
priority = (invest_delta * 0.4) + (coverage_delta * 0.4) + (novelty_score * 0.2)
```

#### Orchestrator Failure Mode Table

| Failure | System Action |
|---------|---------------|
| Agent outputs invalid JSON | Retry once → If still invalid → Abort run with error envelope |
| RAG returns empty | Fallback to glossary store → Warn in trace |
| Persona produces >3 suggestions | Trim to 3 deterministically (by priority) |
| Validator score < threshold | Gap agent MUST add 1–3 remediation stories |
| Composer fails | Retry once → Fail and return partial bundle |
| Model timeout (>30s) | Retry with fallback model → Log warning |
| Total turns exceed 25 | Force early termination → Proceed to Compose |

---

### L4 — Quality & Governance ✅ COMPLETE

**Purpose**: Evaluate and enforce requirements quality with measurable signals.

**Status**: ✅ **COMPLETE** (integrated into MAF pipeline, Phase 5)

#### INVEST Checker

**Input**: User story
**Output**: Per-dimension score, overall status (OK/WARN)

#### Rule Engine — `/validate/requirements`

**Scoring Model (per story)**:

| Metric       | Scale | Description                                    |
|--------------|-------|------------------------------------------------|
| INVEST       | 0–6   | Independent, Negotiable, Valuable, Estimable, Small, Testable |
| ISO-29148    | 0–5   | Necessary, Unambiguous, Verifiable, Achievable, Traceable |
| Clarity      | 0–1   | Penalty for unresolved ambiguities             |
| Testability  | 0–1   | AC references measurable inputs/outputs        |

**Acceptance Guard**: Avg INVEST ≥ 4.3

#### Requirements Quality Rules

Checks for:
- Ambiguous words
- Missing actors
- Missing success conditions
- Contradictory acceptance criteria

**Ambiguity → SLA Replacement**:

| Vague Term         | Numeric SLA                                   |
|--------------------|-----------------------------------------------|
| "fast"             | API p95 ≤ 200 ms, p99 ≤ 400 ms                |
| "high availability"| SLO ≥ 99.9% monthly; MTTR ≤ 30 min            |
| "secure"           | OWASP Top-10 clear; TLS1.3; Argon2id          |
| "responsive UI"    | TTI ≤ 2.5 s; LCP ≤ 2.5 s                      |
| "scalable"         | 500 RPS sustained, 2× burst 5 min             |
| "accessible"       | WCAG 2.2 AA; contrast ≥ 4.5:1                 |

#### NFR Generator + Normalizer

Ensure coverage across:
- Performance
- Security
- Usability
- Reliability
- Maintainability
- Compliance

#### Duplicate Detector — `/validate/dedupe`

| Threshold | Classification |
|-----------|----------------|
| ≥ 0.90    | Candidate      |
| ≥ 0.93    | Strong         |

**Merge record**: `survivor_id`, `merged_ids[]`, `similarity_scores[]`, `provenance[]`

**Conflict Types**: Logical, Temporal, Numeric, Terminology

#### Coverage Auditor — `/validate/coverage`

**Dimensions**:
- Journey coverage (required stages per domain)
- Roles/Personas (must-cover interactions)
- NFR taxonomy (performance, security, reliability, etc.)
- Traceability (story ↔ AC ↔ API ↔ NFR links)

**Output**: `coverage_score` (0–1) per dimension, `gap_items[]`

#### Data Flow

- **IN**: Candidate stories, NFR suggestions, APIs
- **OUT**: Validated and scored items, quality annotations

---

### L5 — Artifact Composer (Output) 📦 ✅ COMPLETE

**Purpose**: Convert pipeline outputs (ContextPack, StorySet, QualityReport, GapReport, DomainPack) into finalized, deterministic engineering artifacts ready for hand-off to development teams.

**Status**: ✅ **IMPLEMENTED** (Phase 6 complete)

#### Implementation Snapshot

- **Module**: `apps/api/composer/`
- **Entry Point**: `compose_all(run_id, context_pack, story_set, quality_report, gap_report, domain_pack) → BundleArtifacts`
- **Determinism**: All generators use stable sorting (journey → title → id), fixed CSV headers, alphabetical resource ordering
- **API Exposure**:
  - `GET /download/{id}/info` — Returns artifact metadata and URLs
  - `GET /download/{id}/artifact/{name}` — Downloads individual artifact files
- **Testing**: 19 unit tests covering all artifact types

#### Artifacts Generated

| Artifact | Format | Description |
|----------|--------|-------------|
| `stories.json` | JSON | Canonical story export with v1 schema, deterministic ordering |
| `stories.md` | Markdown | Human-readable story document grouped by journey |
| `srs.md` | Markdown | IEEE-830 compliant SRS document |
| `traceability.csv` | CSV | Story ↔ Persona ↔ Journey ↔ NFR Tags ↔ AC matrix |
| `api_spec.md` | Markdown | Draft REST API specification inferred from stories |
| `quality.json` | JSON | L4 quality metrics and validation results |
| `trace.jsonl` | JSON Lines | Complete pipeline execution trace (1 event per line) |
| `manifest.json` | JSON | Artifact manifest with metadata, sizes, SHA-256 hashes |
| `bundle.zip` | ZIP | Complete archive of all artifacts + manifest |

#### SRS Document Structure (srs.md)

Generated SRS follows IEEE-830 / ISO-29148 structure:

**Section 1 — Introduction**
- Purpose
- Scope
- Definitions / Abbreviations

**Section 2 — Overall Description**
- User Classes & Personas
- System Goals
- Assumptions & Constraints

**Section 3 — Functional Requirements**
- Stories grouped by journey (deterministic ordering)
- Each story includes: FR-{id}, title, persona, description, acceptance criteria
- Journey subsections (3.1, 3.2, etc.)

**Section 4 — Quality Requirements**
- L4 quality summary (total stories, passed/warned/failed, average score)
- References to INVEST and ISO-29148 metrics

**Section 5 — Known Gaps**
- Reference to L4 Gap Report
- Coverage issues (missing journeys, roles, NFR categories)

**Section 6 — Appendix**
- Revision history
- Glossary (placeholder for future expansion)

#### Story Exports (stories.json + stories.md)

**stories.json**:
```json
{
  "version": "v1",
  "stories": [
    {
      "id": "story-001",
      "title": "Book appointment",
      "journey": "appointment booking",
      "persona": "Patient",
      "story": "As a Patient, I want to...",
      "objective": "Enable appointment scheduling",
      "flow": [...],
      "ac": [...],
      "tags": [...]
    }
  ]
}
```

**stories.md** — Grouped by journey with headers, tags, and formatted AC lists

#### Traceability Matrix (traceability.csv)

CSV with columns: `story_id, title, persona, journey, nfr_tags, acceptance_criteria`

- Stories sorted by ID for stability
- Multiple ACs joined with ` || ` delimiter
- NFR tags comma-separated
| 4       | External Interface Requirements (UI, API, HW, Comm)  |
| 5       | Nonfunctional Requirements (Perf, Security, etc.)    |
| 6       | Data Requirements (entities, schemas, retention)     |
| 7       | Quality & Verification (testability, traceability)   |

**Annexes**: Glossary, Standards & Policies, Change Log

#### Traceability Matrix — `/compose/traceability/:session_id`

**Outputs**: `traceability.csv`, `traceability.json`

**CSV Columns**:
```
story_id, ac_id, nfr_id, api_id, test_id, coverage_flag, notes
```

**Coverage flags**: `OK`, `MISSING_NFR`, `MISSING_API`, `MISSING_TEST`

#### Export Service — `/download/:session_id`

**Bundle Layout**:
```
/<project_slug>__<session_short>__v<bundle_version>/
  SRS.docx
  SRS.pdf
  stories.md
  stories.pdf
  stories.csv
  traceability.csv
  traceability.json
  quality_report.json
  gap_report.json
  trace.jsonl
  manifest.json
  checksums.txt
```

**Manifest Fields**:
- `session_id`, `bundle_version`, `created_at`, `timezone`
- Source fingerprints: `runner_seed`, `temperature`, `glossary_version`, `ontology_version`, `rules_version`
- Counts: stories, ac_total, nfrs, apis, tests
- File list with sizes & SHA-256
- `"deterministic": true`

**Output Formats**:
- JSON (source of truth)
- Later: docx/pdf exporter (optional extra component)

---

### L6 — Storage & Ops ✅ COMPLETE

**Purpose**: Persist and observe everything needed to replay and inspect runs.

**Status**: ✅ **COMPLETE** (Phases 1–7: DB, storage, FAISS packaging, observability, golden run)

**✅ Storage & Persistence (Phases 1–5):**
- PostgreSQL database via Supabase (connection pooler on port 6543)
- Supabase Storage for artifacts with signed URLs
- Core database tables: `sessions`, `runs`, `trace_events`, `artifacts`
- Phase 5 tables: `stories`, `nfrs`, `apis`, `quality_reports`, `gap_reports`
- Artifact persistence for 6 types: stories_md, srs_md, quality_json, gaps_json, trace_jsonl, bundle_zip
- Triple-write trace persistence: database + JSONL file + SSE stream
- Download endpoints with 1-hour signed URL expiry
- Storage adapter pattern with graceful degradation
- Bundle manifest + checksums for tamper-evident downloads
- **FAISS packaging with versioned indices and manifest pinning**
- `runs.rag_manifest_hash` column for exact replay
- `/rag/ready` returns loaded index identity
- `/version` endpoint with all component versions
- Alembic migrations applied (init_l6_schema, phase5 normalize, step4_rag_manifest_pinning)

**✅ Observability & Golden Run (Phases 6–7):**
- Structured logging middleware with JSON logs and correlation IDs (`observability/logging_middleware.py`)
- Metrics collector and `/metrics` endpoint (Prometheus format) (`observability/metrics.py`, `routers/health.py`)
- Health endpoints: `/live`, `/ready`, `/metrics/summary` (`observability/health.py`)
- Correlation header contract and enforcement (`observability/correlation.py`)
- Per-run stats persisted to `runs.stats_json` (`observability/run_stats.py`)
- Golden-run folder with frozen brief, config, and RAG pin (`apps/api/golden/*`)
- Golden baseline structure for manifest, checksums, trace sequence, and summary
- 28 golden-run acceptance tests (7A–7D) verifying RAG pin, trace ordering, artifact hashes, and content stability

For full L6 details see:
- `docs/layers/L6-STORAGE-OPS.md` — Layer 6 design
- `L6-IMPLEMENTATION-REPORT.md` — End-to-end implementation report
- `apps/api/golden/README.md` — Golden-run acceptance guide

#### Postgres Schema

| Table             | Key Columns                                              |
|-------------------|----------------------------------------------------------|
| `sessions`        | session_id PK, status, seed, temp, domain, journey       |
| `runs`            | run_id PK, session_id FK, status, started_at, completed_at |
| `artifacts`       | artifact_id PK, run_id FK, type, content JSONB, checksum |
| `stories`         | story_id PK, session_id FK, journey, persona, title, ac JSONB |
| `nfrs`            | nfr_id PK, session_id FK, class, text, sla JSONB         |
| `apis`            | api_id PK, session_id FK, method, path, io_schema JSONB  |
| `quality_reports` | id PK, session_id FK, averages JSONB, per_story JSONB    |
| `gap_reports`     | id PK, session_id FK, items JSONB, coverage JSONB        |
| `trace_events`    | event_id PK, session_id FK, turn, agent, tool_calls JSONB|
| `ddas`            | dda_id PK, session_id FK, role, persona, capabilities JSONB |
| `domain_models`   | id PK, session_id FK, domain_name, roles JSONB, flows JSONB |

**Conventions**:
- Soft-delete via `deleted_at`
- `version` column for optimistic concurrency
- Foreign keys with `ON DELETE RESTRICT`
- `created_at`, `updated_at` timestamps on all tables

#### FAISS Store ✅ IMPLEMENTED

**Layout**:
```
rag/build/
├── manifest.json          # Legacy (backward compatible)
├── chunks.parquet
├── vectors.faiss
│
└── hospital/              # Versioned structure
    └── 1.0.0/             # glossary_version
        └── 20260127-223309/   # index_version (timestamp)
            ├── vectors.faiss
            ├── meta.parquet
            ├── manifest.json
            └── manifest.sha256
```

**Pin Policy**: 
- `runs.rag_manifest_hash` stores SHA-256 of manifest used
- Loader verifies integrity before loading pinned version
- `RagIndexLoader(pinned_manifest_hash="...")` for exact replay
- `/version` endpoint reports current loaded manifest hash

#### Object Storage

**Per-session**:
```
/bundles/<session_short>/
  stories.md, stories.pdf, stories.csv
  SRS.docx, SRS.pdf
  traceability.csv, traceability.json
  quality_report.json, gap_report.json
  trace.jsonl
  manifest.json, checksums.txt
```

**Immutability**: Never overwrite; new exports get incremented `bundle_version`.

#### Config (.env)

| Category    | Keys                                              |
|-------------|---------------------------------------------------|
| **Provider**| `PROVIDER_DEFAULT`, `MODEL_DEFAULT`               |
| **API Keys**| `GEMINI_API_KEY`, `OPENAI_API_KEY`, `DEEPSEEK_API_KEY` |
| **LLM**     | `LLM_TEMPERATURE_DEFAULT`, `LLM_SEED_DEFAULT`, `TOP_P_DEFAULT` |
| **RAG**     | `EMBED_MODEL`, `K_DEFAULT`, `DOMAIN_HARD_FILTER`  |
| **Thresholds** | INVEST min, dedupe (0.90/0.93), quality freeze |
| **Paths**   | `DATABASE_URL`, `OBJECT_STORAGE_BUCKET`, `FAISS_ROOT` |
| **Security**| `JWT_SECRET`, token TTL, allowed origins          |

**Full .env Example:**

```bash
# Model Provider (default: gemini)
PROVIDER_DEFAULT=gemini
MODEL_DEFAULT=gemini-2.0-flash

# API Keys
GEMINI_API_KEY=AIza...
OPENAI_API_KEY=sk-...          # optional
DEEPSEEK_API_KEY=...           # optional

# Determinism
LLM_TEMPERATURE_DEFAULT=0.0
LLM_SEED_DEFAULT=42
TOP_P_DEFAULT=0.3

# RAG
EMBED_MODEL=all-MiniLM-L6-v2
K_DEFAULT=10
DOMAIN_HARD_FILTER=true

# Database
DATABASE_URL=postgresql://user:pass@localhost:5432/aimares

# Security
JWT_SECRET=your-secret-key
```

#### Auth & Audit

**JWT Demo Roles**: `patient`, `clerk`, `doctor`, `admin`

**Audit Log** (write-only):
- who (sub), role, when, endpoint, verb, session_id, status, ip
- Log mutating endpoints and bundle downloads

#### Observability

**Metrics** (via `/metrics`):
- Request count, p50/p95 latency by endpoint
- Tokens (est.) per agent class
- Quality: avg INVEST, ISO score, coverage score
- Runs: total turns, tool calls per agent, early-stop rate
- RAG: search p95, cache hit ratio

**Health Checks**:
- `/ready` — DB + FAISS + object storage reachable
- `/live` — basic process liveness
- `/version` — git sha, rules_version, glossary_version

---

## LLM Client Abstraction (Model Layer)

To keep the system **provider-agnostic**, we use a `ModelClient` abstraction that can work with multiple LLM providers.

### Directory Structure

```
orchestrator/
  model_client/
    __init__.py
    base.py              # ModelClient interface
    gemini_client.py     # GeminiClient (default)
    openai_client.py     # OpenAIClient (optional)
    deepseek_client.py   # DeepSeekClient (optional)
    router.py            # Provider selection logic
```

### ModelClient Interface

```python
class ModelClient(ABC):
    @abstractmethod
    def generate(
        self,
        prompt: str,
        *,
        model_id: str = None,
        temperature: float = 0.0,
        max_tokens: int = 4096,
        json_mode: bool = True,
        seed: int = None
    ) -> ModelResponse:
        """Generate completion with optional JSON schema enforcement"""
        pass
```

### Provider Implementations

#### GeminiClient (Default)

```python
class GeminiClient(ModelClient):
    """
    Default provider for AIMARES.
    Uses Google Generative AI / Vertex AI HTTP API.
    """
    # Default model: gemini-2.0-flash
    # Auth: GEMINI_API_KEY or GOOGLE_API_KEY
```

#### OpenAIClient (Optional)

```python
class OpenAIClient(ModelClient):
    """
    Optional provider for OpenAI models.
    """
    # Models: gpt-4.1-mini, gpt-4-turbo, etc.
    # Auth: OPENAI_API_KEY
```

#### DeepSeekClient (Optional)

```python
class DeepSeekClient(ModelClient):
    """
    Optional provider for DeepSeek models.
    """
    # Models: deepseek-chat, deepseek-reasoner
    # Auth: DEEPSEEK_API_KEY
```

### Provider Selection Logic

At runtime, the system selects a provider:

```python
def get_model_client(provider: str = None, model_id: str = None) -> ModelClient:
    """
    1. If request specifies provider + model_id → use that
    2. Else → use defaults from config:
       - provider = "gemini"
       - model_id = "gemini-2.0-flash"
    """
```

### Supported Providers & Models

| Provider   | Models                        | Status   |
|------------|-------------------------------|----------|
| `gemini`   | `gemini-2.0-flash` (default)  | ✅ Active |
| `openai`   | `gpt-4.1-mini`, `gpt-4-turbo` | 🔲 Future |
| `deepseek` | `deepseek-chat`, `deepseek-reasoner` | 🔲 Future |

> **Note**: For the FYP demo, only **Gemini 2.0 Flash** is actually used in code. OpenAI/DeepSeek remain future extensions.

### Central Configuration

All model settings are centralized in `config.py` and environment variables:

```python
# config.py
PROVIDER_DEFAULT = os.getenv("PROVIDER_DEFAULT", "gemini")
MODEL_DEFAULT = os.getenv("MODEL_DEFAULT", "gemini-2.0-flash")
LLM_TEMPERATURE_DEFAULT = float(os.getenv("LLM_TEMPERATURE_DEFAULT", "0.0"))
LLM_SEED_DEFAULT = int(os.getenv("LLM_SEED_DEFAULT", "42"))
TOP_P_DEFAULT = float(os.getenv("TOP_P_DEFAULT", "0.3"))
```

### Environment Variables

```bash
# Provider & Model Selection
PROVIDER_DEFAULT=gemini
MODEL_DEFAULT=gemini-2.0-flash

# API Keys
GEMINI_API_KEY=your-gemini-key        # or GOOGLE_API_KEY
OPENAI_API_KEY=your-openai-key        # optional
DEEPSEEK_API_KEY=your-deepseek-key    # optional

# Determinism Settings
LLM_TEMPERATURE_DEFAULT=0.0
LLM_SEED_DEFAULT=42
TOP_P_DEFAULT=0.3
```

**Key Principle**: Changing the default from Gemini to OpenAI/DeepSeek is done in config only, without touching L3 orchestration logic.

---

## MAF Mapping

### Agents

**Core**:
- `SystemAnalystAgent`, `BusinessAnalystAgent`, `UIUXAnalystAgent`
- `LeadDeveloperAgent`, `ValidatorAgent`, `GapFinderAgent`, `ComposerAgent`

**Dynamic** (instantiated from DDA):
- `PatientAgent`, `ClerkAgent`, `DoctorAgent`, `StaffAgent`

### Tools (MAF HTTP)

| Tool                    | Purpose                              | Status |
|-------------------------|--------------------------------------|--------|
| `dda.detect`            | Domain detection                     | ✅ L1  |
| `dda.ontology`          | Ontology retrieval                   | ✅ L1  |
| `dda.prepare`           | Prepare agent configs                | ✅ L1  |
| `dda.kp`                | Knowledge pack retrieval             | ✅ L1  |
| `rag.search`            | Vector similarity search             | 🔲 L2  |
| `rag.glossary`          | Domain glossary lookup               | 🔲 L2  |
| `validate.requirements` | INVEST/ISO scoring                   | 🔲 L4  |
| `validate.dedupe`       | Duplicate detection                  | 🔲 L4  |
| `validate.coverage`     | Coverage audit                       | 🔲 L4  |
| `compose.stories`       | Stories booklet generation           | 🔲 L5  |
| `compose.srs`           | SRS document generation              | 🔲 L5  |
| `compose.traceability`  | Traceability matrix generation       | 🔲 L5  |
| `download.bundle`       | Export bundle creation               | 🔲 L5  |

### Workflow Graph

```
┌─────┐   ┌─────┐   ┌─────────┐   ┌──────┐   ┌─────────┐   ┌─────────┐
│ 1.SA│──▶│ 2.BA│──▶│Round-A  │──▶│3.UIUX│──▶│ Round-B │──▶│4.LeadDev│
└─────┘   └─────┘   │(domain) │   └──────┘   │(personas)│   └─────────┘
                    └─────────┘              └─────────┘        │
                                                                ▼
┌─────────┐   ┌──────┐   ┌───────────┐   ┌─────────┐       ┌─────────┐
│ Compose │◀──│ 6.Gap│◀──│5.Validator│◀──│ Round-C │◀──────│         │
└─────────┘   └──────┘   └───────────┘   │(feasibility)    └─────────┘
                                         └─────────┘
```

**Guards**:
- Max suggestions/agent/round: ≤ 3
- Max ACs/story: ≤ 6
- Stop if ≤ 25 turns OR no actionable deltas
- Validator score ≥ threshold before freeze

---

## Runtime Sequence

### Happy Path

```
1. UI posts brief ──────────────────▶ POST /sessions
                                            │
2. DDA Pipeline                             ▼
   ├─ POST /dda/detect ─────────────▶ {domain, confidence}
   ├─ GET  /dda/ontology ───────────▶ {entities, journeys, roles}
   └─ POST /dda/prepare ────────────▶ AgentConfig[]
                                            │
3. POST /crew/run (MAF workflow)            ▼
   ├─ SystemAnalyst ────▶ /rag/search ──▶ Context Pack (10–15 stories)
   ├─ BusinessAnalyst ──────────────────▶ Draft Stories + SRS skeleton
   ├─ Round-A ──────────────────────────▶ Domain agents add constraints
   ├─ UIUX ─────────────────────────────▶ Interface-level AC + WCAG
   ├─ Round-B ──────────────────────────▶ Domain agents (UX suggestions)
   ├─ LeadDev ──────────────────────────▶ APIs/schemas/latency/audit
   ├─ Round-C ──────────────────────────▶ Domain agents (feasibility)
   ├─ Validator ────▶ /validate/* ──────▶ Scores + SLA fixes
   └─ Gap ──────────────────────────────▶ Add/merge stories
                                            │
4. Composer                                 ▼
   ├─ POST /compose/stories ────────────▶ stories.md/pdf/csv
   ├─ POST /compose/srs ────────────────▶ SRS.docx/pdf
   └─ GET  /compose/traceability/:id ───▶ traceability.csv/json
                                            │
5. Export                                   ▼
   └─ GET /download/:session_id ────────▶ BundleLinks + ZIP
```

---

## Request Lifecycle

### End-to-End Flow (Detailed)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ 1. BRIEF SUBMISSION (L0)                                                    │
│    User fills brief form in Next.js UI                                      │
│    UI calls POST /runs with payload                                         │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ 2. RUN INITIALIZATION (L0 → L6)                                             │
│    FastAPI: validates request, creates session_id + run_id                  │
│    Stores run record in DB, triggers L3 runner                              │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ 3. DOMAIN & DDA ANALYSIS (L1)                                               │
│    DomainParser + DDABuilder run                                            │
│    Domain model & DDA set produced                                          │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ 4. CONTEXT RETRIEVAL (L2)                                                   │
│    SystemAnalyst queries RAG                                                │
│    ContextPack prepared with relevant chunks                                │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ 5. MULTI-AGENT RE PIPELINE (L3)                                             │
│    Agents run in strict order (SA → BA → UIUX → LeadDev → Val → Gap → Comp) │
│    Each agent:                                                              │
│      - Calls ModelClient (Gemini by default, provider-agnostic)             │
│      - Emits trace events                                                   │
│      - Produces structured JSON                                             │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ 6. QUALITY CHECKS (L4)                                                      │
│    INVEST & quality rules applied                                           │
│    Issues/warnings attached to stories                                      │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ 7. ARTIFACT COMPOSITION (L5)                                                │
│    ComposerAgent builds SRSBundle, StorySet, Traceability                   │
│    Checksum + version assigned                                              │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ 8. PERSISTENCE (L6)                                                         │
│    Artifacts and traces stored in DB                                        │
│    Run marked as completed or failed                                        │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ 9. RESULT DELIVERY (L0)                                                     │
│    UI subscribes to /runs/{run_id}/trace for live events                    │
│    Fetches /runs/{run_id} when complete                                     │
│    Displays bundle + allows downloads                                       │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Data Contracts

> Canonical JSON schemas used across L0–L6. These are the **source of truth** for all layers.

### AgentConfig (v1)

```json
{
  "id": "patient-agent",
  "role": "Patient",
  "goals": [
    "Represent patient perspective in registration and appointment flows",
    "Flag missing patient-facing steps or unclear messages"
  ],
  "guardrails": [
    "Do not propose technical implementation details",
    "Only suggest changes that improve patient clarity or safety"
  ],
  "kp_ids": ["kp-hospital-registration", "kp-patient-portal"],
  "tools": ["rag.search", "rag.glossary"],
  "triggers": [
    "journey == 'registration'",
    "persona == 'patient'"
  ]
}
```

### Story (v1)

```json
{
  "id": "story-001",
  "journey": "registration",
  "persona": "patient",
  "title": "Patient uploads medical documents during registration",
  "story": "As a patient, I want to upload my medical documents during registration so that the doctor can review my history before the appointment.",
  "objective": "Enable patients to attach relevant documents at the time of registration.",
  "flow": [
    "Patient opens the registration form.",
    "Patient fills in required personal details.",
    "Patient clicks on 'Upload documents'.",
    "System allows selecting one or more files.",
    "System validates file type and size.",
    "If validation passes, files are attached to the registration submission.",
    "Patient submits the registration form."
  ],
  "ac": [
    "Patient can upload at least one document during registration.",
    "Allowed file types: pdf, jpg, png.",
    "Maximum file size per file is 5 MB.",
    "If file is invalid, a clear error message is shown and the file is not attached.",
    "On successful submission, uploaded documents are stored and linked to the patient record."
  ],
  "tags": ["registration", "upload", "documents"],
  "links": {
    "api_ids": ["api-upload-documents"],
    "nfr_ids": ["nfr-upload-performance"],
    "test_ids": ["test-case-REG-UPLOAD-001"]
  },
  "linked_nfr_ids": ["nfr-upload-performance", "nfr-upload-security"]
}
```

### NFR (v1)

**Performance Example:**

```json
{
  "id": "nfr-upload-performance",
  "category": "performance",
  "text": "The system shall complete 95% of document uploads of up to 5 MB within 3 seconds over a standard broadband connection.",
  "metric": "p95_upload_time_ms <= 3000"
}
```

**Security Example:**

```json
{
  "id": "nfr-upload-security",
  "category": "security",
  "text": "Uploaded medical documents shall be encrypted at rest and in transit.",
  "metric": "storage_encryption == 'AES-256' AND transport_tls_version >= 1.2"
}
```

### API (v1)

```json
{
  "method": "POST",
  "path": "/api/v1/patients/{patient_id}/documents",
  "req_schema": {
    "type": "object",
    "required": ["patient_id", "files"],
    "properties": {
      "patient_id": { "type": "string" },
      "files": {
        "type": "array",
        "items": {
          "type": "object",
          "required": ["filename", "content_type", "size_bytes"],
          "properties": {
            "filename": { "type": "string" },
            "content_type": { "type": "string" },
            "size_bytes": { "type": "integer" },
            "checksum": { "type": "string" }
          }
        }
      }
    }
  },
  "res_schema": {
    "type": "object",
    "required": ["ok", "uploaded"],
    "properties": {
      "ok": { "type": "boolean" },
      "uploaded": {
        "type": "array",
        "items": {
          "type": "object",
          "required": ["document_id", "filename", "url"],
          "properties": {
            "document_id": { "type": "string" },
            "filename": { "type": "string" },
            "url": { "type": "string" }
          }
        }
      },
      "error": {
        "type": "object",
        "properties": {
          "code": { "type": "string" },
          "message": { "type": "string" }
        }
      }
    }
  },
  "latency_p95_ms": 2500,
  "auth": {
    "required": true,
    "scheme": "BearerJWT",
    "roles": ["doctor", "nurse", "admin"]
  },
  "audit": {
    "enabled": true,
    "pii": true,
    "fields": ["patient_id", "document_id", "actor_id", "ip_address", "timestamp"]
  }
}
```

### QualityReport (v1)

```json
{
  "scores": {
    "invest": 0.87,
    "ambiguity": 0.92,
    "consistency": 0.9,
    "nfr_coverage": 0.78
  },
  "global": "Stories mostly meet INVEST, with some duplication and minor ambiguity in error messages.",
  "recommendations": [
    "Split story-001 into separate stories for upload during registration vs upload from profile.",
    "Clarify error messages for invalid file type in story-001 acceptance criteria."
  ]
}
```

### GapReport (v1)

```json
{
  "new_stories": [
    {
      "id": "story-002",
      "journey": "registration",
      "persona": "admin",
      "title": "Admin views audit log of document uploads",
      "story": "As an admin, I want to view an audit log of document uploads so that I can investigate security incidents.",
      "objective": "Provide traceability for document uploads.",
      "flow": [],
      "ac": [],
      "tags": ["audit", "security"],
      "links": {},
      "linked_nfr_ids": ["nfr-upload-security"]
    }
  ],
  "duplicates_merged": [
    {
      "kept_story_id": "story-001",
      "merged_story_ids": ["story-001-dup-1", "story-001-dup-2"]
    }
  ],
  "coverage": {
    "journeys": {
      "registration": {
        "expected": 5,
        "actual": 4,
        "missing": ["cancel-registration"]
      }
    },
    "personas": {
      "patient": { "covered": true },
      "doctor": { "covered": false }
    }
  }
}
```

### TraceEvent (v1)

```json
{
  "ts": "2025-12-04T19:10:23.456Z",
  "from": "BusinessAnalyst",
  "act": "story-refinement",
  "summary": "Refined initial upload story and linked performance/security NFRs.",
  "refs": [
    { "type": "story", "id": "story-001" },
    { "type": "nfr", "id": "nfr-upload-performance" },
    { "type": "nfr", "id": "nfr-upload-security" }
  ]
}
```

> **Note**: Internal DB fields (e.g., `session_id`, `idx`, `created_at`) are added at persistence layer but not part of the cross-layer contract.

### How Contracts Flow Through the System

| Endpoint | Produces |
|----------|----------|
| `/crew/run` | `Story[]`, `NFR[]`, `API[]`, `QualityReport`, `GapReport`, `TraceEvent[]` |
| `/compose/stories` | Reads `Story[]`, `NFR[]`, `API[]` |
| `/compose/traceability` | Reads `Story[]`, `NFR[]`, `API[]`, `GapReport` |
| `/trace/*` | Streams/returns `TraceEvent[]` |

### SRS

```typescript
{
  sections: {
    introduction: object;
    overall_description: object;
    system_features: object;
    external_interfaces: object;
    nonfunctional_requirements: object;
    data_requirements: object;
    quality_verification: object;
  };
  appendices: {
    glossary: object;
    standards: string[];
  };
}
```

### SRSBundle (Final Output)

```typescript
{
  id: string;              // "bundle-uuid"
  version: number;
  checksum: string;        // "sha256..."
  domain: string;          // "Hospital Management"
  stories: Story[];
  nfrs: NFR[];
  apis: API[];
  ui_screens: UIScreen[];
  traceability: TraceLink[];
}
```

### UIScreen

```typescript
{
  id: string;
  name: string;
  description: string;
  flows: string[];
  linked_story_ids: string[];
}
```

### TraceEvent

```typescript
{
  ts: string;           // ISO timestamp
  from: string;         // agent id
  act: string;          // action type
  summary: string;
  refs: string[];       // referenced IDs
}
```

---

## Tech Stack & Guardrails

### Technology Stack Summary

| Layer           | Technology                                          |
|-----------------|-----------------------------------------------------|
| **Frontend**    | Next.js (React + TypeScript), TailwindCSS, SSE/WebSocket |
| **Backend**     | FastAPI (Python), Pydantic models, Uvicorn          |
| **Orchestrator**| Python, Microsoft Agentic Framework (MAF)           |
| **Model Layer** | Provider-agnostic `ModelClient` (Gemini default, OpenAI/DeepSeek optional) |
| **RAG**         | FAISS vector store, sentence-transformers (abstracted) |
| **Storage**     | PostgreSQL, Optional object storage, Docker         |

### Model Configuration

| Parameter     | Default Value                  | Description                    |
|---------------|--------------------------------|--------------------------------|
| `provider`    | `gemini`                       | LLM provider                   |
| `model_id`    | `gemini-2.0-flash`             | Specific model to use          |
| `temperature` | `0.0`                          | Deterministic output           |
| `seed`        | `42`                           | Reproducible randomness        |
| `top_p`       | `0.3`                          | Nucleus sampling               |
| `json_mode`   | `true`                         | Force JSON responses           |

### Supported Providers

| Provider   | Default Model        | Auth Key           | Status   |
|------------|----------------------|--------------------|----------|
| `gemini`   | `gemini-2.0-flash`   | `GEMINI_API_KEY`   | ✅ Active |
| `openai`   | `gpt-4.1-mini`       | `OPENAI_API_KEY`   | 🔲 Future |
| `deepseek` | `deepseek-chat`      | `DEEPSEEK_API_KEY` | 🔲 Future |

**Architecture Principle**: LLM is abstracted behind `ModelClient` interface — switching providers requires only config changes, not code changes.

### RAG Configuration

| Parameter       | Value                              |
|-----------------|------------------------------------|
| Embedding model | sentence-transformers (e.g., all-MiniLM-L6-v2) |
| Chunk strategy  | One story per chunk                |
| k (default)     | 10                                 |
| Similarity      | Cosine                             |

### Determinism Rules

- Shared `SEED` across all operations
- Fixed workflow order
- Suggestion caps per agent/round
- AC cap (≤ 6)
- Golden-session regression tests
- Low temperature (0.0–0.2)
- Stable prompts & JSON schemas

### Performance Targets

| Metric              | Target                          |
|---------------------|---------------------------------|
| RAG search p95      | < 50 ms (local CPU)             |
| `/runs` latency     | < ~40 s for 10–12 stories       |
| Quality threshold   | avg ≥ 0.82, no dimension < 0.75 |

### Security

- Demo JWT roles (patient/clerk/doctor/admin)
- Audit every mutating call
- No PHI/PII in corpus
- TLS 1.3 in transit
- Encryption at rest (DB, object store)

---

## Cross-Cutting Concerns

### Model Router

- Selects provider + model based on request or config defaults
- Routes to `cheap` (drafting: gemini-2.0-flash) or `review` (validation) model
- Logs tokens & latency per call
- Circuit breaker: failover on 3× failures or 5xx spike
- Falls back to alternative provider if primary unavailable

### Prompt Library

Location: `/prompts/*`

Per agent:
- JSON schema for expected output
- Guardrails (do/don't)
- Few-shot examples tied to ontology version
- `CHANGELOG.md` (versioned)

### Golden Session

- Fixed hospital brief with expected artifacts
- Tolerances: score drift ≤ 0.05, story IDs exact match
- Run in CI on every change to contracts, prompts, thresholds, FAISS

---

## Extensibility Points

### Add New Model Providers

Implement a new `ModelClient` subclass:

```python
class AnthropicClient(ModelClient):
    def generate(
        self,
        prompt: str,
        *,
        model_id: str = "claude-3-sonnet",
        temperature: float = 0.0,
        max_tokens: int = 4096,
        json_mode: bool = True,
        seed: int = None
    ) -> ModelResponse:
        # Anthropic Claude implementation
        pass
```

Then register in `config.py`:

```python
SUPPORTED_PROVIDERS = {
    "gemini": GeminiClient,
    "openai": OpenAIClient,
    "deepseek": DeepSeekClient,
    "anthropic": AnthropicClient,  # New!
}
```

### Add More Agents

Add specialized agents to the pipeline:
- `TesterAgent` — generate test cases from stories
- `SecurityAnalystAgent` — security-focused NFR analysis
- `PerformanceAnalystAgent` — latency/throughput requirements

### Add More Domain Packs

Expand RAG knowledge base:
- New domain documents for different industries
- Domain-specific SRS templates
- Industry standards and regulations

### Integrations

- Export stories to **Jira** or similar tools
- Export APIs as **OpenAPI spec**
- Export to **Confluence** for documentation
- CI/CD integration for automated validation

---

## MVP Scope (Hospital v1)

### Scope

| Dimension | Value                                |
|-----------|--------------------------------------|
| Journeys  | OPD + Labs                           |
| Stories   | 8–12                                 |
| Roles     | Patient, Clerk, Doctor, Staff        |
| Rounds    | 1–2 domain persona rounds            |

### RAG

- FAISS + all-MiniLM-L6-v2
- k=10, one story per chunk

### Runner

- MAF workflow
- temp 0.1–0.2
- Deterministic (fixed seed)

### Outputs

- SRS (docx/pdf)
- Stories booklet (md/pdf/csv)
- Traceability matrix (csv/json)
- Quality report (json)
- Trace log (jsonl)
- ZIP bundle with manifest

### Definition of Done

- Bundle deterministic
- INVEST avg ≥ 4.3
- Coverage gaps clearly enumerated
- Dashboards populated
- Golden session passes

---

## Definition of "Architecture Locked"

- Interfaces & routes are fixed
- Workflow graph & agent roster are fixed
- Data contracts are fixed
- Non-functional guardrails & acceptance targets are declared
- MAF is used only to implement the runner (L3); all other layers remain framework-agnostic

