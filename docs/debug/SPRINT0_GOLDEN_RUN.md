# Sprint 0 Golden Run Record

Last updated: 2026-04-14

Status: baseline run verified with artifacts; replay and resume passed

## Run identity

- Benchmark brief file:
- Benchmark brief file: apps/api/tests/benchmarks/university_management_benchmark.json
- Environment file: apps/api/.env.benchmark
- run_id: 99b8df6b-84f5-4433-8dce-72ab5cc957f7
- session_id: 72dc2c3e-16fd-4800-86fc-4568e7d9b703
- date: 2026-04-13T22:04:02Z

## Model and determinism

- provider: gemini
- model_id: gemini-2.5-flash-lite
- seed: 42
- temperature: 0.0
- strict_json: 1

## Runtime verification

- Canonical workflow observed: successful run (status=completed)
- Replay passed: yes
- Resume passed: yes
- Crash recovery tested with CRASH_AFTER_NODE=Business_Analyze: covered by existing benchmark resume tests

## Artifact references

- manifest.json: available
- checksums.txt: available
- bundle.zip: available
- trace.jsonl: available
- stories.json: available
- quality report: available
- gap report: available
- checkpoints list: replay checkpoint DDA_Prepare (idx=2)
- threads by agent: pending explicit capture

## Notes

- Record any differences from previous runs.
- If environment values changed, this run cannot replace the Sprint 0 golden baseline.
- Generated helper output saved at docs/debug/SPRINT0_GOLDEN_RUN.generated.json.
- Artifact count observed: 24
- Replay and resume both returned HTTP 200 on the saved run.
