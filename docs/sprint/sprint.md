# Sprint Backlog

Last updated: 2026-04-26

## Current Active Sprint

- Active sprint guide: sprint 5 F.7 guide.md
- Active focus: Business_Analyze refactor, story quality, coverage, and downstream stability.

## Context

The platform is already at a mature stage: L0-L6 implemented, AF phases A-G complete, deterministic workflow, checkpointing, replay/resume, and quality/composer/storage layers in place.

This backlog is for controlled refactor and debugging, not random feature expansion.

Canonical execution path:

`NodeA -> NodeB -> DDA_Prepare -> RAG_Search -> System_Analyze -> Business_Analyze -> UIUX_Design -> LeadDev_Plan -> Validate -> Gap_Apply -> Compose`

Debug constraints to keep for all sprints:

- Deterministic behavior
- Temperature in 0.0-0.2
- JSON-only agent outputs
- Fixed workflow ordering
- Reproduce-before-fix
- Snapshot-style testing for core artifacts

## Overall Objective

Refactor the pipeline so every pitch is diagnosed deeply, not paraphrased into shallow stories.

Each sprint must improve at least one area:

- Input understanding
- Domain grounding
- Story depth
- UI/API realism
- Validator strictness
- Repair loop quality
- Traceability and evidence

## Sprint 0 - Freeze the Debug Baseline

Goal:

- Create one controlled benchmark environment so every change is measurable.

Why first:

- Rules already prioritize deterministic debugging and replay/checkpoint support.

What to do:

- Lock benchmark brief: Hospital Management System Benchmark Edition.
- Lock environment settings: `seed=42`, `temperature=0.0`, same `model_id`.
- Freeze one golden prompt version.
- Freeze one golden RAG index version.
- Freeze one output evaluation sheet.

Deliverables:

- `benchmark_brief_hospital_benchmark_edition.json`
- `debug_env.md`
- `agent_scorecard.md`
- One saved golden `run_id`

Acceptance:

- Same brief + same config + same branch gives same artifacts/checkpoints.
- Replay works from stored checkpoint.
- Bundle provenance is identical except allowed runtime metadata fields.

## Sprint 1 - Instrument Node-by-Node Debugging

Goal:

- Make each node inspectable with evidence before changing logic.

What to capture per node:

- Input snapshot
- Output snapshot
- RAG hits used
- Delta summary from previous state
- Error/retry metadata
- Schema validation result
- Token/latency metrics

Refactor tasks:

- Standardize per-node debug envelope.
- Ensure all node outputs are persisted in checkpoint state.
- Expose one consistent debug reader endpoint/view per node.
- Add state diff helper (`before`, `after`, changed fields only).

Deliverables:

- `debug_node_payload.py`
- `state_diff.py`
- `tests/debug/test_node_state_capture.py`

Acceptance:

- For one run, it is possible to answer:
- What each node received
- What each node produced
- Whether it improved the run

## Sprint 2 - DDA Refactor and Domain-Role Correctness

Goal:

- Make DDA detect the pitch reliably and return correct business actors.

Hospital benchmark roles should include:

- Patient
- Doctor
- Nurse
- Receptionist/Front Desk
- Lab Technician
- Pharmacist
- Billing/Finance Officer
- Hospital Admin

Refactor tasks:

- Expand domain catalog with hospital/healthcare/clinic synonyms.
- Improve negative keyword handling (avoid hospital/school/ecommerce/finance confusion).
- Keep `domain_hint` override-only, not primary truth.
- Separate:
- detected domain
- detected journey
- allowed business roles
- ontology metadata
- Stop ontology roles from silently replacing brief roles.

Debug tasks:

- Test DDA against 10 hospital-style briefs:
- OPD-heavy outpatient flow
- emergency-first intake flow
- inpatient admission/ward flow
- lab diagnostics-heavy flow
- pharmacy dispensing flow
- billing/insurance-heavy flow
- surgery/theatre coordination flow
- discharge + follow-up flow
- multi-branch hospital ERP flow
- admin/compliance-heavy flow

Deliverables:

- Updated `domain_catalog.yaml`
- Hospital journeys YAML
- Hospital ontology YAML
- DDA role/journey tests

Acceptance:

- Correct domain
- Sensible journeys
- Correct roles
- Confidence + rationale
- Deterministic trace of selection reason

## Sprint 3 - RAG Quality Refactor

Goal:

- Make retrieval strong enough that SA/BA stop producing generic output.

Refactor tasks:

- Create domain-separated corpora for hospital/healthcare.
- Enforce hard domain filters.
- Add journey-aware retrieval.
- Add role-aware retrieval where relevant.
- Reduce duplicate chunks.
- Enforce one-full-story-per-chunk policy.
- Add rerank stage if top-k is noisy.
- Store `rag_by_step` consistently for debugging.

Debug tasks per major node:

- Inspect top-k chunks.
- Score: relevance, diversity, role coverage, journey coverage, redundancy.

Deliverables:

- `rag_eval_hospital.json`
- `rag_regression_tests.py`
- Corpus gap list

Acceptance:

- Retrieval coverage for: appointment scheduling, OPD triage, inpatient admission/discharge, lab diagnostics, pharmacy, billing/insurance, emergency handling, role-specific edge cases.

## Sprint 4 - SystemAnalyst Deep Diagnosis Refactor

Goal:

- Make SA produce true ContextPack diagnosis, not summary.

SA output should include:

- Core business modules
- Actor map
- System boundaries
- Assumptions
- Hidden complexities
- Risks
- Terminology normalization
- Module dependencies
- Differences from a generic CRUD application

Refactor tasks:

- Strengthen prompt/schema to require:
- modules
- actor-responsibility matrix
- workflows
- business rules
- edge scenarios
- risk and assumptions
- unresolved ambiguities
- implied NFR hints
- data sensitivity zones

Deliverables:

- SA schema update
- SA prompt update
- SA diff report

Acceptance:

- Human analyst can draft backlog from SA output alone.

## Sprint 5 - BusinessAnalyst Story Depth Refactor

Goal:

- Make BA stories complete, granular, and implementation-ready.

Stop:

- Generic "As a user..."
- Reused AC templates
- Vague business value
- Missing alternate flows
- Missing admin/backoffice stories

Start:

- Role-specific story clusters (admissions, verification, merit, registration, timetable conflicts, attendance, exams, marks, results, transcript, challan, scholarship, hostel/transport/library, grievance/approval).

Refactor tasks:

- Improve decomposition logic.
- Add role-specific generation constraints.
- Require business value + flow + measurable AC.
- Require exception path where relevant.
- Prevent over-broad grouping.
- Enforce persona alignment to allowed roles.

Deliverables:

- BA prompt/schema v2
- Story linter for generic phrasing
- BA regression set

Acceptance:

- PM, dev, and QA can use stories directly.

## Sprint 6 - UIUX Realism Refactor

Goal:

- Make UIUX outputs expose real screens, states, role differences, and missing requirements.

Refactor tasks:

- Require screen inventory by actor.
- Require primary/alternate/empty/failure states.
- Require validation behavior.
- Require role-based visibility notes.
- Link screens back to stories.

Deliverables:

- UIUX schema v2
- Screen-to-story mapping validator
- UIUX completeness checklist

Acceptance:

- UIUX reveals missing stories rather than mirroring existing ones.

## Sprint 7 - LeadDev Technical Realism Refactor

Goal:

- Ensure stories are technically buildable.

Refactor tasks:

- Require entity model extraction.
- Require endpoint coverage for critical flows.
- Require permission and audit implications.
- Require domain events/background jobs when needed.
- Require NFR-sensitive technical notes.

Debug mappings:

- story -> endpoint
- story -> entity
- story -> permission rule
- story -> audit requirement

Deliverables:

- LeadDev schema v2
- API coverage tests
- Technical consistency checker

Acceptance:

- No major accepted story remains technically unmapped.

## Sprint 8 - Validator Hardening

Goal:

- Make Validator a strict quality gate.

Refactor tasks:

- Tighten thresholds.
- Require fail/warn reason per story.
- Strengthen ambiguity-to-measurable replacement rules.
- Add stronger coverage checks across roles/journeys/NFRs.
- Ensure failed validation changes routing behavior.

Deliverables:

- Stricter threshold config
- Validator red-team tests
- Failure reason schema

Acceptance:

- Weak stories are blocked or routed to gap remediation.

## Sprint 9 - GapApply Redesign

Goal:

- Make GapApply fix structural omissions, not filler.

Refactor tasks:

- Add missing role coverage.
- Add missing journeys.
- Add missing edge/error flows.
- Fix duplicates/conflicts.
- Patch story set deterministically.
- Require patch root cause.
- Require patch type taxonomy: add, merge, split, strengthen AC, fill coverage.
- Require before/after delta logging.

Deliverables:

- Gap patch action taxonomy
- Before/after comparison tool
- Gap regression tests

Acceptance:

- Coverage metrics improve materially after GapApply.

## Sprint 10 - Composer and Final Artifact Trustworthiness

Goal:

- Ensure final artifacts faithfully reflect pipeline state.

Verification tasks:

- No story lost between BA and final outputs.
- Validation issues not hidden in SRS.
- Traceability matrix complete.
- API spec matches LeadDev output.
- Manifest/checksum consistency maintained.

Deliverables:

- Composer integrity tests
- Artifact diff tool
- Traceability audit

Acceptance:

- Final bundle is an honest projection of pipeline state.

## Debug Loop for Every Sprint

1. Reproduce with one fixed brief + one failing case + one expected outcome.
2. Capture evidence: run_id, checkpoints, threads, trace events, artifacts.
3. Score target node: input quality, output quality, downstream effect, determinism, schema validity.
4. Change one thing only (prompt or schema or merge logic or retrieval filter).
5. Re-run same benchmark and compare deltas/regressions.
6. Lock with tests (unit + integration + golden snapshot as needed).

## Suggested Sprint Board Grouping

- Sprint A: Baseline + instrumentation
- Sprint B: Upstream intelligence (DDA, RAG, SA)
- Sprint C: Story generation quality (BA + role governance)
- Sprint D: Buildability realism (UIUX + LeadDev)
- Sprint E: Governance loop (Validator + GapApply)
- Sprint F: Artifact integrity (Composer + traceability + replay/resume)

## Minimum Test Suite to Maintain

Unit tests:

- DDA domain detection
- RAG filter logic
- SA schema validation
- BA story linter
- Validator scoring
- Gap patch application

Integration tests:

- `/maf/hello`
- `/maf/checkpoints/{run_id}`
- `/maf/threads/{run_id}`
- `/maf/resume/{run_id}`
- `/maf/replay/{run_id}`
- `/maf/download/{run_id}`

Golden tests:

- One benchmark brief
- One expected checkpoint path
- One expected final bundle checksum family

## Important Refactor Principle

Do not refactor all agents at once.

Order should remain upstream to downstream:

`DDA -> RAG -> SystemAnalyst -> BusinessAnalyst -> UIUX -> LeadDev -> Validator -> GapApply -> Composer`

## Immediate Next Move

Start with first three immediate sprints:

1. Freeze benchmark + node debug capture + state diff + golden run
2. Debug DDA for Hospital Management System Benchmark Edition domain/role detection
3. Debug RAG and SystemAnalyst together
