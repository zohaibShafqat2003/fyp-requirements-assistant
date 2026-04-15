# Sprint 2 Complete

Last updated: 2026-04-14
Status: Completed and verified

## Scope Closed

Sprint 2 was delivered as hospital-first DDA refactor with cross-domain regression safety checks (finance and ecommerce), while keeping major RAG redesign deferred to Sprint 3.

## Implemented Deliverables

- Canonical benchmark updated:
  - apps/api/tests/benchmarks/hospital_management_benchmark_edition.json (rich_brief v2)
- Sprint 2 fixtures created:
  - apps/api/tests/sprint2/hospital_briefs/*.json (10 briefs)
  - apps/api/tests/sprint2/cross_domain_briefs/*.json (finance + ecommerce)
- Sprint 2 tests added:
  - apps/api/tests/sprint2/test_dda_hospital_domain_detection.py
  - apps/api/tests/sprint2/test_dda_hospital_role_governance.py
  - apps/api/tests/sprint2/test_dda_hospital_journey_detection.py
  - apps/api/tests/sprint2/test_dda_hospital_hint_override.py
  - apps/api/tests/sprint2/test_dda_hospital_determinism.py
  - apps/api/tests/sprint2/test_dda_trace_quality.py
  - apps/api/tests/sprint2/test_dda_finance_not_misclassified_as_hospital.py
  - apps/api/tests/sprint2/test_dda_ecommerce_not_misclassified_as_hospital.py
  - apps/api/tests/sprint2/test_dda_cross_domain_negative_keyword_protection.py
  - apps/api/tests/sprint2/test_sprint2_brief_fixture_integrity.py
- DDA catalog/journey hardening completed:
  - apps/api/dda/catalog/domain_catalog.yaml
  - apps/api/dda/catalog/hospital_journeys.yaml
  - apps/api/dda/catalog/finance_journeys.yaml
- DDA/RAG runtime resilience patch for Sprint 2 cross-domain resume:
  - apps/api/maf/providers/rag_provider.py
  - apps/api/tests/test_maf_phase8_rag_provider.py (coverage error fail-open regression test)

## Verification Evidence

Generated evidence files:

- docs/debug/SPRINT2_PLAN.md
- docs/debug/SPRINT2_SCORECARD.md
- docs/debug/SPRINT2_BAD_BASELINE.md
- docs/debug/SPRINT2_FIXED_RESULT.md
- docs/debug/SPRINT2_CROSS_DOMAIN_REGRESSION.md
- docs/debug/SPRINT2_MAIN_RUN_DEBUG.generated.json
- docs/debug/SPRINT2_HOSPITAL_DDA_SWEEP.generated.json
- docs/debug/SPRINT2_CROSS_DOMAIN.generated.json

Main hospital run evidence (from fixed result):

- run_id: 28027d47-7557-47a6-b843-b66f24663154
- session_id: 55bc6fa4-c3ed-4608-b1ce-b91580bbb230
- checkpoint last node: Compose
- download status: completed

Cross-domain evidence (from regression report):

- finance run_id: 20b29bd5-b4d5-44fe-89f1-9cdb59ee3f80
- ecommerce run_id: 3f89ac63-01e2-4f2e-9a75-e3f7a573241e
- both remained correctly classified (not hospital)

## Test Results

- pytest tests/sprint2 -q -> 12 passed, 0 failed
- pytest tests/test_maf_phase8_rag_provider.py -q -> 7 passed, 0 failed

## Acceptance Checklist

Functional:
- [x] Hospital benchmark detected as hospital
- [x] Hospital journeys improved and validated via stress sweep
- [x] Hospital role vocabulary preserved
- [x] Ontology remains enrichment (no silent replacement behavior introduced)
- [x] Confidence/rationale evidence present

Cross-domain safety:
- [x] Finance briefs not misclassified as hospital
- [x] Ecommerce briefs not misclassified as hospital
- [x] Domain hardening did not cause hospital over-detection in regression checks

Debuggability:
- [x] DDA state/diff evidence captured
- [x] Trace/rationale evidence captured
- [x] Deterministic repeat behavior covered by Sprint 2 tests

Compatibility:
- [x] Full hospital pipeline run reaches Compose
- [x] Cross-domain runs preserved via Sprint 2 fail-open RAG coverage guard until Sprint 3 index expansion

## Note For Sprint 3

RAG domain corpus/index completeness for non-hospital domains remains a Sprint 3 quality scope. Sprint 2 preserves runtime continuity by failing open on domain index coverage gaps during injection, preventing resume 500 failures while keeping explicit warnings in run evidence.
