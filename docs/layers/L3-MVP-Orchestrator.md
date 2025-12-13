Minimal Deterministic Orchestrator Plan (Version 0.1)

This document describes how to implement the minimal L3 orchestrator for AIMARES using existing L0 (UI + API), L1 (DDA), and L2 (RAG) work. It focuses on a simple, deterministic pipeline that turns a brief into user stories, with real trace events and RAG grounding.

1. Purpose & Goals 🎯

📌 Goal:
Implement a minimal but real L3 orchestrator that:

Takes a brief + domain detection + RAG context

Runs two core agents in sequence:

SystemAnalystAgent

BusinessAnalystAgent

Produces:

A ContextPack (system understanding)

A StorySet (list of user stories in canonical JSON shape)

Emits real trace events over existing SSE (/trace/{id}/stream).

This is MVP L3: no persona rounds, no full quality engine, no full SRS composer yet.

2. Scope & Non-Goals 📦
In Scope ✅

Minimal L3 state models (ContextPack, StorySet, RunConfig).

LLM client abstraction (ModelClient) wired to Gemini (deterministic).

Two L3 agents:

SystemAnalystAgent → builds context

BusinessAnalystAgent → generates stories (Story v1 contract)

A simple sequential runner:

brief → L1 (DDA) → L2 (RAG) → SA → BA → bundle-lite

Integration with:

/crew/run/{session_id} (start pipeline)

/trace/{id}/stream (stream orchestrator trace events)

In-memory result storage for runs (no DB yet).

Out of Scope (for this MVP) ❌

Persona-based dynamic agents from DDA (PatientAgent, DoctorAgent, etc.) participating as separate L3 steps.

Full Microsoft Agent Framework graph integration (we start with a simple Python runner; MAF can wrap this later).

Full L4 quality engine (INVEST scoring, coverage, dedupe).

Full L5 SRS composer (DOCX/Markdown bundle) — only a JSON bundle-lite is required.

L6 Postgres & Alembic migrations (still allowed later; for now, in-memory).

3. Current Dependencies & Preconditions 🔗

You already have:

L0: UI + API Gateway, sessions, runs stub, SSE streaming, download links.

L1: DDA subsystem with BriefInput, DomainPack, AgentConfig, AgentKit, POST /dda/prepare.

L2: RAG subsystem with:

stories.jsonl, domain-glossary.yaml

ingest.py → chunks.parquet, vectors.faiss, manifest.json

GET /rag/ready, /rag/glossary/{domain}, POST /rag/search.

RULES: Determinism, JSON-only output, stable contracts.

Assumption:
For MVP, L3 will live entirely inside apps/api, not as a separate service.

4. High-Level Minimal L3 Workflow 🔄
4.1 Logical Sequence

Input:

session_id (from L0)

BriefInput (title, scope, constraints, optional domain_hint)

L1 (DDA):

DomainPack + AgentKit from your existing /dda/prepare implementation.

L2 (RAG):

ContextHits via rag.search with:

query = brief.scope

filters.domain = domain_pack.domain

L3 Agents:

SystemAnalystAgent:

Input: brief + DomainPack + top-k RAG hits + AgentKit metadata

Output: ContextPack

BusinessAnalystAgent:

Input: ContextPack + DomainPack + AgentKit

Output: StorySet (canonical Story JSON objects)

Bundle-Lite:

Compose a small SRSBundleLite JSON containing:

domain

summary

stories[] (Story contract)

stats: story_count, persona_count, journeys_covered

Trace:

Each step emits TraceEvent objects to the trace stream.

5. Target Folder Structure 📁

Inside apps/api:

apps/api/orchestrator/

__init__.py

client.py → ModelClient (Gemini wrapper)

state.py → shared L3 state models

agents/

__init__.py

system_analyst.py

business_analyst.py

runner.py → run_brief_pipeline(...)

trace.py → helper to emit L3-specific trace events (or reuse existing)

No changes to L1/L2 modules, only imports.

6. Data Models for L3 🧱
6.1 RunConfig

Minimal config for L3 run, aligned with your API model provider fields.

provider: str (default "gemini")

model_id: str (default "gemini-2.0-flash")

temperature: float (0.0–0.2)

seed: int (42)

6.2 ContextPack (from SystemAnalystAgent)

Example shape:

{
  "domain": "Hospital Management",
  "main_goals": ["Streamline OPD appointments", "Ensure billing transparency"],
  "key_personas": ["Patient", "Doctor", "Clerk"],
  "core_journeys": ["opd", "labs", "billing"],
  "risks": ["double-booking", "billing disputes"],
  "assumptions": ["Patients have internet access"],
  "version": 1
}

6.3 StorySet (from BusinessAnalystAgent)

Contains array of Story objects (canonical v1 from RULES.md).

{
  "stories": [ { "...Story" } ],
  "version": 1
}

6.4 SrsBundleLite (returned by runner)

Minimal bundle:

{
  "domain": "Hospital Management",
  "summary": "MVP stories for OPD + labs + billing",
  "stats": {
    "story_count": 12,
    "personas": ["Patient", "Doctor", "Clerk"],
    "journeys": ["opd", "labs", "billing"]
  },
  "stories": [ { "...Story" } ],
  "version": 1
}

7. LLM Client (ModelClient) 🧠
7.1 Responsibilities

Provide a deterministic wrapper around Gemini calls:

Enforce temperature 0.0–0.2

Use seed from config

Provide JSON output only

Log model usage (model_id, elapsed time).

7.2 Minimal Interface
class ModelClient:
    def __init__(self, provider: str, model_id: str, temperature: float, seed: int):
        ...

    async def complete_json(self, *, system_prompt: str, user_prompt: str, schema: dict) -> dict:
        """
        Call the underlying LLM and return parsed JSON validated against `schema`.
        """


schema can be a JSON schema built from Pydantic or manually defined.

This allows reuse between agents.

8. Agent Design 👥
8.1 SystemAnalystAgent

📌 Goal: Turn brief + RAG hits into a structured ContextPack.

Inputs:

BriefInput

DomainPack

AgentKit (list of DDA roles, goals)

RagHits[] (top-k chunks from /rag/search)

Steps:

Construct a prompt that:

Explains the domain

Includes RAG snippets (short, as context)

Shows allowed JSON schema for ContextPack

Emphasizes determinism + JSON-only output (from RULES).

Call ModelClient.complete_json(...).

Validate response with Pydantic (ContextPackModel).

Emit TraceEvent:

agent = "SystemAnalyst"

type = "context_pack_generated"

payload = { "journeys": [...], "personas": [...], "rag_hits": k }

8.2 BusinessAnalystAgent

📌 Goal: Generate a small set of canonical user stories from context.

Inputs:

ContextPack

DomainPack

AgentKit (personas, goals, guardrails)

(Optionally) RAG hits again for refinement.

Steps:

Build prompt using:

Domain: hospital/school/ecommerce

Personas & roles from AgentKit

ContextPack goals, journeys, risks

Story JSON schema (from RULES + contracts).

Call ModelClient.complete_json(...).

Validate JSON into:

List[StoryModel] (Pydantic, following your Story v1 shape)

Emit trace:

agent = "BusinessAnalyst"

type = "stories_generated"

payload = { "story_count": n, "personas": [...], "journeys": [...] }

9. Runner: run_brief_pipeline 🏃
9.1 Signature

In apps/api/orchestrator/runner.py:

async def run_brief_pipeline(
    session_id: str,
    brief: BriefInput,
    config: RunConfig,
) -> SrsBundleLite:
    ...

9.2 Internal Steps

Emit trace: run_started with session_id.

Call L1 (internal function or import) to get DomainPack + AgentKit.

Or reuse dda.prepare logic directly.

Call L2 (rag.search) with:

query = brief.scope

filters.domain = domain_pack.domain

Call SystemAnalystAgent → ContextPack.

Call BusinessAnalystAgent → StorySet.

Build SrsBundleLite from StorySet + domain info.

Emit run_completed trace with stats.

Return bundle.

9.3 In-Memory Run Store

Create a simple in-memory dict in runner.py or state.py:

RUN_RESULTS: dict[str, SrsBundleLite] = {}
RUN_STATUS: dict[str, str] = {}  # "pending" | "running" | "completed" | "failed"


run_id can be "run-{session_id}" for MVP.

Later, move this into Postgres (L6).

10. API Integration 🌐
10.1 /crew/run/{session_id} (Start Run)

Update router in apps/api/routers/crew.py to:

Accept session_id.

Load BriefInput for that session (for now, you can store brief in memory or simple dict keyed by session_id).

Create RunConfig using defaults or request body.

Set RUN_STATUS[run_id] = "running".

Kick off run_brief_pipeline in background (FastAPI BackgroundTasks or asyncio.create_task).

Return:

{
  "ok": true,
  "data": {
    "run_id": "run-<session_id>",
    "session_id": "<session_id>",
    "status": "running"
  }
}

10.2 /trace/{id}/stream (SSE)

Instead of emitting fake steps, subscribe to real trace events produced by L3.

Simple approach:

Maintain per-run async queue (or list + polling) of trace events.

SSE generator yields events as they are appended.

When RUN_STATUS[run_id] becomes "completed" or "failed", close the stream gracefully.

Your existing L0 SSE implementation can be adapted to read from this L3 trace source.

11. Determinism & Guardrails 🧯

Follow RULES.md strictly for L3:

temperature in [0.0–0.2] (default 0.0).

seed = 42 (configurable but fixed per run).

JSON-only outputs from agents.

No persona rounds or loops in MVP:

Exactly 2 L3 agents in a fixed order (SA → BA).

Stable contracts:

Story shape exactly as v1 (no extra fields).

Error behavior:

If an agent outputs invalid JSON:

Retry once.

If still invalid, mark run failed, emit error trace, and return a standard error envelope via /sessions/{id} or /crew/run.

12. Testing Strategy 🧪
12.1 Unit Tests

test_system_analyst_agent.py

Given a fixed brief + fixed RAG hits mock → assert ContextPack schema & determinism (same output for identical seed).

test_business_analyst_agent.py

Given ContextPack + DomainPack mock → assert StorySet complies with Story contract and is deterministic (under same config).

12.2 Integration Tests

test_runner_flow.py

Mock ModelClient to return canned JSON (no real Gemini call).

Run run_brief_pipeline → assert:

domain copied correctly

story_count > 0

trace events emitted in correct order.

12.3 Golden Session Test (Extended)

Extend your existing golden session test idea:

Fix:

brief text

model config (provider/model/seed/temperature)

Run pipeline end-to-end.

Save:

Story list

Basic stats

Trace sequence

Compare future runs against this baseline (must match exactly or within defined tolerance).

13. Definition of Done ✅

L3-MVP is considered done when:

run_brief_pipeline can be called with a real brief and returns a Story-set bundle.

/crew/run/{session_id} actually triggers the L3 pipeline (not a stub).

/trace/{id}/stream shows real L3 events (SA + BA, start + end).

UI at /run/[id]:

Shows meaningful trace messages:
“[SystemAnalyst] Built context (journeys: opd, labs, billing)”
“[BusinessAnalyst] Generated 10 stories (personas: Patient, Doctor, Clerk)”

Rerunning with the same brief + config produces the same stories and trace (determinism proven).

Basic tests for L3 pass:

Unit tests for agents.

Integration test for runner.

No breaking changes to existing contracts (Story, TraceEvent, envelopes).

14. Future Extensions (After MVP) 🔮

Once this minimal L3 is stable:

Add persona rounds (A/B/C) where DDA agents propose additional stories.

Introduce ValidatorAgent for INVEST scoring (L4).

Add GapFinderAgent for coverage (L4).

Move composer logic into dedicated L5 module producing markdown + DOCX.

Persist runs, stories, and traces in Postgres (L6) instead of in-memory.

Wrap agents and runner into Microsoft Agent Framework for richer tooling.