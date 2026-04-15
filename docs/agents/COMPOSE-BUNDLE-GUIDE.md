# Compose Bundle Guide

Last updated: 2026-04-14
Status: Source-of-truth guide for current implementation

## 1) What this component does

Compose is the terminal pipeline node that builds, stores, and references the final artifact bundle for a run.

It is responsible for:
- assembling canonical JSON and markdown/csv outputs
- generating bundle.zip
- generating manifest.json and checksums.txt
- persisting artifacts to storage
- returning artifact references to state
- surfacing storage failures as warnings (best effort)

## 2) Where it lives

Core compose implementation:
- apps/api/maf/tools/compose.py

AF wrapper:
- apps/api/af/tools/compose_tools.py

Runner compose step integration:
- apps/api/maf/runner.py

Artifact/state models and DB persistence are used through:
- maf.state.contracts
- orchestrator composer/storage helpers imported inside compose tool

## 3) Pipeline position

Compose is the final step:
... -> Validate -> Gap_Apply (optional loop) -> Compose -> completed

Node id:
- Compose

## 4) Input contract

tool_compose_bundle input:
- db, session_id, run_id, node_id
- state: full serialized RunState payload

Compose reads from state:
- brief
- domain_pack
- context_pack
- stories
- quality_report
- gap_report
- uiux_pack
- dev_plan
- agent_kit
- rag_hits
- rag_by_step
- pins
- notes
- maf metadata fields (iter_no, warnings, routing, etc.)

## 5) Output contract

tool_compose_bundle returns:
- artifacts: list[ArtifactRef]
- counts.artifacts
- counts.stories
- pins (pass-through)
- storage_errors: list of upload failures

Runner then:
- converts artifacts into ArtifactRef models
- stores state.artifacts
- converts storage_errors into run warnings and trace events

## 6) Artifact set produced

Core artifacts include:
- brief.json
- domain_pack.json
- rag_hits.json
- context_pack.json
- stories.json
- stories.md
- srs.md
- traceability.csv
- traceability_summary.json
- evidence_map.json
- api_spec.md
- uiux_spec.md
- devplan_spec.md
- gap_report.md
- quality_report.json
- gap_report.json
- trace.jsonl
- bundle.zip

Conditional artifacts:
- agent_kit.json (if available)
- rag_by_step.json (if available)
- uiux_pack.json (if available)
- dev_plan.json (if available)

Final provenance files:
- manifest.json
- checksums.txt

## 7) Manifest and checksum behavior

Compose builds manifest metadata with fingerprints such as:
- config_fingerprint
- rules_version
- glossary_version
- index_version
- prompts_hash/prompts_version
- rag_manifest_hash
- workflow_version
- run_config

Hard guard:
- run_config must be non-null, else RuntimeError.

Manifest/checksum consistency guard:
- assert_manifest_checksums_consistent is called before finalizing checksums upload.

Self-excluded placeholders:
- manifest.json and checksums.txt are represented in manifest files[] with self_excluded markers to avoid circular hashing dependencies.

## 8) Best-effort storage semantics

Uploads use _try_store wrapper:
- successful upload creates FileEntry + ArtifactRef
- failed upload appends entry to storage_errors
- compose continues despite partial failures

Runner post-processing:
- each storage error becomes a user-visible run warning
- each storage error emits storage_upload_failed trace

This prevents losing entire runs due to one backend storage issue.

## 9) Traceability and evidence linkage

Compose generates enriched traceability outputs:
- traceability.csv
- traceability_summary.json
- evidence_map.json

It also exports DB trace events to trace.jsonl, preserving node/tool lifecycle evidence for replay and audit.

## 10) AF path

When AF tools are enabled:
- runner dispatches compose calls to apps/api/af/tools/compose_tools.py

AF wrapper:
- checks allowlist
- calls same MAF core _compose_bundle_impl
- emits AF tool trace summaries

Again, one compose implementation is shared across MAF and AF wrapper execution.

## 11) Determinism guarantees

Determinism is maintained by:
- canonical JSON serialization for core artifacts
- sorted upload iteration over artifact keys
- consistent manifest/fingerprint construction
- explicit checksum consistency assertion
- fixed artifact naming and kind mapping

## 12) Common failure modes

1. Missing run_config
- Symptom: RuntimeError before manifest build.
- Cause: invalid/missing env-derived run config.
- Fix: verify compose/run config env and builder behavior.

2. Storage partial failures
- Symptom: storage_errors in compose output; warnings in run state.
- Cause: transient/object-store write issues.
- Fix: inspect storage key error entries and backend connectivity.

3. Invalid upstream artifact payloads
- Symptom: model validation/coercion warnings or compose failure.
- Cause: malformed quality/gap/uiux/devplan structures in state.
- Fix: inspect upstream node outputs and coercion warning traces.

## 13) Useful files for debugging

- apps/api/maf/tools/compose.py
- apps/api/af/tools/compose_tools.py
- apps/api/maf/runner.py
- docs/debug/SPRINT0_GOLDEN_RUN.md
- docs/debug/SPRINT1_NODE_REVIEW.generated.json
