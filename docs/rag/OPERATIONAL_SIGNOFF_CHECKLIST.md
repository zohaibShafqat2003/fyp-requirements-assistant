# RAG Operational Sign-Off Checklist

Date: 2026-03-20
Scope: Production readiness and live operational evidence for multi-domain RAG rollout
Owner: ____________________
Release ID: ____________________
Environment: ____________________

## How To Use
- Mark each item as PASS, FAIL, or N/A.
- Add concrete evidence links/paths for every PASS item.
- Do not approve release if any required gate is FAIL.
- Keep this file and linked evidence immutable for audit.

## One-Command Verifier
From apps/api:

```bash
python -m rag.scripts.operational_verify --output ../../docs/rag/operational_evidence_summary.json
```

Generated machine-readable summary:
- docs/rag/operational_evidence_summary.json

Demo/live evidence command (recommended):

```bash
python -m rag.scripts.operational_verify \
  --live-manifest-hashes ../../docs/rag/live_manifest_hashes.sample.json \
  --live-domain-consistency ../../docs/rag/live_domain_consistency.sample.json \
  --output ../../docs/rag/operational_evidence_summary.json
```

Log-driven live verification (single command):

```bash
python -m rag.scripts.verify_live_logs \\
  --trace-file data/traces/<your-live-run>.trace.jsonl \\
  --expected-domain hospital \\
  --out-domain-consistency ../../docs/rag/live_domain_consistency.from_logs.json \\
  --out-evidence-summary ../../docs/rag/operational_evidence_summary.json
```

Notes:
- If `--trace-file` is omitted, the latest trace in `apps/api/data/traces` is used.
- `--live-manifest-hashes` is optional; if omitted, it is generated from build summary.

Status legend:
- [ ] Not started
- [~] In progress
- [x] Complete (PASS)
- [!] Complete (FAIL)

## Section A: Deployment Scope And Config Evidence

### A1. Canonical domains configured
- Required: hospital, finance, ecommerce all configured in deployment
- Status: [ ]
- Evidence:
  - Config export/screenshot: ____________________
  - Runtime startup logs showing all three: ____________________
- Reviewer: ____________________

### A2. Alias policy enforced (alias-only)
- Required aliases: healthcare -> hospital, e-commerce -> ecommerce
- Forbidden fallback: finance -> hospital or ecommerce -> hospital
- Status: [ ]
- Evidence:
  - Policy doc: docs/rag/DOMAIN_ALIAS_POLICY.md
  - Runtime config/code reference: ____________________
  - Negative test proof (forbidden fallback rejected): ____________________
- Reviewer: ____________________

### A3. Rollout guard controls set correctly
- Required controls:
  - MAF_RAG_ALLOWED_DOMAINS
  - MAF_RAG_ENFORCE_ROLLOUT=true for controlled rollout
- Status: [ ]
- Evidence:
  - Environment variable capture (redacted as needed): ____________________
  - Runtime log proving guard decision path: ____________________
- Reviewer: ____________________

## Section B: Live Runtime Index Evidence

### B1. Three true domain indexes live
- Required: each domain serving from its own pinned manifest hash
- Status: [ ]
- Evidence:
  - Hospital live manifest hash: ____________________
  - Finance live manifest hash: ____________________
  - Ecommerce live manifest hash: ____________________
  - Build summary reference: apps/api/rag/build/build_all_indices_20260319-Phase2B.json
  - Golden pin reference: docs/rag/golden_run_pins_20260320.json
- Reviewer: ____________________

### B2. Manifest integrity checks passed
- Required per domain: manifest.json and manifest.sha256 verified
- Status: [ ]
- Evidence:
  - Verification command output/logs: ____________________
  - Failure handling test (tampered manifest rejected): ____________________
- Reviewer: ____________________

### B3. Deterministic replay with pinned manifests
- Required: replay run returns same pinned hashes and expected artifacts
- Status: [ ]
- Evidence:
  - Replay command output: ____________________
  - Result artifact path: ____________________
- Reviewer: ____________________

## Section C: Retrieval Behavior Evidence

### C1. No cross-domain leakage in live traffic
- Required: evidence references and hit domains match requested domain
- Status: [ ]
- Evidence:
  - Domain consistency sample report: ____________________
  - Negative tests (cross-domain prompts): ____________________
  - Incident count for cross-domain leakage: ____________________
- Reviewer: ____________________

### C2. Hybrid + MMR live and active
- Required: upgraded retrieval path active in production
- Status: [ ]
- Evidence:
  - Runtime flags/config snapshot: ____________________
  - App logs/metrics proving hybrid and MMR branch execution: ____________________
  - Comparison against dense-only baseline in same env: ____________________
- Reviewer: ____________________

### C3. Latency p95 budget met
- Required: p95 within approved threshold
- Current reference report: docs/rag/latency_p95_report.json
- Status: [ ]
- Evidence:
  - Live p95 dashboard snapshot: ____________________
  - Query sample size and window: ____________________
  - Alert history in rollout window: ____________________
- Reviewer: ____________________

## Section D: Evidence-Bound Output Contracts

### D1. BA outputs include evidence references
- Required fields present and populated where applicable
- Status: [ ]
- Evidence: ____________________
- Reviewer: ____________________

### D2. UIUX outputs include evidence references
- Required fields present and populated where applicable
- Status: [ ]
- Evidence: ____________________
- Reviewer: ____________________

### D3. LeadDev outputs include evidence references
- Required fields present and populated where applicable
- Status: [ ]
- Evidence: ____________________
- Reviewer: ____________________

## Section E: Grounding Gates (Release Blockers)

### E1. Coverage thresholds pass
- BA >= 80%
- UI >= 80%
- LeadDev >= 80%
- Status: [ ]
- Evidence:
  - quality.json with rag_grounding section: ____________________
  - Coverage report link: ____________________
- Reviewer: ____________________

### E2. Unsupported critical items = 0
- Status: [ ]
- Evidence: ____________________
- Reviewer: ____________________

### E3. Dominant evidence collapse check pass
- Required: dominant evidence ratio <= 35% unless exception approved
- Status: [ ]
- Evidence: ____________________
- Exception ticket (if any): ____________________
- Reviewer: ____________________

### E4. Domain consistency gate pass
- Required: no mismatches between output domain and cited evidence domain
- Status: [ ]
- Evidence: ____________________
- Reviewer: ____________________

## Section F: Data And Build Provenance

### F1. Phase 1 quality gates were enforced before build
- Required:
  - required-field pass rate 100% for indexable
  - empty persona indexable = 0
  - canonical domains only
  - exact duplicates indexable = 0
  - near-duplicate ratio <= threshold
- Status: [ ]
- Evidence:
  - Audit report: apps/api/rag/data/normalized/audit_report.json
  - Quarantine reports: apps/api/rag/data/normalized/
- Reviewer: ____________________

### F2. Build artifacts complete per domain
- Required: vectors.faiss, meta.parquet, manifest.json, manifest.sha256
- Status: [ ]
- Evidence: ____________________
- Reviewer: ____________________

## Section G: Operational Safety

### G1. Monitoring and alerting in place
- Required metrics: latency p95, error rate, grounding gate failure rate, domain mismatch rate
- Status: [ ]
- Evidence: ____________________
- Reviewer: ____________________

### G2. Rollback plan tested
- Required: rollback to previous pinned manifests validated
- Status: [ ]
- Evidence:
  - Rollback test timestamp: ____________________
  - Rollback command/log: ____________________
  - Recovery validation proof: ____________________
- Reviewer: ____________________

### G3. Runbook and on-call readiness
- Required: runbook updated and on-call acknowledged
- Status: [ ]
- Evidence: ____________________
- Reviewer: ____________________

## Live Run Verification Log (Fill During Release)
- Start time (UTC): ____________________
- End time (UTC): ____________________
- Total queries sampled: ____________________
- Domains sampled: ____________________
- Gate failures observed: ____________________
- Incidents opened: ____________________
- Final release recommendation: APPROVE / HOLD

## Final Sign-Off

Release Manager
- Name: ____________________
- Decision: APPROVE / HOLD
- Date (UTC): ____________________
- Signature: ____________________

Tech Lead
- Name: ____________________
- Decision: APPROVE / HOLD
- Date (UTC): ____________________
- Signature: ____________________

QA Lead
- Name: ____________________
- Decision: APPROVE / HOLD
- Date (UTC): ____________________
- Signature: ____________________

Security/Compliance
- Name: ____________________
- Decision: APPROVE / HOLD
- Date (UTC): ____________________
- Signature: ____________________

## Hard Release Rule
Release is blocked unless all required gates in Sections A-E are PASS and final sign-off is APPROVE by required approvers.
