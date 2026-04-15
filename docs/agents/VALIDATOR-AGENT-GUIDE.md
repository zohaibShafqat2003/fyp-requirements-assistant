# Validator Agent Guide

Last updated: 2026-04-14
Status: Source-of-truth guide for current implementation

## 1) What this agent does

Validator scores stories and cross-artifact consistency, then produces:
- quality_report
- gap_report

It is the governance gate for INVEST/ISO quality, coverage gaps, duplicates, grounding checks, and traceability consistency.

## 2) Where it lives (MAF and AF)

MAF deterministic implementation:
- apps/api/maf/agents/validator.py

AF wrapper:
- apps/api/af/agents/validator_agent.py

Orchestration:
- apps/api/maf/runner.py (Validate step)
- apps/api/af/runner.py
- apps/api/maf/workflow.py

Prompt asset reference:
- apps/api/prompts/v1/validator.md

## 3) Pipeline position

Node id:
- Validate

Order:
- Runs after LeadDev_Plan
- Produces quality and gap inputs for Gap_Apply

## 4) Inputs

Validator consumes:
- stories
- domain and ontology_ref
- core_journeys from context_pack
- key_personas from context_pack
- dev_plan
- uiux_pack
- rag_hits

This broad input set enables cross-artifact and grounding checks, not just story-only scoring.

## 5) Output contract

Native returns tuple:
- quality_report
- gap_report

AF wrapper output shape:
- { "quality_report": ..., "gap_report": ... }

Expected nested keys in quality_report include:
- global_summary
- story_scores
- recommendations
- ambiguity findings
- cross_artifact_report
- rag_grounding

Gap report includes:
- coverage summary and gaps
- dedupe details

## 6) MAF native behavior

Implementation entry:
- run_validator_agent / validate_outputs in apps/api/maf/agents/validator.py

Major validation stages:
- INVEST and ISO scoring
- ambiguity and weak-AC checks
- NFR over-linking checks
- cross-artifact consistency checks
- coverage and dedupe analysis
- grounding gate evaluation based on RAG evidence

Global status may be downgraded to warn/fail when gates are not met.

## 7) AF behavior

Wrapper entry:
- run_validator_agent_af in apps/api/af/agents/validator_agent.py

AF wrapper requires strict two-key top-level object and schema-constrained output.

Modes:
- native: deterministic validator output used
- shadow: compare only
- active: AF output can replace native only if structurally valid

In runner active mode, structural/type checks are applied before accepting AF quality output.

## 8) MAF runner merge logic

In apps/api/maf/runner.py Validate block:
1. native validator generates quality/gap reports
2. AF node invoked
3. shadow compare trace emitted in shadow mode
4. active AF output accepted only if structural guards pass
5. reports stored in state

Inputs summary and journey coverage diagnostics are logged before validation.

## 9) State impact and debug

Validator updates:
- state.quality_report
- state.gap_report

Debug endpoints:
- GET /maf/debug/state/{run_id}/Validate
- GET /maf/debug/diff/{run_id}/Validate
- GET /maf/debug/rag/{run_id}/Validate

## 10) Dependencies and downstream use

Gap_Apply consumes gap_report and quality_report.
Compose includes quality/gap artifacts in final bundle.

## 11) Relevant settings

Config sources:
- apps/api/config.py
- apps/api/af/config.py

Important thresholds are enforced in validator modules and policy logic, while AF behavior is mode-dependent.

## 12) Testing references

Representative tests:
- apps/api/tests/test_validator_cross_checks.py
- apps/api/tests/phase10/test_phaseC_validator_agent_shadow_parity.py
- apps/api/tests/phase10/test_af_agents_use_run_with_schema.py
- apps/api/tests/debug/test_maf_debug_read_apis.py

## 13) Troubleshooting

Symptom: quality_report unexpectedly pass with obvious gaps.
- inspect cross_artifact_report and rag_grounding in quality_report.
- verify core_journeys/key_personas passed from context_pack.

Symptom: AF active output rejected.
- check structure: global_summary dict, story_scores list, required fields.
- review schema parse retries and runner structural validation logs.

Symptom: gap_report seems empty.
- check coverage expected sets (journeys, roles, NFR categories).
- verify stories are canonical and non-empty.

Symptom: fail due to grounding gates.
- inspect rag_grounding gate breakdown and evidence coverage.
- verify RAG retrieval relevance and domain consistency.

## 14) Practical flow summary

1. Validate consumes stories + context + artifacts.
2. Native computes quality/gap reports with governance checks.
3. AF can shadow/replace (guarded).
4. Reports are checkpointed.
5. Gap_Apply uses them for remediation loop.
