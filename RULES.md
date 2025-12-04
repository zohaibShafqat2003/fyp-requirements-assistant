# Engineering Rules

> **Engineering Standards for Deterministic Pipelines & Multi-Agent RE System**

These rules ensure that development remains **predictable**, **debuggable**, **consistent**, and **explainable** across the entire FYP.

Every component — frontend, backend, orchestrator, agents — must follow these guidelines.

---

## Table of Contents

1. [Ground Rules (Non-Negotiable)](#00--ground-rules-non-negotiable)
2. [Repo, Branching & Structure](#01--repo-branching--structure)
3. [Backend Rules (Python + FastAPI)](#02--backend-rules-python--fastapi)
4. [Frontend Rules (Next.js + TypeScript)](#03--frontend-rules-nextjs--typescript)
5. [Testing & Debugging](#04--testing--debugging)
6. [Documentation Rules](#05--documentation-rules)
7. [Feature Workflow Checklist](#06--feature-workflow-checklist)
8. [Pre-Commit Checklist](#07--pre-commit-checklist)

---

## 00 — Ground Rules (Non-Negotiable)

### 1. Determinism

> Deterministic systems behave the same way every time for the same input.
> This makes debugging scientific and repeatable.

#### 1.1 What is a seed?

A **seed** is the starting value for randomness. Setting a seed ensures that:

- Random numbers become repeatable
- Embeddings and sampling stabilize
- Agent decisions stay consistent
- Tests become reproducible

```
RULE: All randomness must use the global SEED from orchestrator config.
```

#### 1.2 Temperature must be 0.0–0.2

| Temperature | Behavior                              |
|-------------|---------------------------------------|
| 0.6–1.0     | Creative, unpredictable               |
| 0.0–0.2     | Stable, repeatable, machine-readable  |

Agent workflows require deterministic JSON output.

```
RULE: Default temperature = 0.0–0.2 unless explicitly justified.
```

#### 1.3 JSON is the only valid output format

JSON ensures:
- Easy parsing
- Validation
- Traceability
- Reproducible structure
- Stable diffs
- Agent-to-agent communication

```
RULE: All agent outputs must be pure JSON.
      No "natural language paragraphs" in pipeline communication.
```

#### 1.4 Deterministic pipelines reduce debugging chaos

A deterministic pipeline:
- Produces identical outputs for identical inputs
- Makes trace logs reproducible
- Simplifies debugging
- Enables snapshot tests
- Prevents random failures

```
RULE: All critical paths must avoid randomness, nondeterministic ordering,
      or unstable formatting.
```

#### 1.5 Deterministic Object Shapes (v1 Contracts)

All data contracts must follow these exact shapes. No additional fields allowed in v1.

**Story:**
```
{
  id: string,
  journey: string,
  persona: string,
  title: string,
  story: string,
  objective: string,
  flow: string[],
  ac: string[],           // ≤ 6 items
  tags: string[],
  links: object,
  linked_nfr_ids: string[]
}
```

**NFR:**
```
{
  id: string,
  category: string,       // "performance" | "security" | ...
  text: string,
  metric: string
}
```

**API:**
```
{
  method: string,
  path: string,
  req_schema?: object,
  res_schema?: object,
  latency_p95_ms?: number,
  auth?: object,
  audit?: object
}
```

**TraceEvent:**
```
{
  ts: string,             // ISO-8601
  from: string,           // agent id
  act: string,            // action type
  summary: string,
  refs: { type: string, id: string }[]
}
```

**QualityReport:**
```
{
  scores: object,
  global: string,
  recommendations: string[]
}
```

**GapReport:**
```
{
  new_stories: Story[],
  duplicates_merged: object[],
  coverage: object
}
```

```
RULE: Order of keys is fixed for hashing and deterministic comparison.
RULE: No additional fields allowed in v1 contracts.
RULE: All IDs must be stable UUIDs or semantic IDs (e.g., "story-001").
```

#### 1.6 Orchestrator Workflow Rule (L3 Deterministic Sequence)

All agent workflows MUST follow the deterministic L3 workflow defined in ARCHITECTURE.md:

```
SystemAnalyst → BusinessAnalyst → Round-A Personas → UI/UX → Round-B Personas → LeadDev → Round-C Personas → Validator → Gap → Compose
```

```
RULE: No agent may violate ordering, repeat steps, or introduce unbounded loops.
RULE: Persona rounds are optional but if present, must follow A → B → C order.
RULE: Early termination only allowed if no-delta detected for 2 consecutive rounds.
```

#### 1.7 Model Router Standard (cheap + review models)

The system MUST use a dual-model routing strategy:

| Model Type | Purpose | Examples |
|------------|---------|----------|
| `cheap_model` | Drafting, brainstorming | GPT-4.1-mini, Gemini Flash |
| `review_model` | Validation, refinement | o4-mini, Claude Haiku |

```
RULE: Model versions must be pinned; no auto-upgrade without explicit approval.
RULE: All model calls must log: model_id, tokens_in, tokens_out, latency_ms.
RULE: Fallback to review_model if cheap_model fails 2× consecutively.
```

#### 1.8 Universal Error Envelope

All FastAPI and Orchestrator responses MUST follow this envelope:

**Success:**
```json
{
  "ok": true,
  "data": { ... }
}
```

**Error:**
```json
{
  "ok": false,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Human-readable reason for failure",
    "details": {}
  }
}
```

```
RULE: Never return raw exceptions to clients.
RULE: All errors must include a machine-readable code and human message.
RULE: Details field is optional but must be an object if present.
```

---

### 2. Stable IDs & Versioning

#### 2.1 UUIDs everywhere

UUIDs guarantee unique identity across all artifacts.

**Use UUIDs for:**
- Session IDs
- Run IDs
- Trace event IDs
- Dynamic agent IDs
- Requirement IDs
- Story IDs
- API IDs
- Bundle IDs

```
RULE: No entity enters the pipeline without a UUID.
```

#### 2.2 Version numbers matter

Every artifact evolves. Versioning allows:
- Diffing
- Rollback
- Change logs
- Requirement evolution tracking

```
RULE: Every structured artifact must include a "version": <int> field.
      When content changes → increment version.
```

#### 2.3 Content checksums

Checksums detect silent changes.

```python
import hashlib, json

checksum = hashlib.sha256(
    json.dumps(obj, sort_keys=True).encode()
).hexdigest()
```

**Use checksums for:**
- Export bundles
- Story sets
- SRS sections
- API specs

```
RULE: All exported deliverables must include a "checksum" field.
```

---

### 3. Trace Mindset (Black Box Recorder)

> The system must always be explainable.
> Every meaningful action must emit a structured trace event.

#### 3.1 Every important function logs a trace event

Events must be emitted for:
- DDA decomposition
- RAG retrieval
- BA story generation
- SystemAnalyst context pack
- LeadDeveloper API generation
- Validation results
- Gap detection
- Errors & exceptions

#### 3.2 Trace event structure

Every trace event must follow this template:

```json
{
  "event_id": "uuid",
  "session_id": "uuid",
  "run_id": "uuid",
  "agent": "BusinessAnalyst",
  "type": "stories_generated",
  "timestamp": "ISO-8601",
  "payload": {
    "story_count": 12
  }
}
```

**Properties:**
- Small
- Flat
- JSON
- Timestamped

#### 3.3 Live trace streaming

| Layer    | Implementation                    |
|----------|-----------------------------------|
| Backend  | SSE or WebSockets                 |
| Frontend | Live Pipeline Viewer component    |

**Example UI output:**
```
[DDA] Identified 4 domain entities
[SystemAnalyst] Context pack ready
[BA] Generated 12 stories
[LeadDev] Produced 9 APIs
[Validator] Error: Missing field appointment_date
```

```
RULE: Every run must produce a full trace history.
```

---

## 01 — Repo, Branching & Structure

### 1.1 Monorepo Structure

```
/fyp-requirements-assistant/
  apps/
    ui/              # Next.js + TypeScript
    api/             # FastAPI + Pydantic
  packages/
    contracts/       # Shared types (Zod + Pydantic)
    client/          # Generated API client
  orchestrator/      # Agents, L3 runner, prompts
  docs/              # SRS, diagrams, architecture notes
  scripts/           # Seeds, migrations, utilities
```

### 1.2 Branching Rules

Use descriptive names:
- `feature/dda-hospital`
- `feature/live-trace-ui`
- `bugfix/validator-nfr`
- `refactor/l3-runner-deterministic`

```
RULE: Every new logical unit of work → new branch.
```

---

## 02 — Backend Rules (Python + FastAPI)

### 2.1 Formatting & static analysis

Backend code must pass:
- `black` (formatting)
- `ruff` (linting)
- `mypy` (type checking)

```
RULE: No commit allowed until these pass.
```

### 2.2 Pydantic everywhere

All inputs/outputs must use Pydantic models.

```
RULE: Never pass raw dicts between layers unless in low-level utilities.
```

### 2.3 Layered architecture (imports only downward)

```
API → Services → Orchestrator → LLM Tools → Utils
```

```
RULE: Never reverse-import.
```

### 2.4 No logic in API routes

Routes must only:
1. Parse input
2. Call services
3. Return Pydantic models

```
RULE: All real logic lives in services/orchestrator.
```

### 2.5 Deterministic L3 Orchestrator

The orchestrator must:
- Run agents in strict sequence
- Use low temperature (0.0–0.2)
- Validate JSON at each step
- Emit trace events per step
- Produce consistent outputs across runs

---

## 03 — Frontend Rules (Next.js + TypeScript)

### 3.1 TypeScript Strict Mode

Enable `"strict": true` in `tsconfig.json`.

```
RULE: No `any` allowed except temporary with a TODO and issue reference.
```

### 3.2 Component boundaries

| Type       | Responsibility                |
|------------|-------------------------------|
| Pages      | Routing + data fetching       |
| Components | Pure UI                       |
| Hooks      | Side effects + API calls      |

### 3.3 ESLint + Prettier required

```
RULE: Commits must pass lint & formatting.
```

### 3.4 State Rules

**Global state only for:**
- Session
- Run + trace
- User

```
RULE: Everything else remains local.
```

---

## 04 — Testing & Debugging

### 4.1 Test public behavior, not internals

**Test:**
- The orchestrator given a prompt
- The validity of JSON schemas
- Snapshot outputs of SRS bundles

### 4.2 Snapshot tests for core artifacts

```
RULE: If snapshot changes → developer must approve the diff.
```

### 4.3 Reproduce before fixing

If there is a bug:

1. Write a failing test / reproduction script
2. Fix code
3. Commit both

---

## 05 — Documentation Rules

**Minimal but essential:**

| File              | Purpose                           |
|-------------------|-----------------------------------|
| `RULES.md`        | This file                         |
| `ARCHITECTURE.md` | L0–L6 diagrams + relations        |
| `API.md`          | Endpoint contracts                |

**Docstrings required only for:**
- Orchestrator
- Validator
- Agents
- RAG components

---

## 06 — Feature Workflow Checklist

Before implementation:

- [ ] Define types/interfaces
- [ ] Identify layer (L0–L6)
- [ ] Mock API or create failing test
- [ ] Implement smallest workable piece
- [ ] Add trace logs
- [ ] Validate JSON
- [ ] Commit with clean message

---

## 07 — Pre-Commit Checklist

### Frontend

```bash
npm run lint
npm run build
```

### Backend

```bash
ruff check .
black --check .
pytest  # core tests
```

### Universal

- [ ] No TODOs without issue links
- [ ] Artifacts include UUID, version, checksum
- [ ] All new logic emits trace events

---

## Final Rule

```
If a rule conflicts with determinism    → determinism wins.
If a decision increases transparency    → prefer it.
If a choice reduces debugging time      → enforce it.
```

---

## Quick Reference Card

| Aspect          | Rule                                          |
|-----------------|-----------------------------------------------|
| Temperature     | 0.0–0.2                                       |
| Output format   | JSON only                                     |
| IDs             | UUID for everything                           |
| Artifacts       | Must have `version` + `checksum`              |
| Trace           | Every action emits an event                   |
| Backend         | Pydantic models, layered imports              |
| Frontend        | Strict TypeScript, component boundaries       |
| Testing         | Snapshot tests, reproduce-before-fix          |
| Commits         | Pass lint/format, no orphan TODOs             |

