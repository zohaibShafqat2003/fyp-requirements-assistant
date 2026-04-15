# Sprint 1 Guide

Last updated: 2026-04-14

## Current Sprint Focus

Start Sprint 1 instrumentation: standard node debug envelope, state diff capture, and runner-level node lifecycle debug events.

## Goals

- [x] Freeze benchmark brief and baseline environment profile
- [x] Create Sprint 0 scorecard and golden-run record templates
- [x] Add Sprint 0 benchmark test suite for start/checkpoint/replay/resume/bundle integrity
- [x] Add Sprint 1 debug envelope contract and state diff helper
- [x] Instrument runner with node_started/node_completed/node_failed structured debug events
- [x] Add Sprint 1 debug read APIs for state/diff/rag endpoints
- [x] Surface Sprint 1 node debug panel in UI run screen
- [x] Complete Step 10 node-by-node debug inspection and save generated evidence

## In Progress

- Golden benchmark run verified (hospital benchmark, run_id: 416219ea-385e-4f27-9963-62aa7caf2af4): 24 artifacts available, replay passed, resume passed.
- Step 10 node review regenerated on successful run; only RAG_Search returns 404 as expected in per_step mode.

## Done

- Added benchmark brief JSON at apps/api/tests/benchmarks/hospital_management_benchmark_edition.json
- Added benchmark fixture mirror at apps/api/tests/fixtures/hospital_management_benchmark_edition.json
- Added frozen benchmark env profile at apps/api/.env.benchmark
- Added docs/debug/SPRINT0_ENV.md
- Added docs/debug/SPRINT0_SCORECARD.md
- Added docs/debug/SPRINT0_GOLDEN_RUN.md
- Added benchmark test package apps/api/tests/benchmark with:
- test_benchmark_run_starts.py
- test_benchmark_checkpoint_sequence.py
- test_benchmark_replay_works.py
- test_benchmark_resume_works.py
- test_benchmark_bundle_integrity.py
- Added benchmark execution helper: apps/api/tests/benchmark/run_sprint0_golden.py
- Verified suite passes locally: 6 passed.
- Added Sprint 1 shared debug envelope model at apps/api/maf/state/debug_models.py
- Added Sprint 1 state diff helper at apps/api/maf/state/state_diff.py
- Exported Sprint 1 debug helpers through apps/api/maf/state/__init__.py
- Instrumented runner step lifecycle in apps/api/maf/runner.py with:
- maf.node_started trace + debug envelope emission
- maf.node_completed trace + debug envelope emission with checkpoint_idx
- maf.node_failed trace + debug envelope emission with error fields
- Added Sprint 1 debug unit tests under apps/api/tests/debug:
- test_node_debug_models.py
- test_state_diff.py
- Added Sprint 1 debug read API routes in apps/api/routers/maf.py:
- GET /maf/debug/state/{run_id}/{node_id}
- GET /maf/debug/diff/{run_id}/{node_id}
- GET /maf/debug/rag/{run_id}/{node_id}
- Added Sprint 1 debug read API tests:
- apps/api/tests/debug/test_maf_debug_read_apis.py
- Added Sprint 1 UI node debug inspector tabs in apps/ui/src/components/pipeline/PipelineView.tsx:
- State tab
- Diff tab
- RAG tab
- Added Sprint 1 UI hooks:
- apps/ui/src/hooks/useNodeDebugDiff.ts
- apps/ui/src/hooks/useNodeDebugRag.ts
- Saved Step 10 node-by-node inspection evidence at docs/debug/SPRINT1_NODE_REVIEW.generated.json.
- Verified combined suites pass locally: 9 passed (tests/debug + tests/benchmark).
- Verified updated suites pass locally: 12 passed (tests/debug + tests/benchmark).

## Blockers

- No blocker for file/test scaffolding.
- Golden run record has been captured and updated.
- No active Sprint 0 operational blocker.

## Next

- Optional: capture explicit RAG_Search checkpoint evidence if workflow mode is switched from per_step.
- Proceed to next sprint tasks now that Sprint 0 and Sprint 1 verification evidence is saved.
