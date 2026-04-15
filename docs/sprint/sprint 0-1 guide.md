# Sprint 0-1 Implementation Guide

This guide is built for your current AIMARES codebase, not a hypothetical rewrite. Your repo already has a deterministic MAF+AF pipeline, checkpoints, replay/resume paths, trace streaming, and shared contracts, so Sprint 0 and Sprint 1 should focus on freezing the benchmark and making every node inspectable rather than adding new agent behavior first.

The current canonical workflow is:

NodeA -> NodeB -> DDA_Prepare -> RAG_Search -> System_Analyze -> Business_Analyze -> UIUX_Design -> LeadDev_Plan -> Validate -> Gap_Apply -> Compose

The system already exposes replay/resume/checkpoint behavior through the MAF stack.

Your engineering rules and project guarantees already lock the most important constraints:

- fixed seed
- low temperature
- JSON-only outputs
- deterministic comparison
- reproducible testing

## Sprint 0 - Baseline Freeze

### Objective

Create one official, repeatable benchmark run so every later fix can be judged against a stable baseline.

### Why this sprint comes first

Your own project docs state that the system is meant to be deterministic, replayable, and checkpoint-backed, with fixed seed 42, temperature 0.0, and replay/resume support.

### Step 1 - Freeze the benchmark brief

Create one benchmark brief file in the repo, for example:

`apps/api/tests/benchmarks/hospital_management_benchmark_edition.json`

Include:

- title
- scope
- constraints
- optional domain hint only if you are intentionally testing override behavior

Use one benchmark that is rich enough to stress all major nodes:

- appointment scheduling
- OPD triage
- emergency intake
- inpatient admission/discharge
- lab diagnostics
- pharmacy dispensing
- billing and insurance
- admin and compliance workflows

### Step 2 - Freeze the run config

Use one exact environment profile for all Sprint 0 and Sprint 1 runs.

Recommended values based on your existing config:

- `USE_MAF=1`
- `AF_ENABLED=1`
- `AF_AGENTS_MODE=active`
- `AF_MODEL_PROVIDER=gemini`
- `AF_MODEL_ID=gemini-2.5-flash-lite`
- `AF_SEED=42`
- `AF_TEMPERATURE=0.0`
- `MAF_STRICT_JSON=1`
- `MAF_RAG_K=8`
- `MAF_MAX_ITERS=2`
- `MAF_MIN_QUALITY_DELTA=0.05`
- `AF_MAX_HISTORY_MESSAGES=18`
- `AF_HISTORY_KEEP_TAIL=8`
- `REPLAY_MODE=0` for normal run
- `REPLAY_MODE=1` for replay tests later

Save this in:

- `apps/api/.env.benchmark`
- `docs/debug/SPRINT0_ENV.md`

### Step 3 - Freeze the benchmark evaluation rubric

Create:

`docs/debug/SPRINT0_SCORECARD.md`

Score each run on:

- domain correctness
- role correctness
- story granularity
- UI realism
- API realism
- validation strictness
- trace completeness
- replay success
- bundle integrity

Keep it numeric so you can compare later runs.

### Step 4 - Produce the official golden run

Run the benchmark through the canonical entrypoint:

- POST `/maf/hello` from the UI or API client
- save the returned `run_id`
- save all checkpoint, thread, and artifact references

Your architecture already routes the UI to POST `/maf/hello`, streams via `/trace/{id}/stream`, and serves signed downloads afterward.

Create:

`docs/debug/SPRINT0_GOLDEN_RUN.md`

Record:

- benchmark brief file path
- exact env file used
- `run_id`
- model id
- seed
- temperature
- date
- artifact list
- whether replay/resume passed

### Step 5 - Save benchmark outputs as reference artifacts

Collect and store:

- manifest
- bundle zip
- trace jsonl
- checkpoints list
- threads by agent
- final stories output
- quality/gap outputs

The project already treats signed downloads, DB trace persistence, JSONL trace files, and checkpoint-backed runs as core runtime behavior.

### Step 6 - Add baseline tests

Add a dedicated benchmark test folder, for example:

`apps/api/tests/benchmark/`

Create at least these tests:

- `test_benchmark_run_starts.py`
- `test_benchmark_checkpoint_sequence.py`
- `test_benchmark_replay_works.py`
- `test_benchmark_resume_works.py`
- `test_benchmark_bundle_integrity.py`

What each should verify:

- run starts successfully
- node order matches canonical workflow
- checkpoints exist for expected nodes
- replay works without fresh LLM calls
- resume works from interruption
- manifest/checksum symmetry holds

Your docs already note passing tests for determinism, replay/resume, and manifest consistency, so this extends the same philosophy into a controlled benchmark suite.

### Step 7 - Test crash recovery on purpose

Use your existing crash simulation support:

- set `CRASH_AFTER_NODE=Business_Analyze`
- trigger a run
- verify that `run_id` is preserved
- verify `/maf/resume/{run_id}` resumes correctly

This behavior is explicitly documented in your current stack.

### Sprint 0 deliverables

- benchmark brief json
- benchmark env file
- scorecard md
- golden run md
- benchmark tests
- one stable golden `run_id`

### Sprint 0 acceptance criteria

Sprint 0 is done when:

- the same benchmark can be rerun with the same config
- checkpoint order is stable
- replay works
- resume works
- artifact integrity checks pass
- the benchmark becomes the official before/after yardstick for all future refactors

## Sprint 1 - Instrumentation and Node-by-Node Debugging

Implementation status (2026-04-14):

- Step 1 started/completed: shared node debug envelope added in apps/api/maf/state/debug_models.py
- Step 2 started/completed: runner emits structured node_started/node_completed/node_failed envelopes
- Step 3 started/completed: state diff helper added in apps/api/maf/state/state_diff.py and integrated in runner events
- Steps 4-10: pending

### Objective

Make every node debuggable with observable input, output, delta, trace, and failure reason.

### Why this sprint is next

You already have a rich pipeline and many moving parts. Without structured instrumentation, you cannot prove where basic stories are actually being introduced.

Your current architecture already includes:

- MAF workflow nodes
- AF node dispatch
- contracts/state
- trace sinks
- checkpoints
- SSE updates

### Step 1 - Define one standard node debug envelope

Create one shared shape for all nodes, for example in:

`apps/api/maf/state/debug_models.py`

Suggested fields:

- run_id
- node_id
- checkpoint_idx
- started_at
- ended_at
- status
- input_summary
- input_refs
- rag_refs
- output_summary
- output_refs
- state_fields_changed
- validation_status
- error_code
- error_message
- retry_count

Do not let each node invent its own debug format.

### Step 2 - Add pre-node and post-node capture hooks

Instrument the runner so every node emits:

- `node_started`
- `node_completed`
- `node_failed`

For each event, capture:

- node name
- checkpoint index
- timing
- key input/output summaries
- changed state fields

The architecture already has clear runner/workflow/state/checkpoint boundaries, so the cleanest place to do this is around node execution in the MAF runner path rather than inside each agent implementation.

### Step 3 - Add state diff generation

Create a helper like:

`apps/api/maf/state/state_diff.py`

It should compare:

- RunState before node
- RunState after node

Return only changed top-level and important nested fields, for example:

- domain_pack
- rag_hits
- context_pack
- story_set
- uiux_pack
- dev_plan
- quality_report
- gap_report
- artifacts

Store only the diff summary in trace, but allow full before/after snapshots in debug storage if needed.

### Step 4 - Capture per-node RAG evidence

For nodes that use grounding, log:

- query used
- top-k count
- source chunk ids
- short relevance summary

This is especially important for:

- RAG_Search
- System_Analyze
- Business_Analyze
- UIUX_Design
- LeadDev_Plan
- Validate
- Gap_Apply

Your architecture explicitly notes per-step context injection and preserved retrieval audit structures, so Sprint 1 should expose them cleanly.

### Step 5 - Expose node-level debug read APIs

Add read-only endpoints, for example:

- GET `/maf/debug/state/{run_id}/{node_id}`
- GET `/maf/debug/diff/{run_id}/{node_id}`
- GET `/maf/debug/rag/{run_id}/{node_id}`

These should return structured JSON only.

The point is simple: for any failing run, you should be able to inspect one node without digging manually through mixed logs.

### Step 6 - Add per-node validation status

For every node, record:

- schema parse success/failure
- JSON normalization success/failure
- retry count
- whether output was patched or repaired
- whether any guardrail/middleware warning fired

This is important because your AF layer already includes:

- schema guards
- replay guard
- quality gate middleware
- history cap

### Step 7 - Add latency and token observability to node debug

Capture:

- latency ms
- prompt token estimate if available
- output token estimate if available
- retry count
- truncation/history-cap applied or not

This makes it much easier to separate:

- quality failure
- context failure
- timeout/length failure

### Step 8 - Surface node debug in the UI

Add a developer-only panel in the run screen.

Suggested UI tabs:

- Trace
- Checkpoints
- Node Debug
- State Diff
- RAG Evidence

Your frontend already has live SSE hooks and pipeline visual state, so Sprint 1 should extend that rather than creating a separate debug app.

### Step 9 - Add instrumentation tests

Create tests such as:

- `test_node_started_event_emitted.py`
- `test_node_completed_event_contains_diff.py`
- `test_node_failure_event_contains_error.py`
- `test_rag_debug_payload_present_for_grounded_nodes.py`
- `test_debug_endpoint_returns_node_snapshot.py`

### Step 10 - Run the benchmark and inspect each node

Use the Sprint 0 golden brief and compare node-by-node:

- what entered the node
- what changed
- whether the node improved the state
- whether it introduced genericity or ambiguity

This is the whole point of Sprint 1: you are not fixing BA yet; you are proving where the weakness starts.

## Suggested File Touch List

### Sprint 0

- `apps/api/.env.benchmark`
- `apps/api/tests/benchmark/*`
- `apps/api/tests/fixtures/hospital_management_benchmark_edition.json`
- `docs/debug/SPRINT0_ENV.md`
- `docs/debug/SPRINT0_SCORECARD.md`
- `docs/debug/SPRINT0_GOLDEN_RUN.md`

### Sprint 1

- `apps/api/maf/runner.py`
- `apps/api/maf/state/debug_models.py`
- `apps/api/maf/state/state_diff.py`
- `apps/api/routers/maf_debug.py` or equivalent
- `apps/ui/src/app/run/[id]/*`
- `apps/ui/src/hooks/usePipelineSSE.ts`
- `apps/api/tests/debug/*`

## What Not To Do in Sprint 0-1

Do not yet:

- rewrite BA prompts
- redesign DDA catalogs
- change validator thresholds
- modify story decomposition logic

That comes later.

Sprint 0-1 should only do two things:

- freeze the benchmark
- make the pipeline observable

If you change agent logic too early, you lose the baseline and you will not know whether the improvement is real or accidental.

## Done Definition

### Sprint 0 is done when

- one benchmark brief is official
- one golden run is saved
- env is frozen
- replay/resume/crash tests pass
- benchmark outputs are archived

### Sprint 1 is done when

- every node emits structured start/completion/failure debug information
- state diff is inspectable per node
- grounded nodes show RAG evidence
- debug endpoints return useful data
- the UI can inspect node internals during a run
