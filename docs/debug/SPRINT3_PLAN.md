# Sprint 3 Plan

Last updated: 2026-04-14
Status: Steps 1-7 in progress (Steps 4-7 implemented)
Sprint focus: RAG quality refactor

## Scope

- Verify active runtime build and manifest hash correctness
- Improve corpus quality, chunk quality, and domain separation
- Enforce hard domain filtering and deterministic retrieval behavior
- Improve journey-aware and role-aware query construction
- Tune hybrid/MMR only where baseline evidence shows noise
- Ensure rag_by_step consistency and node-level inspectability
- Add hospital + cross-domain retrieval tests and benchmark validations

## Benchmark and Environment

- Main benchmark: apps/api/tests/benchmarks/hospital_management_benchmark_edition.json
- Frozen env profile: apps/api/.env.benchmark

## Step 1 Baseline Reconciliation (Completed)

### Baseline facts verified

- Benchmark file exists: apps/api/tests/benchmarks/hospital_management_benchmark_edition.json
- Env profile exists and is readable: apps/api/.env.benchmark
- Current env RAG mode: MAF_RAG_MODE=per_step
- Current env retrieval size: MAF_RAG_K=8

### Active golden-run reference in current docs

Current docs point to:

- run_id: 99b8df6b-84f5-4433-8dce-72ab5cc957f7
- session_id: 72dc2c3e-16fd-4800-86fc-4568e7d9b703
- source file: docs/debug/SPRINT0_GOLDEN_RUN.md

Note:

- Sprint history references also mention 416219ea-385e-4f27-9963-62aa7caf2af4 in older completion records.
- For Sprint 3 runtime evidence, 99b8df6b-84f5-4433-8dce-72ab5cc957f7 is the currently documented active golden run in the debug file.

### Current RAG build layout on disk

- Versioned builds present for all canonical domains:
	- apps/api/rag/build/hospital/1.0.0/20260414-211352/
	- apps/api/rag/build/finance/1.0.0/20260414-211352/
	- apps/api/rag/build/ecommerce/1.0.0/20260414-211352/
- Runtime readiness now reports:
	- index_version: 20260414-211352
	- hospital manifest hash: 400b4a965475831be85c880b3d5276e691e88d047df30f57a6f4825fe5467b2c
	- total_chunks (hospital): 516 (duplicate-controlled build)

## Baseline Inputs

- docs/debug/SPRINT0_GOLDEN_RUN.md
- docs/debug/SPRINT1_NODE_REVIEW.generated.json
- docs/debug/SPRINT2_FIXED_RESULT.md
- docs/debug/SPRINT2_CROSS_DOMAIN_REGRESSION.md

## Primary Files to Touch

- apps/api/rag/index.py
- apps/api/rag/builder.py
- apps/api/rag/scripts/build_all_indices.py
- apps/api/rag/scripts/normalize_stories.py
- apps/api/rag/scripts/split_by_domain.py
- apps/api/routers/rag.py
- apps/api/maf/providers/rag_provider.py
- apps/api/maf/providers/rag_query.py
- apps/api/maf/tools/rag.py

## Tests to Add

- apps/api/tests/sprint3/test_rag_ready_reports_loaded_manifest.py
- apps/api/tests/sprint3/test_rag_latest_build_selected_after_restart.py
- apps/api/tests/sprint3/test_rag_pinned_manifest_respected.py
- apps/api/tests/sprint3/test_rag_manifest_hash_visible_in_debug.py
- apps/api/tests/sprint3/test_rag_wrong_manifest_mismatch_raises_or_warns_correctly.py
- apps/api/tests/sprint3/test_rag_hospital_appointment_coverage.py
- apps/api/tests/sprint3/test_rag_hospital_opd_triage_coverage.py
- apps/api/tests/sprint3/test_rag_hospital_admission_discharge_coverage.py
- apps/api/tests/sprint3/test_rag_hospital_lab_coverage.py
- apps/api/tests/sprint3/test_rag_hospital_pharmacy_coverage.py
- apps/api/tests/sprint3/test_rag_hospital_billing_insurance_coverage.py
- apps/api/tests/sprint3/test_rag_hospital_emergency_coverage.py
- apps/api/tests/sprint3/test_rag_role_specific_edge_case_coverage.py
- apps/api/tests/sprint3/test_rag_finance_account_management_coverage.py
- apps/api/tests/sprint3/test_rag_finance_loan_workflow_coverage.py
- apps/api/tests/sprint3/test_rag_ecommerce_checkout_coverage.py
- apps/api/tests/sprint3/test_rag_ecommerce_fulfillment_coverage.py

## Work Log

- 2026-04-14: Sprint 3 guide created and aligned to backlog + codebase.
- 2026-04-14: Sprint 3 debug scaffold files created.
- 2026-04-14: Step 1 baseline reconciliation completed (benchmark/env/golden/build-layout captured).
- 2026-04-14: Runtime Step 2 and Step 3 baseline evidence captured and recorded in build audit and bad baseline docs.
- 2026-04-15: Step 4 implemented: retrieval probe fixtures created under apps/api/tests/sprint3/{hospital_queries,cross_domain_queries}/.
- 2026-04-15: Steps 5-7 implemented: corpus structure/chunk-integrity tests added and passing in apps/api/tests/sprint3/.
- 2026-04-15: Builder duplicate-control patch applied (skip duplicate chunk_id and exact duplicate content hash), then all-domain indexes rebuilt to 20260414-211352.
