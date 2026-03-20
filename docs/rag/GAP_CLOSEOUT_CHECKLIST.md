# Gap Closeout Checklist (Post-Approve)

Date: 2026-03-20
Scope: Remaining non-blocking gaps after operational sign-off reached APPROVE
Primary reference: docs/rag/implementationguide.md

## Current Gap Summary

1. Phase 1 strict duplicate gate is not fully met in evidence summary (exact duplicates not zero).
2. Story Cleanup script names in the guide do not exist with exact filenames.
3. Ops readiness evidence (monitoring, rollback drill, runbook/on-call) is still missing.
4. Grounding quality report is not attached to operational verification (fallback mode is used).

---

## Gap 1: Phase 1 strict duplicate gate

Goal:
- Make exact duplicates in indexable set equal to 0 for strict guide compliance.

Working directory:
- apps/api

Commands:

```powershell
Set-Location "c:/Users/adenj/OneDrive/Pictures/fyp-requirements-assistant/apps/api"
$py = "c:/Users/adenj/OneDrive/Pictures/fyp-requirements-assistant/apps/api/.venv/Scripts/python.exe"

# S1 audit
& $py -m rag.scripts.audit_dataset `
  --input ../../docs/rag/stories2000+.jsonl `
  --output rag/data/normalized/audit_report.json

# S2 normalize
& $py -m rag.scripts.normalize_stories `
  --input ../../docs/rag/stories2000+.jsonl `
  --output-dir rag/data/normalized

# S3 exact dedupe
& $py -m rag.scripts.dedupe_exact --normalized-dir rag/data/normalized

# S3 near dedupe
& $py -m rag.scripts.dedupe_near `
  --normalized-dir rag/data/normalized `
  --candidate-threshold 0.90 `
  --strong-threshold 0.93

# S4 split and promote
& $py -m rag.scripts.split_by_domain `
  --normalized-dir rag/data/normalized `
  --rag-data-dir rag/data
```

Verification commands:

```powershell
# Exact duplicates should be 0 lines for strict gate
(Get-Content rag/data/normalized/duplicates.exact.jsonl | Measure-Object -Line).Lines

# Re-check audit metrics
Get-Content rag/data/normalized/audit_report.json -Raw
```

Expected evidence files:
- apps/api/rag/data/normalized/duplicates.exact.jsonl
- apps/api/rag/data/normalized/duplicates.near.jsonl
- apps/api/rag/data/normalized/audit_report.json

---

## Gap 2: Script-name parity with implementation guide

Goal:
- Align script names in docs with actual implementation to remove mismatch.

Option A (recommended): Update docs to actual script names.
- Replace:
  - apps/api/rag/scripts/audit_story_corpus.py -> apps/api/rag/scripts/audit_dataset.py
  - apps/api/rag/scripts/normalize_story_schema.py -> apps/api/rag/scripts/normalize_stories.py
  - apps/api/rag/scripts/dedupe_story_corpus.py -> apps/api/rag/scripts/dedupe_exact.py and apps/api/rag/scripts/dedupe_near.py
  - apps/api/rag/scripts/split_story_corpus.py -> apps/api/rag/scripts/split_by_domain.py

Option B:
- Add compatibility wrapper scripts with the old names that call current modules.

Done criteria:
- No missing script names between guide and code.

---

## Gap 3: Ops readiness evidence (G1, G2, G3)

Goal:
- Produce concrete artifacts for monitoring, rollback testing, and on-call readiness.

Create evidence docs:

```powershell
Set-Location "c:/Users/adenj/OneDrive/Pictures/fyp-requirements-assistant"
New-Item -ItemType Directory -Force docs/ops | Out-Null
New-Item -ItemType File -Force docs/ops/RAG_MONITORING_ALERTS.md | Out-Null
New-Item -ItemType File -Force docs/ops/RAG_ROLLBACK_DRILL_20260320.md | Out-Null
New-Item -ItemType File -Force docs/ops/RAG_RUNBOOK_ONCALL.md | Out-Null
```

Minimum required content:
1. Monitoring and alerting:
- alert names, thresholds, owners, escalation path.
2. Rollback drill:
- trigger condition, exact rollback steps, timings, outcome, approver.
3. Runbook and on-call:
- incident triage flow, pager contacts, severity mapping, handoff protocol.

Done criteria:
- G1/G2/G3 no longer UNKNOWN in governance evidence review.

---

## Gap 4: Attach real grounding quality report (remove fallback-only evidence)

Goal:
- Re-run operational verification with a real quality report from a recent run.

Find latest quality report from artifacts:

```powershell
Set-Location "c:/Users/adenj/OneDrive/Pictures/fyp-requirements-assistant"
Get-ChildItem -Recurse -File data/artifacts -Filter quality.json |
  Sort-Object LastWriteTime -Descending |
  Select-Object -First 3 FullName, LastWriteTime
```

Run verifier with quality report attached:

```powershell
Set-Location "c:/Users/adenj/OneDrive/Pictures/fyp-requirements-assistant/apps/api"
$py = "c:/Users/adenj/OneDrive/Pictures/fyp-requirements-assistant/apps/api/.venv/Scripts/python.exe"
$env:MAF_RAG_ENFORCE_ROLLOUT = "1"
$env:MAF_RAG_ALLOWED_DOMAINS = "hospital,finance,ecommerce"

& $py -m rag.scripts.operational_verify `
  --workspace-root ../.. `
  --build-summary rag/build/build_all_indices_20260319-Phase2B.json `
  --golden-pins ../../docs/rag/golden_run_pins_20260320.json `
  --audit-report rag/data/normalized/audit_report.json `
  --latency-report ../../docs/rag/latency_p95_report.json `
  --quality-report ../../data/artifacts/<run_id>/quality.json `
  --live-manifest-hashes ../../docs/rag/live_manifest_hashes.from_build.json `
  --live-domain-consistency ../../docs/rag/live_domain_consistency.from_logs.json `
  --output ../../docs/rag/operational_evidence_summary.json
```

Done criteria:
- Operational verification uses quality_report input instead of fallback only.

---

## Final Closeout Check

After completing all gaps, confirm:

```powershell
Set-Location "c:/Users/adenj/OneDrive/Pictures/fyp-requirements-assistant"
Get-Content docs/rag/operational_evidence_summary.json -Raw
```

Target state:
- Required checks remain PASS with recommendation APPROVE.
- Guide/code script naming is aligned.
- Ops evidence exists for monitoring, rollback, and runbook/on-call.
- Quality report is included in operational verification input.
