# Phase 10 — Proof Suite (Parity • Determinism • Resilience • Replay)

## Goal
Phase 10 provides **repeatable, viva-ready proof** that the MAF pipeline is:
- **Comparable** to the legacy pipeline (parity)
- **Deterministic** under fixed configuration (determinism)
- **Resilient** to storage failures (run continues, evidence recorded)
- **Replayable** from checkpoints without agent/model steps (replay)
- **Retry-idempotent** on artifact persistence (no duplicate rows on retries)

This phase is intentionally implemented as:
- A focused **test suite** (`apps/api/tests/phase10/`)
- A **golden run script** (`apps/api/scripts/phase10/`) for the viva demo flow

---

## What Phase 10 Adds

### ✅ 1) Parity checks (legacy vs MAF)
A bounded comparison between legacy and MAF outputs:
- Same brief
- Comparable number of stories (within a tolerance)
- Both outputs satisfy a minimal, consistent story shape

Why “bounded”? The legacy pipeline is LLM-driven, while MAF is deterministic; Phase 10 asserts **domain-quality invariants** rather than requiring byte-identical equality.

### ✅ 2) Determinism proof (3 runs)
A three-run determinism test that verifies the stable digest of:
- `stories`
- `quality_report`
- `gap_report`
- `pins`

The digest uses canonical JSON serialization and excludes known timestamp keys.

### ✅ 3) Storage failure resilience
MAF compose/export is treated as **best-effort for storage uploads**:
- If an upload fails, the run continues
- Failures are surfaced as `storage_errors` from the compose tool
- The runner records durable evidence:
  - `run_warnings` entry of the form `storage_upload_failed:<kind>:<filename>`
  - A trace event `storage_upload_failed` with `{kind, filename, error}`

### ✅ 4) Retry idempotency
Artifact persistence is made **idempotent** by upserting on `(run_id, kind)`:
- retries do not create duplicate artifact rows
- the latest metadata is retained

### ✅ 5) Replay from checkpoint
A minimal replay API is added:
- `POST /maf/replay/{run_id}`
- loads the **latest checkpoint**
- calls compose directly (no agent/model steps)

This enables a viva flow where you:
1) run once
2) stop the server
3) restart
4) replay composition from the DB checkpoint

---

## Implementation Locations

### 1) Phase 10 tests and harness
Folder:
- `apps/api/tests/phase10/`

Files:
- `apps/api/tests/phase10/_harness.py`
  - canonical JSON digest helper (timestamp-dropping)
  - simple story shape validator
- `apps/api/tests/phase10/test_parity_old_vs_maf.py`
  - parity metrics between the legacy orchestrator runner and MAF runner
- `apps/api/tests/phase10/test_determinism_3_runs.py`
  - determinism proof across repeated MAF runs
- `apps/api/tests/phase10/test_storage_failure_resilience.py`
  - compose continues on storage failures and returns `storage_errors`
- `apps/api/tests/phase10/test_retry_idempotency.py`
  - repo-layer idempotency for artifact insertion
- `apps/api/tests/phase10/test_replay_from_checkpoint.py`
  - replay endpoint composes without agent calls

Operational note:
- Some CI/dev environments on Windows can crash when importing `torch`/`sentence-transformers`.
  Phase 10 tests patch the validation dedupe embedding loader to force the deterministic fallback path.

### 2) Best-effort storage behavior in compose
File:
- `apps/api/maf/tools/compose.py`

Behavior:
- per-artifact storage uploads are wrapped and failures are captured as:
  - `storage_errors: list[{kind, filename, error}]`
- compose still returns a valid output (with partial uploads)

### 3) Runner evidence for storage failures
File:
- `apps/api/maf/runner.py`

Behavior:
- converts compose `storage_errors` to:
  - `run_warnings` entries
  - `storage_upload_failed` trace events

### 4) Replay endpoint
File:
- `apps/api/routers/maf.py`

Endpoint:
- `POST /maf/replay/{run_id}`

Behavior:
- loads latest checkpoint
- composes from saved state
- returns replay metadata (`replay: true`)

### 5) Integrity verification compatibility (legacy vs MAF)
File:
- `apps/api/routers/download.py`

Behavior:
- integrity verification accepts either:
  - legacy manifest kind `bundle_json`, or
  - MAF manifest kind `manifest_json`

### 6) Artifact insertion idempotency
File:
- `apps/api/db/repo.py`

Behavior:
- `insert_artifact(...)` upserts existing row by `(run_id, kind)`.

---

## Golden Run Script (Viva Flow)
File:
- `apps/api/scripts/phase10/test_maf_golden_run.py`

What it does:
1) Calls `POST /maf/hello` with a fixed configuration
2) Uses download endpoints to fetch:
   - `manifest.json`
   - `checksums.txt`
3) Verifies sha256 checksums for downloadable artifacts
4) Prints provenance pins from the manifest:
   - `rag_manifest_hash`
   - `workflow_version`
   - `prompts_version`
   - `rules_version`
   - `run_config`

Integrity/provenance rule (important for viva + auditors):
- `manifest.json` is **self-describing**: it includes entries for `manifest.json` and `checksums.txt` inside `files[]`.
- Those two entries are marked `self_excluded: true` to avoid circular integrity dependencies.
  - `checksums.txt` is not listed inside itself (standard practice).
  - `checksums.txt` does include a hash for `manifest.json`.

Run configuration provenance rule:
- `manifest.run_config` is always **pinned and non-null** (provider/model_id/seed/temperature).
  Even if LLM/model calls are disabled or you run offline, the system records explicit values (e.g., `provider: "local"`, `model_id: "local-stub"`).

---

## Integration-Grade Proof (End-to-End)

Most Phase 10 tests are intentionally unit-style (fast, deterministic). To claim “complete system proof”, there is also a
live integration test that:
- calls real FastAPI endpoints
- downloads real signed URLs
- recomputes SHA-256 from downloaded bytes
- asserts `manifest.run_config` is pinned

File:
- `apps/api/tests/phase10/test_golden_run_integration.py`

Run (opt-in):
```powershell
cd apps/api
$env:PHASE10_INTEGRATION='1'
pytest -q tests/phase10/test_golden_run_integration.py
```

---

## How to Run

### Run the Phase 10 tests
```powershell
cd apps/api
pytest -q tests/phase10
```

### Run the golden script
```powershell
cd apps/api
.\.venv\Scripts\python.exe scripts/phase10/test_maf_golden_run.py
```

---

## Pass/Fail Signals (What to say in viva)
- **Parity**: “Legacy and MAF both produce valid stories and comparable coverage.”
- **Determinism**: “Three runs produce identical digests of core artifacts.”
- **Resilience**: “Storage errors don’t crash the run; warnings + trace evidence exist.”
- **Idempotency**: “Retries do not duplicate artifact rows; insert is upserted.”
- **Replay**: “The system can re-compose a bundle from the latest checkpoint without agent/model calls.”
