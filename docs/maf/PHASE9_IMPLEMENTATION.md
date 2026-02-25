# Phase 9 — Manifest + Checksums + Version Pinning (Implementation)

## Goal
Phase 9 makes the exported bundle **tamper-evident** and **academically defensible** by proving a run used the same:
- Data (RAG index)
- Instructions (workflow graph + prompts + rules)
- Run configuration (seed/temperature/model)

The key output is `manifest.json` + `checksums.txt` such that anyone can independently verify integrity and provenance.

---

## What Phase 9 Adds

### ✅ manifest.json includes provenance
The bundle manifest now includes the required provenance fields:
- `rag_manifest_hash` — pinned SHA-256 of the RAG index `manifest.json`
- `workflow_version` — hash of the workflow graph definition (nodes + edges + guards)
- `prompts_version` — hash of prompt templates + policy templates
- `rules_version` — hash of validation rules + thresholds + ambiguity catalog inputs
- `run_config` — run configuration snapshot (e.g., `seed`, `temperature`, `model_id`, `provider`)

### ✅ checksums.txt covers all exported artifacts
`checksums.txt` is generated from the actual uploaded artifact list so it includes hashes for:
- `bundle.zip`
- all exported JSON/MD/CSV/JSONL artifacts
- `manifest.json`

Note: `checksums.txt` does not include itself (standard practice).

Manifest self-describing rule:
- `manifest.json -> files[]` includes entries for both `manifest.json` and `checksums.txt`.
- Those two meta-file entries are marked `self_excluded: true` to avoid circular integrity dependencies.
  - `checksums.txt` is not listed inside itself.
  - `checksums.txt` does include a hash for `manifest.json`.

### ✅ poison-pill best-effort is recorded
When the poison-pill / best-effort guard triggers, the runner marks the run as best-effort and records a warning. This is persisted into the exported manifest under `maf`:
- `maf.best_effort` (boolean)
- `maf.run_warnings` (list of strings, e.g. `best_effort_stop:poison_pill`)

---

## Implementation Locations

### 1) Bundle manifest schema + builder
File: `apps/api/orchestrator/bundle_manifest.py`

Changes:
- `schema_version` bumped to `bundle-manifest/v2`
- Added support for:
  - `rag_manifest_hash`
  - `workflow_version`
  - `prompts_version`
  - `rules_version`
  - `run_config`

These fields are written into the root of the manifest and also remain compatible with the existing `fingerprints` block (for backward compatibility / older DB fields).

### 2) Compose/export wiring (manifest + checksums generation)
File: `apps/api/maf/tools/compose.py`

Responsibilities:
- Builds canonical artifacts (`brief.json`, `domain_pack.json`, `context_pack.json`, `stories.json`, `quality_report.json`, etc.)
- Uploads artifacts, then produces tamper-evident metadata:
  1) Upload `manifest.json`
  2) Generate `checksums.txt` from the uploaded set (so `manifest.json` is included)

Provenance inputs:
- **RAG pin**: from `state.pins.rag_manifest_hash` and/or `RunDB.rag_manifest_hash`
- **Workflow version**: hash computed from the workflow descriptor
- **Prompts version**: hash computed from prompt templates directory
- **Rules version**: hash computed from rules + ambiguity catalog + thresholds
- **Run config**: snapshot read from `RunDB.config_json`

### 3) Deterministic hashing utilities
File: `apps/api/maf/state/hashing.py`

Used functions:
- `compute_workflow_version(workflow_descriptor)`
- `compute_prompts_version(prompts_dir)`
- `compute_rules_version(rules_md_path, thresholds, domain_catalogs)`

The hashing utilities follow Phase 0 determinism rules:
- canonical JSON serialization
- stable ordering

### 4) Workflow descriptor source
File: `apps/api/maf/workflow.py`

Provides `get_workflow_descriptor()` which is the canonical graph definition used for `workflow_version`.

### 5) Poison-pill / best-effort
File: `apps/api/maf/runner.py`

When the validator loop decides to stop (including poison-pill stagnation guard), the runner:
- appends a warning (`best_effort_stop:<guard>`) to `run_warnings`
- sets `best_effort=True`

These are exported into the manifest via the `maf` section.

---

## Data Model / Manifest Schema

### Manifest schema version
- `bundle-manifest/v2`

### Key fields (root-level)
- `schema_version`
- `session_id`, `run_id`
- `generated_at_utc`
- `rag_manifest_hash`
- `workflow_version`
- `prompts_version`
- `rules_version`
- `run_config`
- `files[]` (integrity-covered files have `sha256`; `self_excluded` meta files may omit it)

### Tamper-evidence verification
To verify bundle integrity:
1) Download artifacts listed in `manifest.json`
2) Compute SHA-256 for each file and compare to:
  - `manifest.json -> files[].sha256` (for non-`self_excluded` entries)
   - `checksums.txt` entries
3) Compare provenance hashes across runs to confirm identical data + instructions:
   - `rag_manifest_hash`
   - `workflow_version`
   - `prompts_version`
   - `rules_version`

---

## Tests

Added:
- `apps/api/tests/test_phase9_manifest_checksums.py`
  - Asserts schema `bundle-manifest/v2`
  - Asserts required provenance fields appear
  - Asserts `checksums.txt` is deterministic (sorted) and includes the expected file list

Run:
```powershell
cd apps/api
.\.venv\Scripts\python -m pytest -q
```

---

## Notes / Compatibility
- Older tooling that expects `bundle-manifest/v1` must be updated to accept `v2`.
- The manifest still includes the existing `fingerprints` block for continuity with earlier phases.
- `prompts_version` is preferred for Phase 9; `fingerprints.prompts_hash` remains as a fallback when needed.
