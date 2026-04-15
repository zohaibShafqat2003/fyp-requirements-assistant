# Sprint 2 Plan

Last updated: 2026-04-14
Status: Implemented and validated

## Scope

Sprint 2 implemented as hospital-first DDA refactor with cross-domain regression protection.

In scope:
- DDA detector/catalog/journey hardening
- Hospital benchmark + hospital stress briefs
- Cross-domain regression checks (finance, ecommerce)
- DDA trace/state endpoint validation
- Sprint 2 focused pytest suite

Out of scope:
- RAG redesign
- SA/BA/UIUX/LeadDev redesign
- Validator/composer redesign

## Benchmark Anchors

- Main benchmark: apps/api/tests/benchmarks/hospital_management_benchmark_edition.json
- Env profile: apps/api/.env.benchmark
- Active hospital run_id (post-fix): 28027d47-7557-47a6-b843-b66f24663154
- Baseline reference run_id: 416219ea-385e-4f27-9963-62aa7caf2af4

## Files Touched

Core logic/config:
- apps/api/dda/catalog/domain_catalog.yaml
- apps/api/dda/catalog/hospital_journeys.yaml
- apps/api/dda/catalog/finance_journeys.yaml
- apps/api/dda/detector.py
- apps/api/tests/benchmark/run_sprint0_golden.py

Sprint 2 fixtures:
- apps/api/tests/sprint2/hospital_briefs/*.json (10 files)
- apps/api/tests/sprint2/cross_domain_briefs/*.json (2 files)

Sprint 2 tests:
- apps/api/tests/sprint2/test_dda_hospital_domain_detection.py
- apps/api/tests/sprint2/test_dda_hospital_role_governance.py
- apps/api/tests/sprint2/test_dda_hospital_journey_detection.py
- apps/api/tests/sprint2/test_dda_hospital_hint_override.py
- apps/api/tests/sprint2/test_dda_hospital_determinism.py
- apps/api/tests/sprint2/test_dda_finance_not_misclassified_as_hospital.py
- apps/api/tests/sprint2/test_dda_ecommerce_not_misclassified_as_hospital.py
- apps/api/tests/sprint2/test_dda_cross_domain_negative_keyword_protection.py
- apps/api/tests/sprint2/test_dda_trace_quality.py
- apps/api/tests/sprint2/test_sprint2_brief_fixture_integrity.py

Evidence outputs:
- docs/debug/SPRINT2_MAIN_RUN_DEBUG.generated.json
- docs/debug/SPRINT2_HOSPITAL_DDA_SWEEP.generated.json
- docs/debug/SPRINT2_CROSS_DOMAIN.generated.json

## API Endpoints Used

- POST /maf/hello
- GET /maf/checkpoints/{run_id}
- GET /maf/debug/state/{run_id}/DDA_Prepare
- GET /maf/debug/diff/{run_id}/DDA_Prepare
- GET /maf/debug/state/{run_id}/System_Analyze
- GET /maf/debug/rag/{run_id}/DDA_Prepare
- GET /download/{session_id}/info

## Test Execution

Command:
- pytest tests/sprint2 -q

Result:
- 12 passed
- 0 failed

## Change Log Summary

1. Added canonical rich_brief benchmark payload for hospital benchmark.
2. Added Sprint 2 stress fixtures (hospital + cross-domain).
3. Hardened hospital keyword and negative-keyword catalog.
4. Added finance domain catalog support + finance journeys.
5. Added hospital-specific journey entries for emergency/compliance/follow-up/admin.
6. Expanded domain hint alias mapping for hospital synonyms.
7. Added complete Sprint 2 test suite and verified green.
8. Collected and saved endpoint/state evidence artifacts.
