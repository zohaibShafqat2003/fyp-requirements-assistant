
# Microsoft Agentic Framework Integration Plan (Full, end-to-end) ✅

This document defines an end-to-end plan to integrate **Microsoft Agentic Framework** (referred to as **AF**) into this repository’s existing **MAF-style deterministic pipeline** (our orchestrator remains **MAF**).

## 🎯 Goal

Integrate **AF** without losing:

- ✅ Deterministic workflow (outer graph)
- ✅ DB truth + checkpoints
- ✅ `trace.jsonl` + `manifest.json`/checksums
- ✅ Phase 10 verification + replay

---

## 0) Integration principles (lock these) 🔒

**LOCKED (2026-02-19):** Treat this section as non-negotiable. If any future implementation work appears to violate these constraints, stop and reconcile the design before proceeding.

### 📌 Non-negotiables

- ✅ `workflow.py` stays the boss (outer loop + guards + poison-pill)
- ✅ Agentic Framework runs inside nodes (inner loop: think → tool → observe)
- ✅ DB tables remain the source of truth (`RunDB`, checkpoints, artifacts)
- ✅ Bundle pipeline remains canonical (`manifest.json` + `checksums.txt` + `bundle.zip`)

### 📌 Naming rule

Keep project name **“MAF”** (your orchestrator). Call Microsoft framework **“AF”** internally to avoid confusion.

---

## 1) Phase A — Install + Skeleton Adapter (no behavior changes) 🧱

### ✅ Deliverables

- `apps/api/af/` module created (clean boundary)
- “hello agent” works but does not change the pipeline yet

### 📌 Tasks

#### ✅ A1) Add dependency + version pin

- Add **Agentic Framework** package (whatever exact package you’re using) to `requirements.txt` / `pyproject.toml`
- Pin version
- Add to `manifest.json`: `agent_framework_version`

#### ✅ A2) Create AF boundary folder

Create:

```
apps/api/af/
	__init__.py
	config.py
	runtime.py
	session.py
	middleware/
	tools/
	agents/
	checkpoints/
```

#### ✅ A3) Create AF runtime wrapper

`apps/api/af/runtime.py` must expose 3 minimal functions:

- `get_agent(name, tools, middleware, model_config)`
- `run_agent(agent, messages, context_items)`
- `extract_usage(result)` (tokens/latency if available)

#### ✅ A4) Add a smoke endpoint (optional)

- `/af/smoke` returns `"agent ok"` + tool schema list

### 📌 Exit criteria ✅

- AF installs + imports + runs one message successfully

---

## 2) Phase B — Tools Migration (`@ai_function`) (RAG first) 🧰

### 🎯 Why start with tools?

Tools are the safest upgrade and immediately improve:

- JSON correctness
- schema validation
- traceability (known args)

### ✅ Deliverables

- AF tool versions of existing tools
- tool allowlists per agent role

### 📌 Tasks

#### ✅ B1) Wrap existing tool logic (don’t rewrite)

Create:

- `apps/api/af/tools/rag_tools.py` → `rag_search(...)`
- `apps/api/af/tools/dda_tools.py` → `dda_prepare(...)`
- `apps/api/af/tools/validate_tools.py` → `validate_requirements(...)`
- `apps/api/af/tools/compose_tools.py` → `compose_bundle(...)`

#### ✅ B2) Tool policy allowlists (security)

Create `apps/api/af/tools/policies.py` with allowlists:

- SystemAnalyst: `rag_search`, `glossary`
- BusinessAnalyst: `rag_search`, `validate_ac`
- UIUX: `rag_search`
- LeadDev: `rag_search`
- Validator: `rag_search`, `validate_*`
- GapAgent: `rag_search`, `apply_patch`

#### ✅ B3) Tool result hashing into trace

After any tool returns, log:

- `args_sha256`
- `result_sha256`
- `output_summary`

### 📌 Exit criteria ✅

- Existing workflow nodes can call AF tools (even before AF agents)

---

## 3) Phase C — Middleware (Quality Gates + Metrics) 🧽📊

### 🎯 Goal

Enforce quality before artifacts are persisted.

### ✅ Deliverables

- Middleware runs for every agent call
- `TraceEvent` includes token usage, latency, quality violations

### 📌 Tasks

#### ✅ C1) Quality Scrubber middleware

Checks:

- vague words (`"fast"`, `"easy"`, `"user-friendly"`, `"optimize"`, `"etc."`)
- acceptance criteria count rules (≤ 6)
- story structure: role/goal/benefit
- forbidden patterns

Behavior modes:

- `QUALITY_MODE=block|rewrite|warn`

#### ✅ C2) Metrics middleware

Capture:

- `latency_ms`
- `tokens_in/out` (if provider exposes)

Attach to `TraceEvent` with stable schema.

#### ✅ C3) Middleware version pin

- Hash middleware file(s) → `middleware_version`
- Add to `manifest.json`

### 📌 Exit criteria ✅

- `trace.jsonl` contains `quality_gate_result` + usage per agent step

---

## 4) Phase D — Replace one agent with AF ChatAgent (safe pilot) 🧪

### 🎯 Goal

Prove real AF integration with minimal blast radius.

### ✅ Deliverables

- SystemAnalyst (or BusinessAnalyst) runs via AF ChatAgent inside workflow node
- Everything else remains unchanged

### 📌 Tasks

#### ✅ D1) Create agent wrapper

Create:

- `apps/api/af/agents/system_analyst.py`

Requirements:

- takes `ContextPack` + RAG hits
- emits the same structured output schema (unchanged contract)

#### ✅ D2) Plug into workflow node

In `workflow.py`, replace:

- `system_analyst.run(state)`

With:

- `af_agent_runner.run("system_analyst", state, allowlisted_tools)`

#### ✅ D3) Guarantee schema outputs

Enforce JSON-only output via:

- response schema validation (Pydantic)
- retry-on-parse-fail (max 2)
- trace parse errors

### 📌 Exit criteria ✅

- One node runs via AF and produces identical artifacts as before

---

## 5) Phase E — Migrate all agents to AF (full runtime swap) 🔁

### ✅ Deliverables

- All 5 core agents + gap agent run via AF
- Tool allowlists enforced
- Middleware applied to every agent

### 📌 Tasks

#### ✅ E1) Agent wrappers

Create:

- `apps/api/af/agents/business_analyst.py`
- `apps/api/af/agents/uiux_agent.py`
- `apps/api/af/agents/leaddev_agent.py`
- `apps/api/af/agents/validator_agent.py`
- `apps/api/af/agents/gap_agent.py`

#### ✅ E2) Standard input contract

Each wrapper takes:

- `RunState`
- `DomainPack`
- `ContextPack`
- RAG hits
- policy allowlist

And returns a validated result object.

#### ✅ E3) Thread/session integration

- Create/load AF session using `session_id`
- Store AF thread id in DB (if different)

### 📌 Exit criteria ✅

- Same `/maf/hello` endpoint generates full bundle using AF agents

---

## 6) Phase F — Checkpoint + Replay mapping (resilience upgrade) ♻️

### 🎯 Goal

Replay must not call LLM, and resume must work.

### ✅ Deliverables

- AF session id + checkpoint id stored alongside your checkpoint rows
- Replay endpoint composes from checkpoint without model calls

### 📌 Tasks

#### ✅ F1) Save AF checkpoint id at supersteps

After each node:

- persist your checkpoint
- persist AF checkpoint reference (if used)

#### ✅ F2) Implement “replay guard”

When `REPLAY_MODE=1`:

- block AF agent calls
- only run compose using stored artifacts/state

#### ✅ F3) Crash recovery

- Simulate crash mid-run
- Resume using last checkpoint

### 📌 Exit criteria ✅

- Replay test passes with model creds removed

---

## 7) Phase G — Phase 10 verification upgrades (prove it’s production-grade) ✅

### ✅ Deliverables

- parity, determinism, idempotency, resilience, replay tests still pass
- at least one “integration verifier” test downloads and verifies hashes

### 📌 Tasks

#### ✅ G1) Manifest completeness

- `run_config` must be non-null
- fail fast if `seed/temp/provider/model_id` not set
- add `agent_framework_version`, `middleware_version`

#### ✅ G2) “files[] vs checksums consistency rule”

- assert both lists match exactly (except `checksums.txt` excludes itself)

#### ✅ G3) Integration verifier test

Create `test_golden_run_integration.py`:

- call `/maf/hello`
- fetch download info
- download every file
- verify sha256 vs manifest + checksums

### 📌 Exit criteria ✅

- Phase 10 passes with AF enabled

---

## 8) Deployment plan (so it’s a real product) 🚀

### 📌 Environments

- ✅ Local dev: AF enabled with mock/recorded model
- ✅ Staging: AF enabled with real model
- ✅ Production: AF enabled, rate limits + audit logs

### 📌 Ops requirements

- env vars pinned into manifest: `model_id/provider/seed/temp`
- secrets never logged
- tool allowlist enforced server-side

---

## 9) Timeline-style checklist (fast execution) ✅

### 📌 Week/Chunk 1

- Phase A + B (install + tools)

### 📌 Week/Chunk 2

- Phase C + D (middleware + 1 agent pilot)

### 📌 Week/Chunk 3

- Phase E (all agents)

### 📌 Week/Chunk 4

- Phase F + G (checkpoint/replay + Phase 10 proof)

---

## 10) “Done” definition (what you can claim in viva) 🎤✅

You can confidently claim **“Microsoft Agentic Framework integrated”** when:

- Agents run through AF ChatAgent
- Tools are AF `@ai_function`
- Middleware enforces quality + logs metrics
- Sessions/checkpoints wired to DB truth
- Phase 10 verification passes end-to-end

