# Sprint 4 Plan

Last updated: 2026-04-21

## Step 1 - Plan Shell

- Active benchmark file: apps/api/tests/benchmarks/hospital_management_benchmark_edition.json
- Environment profile: apps/api/.env.benchmark
- Comparison run for current code-under-test: 9426ac8d-160b-438f-9983-827e105388bc
- Sprint 0 golden reference run: 99b8df6b-84f5-4433-8dce-72ab5cc957f7
- Branch: complete-till-sprint-3
- Commit: b87c31c
- Current retrieval pin seen in baseline state: 32207a39e203a6a9811ee434d6a842f237157e3947885cbc1da2141799da58b1
- Retrieval state reference: Sprint 3D fixed state with build version 20260415-011727

## Sprint 4 Scope (Steps 1-5)

- System_Analyze quality baseline and diagnosis
- context_pack grounding quality baseline
- No refactor code changes yet (analysis-only phase)

## Files In Scope

Primary implementation files:
- apps/api/maf/agents/system_analyst.py
- apps/api/af/agents/system_analyst.py
- apps/api/maf/agents/_schema_guard.py

Integration files:
- apps/api/maf/runner.py
- apps/api/af/runner.py
- apps/api/maf/workflow.py

Providers/tools in analysis scope:
- apps/api/maf/providers/rag_provider.py
- apps/api/maf/providers/rag_query.py
- apps/api/maf/tools/dda.py

## Planned Test Files

- apps/api/tests/sprint4/test_system_analyst_hospital_context_pack_quality.py
- apps/api/tests/sprint4/test_system_analyst_hospital_personas_are_canonical.py
- apps/api/tests/sprint4/test_system_analyst_hospital_journeys_are_canonical.py
- apps/api/tests/sprint4/test_system_analyst_rag_binding_present.py
- apps/api/tests/sprint4/test_system_analyst_determinism.py
- apps/api/tests/sprint4/test_system_analyst_finance_regression.py
- apps/api/tests/sprint4/test_system_analyst_ecommerce_regression.py
- apps/api/tests/sprint4/test_system_analyst_downstream_ba_improvement.py

## Acceptance Criteria (Sprint 4 end-state)

- context_pack is domain-correct, role-correct, journey-correct
- context_pack contains specific goals, meaningful risks, and meaningful assumptions
- RAG grounding is preserved and reflected semantically
- Output is deterministic and schema-safe
- Downstream BA quality improves measurably
- Finance and ecommerce remain regression-safe

## Step 4 - Current Native System_Analyze Logic Inspection (Before Edits)

Evidence source:
- apps/api/maf/agents/system_analyst.py
- apps/api/maf/runner.py
- apps/api/af/agents/system_analyst.py

Observed native behavior:
- Domain is taken from domain_pack with generic fallback.
- Roles are extracted from agent_kit deterministically.
- main_goals is built from scope plus a generic deterministic line.
- assumptions and risks are mostly static templates with limited contextual synthesis.
- core_journeys is composed from:
  - primary journey hint
  - role-keyword journey expansion
  - constraint-derived cross-cutting journeys
  - scope-derived journeys
  - minimum-size fallback padding
  - canonicalization and sorting
- Native path always runs first in runner.
- If AF mode is active, AF output can replace native context_pack, then journeys/personas are normalized and reconciled to canonical roles.

Step 4 diagnosis notes:
- Journey list can become over-expanded and mixed-granularity.
- Goals can remain broad capability bullets instead of benchmark-priority goals.
- risks and assumptions can remain generic across hospital contexts.
- context_pack rag_manifest_hash propagation should be verified and enforced.

## Step 5 - Target Quality Spec For Hospital

Target persona quality:
- Patient
- Doctor
- Nurse
- Receptionist
- Lab Technician
- Pharmacist
- Billing Officer
- Hospital Admin

Target journey quality:
- appointment / OPD flow
- emergency intake
- inpatient admission/discharge
- diagnostics/lab
- pharmacy/prescription
- billing/insurance
- compliance/admin support

Target grounding quality:
- main_goals linked to benchmark scope and top RAG evidence
- journeys selected by relevance first, canonicalized second
- risks tied to hospital operational and compliance realities
- assumptions tied to operating environment and constraints
- rag_hit_ids, rag_hit_titles, and rag_manifest_hash preserved and semantically reflected

## Step Completion Status (This change set)

- Step 1 complete
- Step 2 complete
- Step 3 complete
- Step 4 complete
- Step 5 complete
- Step 6 complete
- Step 7 complete
- Step 8 complete
- Step 9 complete
- Step 10 complete
- Step 11 complete
- Step 12 complete
- Step 13 complete
- Step 14 complete
- Step 15 complete
- Step 16 complete
- Step 17 complete
- Step 18 complete
- Step 19 complete
- Step 20 complete

## Step 6-8 Implementation Notes

Updated implementation files:
- apps/api/maf/agents/system_analyst.py
- apps/api/af/agents/system_analyst.py
- apps/api/maf/runner.py

Added Sprint 4 tests:
- apps/api/tests/sprint4/test_system_analyst_hospital_context_pack_quality.py
- apps/api/tests/sprint4/test_system_analyst_hospital_personas_are_canonical.py
- apps/api/tests/sprint4/test_system_analyst_hospital_journeys_are_canonical.py
- apps/api/tests/sprint4/test_system_analyst_determinism.py

Validation run:
- command: c:/Users/DELL/Documents/fyp-requirements-assistant/.venv/Scripts/python.exe -m pytest apps/api/tests/sprint4/test_system_analyst_hospital_context_pack_quality.py apps/api/tests/sprint4/test_system_analyst_hospital_personas_are_canonical.py apps/api/tests/sprint4/test_system_analyst_hospital_journeys_are_canonical.py apps/api/tests/sprint4/test_system_analyst_determinism.py -q
- result: 7 passed

## Step 9-12 Implementation Notes

Updated implementation files:
- apps/api/maf/agents/system_analyst.py
- apps/api/af/agents/system_analyst.py

Added Sprint 4 tests:
- apps/api/tests/sprint4/test_system_analyst_risks_assumptions_parity.py

Validation run:
- command: c:/Users/DELL/Documents/fyp-requirements-assistant/.venv/Scripts/python.exe -m pytest tests/sprint4 -q
- working directory: apps/api
- result: 11 passed

## Step 13 Implementation Notes

Updated implementation files:
- apps/api/maf/runner.py

Added Sprint 4 tests:
- apps/api/tests/sprint4/test_system_analyze_runner_step13_merge.py

Validation run:
- command: c:/Users/DELL/Documents/fyp-requirements-assistant/.venv/Scripts/python.exe -m pytest tests/sprint4 -q
- working directory: apps/api
- result: 13 passed

## Step 14-15 Implementation Notes

Updated test fixtures:
- apps/api/tests/sprint4/_system_analyst_fixtures.py

Added Sprint 4 tests:
- apps/api/tests/sprint4/test_system_analyst_rag_binding_present.py
- apps/api/tests/sprint4/test_system_analyst_finance_regression.py
- apps/api/tests/sprint4/test_system_analyst_ecommerce_regression.py
- apps/api/tests/sprint4/test_system_analyst_downstream_ba_improvement.py
- apps/api/tests/sprint4/test_system_analyze_trace_debug_quality.py

Validation run:
- command: c:/Users/DELL/Documents/fyp-requirements-assistant/.venv/Scripts/python.exe -m pytest tests/sprint4 -q
- working directory: apps/api
- result: 21 passed

## Step 16 Implementation Notes

Generated sweep artifact:
- docs/debug/SPRINT4_SYSTEM_ANALYST_SWEEP.generated.json

Method:
- executed deterministic System_Analyze sweep for:
  - hospital_canonical_roles
  - hospital_alias_roles
  - hospital_no_rag
- captured context_pack fields and downstream BA sample quality for each case.

## Step 17 Implementation Notes

Benchmark-level validation run:
- command: c:/Users/DELL/Documents/fyp-requirements-assistant/.venv/Scripts/python.exe -m pytest tests/benchmark -q
- working directory: apps/api
- result: 6 passed

System_Analyze full-path validation run:
- command: c:/Users/DELL/Documents/fyp-requirements-assistant/.venv/Scripts/python.exe -m pytest tests/sprint4/test_system_analyze_runner_step13_merge.py tests/sprint4/test_system_analyze_trace_debug_quality.py -q
- working directory: apps/api
- result: 3 passed

## Step 18 Implementation Notes

Added end-to-end cross-domain smoke tests:
- apps/api/tests/sprint4/test_system_analyze_cross_domain_smoke.py

Validation run:
- command: c:/Users/DELL/Documents/fyp-requirements-assistant/.venv/Scripts/python.exe -m pytest tests/sprint4/test_system_analyze_cross_domain_smoke.py -q
- working directory: apps/api
- result: 2 passed

Cross-domain report:
- docs/debug/SPRINT4_CROSS_DOMAIN_REGRESSION.md

## Step 19 Implementation Notes

Scorecard finalized with before/after deltas:
- docs/debug/SPRINT4_SCORECARD.md

Result:
- All Sprint 4 quality dimensions reached target score in current validation evidence.

## Step 20 Implementation Notes

Final fixed-result signoff updated:
- docs/debug/SPRINT4_FIXED_RESULT.md

Result:
- Sprint 4 documented as complete through Step 20 with latest run reference and validation evidence.
