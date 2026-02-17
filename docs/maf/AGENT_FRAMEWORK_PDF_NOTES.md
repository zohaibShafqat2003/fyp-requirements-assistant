# Microsoft Agent Framework PDF — Notes & Repo Mapping

**Source**: `docs/maf/agent-framework.pdf` (extracted to `docs/maf/agent-framework.extracted.txt` locally)

This note captures the key concepts described in the PDF and how they map onto the implementation in this repo (Phases 0–3). It is intentionally practical: the goal is to identify what we already implemented, what is aligned, and what remains for Phase 4+.

---

## 1) What the PDF says MAF is (high-level)

From the extracted text:
- MAF is an open-source kit for **AI agents** and **multi-agent workflows** for **.NET and Python**.
- It merges/extends ideas from **Semantic Kernel** and **AutoGen**, adding new capabilities.
- Two primary capability categories:
  - **AI agents**: agentic loop (LLM → decide → tool/MCP calls → continue until task complete)
  - **Workflows**: **graph-based** execution connecting agents and functions, supporting **routing**, **nesting**, **checkpointing**, and request/response patterns (human-in-the-loop)
- Foundational building blocks referenced in the PDF:
  - **Model clients** (chat completions / responses)
  - **Agent thread** for state management
  - **Context providers** for memory
  - **Middleware** for intercepting agent actions
  - **MCP clients** for tool integration

---

## 2) Key PDF concepts that match what we built (Phase 0–3)

### A) Workflows as a graph + deterministic execution
The PDF explicitly positions workflows as graph-based, modular, and type-safe. Our Phase 3 “Hello World workflow” is a minimal, deterministic workflow:
- Two nodes (NodeA → NodeB)
- Explicit sequencing
- Deterministic state evolution

**Repo mapping**:
- Workflow definition and deterministic nodes: `apps/api/maf/workflow.py`
- Runner execution (resume-aware): `apps/api/maf/runner.py`

### B) Checkpointing + resumption
The PDF calls out checkpointing for long-running/human-in-the-loop scenarios.

**Repo mapping**:
- Postgres persistence for checkpoints: `apps/api/maf/state/checkpoints.py`
- DB migration already exists for `run_checkpoints`: `apps/api/alembic/versions/494c9713a428_add_run_checkpoints_table_for_maf_phase_.py`

### C) State management as a first-class concern
The PDF mentions an “agent thread for state management” and “context providers.” Our Phase 2 formalized a strict, deterministic state contract.

**Repo mapping**:
- Deterministic state + patching model: `apps/api/maf/state/contracts.py`, `apps/api/maf/state/patch.py`
- Canonical JSON + hashing (excluding timestamps/metrics): `apps/api/maf/state/canonical.py`, `apps/api/maf/state/hashing.py`

### D) Tracing/telemetry hooks
The PDF references enterprise-grade features (telemetry) inherited from SK lineage.

**Repo mapping**:
- Minimal step events used for UX compatibility: `apps/api/maf/trace/emit.py`

---

## 3) Concepts mentioned in the PDF that we have NOT implemented yet (Phase 4+ candidates)

### A) Tool integration via MCP
The PDF emphasizes “tools and MCP servers” as a core part of the agentic loop.

**Where we are now**:
- Phase 3 is “no LLM” and uses no tools.

**Likely next repo work** (Phase 4):
- Wrap existing internal capabilities as tools (DDA, RAG, Composer, validators)
- Add MCP client integration path if required by your viva/spec

### B) Agent thread + context providers (memory)
The PDF describes a “thread” abstraction and context providers (memory).

**Where we are now**:
- We have RunState (global run state) and checkpoints.

**Likely next repo work**:
- Introduce an `agent_messages` store (thread history) and a way to load/append messages deterministically
- Define a minimal “thread contract” for messages separate from RunState (so the workflow can be resumed with correct conversational context)

### C) Middleware
PDF calls out middleware to intercept agent actions.

**Where we are now**:
- We emit step events and have clear runner boundaries, but no middleware chain.

**Likely next repo work**:
- Middleware for logging/trace enrichment
- Policy enforcement (redactions, allowlists for tools)

### D) Type-based routing, nesting, concurrency
PDF lists advanced workflow features.

**Where we are now**:
- Minimal linear workflow and explicit resume.

**Likely next repo work**:
- Add guarded routing or conditional edges
- Potential nested subworkflow execution
- Concurrency only if required by your spec (otherwise avoid complexity)

---

## 4) Concrete “Phase 4+” checklist (practical)

If we follow the PDF emphasis, the next incremental steps that fit your current architecture are:

1. **Tool wrappers**: expose existing domain/RAG/composer calls behind a tool interface (and keep deterministic I/O)
2. **Thread store**: add `agent_messages` DB table + a small module to append/load messages for a run
3. **Middleware hooks**: define a chain that can observe agent/tool calls and emit trace events
4. **Workflow routing**: add one conditional edge (simple if/else) to prove graph routing

---

## 5) Local extraction artifact

- Extracted text file (ignored by git): `docs/maf/agent-framework.extracted.txt`
- Generated via `pypdf` using the existing `apps/api/.venv`

If you want, I can also generate a smaller “section index” file (page → heading) to make the PDF easier to navigate.
