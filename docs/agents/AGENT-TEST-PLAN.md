# Agent-by-Agent Test Plan

> **Goal:** Verify each agent individually in a controlled, repeatable, evidence-based way so you can prove:
>
> - ✅ The agent runs
> - ✅ It gets the right inputs
> - ✅ It returns the right schema
> - ✅ Its output is saved into `RunState`
> - ✅ Downstream nodes can use that output
> - ✅ AF thread + checkpoint + trace are all correct

This plan is based directly on the documented agent structure in [AGENTS-IMPLEMENTATION.md](AGENTS-IMPLEMENTATION.md), [ARCHITECTURE.md](../architecture/ARCHITECTURE.md), and [MASTER_REFERENCE.md](../reference/MASTER_REFERENCE.md).

---

## Table of Contents

1. [Overall Testing Strategy](#1-overall-testing-strategy)
2. [Test Environment Setup](#2-test-environment-setup)
3. [Evidence Collection Requirements](#3-evidence-collection-requirements)
4. [Test Sequence](#4-test-sequence)
5. [Phase A — Baseline Pipeline Health Check](#5-phase-a--baseline-pipeline-health-check)
6. [Phase B — Test One Agent at a Time](#6-phase-b--test-one-agent-at-a-time)
7. [Agent Test Template](#7-agent-test-template)
8. [Detailed Test Plan Per Agent](#8-detailed-test-plan-per-agent)
   - 8.1 [Agent 1 — System Analyst](#81-agent-1--system-analyst)
   - 8.2 [Agent 2 — Business Analyst](#82-agent-2--business-analyst)
   - 8.3 [Agent 3 — UIUX Agent](#83-agent-3--uiux-agent)
   - 8.4 [Agent 4 — LeadDev Agent](#84-agent-4--leaddev-agent)
   - 8.5 [Agent 5 — Validator](#85-agent-5--validator)
   - 8.6 [Agent 6 — Gap Agent](#86-agent-6--gap-agent)
9. [Endpoints for Testing](#9-endpoints-for-testing)
10. [Pass/Fail Evaluation Matrix](#10-passfail-evaluation-matrix)
11. [Recommended Daily Testing Flow](#11-recommended-daily-testing-flow)
12. [What "Proper" Means](#12-what-proper-means)
13. [Best Deliverable Format for Audit](#13-best-deliverable-format-for-audit)
14. [Concrete Action Plan](#14-concrete-action-plan)

---

## 1. Overall Testing Strategy

### Core Principle

Do **not** judge agents from the final bundle only.

Test each agent using **4 evidence sources**:

| # | Evidence Source | What It Proves |
|---|----------------|----------------|
| 1 | **Checkpoint data** | What was actually written into state |
| 2 | **Thread messages** | What prompt/context the agent received |
| 3 | **Trace events** | Whether middleware/tools/latency executed |
| 4 | **Downstream effect** | Whether the next node used the output properly |

---

## 2. Test Environment Setup

### Fixed Configuration

Use a stable deterministic setup before every test run:

```env
AF_AGENTS_MODE=active
MAF_RAG_MODE=per_step
MAF_RAG_K=8
AF_MAX_HISTORY_MESSAGES=18
AF_HISTORY_KEEP_TAIL=8
MAF_MAX_ITERS=2
MAF_MIN_QUALITY_DELTA=0.05
```

### Standard Benchmark Brief

Use **one single benchmark brief** for all agents so results are comparable.

**Recommended:**

| Field | Value |
|-------|-------|
| **Domain** | Hospital Management System |
| **Scope** | Medium |
| **Constraints** | 3–5 clear constraints |
| **Personas** | 5–8 max |

### Golden Test Brief

Save the **exact same payload** for all runs so agent quality differences are real, not caused by changing inputs. Store it in a known location and reuse it for every test execution.

---

## 3. Evidence Collection Requirements

For **every** agent test, save these:

| # | Evidence | Format |
|---|----------|--------|
| 1 | `run_id` | String |
| 2 | Checkpoint JSON for that node | JSON |
| 3 | AF thread for that agent | JSON |
| 4 | Relevant trace events | JSONL |
| 5 | Short verdict | `pass` / `warning` / `fail` |
| 6 | Root cause note (if failed) | Free text |

---

## 4. Test Sequence

Test agents in this **exact order** because each depends on previous outputs:

```
1. System Analyst
2. Business Analyst
3. UIUX Agent
4. LeadDev Agent
5. Validator Agent
6. Gap Agent
```

This follows the documented workflow order in [AGENTS-IMPLEMENTATION.md](AGENTS-IMPLEMENTATION.md).

---

## 5. Phase A — Baseline Pipeline Health Check

### Purpose

Before testing any individual agent, confirm the **pipeline itself** is healthy.

### Steps

1. Run `POST /maf/hello`
2. Confirm run completes or reaches at least the first AI node
3. Fetch:
   - `GET /maf/checkpoints/{run_id}`
   - `GET /maf/threads/{run_id}`
   - `GET /maf/download/{run_id}`

### Pass Criteria

| Check | Required |
|-------|----------|
| Run created successfully | ✅ |
| Checkpoints exist | ✅ |
| Threads exist | ✅ |
| No silent crash before `System_Analyze` | ✅ |

### If This Fails — Do Not Test Agents Yet

Fix these first:

- AF wiring
- DB checkpointing
- Session/thread persistence
- Endpoint routing

---

## 6. Phase B — Test One Agent at a Time

### Core Principle

When testing one agent, **reduce noise** from later stages.

### Proper Method

For each agent under test:

1. Run full pipeline once
2. Inspect **target agent** deeply
3. Inspect **immediate downstream node**
4. Decide whether failure belongs to:
   - Input preparation
   - Prompt/schema
   - State merge
   - Downstream consumption

### Better Method for Strict Isolation

Temporarily stop workflow after the target node, or ignore later nodes during evaluation.

| Testing | Inspect Target | Inspect Downstream Input |
|---------|---------------|-------------------------|
| SA | System Analyst output | Business Analyst input |
| BA | Business Analyst output | UIUX Agent input |
| UIUX | UIUX Agent output | LeadDev Agent input |
| LeadDev | LeadDev Agent output | Validator input |
| Validator | Validator output | Gap Agent / Compose input |
| Gap | Gap Agent output | Re-Validate input |

---

## 7. Agent Test Template

Use this **same template** for all 6 agents.

### A. Execution

- [ ] Did the node run?
- [ ] Is checkpoint present?
- [ ] Is AF thread present?

### B. Input Correctness

- [ ] Did it receive the correct upstream state?
- [ ] Did it receive `rag_hits`?
- [ ] Did prompt include relevant prior outputs?

### C. Output Correctness

- [ ] Is output non-empty?
- [ ] Is schema valid?
- [ ] Are required fields populated?

### D. State Integration

- [ ] Did output save into correct `RunState` field?

### E. Downstream Usability

- [ ] Did next node use it correctly?

### F. Observability

- [ ] Are trace events present?
- [ ] Did middleware fire?
- [ ] Any tool calls?

---

## 8. Detailed Test Plan Per Agent

---

### 8.1 Agent 1 — System Analyst

#### What It Should Produce

`context_pack` with:

| Field | Description |
|-------|-------------|
| `domain` | Detected domain from brief |
| `main_goals` | Project goals derived from scope |
| `key_personas` | User personas from agent_kit |
| `core_journeys` | User journeys from domain_pack |
| `risks` | Identified requirement risks |
| `assumptions` | Technical assumptions and constraints |
| `rag_hit_ids` / `rag_hit_titles` | RAG evidence references |

*Reference:* [AGENTS-IMPLEMENTATION.md § 5.1](AGENTS-IMPLEMENTATION.md#51-system-analyst-agent)

#### Test Steps

1. Run pipeline
2. Open checkpoint for `System_Analyze`
3. Open thread for System Analyst
4. Inspect downstream `Business_Analyze` input behavior

#### Pass Criteria

| Check | Criteria |
|-------|----------|
| `state.context_pack` exists | ✅ Required |
| `main_goals` meaningful, not generic filler | ✅ Required |
| `key_personas` populated | ✅ Required |
| `core_journeys` populated | ✅ Required |
| `risks` and `assumptions` present | ✅ Required |
| RAG evidence visible in output or thread | ✅ Required |

#### Failure Patterns

| Symptom | Likely Cause |
|---------|-------------|
| Empty personas | `agent_kit` or prompt issue |
| Generic goals | Weak prompt / poor grounding |
| No RAG references | RAG injection not reaching agent |
| BA ignores `context_pack` | State passing issue |

---

### 8.2 Agent 2 — Business Analyst

#### What It Should Produce

`stories[]` with strong structure and domain relevance. Story count is bounded and schema is canonicalized.

*Reference:* [AGENTS-IMPLEMENTATION.md § 5.2](AGENTS-IMPLEMENTATION.md#52-business-analyst-agent)

#### Test Steps

1. Inspect `Business_Analyze` checkpoint
2. Inspect BA thread
3. Compare stories against `context_pack`
4. Inspect UIUX input to see if stories were usable

#### Pass Criteria

**Per story:**

| Field | Required |
|-------|----------|
| `id` | ✅ |
| `title` | ✅ |
| `persona` | ✅ |
| `journey` | ✅ |
| `story` (As a... I want... So that...) | ✅ |
| `flow` | ✅ |
| `ac` (acceptance criteria) | ✅ |
| `tags` | ✅ |

**Overall:**

| Check | Criteria |
|-------|----------|
| Stories are not duplicated | ✅ |
| Journeys align with `context_pack` | ✅ |
| Personas align with domain/brief | ✅ |
| ACs are specific, not vague | ✅ |
| Count stays within expected limits (≤ 12) | ✅ |

#### Failure Patterns

| Symptom | Likely Cause |
|---------|-------------|
| Stories structurally valid but shallow | Prompt quality issue |
| Wrong journeys/personas | SA → BA handoff issue |
| Duplicate stories | Canonicalization/dedup issue |
| UIUX cannot infer screens | BA output too weak |

---

### 8.3 Agent 3 — UIUX Agent

#### What It Should Produce

`uiux_pack` with:

| Field | Description |
|-------|-------------|
| `information_architecture` | IA sections and navigation |
| `screens` | Screen specs with components |
| `design_tokens` | Colors, typography, spacing |
| `ui_acceptance_criteria` | Per-story UI ACs |
| `risks` | UX risk notes |

*Reference:* [AGENTS-IMPLEMENTATION.md § 5.3](AGENTS-IMPLEMENTATION.md#53-uiux-agent)

#### Test Steps

1. Inspect `UIUX_Design` checkpoint
2. Inspect UIUX thread
3. Compare screens to BA stories
4. Inspect LeadDev input to see whether UIUX pack is usable

#### Pass Criteria

| Check | Criteria |
|-------|----------|
| `uiux_pack` exists | ✅ Required |
| IA sections make sense | ✅ Required |
| Screens are derived from stories | ✅ Required |
| No random generic screens only | ✅ Required |
| Design tokens present | ✅ Required |
| UI acceptance criteria linked to flows/stories | ✅ Required |

#### Failure Patterns

| Symptom | Likely Cause |
|---------|-------------|
| Screens too generic | Agent not reading stories deeply |
| No mapping to journeys | Weak prompt or poor story handoff |
| Design tokens only, no real IA | Output is decorative, not functional |
| LeadDev ignores UIUX pack | Downstream integration issue |

---

### 8.4 Agent 4 — LeadDev Agent

#### What It Should Produce

`dev_plan` with:

| Field | Description |
|-------|-------------|
| `api_endpoints` | REST API endpoints per resource |
| `data_models` | Entity definitions with key fields |
| `tasks` | Ordered implementation tasks |
| `architecture_notes` | Domain/context-aware notes |
| `non_functional_plan` | Security, performance, observability items |

*Reference:* [AGENTS-IMPLEMENTATION.md § 5.4](AGENTS-IMPLEMENTATION.md#54-lead-developer-agent)

#### Test Steps

1. Inspect `LeadDev_Plan` checkpoint
2. Inspect LeadDev thread
3. Compare API/resources to stories + UIUX pack
4. Inspect Validator input quality

#### Pass Criteria

| Check | Criteria |
|-------|----------|
| `dev_plan` exists | ✅ Required |
| APIs align with key resources in stories | ✅ Required |
| Entities/data models align with modules | ✅ Required |
| Implementation tasks are realistic and ordered | ✅ Required |
| Architecture notes reflect context, not generic filler | ✅ Required |

#### Failure Patterns

| Symptom | Likely Cause |
|---------|-------------|
| Generic CRUD for everything | Agent not reasoning from domain |
| No mapping to journeys/screens | Weak upstream consumption |
| Tasks too broad | Prompt/schema too loose |
| Validator scores weak because dev plan is empty | LeadDev output issue |

---

### 8.5 Agent 5 — Validator

#### What It Should Produce

| Output | Description |
|--------|-------------|
| `quality_report` | INVEST + ISO-29148 scoring per story |
| `gap_report` | Coverage analysis and gap items |
| Routing signal | `compose` vs `gap_apply` decision |

*Reference:* [AGENTS-IMPLEMENTATION.md § 5.5](AGENTS-IMPLEMENTATION.md#55-validator-agent)

#### Test Steps

1. Inspect `Validate` checkpoint
2. Inspect validator thread
3. Compare scores to actual story quality
4. Check routing decision after validation

#### Pass Criteria

| Check | Criteria |
|-------|----------|
| `quality_report` exists | ✅ Required |
| `gap_report` exists | ✅ Required |
| Story-level quality is explained | ✅ Required |
| Ambiguous/vague stories are penalized | ✅ Required |
| Gaps correspond to missing journeys/personas/NFRs | ✅ Required |
| Routing decision makes sense | ✅ Required |

#### Failure Patterns

| Symptom | Likely Cause |
|---------|-------------|
| Everything passes too easily | Validator too lenient |
| Everything fails | Thresholds/prompt too strict |
| Gaps unrelated to actual missing content | Validator logic weak |
| No loop triggered despite obvious gaps | Routing/state issue |

---

### 8.6 Agent 6 — Gap Agent

#### What It Should Produce

Patch actions or improved stories that close **real gaps** before re-validation.

*Reference:* [AGENTS-IMPLEMENTATION.md § 5.6](AGENTS-IMPLEMENTATION.md#56-gap-agent)

#### Test Steps

1. Force a run where validator finds real gaps
2. Inspect `Gap_Apply` checkpoint
3. Compare stories **before** and **after** patch
4. Inspect second validation result

#### Pass Criteria

| Check | Criteria |
|-------|----------|
| Gap actions exist | ✅ Required |
| Stories actually changed | ✅ Required |
| Changes correspond to reported gaps | ✅ Required |
| Second validation improves or resolves missing coverage | ✅ Required |
| Loop stops for a rational reason | ✅ Required |

#### Failure Patterns

| Symptom | Likely Cause |
|---------|-------------|
| Patch generated but stories unchanged | State patch merge bug |
| Changes unrelated to gaps | Bad gap logic |
| Quality score unchanged | Ineffective remediation |
| Endless/meaningless loop | Routing guard issue |

---

## 9. Endpoints for Testing

Use these for **every** audit:

| Endpoint | Purpose |
|----------|---------|
| `POST /maf/hello` | Trigger a pipeline run |
| `GET /maf/checkpoints/{run_id}` | Fetch all checkpoints for a run |
| `GET /maf/threads/{run_id}` | Fetch all agent threads |
| `GET /maf/threads/{run_id}/{agent}` | Fetch thread for a specific agent |
| `GET /maf/download/{run_id}` | Download artifact bundle |
| `GET /maf/bundle/{run_id}` | Fetch bundle metadata |

These are documented in [ARCHITECTURE.md](../architecture/ARCHITECTURE.md) and [MASTER_REFERENCE.md](../reference/MASTER_REFERENCE.md).

---

## 10. Pass/Fail Evaluation Matrix

Use this table for **each agent** in every test run:

| # | Check | Result |
|---|-------|--------|
| 1 | Node executed | `Pass` / `Fail` |
| 2 | Thread exists | `Pass` / `Fail` |
| 3 | Checkpoint exists | `Pass` / `Fail` |
| 4 | Input state correct | `Pass` / `Warning` / `Fail` |
| 5 | Output schema valid | `Pass` / `Warning` / `Fail` |
| 6 | Output quality useful | `Pass` / `Warning` / `Fail` |
| 7 | State field updated | `Pass` / `Fail` |
| 8 | Downstream consumed correctly | `Pass` / `Warning` / `Fail` |
| 9 | Trace/middleware visible | `Pass` / `Warning` / `Fail` |
| 10 | **Final verdict** | **`Pass` / `Warning` / `Fail`** |

---

## 11. Recommended Daily Testing Flow

### Best Workflow

| Step | Action |
|------|--------|
| **Step 1** | Run one baseline case |
| **Step 2** | Audit System Analyst fully |
| **Step 3** | Audit Business Analyst fully |
| **Step 4** | Stop and document findings |
| **Step 5** | Then audit: UIUX → LeadDev → Validator → Gap |

### Why This Order

If SA or BA is weak, **every later agent will look bad** even if their code is fine. Fix upstream first.

---

## 12. What "Proper" Means

A correct agent is **not** just one that "returns something."

A correct agent must satisfy **all 4**:

| # | Correctness Type | Definition |
|---|-----------------|------------|
| 1 | **Contract correctness** | Schema and required fields are valid |
| 2 | **Semantic correctness** | Output actually matches brief/domain |
| 3 | **Pipeline correctness** | Saved into state and passed forward |
| 4 | **Observability correctness** | Trace/thread/checkpoint all prove it happened |

---

## 13. Best Deliverable Format for Audit

Create one audit sheet per run with these sections:

### Run Metadata

| Field | Value |
|-------|-------|
| `run_id` | |
| Date | |
| Brief title | |
| Config used | |

### Agent Findings

For each agent:

| Field | Details |
|-------|---------|
| Expected output | |
| Actual output summary | |
| Defects found | |
| Severity | |
| Likely cause | |
| Recommended fix | |

### Final Diagnosis

Group issues into root-cause categories:

| Category | Issues Found |
|----------|-------------|
| **Prompt issue** | |
| **RAG issue** | |
| **Orchestration/state issue** | |
| **Schema/normalization issue** | |
| **Validator logic issue** | |

---

## 14. Concrete Action Plan

### Phase 1 — Execute

Run one standard brief through the full pipeline.

### Phase 2 — Collect Evidence

Gather for every agent:
- Checkpoints
- SA thread
- BA thread
- Validator thread
- All trace events

### Phase 3 — Score

Score each agent using the [Pass/Fail Evaluation Matrix](#10-passfail-evaluation-matrix).

### Phase 4 — Diagnose

List defects by root cause:

| Root Cause | Agent(s) Affected | Severity |
|------------|-------------------|----------|
| Bad prompt | | |
| Missing context | | |
| Wrong state mapping | | |
| Weak RAG | | |
| Weak validation | | |

### Phase 5 — Fix

**Fix the highest upstream issue first.**

> If SA and BA are not strong, do not tune UIUX or LeadDev yet.
> That would be treating symptoms, not cause.

---

## Quick Reference — Test Order

```
1. ✅ Phase A: Baseline pipeline health check
2. 🟦 Agent 1: System Analyst
3. 🟩 Agent 2: Business Analyst
4. 🟨 Agent 3: UIUX Agent
5. 🟥 Agent 4: LeadDev Agent
6. 🟪 Agent 5: Validator
7. 🟫 Agent 6: Gap Agent
```
