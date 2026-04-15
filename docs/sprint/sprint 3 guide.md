# Sprint 3 Implementation Guide - RAG Quality Refactor

Last updated: 2026-04-15

## Current Progress

- Step 1 completed: baseline reconciled and documented in docs/debug/SPRINT3_PLAN.md
- Step 2 completed: build/manifest/runtime audit documented in docs/debug/SPRINT3_BUILD_AUDIT.md
- Step 3 completed: bad baseline retrieval evidence documented in docs/debug/SPRINT3_BAD_BASELINE.md
- Steps 4+ are tracked in Sprint 3B/3C workstreams and should not be counted as completed in this Sprint 3 guide.
- Next active step in this guide: Step 4 retrieval probe set creation.

## Sprint Framing

This is the correct next sprint.

Sprint 3 should be treated as:

RAG quality + RAG freshness + manifest/build correctness + retrieval evidence enforcement.

Not just improve search, and not yet a full BA/SA redesign.

Sprint 2 completion already states non-hospital corpus/index completeness remains Sprint 3 scope, and Sprint 2 only added fail-open protection so runs do not crash on coverage gaps.

## 1. Sprint 3 Purpose

Main goal:

Make the RAG subsystem reliably load the correct current build, retrieve the right evidence, and provide strong enough grounded context that upstream nodes stop producing shallow, generic output.

Sprint 3 must prove retrieval is:

- domain-correct
- build-correct
- journey-aware
- role-aware where needed
- low-duplication
- replay-safe
- inspectable at node level

Sprint 3 must also verify this suspicion explicitly:

- old build still loaded
- wrong manifest hash pinned
- latest build not picked up
- non-hospital domains still using incomplete or weak corpora

## 2. Scope and Non-Scope

In scope:

- actual loaded RAG build verification
- pinned manifest verification
- corpus quality and chunk quality
- hospital corpus hardening
- finance and ecommerce corpus completion
- query construction quality
- retrieval filtering
- duplicate reduction
- reranking
- consistent rag_by_step
- RAG debug evidence
- retrieval regression tests
- end-to-end benchmark validation

Out of scope:

- full System Analyst redesign
- full Business Analyst redesign
- validator threshold redesign
- UIUX redesign
- LeadDev redesign
- composer redesign

Sprint order remains upstream to downstream. The immediate next move remains debugging RAG and System Analyst together.

## 3. Sprint 3 Benchmark Policy

Official main benchmark:

- apps/api/tests/benchmarks/hospital_management_benchmark_edition.json

Supporting benchmark policy:

- Hospital as primary quality target
- Finance as regression-protected and corpus-completion target
- Ecommerce as regression-protected and corpus-completion target

## 4. Sprint 3 Success Criteria

Functional:

- GET /rag/ready and run-time node evidence must show expected build and manifest hash for each tested domain.
- Hospital top-k evidence must materially cover:
  - appointment scheduling
  - OPD triage
  - inpatient admission/discharge
  - lab diagnostics
  - pharmacy
  - billing/insurance
  - emergency handling
  - role-specific edge cases

Technical:

- retrieval uses hard domain filtering
- retrieval is journey-aware
- role-aware retrieval is used where relevant
- duplicate reduction is in place
- optional rerank/MMR when noisy
- rag_by_step is consistent

Debuggability:

For each major node, inspectable values include:

- query used
- manifest hash used
- top-k hits
- relevance/diversity coverage
- redundancy

Cross-domain safety:

- finance and ecommerce runs must no longer rely on Sprint 2 fail-open as primary protection

## 5. Primary Files for Sprint 3

Primary implementation set:

- apps/api/rag/index.py
- apps/api/rag/builder.py
- apps/api/rag/scripts/build_all_indices.py
- apps/api/rag/scripts/normalize_stories.py
- apps/api/rag/scripts/split_by_domain.py
- apps/api/routers/rag.py
- apps/api/maf/providers/rag_provider.py
- apps/api/maf/providers/rag_query.py
- apps/api/maf/tools/rag.py

Verification and baseline context:

- docs/debug/SPRINT0_GOLDEN_RUN.md
- docs/debug/SPRINT1_NODE_REVIEW.generated.json
- docs/debug/SPRINT2_FIXED_RESULT.md
- docs/debug/SPRINT2_CROSS_DOMAIN_REGRESSION.md

## 6. Docs to Create in Sprint 3

Create these files:

- docs/debug/SPRINT3_PLAN.md
- docs/debug/SPRINT3_SCORECARD.md
- docs/debug/SPRINT3_BAD_BASELINE.md
- docs/debug/SPRINT3_BUILD_AUDIT.md
- docs/debug/SPRINT3_RETRIEVAL_SWEEP.generated.json
- docs/debug/SPRINT3_FIXED_RESULT.md
- docs/debug/SPRINT3_CROSS_DOMAIN_REGRESSION.md
- docs/debug/SPRINT3_CORPUS_GAP_LIST.md

Required contents:

SPRINT3_PLAN.md:

- scope
- benchmark
- active env
- active golden run
- files to touch
- tests to add
- change log

SPRINT3_SCORECARD.md scoring dimensions:

- build correctness
- manifest correctness
- domain filtering
- journey coverage
- role coverage
- relevance
- diversity
- redundancy control
- hospital retrieval fitness
- finance retrieval fitness
- ecommerce retrieval fitness
- determinism
- trace clarity

SPRINT3_BAD_BASELINE.md records:

- old build suspicion evidence
- weak/duplicate hits
- generic top-k
- missing journey coverage
- missing non-hospital coverage
- weak grounding passed to nodes

SPRINT3_BUILD_AUDIT.md records:

- latest build on disk per domain
- manifest hash on disk
- GET /rag/ready result
- manifest hash actually seen in fresh runs

SPRINT3_CORPUS_GAP_LIST.md records:

- missing or weak content by domain and journey

## 7. Step 1 - Reconcile Active Baseline

Before touching RAG code, confirm:

- benchmark file
- env file
- golden run id
- current RAG mode
- current RAG build layout

Use:

- Sprint 0 golden run
- Sprint 1 debug tools
- Sprint 2 cross-domain evidence

Record in docs/debug/SPRINT3_PLAN.md.

## 8. Step 2 - Audit Loaded Build and Manifest

Mandatory first check:

- GET /rag/ready

Then inspect node-level usage:

- GET /maf/debug/rag/{run_id}/System_Analyze
- GET /maf/debug/rag/{run_id}/Business_Analyze
- GET /maf/debug/rag/{run_id}/UIUX_Design
- GET /maf/debug/rag/{run_id}/LeadDev_Plan
- GET /maf/debug/rag/{run_id}/Validate

Record per domain:

- latest build path on disk
- latest manifest hash on disk
- /rag/ready manifest hash
- fresh run manifest hash by node
- whether pinned or default loader was used
- whether backend restart changes observed hash

Save in docs/debug/SPRINT3_BUILD_AUDIT.md.

## 9. Step 3 - Reproduce Baseline Retrieval Before Edits

Do not patch queries/corpora first.

For each major node capture:

- query used
- domain
- k
- manifest hash
- top-k source ids
- titles
- scores
- duplication level
- journey coverage
- role coverage

Nodes:

- System_Analyze
- Business_Analyze
- UIUX_Design
- LeadDev_Plan
- Validate

Record in docs/debug/SPRINT3_BAD_BASELINE.md.

## 10. Step 4 - Create Sprint 3 Retrieval Probe Set

Create folders:

- apps/api/tests/sprint3/
- apps/api/tests/sprint3/hospital_queries/
- apps/api/tests/sprint3/cross_domain_queries/

Hospital probes:

- appointment scheduling
- OPD triage
- emergency intake
- inpatient admission/discharge
- lab diagnostics
- pharmacy dispensing
- billing and insurance
- ward transfer
- discharge follow-up
- admin/compliance

Cross-domain probes:

- finance account opening/management
- finance loan workflow
- ecommerce browse/cart/checkout
- ecommerce fulfillment/returns

## 11. Step 5 - Verify Corpus Structure and Domain Separation

Inspect:

- apps/api/rag/data/ domain source folders
- apps/api/rag/build/<domain>/<glossary_version>/<index_version>/
- manifest.json
- meta.parquet
- true domain split quality
- canonical label consistency

Patch if weak:

- normalize_stories.py
- split_by_domain.py
- build_all_indices.py

Goal:

Each domain has sufficient clean source content and no mixed-domain chunk spillover.

## 12. Step 6 - Enforce One-Full-Story-Per-Chunk Policy

Enforce chunking that preserves one story with:

- role/persona
- journey
- business objective
- acceptance criteria set

Required chunk metadata:

- domain
- journey
- persona/role
- title
- stable id/doc_id
- quality tier metadata if used

## 13. Step 7 - Reduce Duplicate and Low-Signal Chunks

Preprocessing should remove:

- exact duplicates
- near-duplicate variants
- templated filler chunks
- tiny low-information fragments

Primary patch points:

- normalize_stories.py
- builder.py
- build_all_indices.py

Output to docs/debug/SPRINT3_CORPUS_GAP_LIST.md.

## 14. Step 8 - Enforce Hard Domain Filters Everywhere

Verify all runtime search paths pass strict domain filter in:

- routers/rag.py
- maf/tools/rag.py
- maf/providers/rag_provider.py
- AF wrapper path if applicable

Acceptance:

- finance queries do not retrieve hospital chunks except explicit failure-path tests.

## 15. Step 9 - Improve Journey-Aware Query Construction

Primary file:

- apps/api/maf/providers/rag_query.py

Build query from structured fields:

- domain
- primary journey
- node type
- key roles
- core actions
- critical constraints

Keep deterministic behavior:

- normalization
- length caps
- stable ordering

## 16. Step 10 - Add Role-Aware Retrieval Where Relevant

Apply strongly for:

- Business_Analyze
- UIUX_Design
- LeadDev_Plan
- Validate

Use:

- allowed roles from state.rich_roles
- key personas from context_pack
- journey-role combinations

## 17. Step 11 - Tune Ranking and Optional Reranking

Baseline and tune one change at a time for:

- RAG_HYBRID_ENABLED
- RAG_MMR_ENABLED
- RAG_HYBRID_DENSE_WEIGHT
- RAG_HYBRID_BM25_WEIGHT
- RAG_MMR_LAMBDA
- RAG_SEARCH_CANDIDATE_MULTIPLIER

Starting recommendation:

- hybrid on
- modest candidate pool expansion
- MMR on only when top-k is repetitive

Acceptance improves:

- relevance
- diversity
- journey coverage
- role coverage
- reduced redundancy

## 18. Step 12 - Ensure rag_by_step Consistency

Verify each injection path writes the same shape with query and manifest metadata and is visible via node debug.

Patch targets:

- maf/providers/rag_provider.py
- maf/tools/rag.py
- debug serializers if needed

## 19. Step 13 - Add Build Freshness and Manifest Safety Tests

Add tests:

- test_rag_ready_reports_loaded_manifest.py
- test_rag_latest_build_selected_after_restart.py
- test_rag_pinned_manifest_respected.py
- test_rag_manifest_hash_visible_in_debug.py
- test_rag_wrong_manifest_mismatch_raises_or_warns_correctly.py

## 20. Step 14 - Add Sprint 3 Hospital Retrieval Quality Tests

Add tests:

- test_rag_hospital_appointment_coverage.py
- test_rag_hospital_opd_triage_coverage.py
- test_rag_hospital_admission_discharge_coverage.py
- test_rag_hospital_lab_coverage.py
- test_rag_hospital_pharmacy_coverage.py
- test_rag_hospital_billing_insurance_coverage.py
- test_rag_hospital_emergency_coverage.py
- test_rag_role_specific_edge_case_coverage.py

Each verifies:

- domain filter correctness
- expected journey evidence in top-k
- duplicate ratio under threshold
- manifest hash present
- deterministic repeat behavior

## 21. Step 15 - Add Finance and Ecommerce Retrieval Tests

Add tests:

- test_rag_finance_account_management_coverage.py
- test_rag_finance_loan_workflow_coverage.py
- test_rag_ecommerce_checkout_coverage.py
- test_rag_ecommerce_fulfillment_coverage.py

Verify:

- no hospital contamination
- relevant domain chunks exist
- no fail-open dependence for normal path
- manifest/build correctness for both domains

## 22. Step 16 - Run Hospital Retrieval Sweep

Before full pipeline reruns, execute RAG-only sweep and score:

- relevance
- diversity
- role coverage
- journey coverage
- redundancy

Save to docs/debug/SPRINT3_RETRIEVAL_SWEEP.generated.json.

## 23. Step 17 - Run Full Hospital Benchmark End-to-End

Run canonical path:

NodeA -> NodeB -> DDA_Prepare -> RAG_Search -> System_Analyze -> Business_Analyze -> UIUX_Design -> LeadDev_Plan -> Validate -> Gap_Apply -> Compose

Inspect improvements vs Sprint 2:

- System_Analyze top-k quality
- less generic context_pack
- more domain-specific BA stories
- stronger role-specific flows
- fewer weak/generic validator findings

## 24. Step 18 - Run Finance and Ecommerce End-to-End Smoke

Run one finance and one ecommerce full smoke run.

Verify:

- correct domain retrieval
- correct manifest/build usage
- sufficient grounding
- no hospital bleed
- no ordinary-path dependence on fail-open

Record in docs/debug/SPRINT3_CROSS_DOMAIN_REGRESSION.md.

## 25. Step 19 - Score Sprint 3

Fill docs/debug/SPRINT3_SCORECARD.md with:

- build freshness correctness
- manifest correctness
- hospital retrieval relevance
- hospital journey coverage
- hospital role coverage
- duplicate reduction
- rerank effectiveness
- rag_by_step consistency
- finance retrieval fitness
- ecommerce retrieval fitness
- determinism
- trace clarity
- downstream SA improvement

## 26. Step 20 - Record Final Result

Update docs/debug/SPRINT3_FIXED_RESULT.md with:

- run_id
- benchmark file
- env file
- active build path per domain
- manifest hash per domain
- major query improvements
- rerank/duplicate fixes
- hospital coverage summary
- finance/ecommerce regression summary
- baseline vs fixed comparison

## 27. Recommended Commit Order

1. Sprint 3 docs, retrieval probe fixtures, scorecard shells
2. Build audit tooling and manifest verification tests
3. Corpus normalization/split/chunking cleanup
4. Duplicate reduction and one-story-per-chunk enforcement
5. Query builder improvements in rag_query.py
6. Hard filter and provider consistency fixes
7. Hybrid/rerank tuning changes
8. Hospital retrieval tests
9. Finance/ecommerce retrieval tests
10. Full benchmark reruns and fixed-result docs

## 28. What Not To Do in Sprint 3

Do not:

- redesign BA prompt/schema
- deeply redesign SA schema
- harden validator thresholds yet
- refactor UIUX/LeadDev output structure
- redesign composer

Sprint 3 remains retrieval-quality and retrieval-correctness focused.

## 29. Final Sprint 3 Summary

Sprint 3 is:

RAG quality refactor with build/manifest verification, corpus hardening, query intelligence, duplicate reduction, rerank tuning, and cross-domain retrieval completion.

Execution path:

reuse frozen hospital benchmark -> audit loaded build/hash -> reproduce baseline -> create probes -> harden corpus split/chunk quality -> reduce duplicates -> enforce hard filters -> improve journey-aware and role-aware queries -> tune hybrid/MMR only where evidence proves noise -> verify rag_by_step consistency -> add hospital tests -> add finance/ecommerce tests -> run hospital full benchmark -> run finance/ecommerce smoke validations -> score and sign off.