# LeadDev Agent Guide

Last updated: 2026-04-14
Status: Source-of-truth guide for current implementation

## 1) What this agent does

LeadDev agent converts stories + UIUX + context into an implementation-ready development plan.

Primary output:
- dev_plan with API endpoints, data models, tasks, NFR controls, UI contracts, deployment notes, and architecture notes.

## 2) Where it lives (MAF and AF)

MAF deterministic implementation:
- apps/api/maf/agents/leaddev_agent.py
- domain helpers in apps/api/maf/agents/leaddev_domains.py

AF wrapper:
- apps/api/af/agents/leaddev_agent.py

Orchestration:
- apps/api/maf/runner.py (LeadDev_Plan step)
- apps/api/af/runner.py
- apps/api/maf/workflow.py

Prompt asset reference:
- apps/api/prompts/v1/leaddev.md

## 3) Pipeline position

Node id:
- LeadDev_Plan

Order:
- Runs after UIUX_Design
- Feeds Validate and Compose

## 4) Inputs

LeadDev consumes:
- stories
- uiux_pack
- context_pack
- domain_pack
- rag_hits/rag manifest hash
- rich_quality_flags and rich_capabilities (AF path)

## 5) Output contract

Output model:
- DevPlan in apps/api/maf/state/contracts.py

Expected sections include:
- api_endpoints
- data_models
- tasks
- nfr_controls
- ui_contracts
- architecture_notes
- deployment_notes

## 6) MAF native behavior

Implementation entry:
- run_leaddev_agent in apps/api/maf/agents/leaddev_agent.py

Native builder behavior:
- resolves domain-specific resources/entities
- infers relationships and endpoint contracts
- builds deterministic task graph and NFR controls
- stamps stable IDs for endpoints/contracts/tasks
- applies role/authz governance and pseudo-role filtering

## 7) AF behavior

Wrapper entry:
- run_leaddev_agent_af in apps/api/af/agents/leaddev_agent.py

AF wrapper enforces strict schema and extensive constraints in instructions:
- role governance for authz/permissions_required
- architecture constraint (modular monolith)
- required endpoint and model contract fields
- required tasks and infra controls
- required NFR categories and controls
- required UI contracts when screens exist

## 8) MAF runner merge and guards

In apps/api/maf/runner.py for LeadDev_Plan:
1. native dev plan generated
2. AF node invoked
3. shadow emits af.shadow_compare
4. active AF output may replace native
5. runner canonicalizes endpoint authz roles to allowed canonical roles

Runner logs rich step metadata:
- stories/screens counts
- context fields
- version pins and rag info

## 9) Governance and authz safety

Authz role validation and cleanup are enforced:
- roles must match canonical allowed set
- pseudo auth tokens are removed
- fallback role chosen deterministically if needed

References:
- apps/api/maf/agents/leaddev_agent.py
- apps/api/maf/runner.py active-path authz cleanup
- apps/api/maf/agents/normalize_guard.py

## 10) State impact and debug

LeadDev updates:
- state.dev_plan

Debug endpoints:
- GET /maf/debug/state/{run_id}/LeadDev_Plan
- GET /maf/debug/diff/{run_id}/LeadDev_Plan
- GET /maf/debug/rag/{run_id}/LeadDev_Plan

## 11) Downstream dependencies

Validator consumes dev_plan for:
- cross-artifact checks
- mapping completeness validation

Compose uses dev plan for:
- final artifact bundle generation

## 12) Relevant settings

Global and AF flags in:
- apps/api/config.py
- apps/api/af/config.py

Most relevant:
- AF_AGENTS_MODE
- AF_FAIL_ON_SCHEMA_ERROR
- AF_MAX_PARSE_RETRIES
- RAG settings for query/hit context feeding this node

## 13) Testing references

Look at:
- apps/api/tests/phase10/test_af_agents_use_run_with_schema.py
- apps/api/tests/test_validator_cross_checks.py
- benchmark/debug suites for pipeline-level verification

## 14) Troubleshooting

Symptom: Invalid endpoint authz roles.
- Check canonical role set from rich_roles/context_pack.key_personas.
- Inspect runner warnings for dropped/blocked roles.

Symptom: Missing required DevPlan sections.
- Verify AF schema output and parse retries.
- Confirm native fallback path in mode native/shadow.

Symptom: UI contracts mismatch with screens.
- Ensure uiux_pack.screens is populated and consistent.
- Verify contract generation logic and stable IDs.

Symptom: Overly generic architecture output.
- Validate domain resolution inputs and capability/entity hints.

## 15) Practical flow summary

1. receives stories + uiux + context.
2. native DevPlan built deterministically.
3. AF may shadow/replace depending on mode.
4. role/authz normalization enforced by runner.
5. dev_plan checkpointed and consumed by Validate/Compose.
