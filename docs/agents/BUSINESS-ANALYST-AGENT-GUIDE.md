# Business Analyst Agent Guide

Last updated: 2026-04-14
Status: Source-of-truth guide for current implementation

## 1) What this agent does

Business Analyst converts context_pack into canonical user stories. It is the main story-generation stage and must maintain coverage across journeys and personas while preserving deterministic output shape.

Primary output:
- stories list (canonicalized)

## 2) Where it lives (MAF and AF)

MAF deterministic implementation:
- apps/api/maf/agents/business_analyst.py

AF wrapper:
- apps/api/af/agents/business_analyst.py

Dispatcher and mode selection:
- apps/api/af/runner.py

Orchestration step:
- apps/api/maf/runner.py (Business_Analyze step)
- apps/api/maf/workflow.py

Prompt asset (documentation reference):
- apps/api/prompts/v1/business_analyst.md

## 3) Pipeline position

Node id:
- Business_Analyze

Order:
- Comes after System_Analyze
- Feeds UIUX_Design, LeadDev_Plan, Validate, Gap_Apply

## 4) Input dependencies

Business Analyst consumes:
- context_pack (especially core_journeys, key_personas)
- agent_kit
- rag_hits and rag_manifest_hash
- brief-derived context from run state
- rich_roles / rich_capabilities / max_stories / primary_objective (AF path supports these)

Critical dependency:
- context_pack.core_journeys drives story coverage spread.

## 5) Output contract

Output is a stories list that is canonicalized through schema guards.

Canonicalization and constraints are enforced by:
- apps/api/maf/agents/_schema_guard.py

Quality expectations include:
- valid story shape
- stable IDs
- normalized fields
- capped acceptance criteria

## 6) MAF native behavior

Implementation entry:
- run_business_analyst_agent in apps/api/maf/agents/business_analyst.py

Important behavior in native path:
- Generates stories spread across journeys (coverage contract)
- Persona governance checks are applied
- Story output passes through canonicalize_stories
- NFR auto-linking support exists (validate.nfr_linker)

Known constants in native generator:
- stories per journey and max journey caps are deterministic

## 7) AF behavior (shadow/active)

Wrapper entry:
- run_business_analyst_agent_af in apps/api/af/agents/business_analyst.py

AF wrapper behavior:
- Uses schema-constrained generation via run_with_schema
- Enforces coverage contract in instructions:
  - exact target count (bounded)
  - use canonical journey IDs
  - distribute across journeys
  - persona alignment
- Emits input diagnostics via trace

Modes:
- native: use deterministic MAF output
- shadow: compute AF output and compare only
- active: AF stories replace native stories, then MAF normalization guard runs

## 8) MAF runner merge and guards

In apps/api/maf/runner.py for Business_Analyze:
1. Native BA stories are generated.
2. AF node is executed through af.runner.run_node.
3. Shadow mode emits af.shadow_compare.
4. Active mode can replace stories.
5. BA normalization guard is applied to enforce canonical personas/journeys and role governance.

Runner also emits rich step diagnostics:
- inputs_summary for journeys/personas/rag
- prompt_context coverage contract
- runner.ba_debug_inputs traces

## 9) Governance and role safety

Role alias and normalization controls are in:
- apps/api/maf/agents/normalize_guard.py
- apps/api/maf/agents/business_analyst.py (ROLE_ALIAS_MAP use)

If persona/journey mismatches occur, warnings are logged and normalization applies deterministic corrections.

## 10) State and persistence impact

Business Analyst updates:
- state.stories

Checkpoint/debug visibility:
- each completed node checkpoint stores updated stories
- inspect with:
  - GET /maf/debug/state/{run_id}/Business_Analyze
  - GET /maf/debug/diff/{run_id}/Business_Analyze
  - GET /maf/debug/rag/{run_id}/Business_Analyze

## 11) Downstream dependencies

Outputs from Business Analyst are used by:
- UIUX agent (screen derivation from stories)
- LeadDev agent (API/data model derivation from stories)
- Validator (quality scoring)
- Gap agent (story patching loop)

## 12) Relevant flags and settings

Global config:
- apps/api/config.py

AF config:
- apps/api/af/config.py

Most relevant:
- AF_AGENTS_MODE
- AF_MAX_PARSE_RETRIES
- AF_FAIL_ON_SCHEMA_ERROR
- MAF_RAG_MODE
- MAF_RAG_K
- MAF_RAG_MIN_SCORE

## 13) Testing references

Representative tests:
- apps/api/tests/phase10/test_phaseC_system_agent_shadow_parity.py
- apps/api/tests/phase10/test_phaseC_validator_agent_shadow_parity.py
- apps/api/tests/phase10/test_af_agents_use_run_with_schema.py
- apps/api/tests/test_maf_phase8_rag_provider.py

Also check benchmark and debug suites for run-level verification.

## 14) Troubleshooting

Symptom: Stories collapse to one journey.
- Verify context_pack.core_journeys is populated.
- Check runner.ba_debug_inputs trace and AF instructions coverage contract.

Symptom: Persona drift from user-selected roles.
- Verify state.rich_roles is set from rich brief.
- Check normalization guard warnings and role alias mapping.

Symptom: Active AF output structurally weak.
- Check AF schema parse retries and output validation traces.
- Confirm run_with_schema is being called by AF wrapper.

Symptom: Story count unexpectedly low.
- Check target/cap logic in AF wrapper.
- Check post-normalization filtering in MAF runner.

## 15) Practical flow summary

1. System_Analyze builds context_pack.
2. Business_Analyze consumes context_pack + rag + role context.
3. Native stories are generated deterministically.
4. AF may shadow or replace depending on mode.
5. Runner normalizes and checkpoints stories.
6. Downstream agents consume stories as primary artifact.
