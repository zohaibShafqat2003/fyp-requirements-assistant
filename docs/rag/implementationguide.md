# RAG Scale Implementation Plan For This Project

## Goal
Upgrade the current RAG stack from single-domain behavior into a reliable multi-domain system for hospital, finance, and ecommerce, with evidence-backed outputs and measurable quality gates.

## Project Principles
- Keep deterministic behavior and pinned-manifest replay.
- Keep story-level chunks.
- Keep FlatIP at current dataset size.
- Prevent cross-domain leakage in production.
- Treat grounding as a release gate, not only an observability metric.

## Phase 0: Alignment And Freeze (1 day)
### Steps
1. Freeze baseline metrics from current main branch.
2. Confirm canonical domain names: hospital, finance, ecommerce.
3. Confirm alias policy and remove non-alias fallbacks from scope.
4. Approve phased rollout and acceptance thresholds.

### Files In Scope
- apps/api/rag/index.py
- docs/rag/RAG_IMPLEMENTATION.md

### Deliverables
- Baseline snapshot document.
- Approved domain/alias policy.

### Exit Criteria
- Team sign-off on target architecture and thresholds.

## Phase 1: Data Readiness Pipeline (3-5 days)
### Steps
1. Add corpus folders for raw, normalized, quarantine, and domain splits.
2. Build dataset auditor to report shape distribution and missing fields.
3. Normalize mixed record shapes into a single canonical schema.
4. Apply deterministic text normalization.
5. Compute exact content hash and exact dedupe.
6. Run near-duplicate pass by domain and journey.
7. Quarantine invalid and low-quality records.
8. Split normalized corpus into hospital, finance, ecommerce files.

### Files In Scope
- apps/api/rag/scripts/audit_dataset.py
- apps/api/rag/scripts/normalize_stories.py
- apps/api/rag/scripts/dedupe_exact.py
- apps/api/rag/scripts/dedupe_near.py
- apps/api/rag/scripts/split_by_domain.py

### Deliverables
- apps/api/rag/data/normalized/all.normalized.jsonl
- apps/api/rag/data/normalized/audit_report.json
- apps/api/rag/data/normalized/duplicates.exact.jsonl
- apps/api/rag/data/normalized/duplicates.near.jsonl
- apps/api/rag/data/normalized/quarantine.invalid.jsonl
- apps/api/rag/data/normalized/quarantine.low_quality.jsonl
- apps/api/rag/data/hospital/stories.jsonl
- apps/api/rag/data/finance/stories.jsonl
- apps/api/rag/data/ecommerce/stories.jsonl

### Exit Criteria
- Three clean domain corpora exist.
- Duplicate and quarantine reports are generated.
- Schema validation passes for all indexable records.

## Phase 2: Multi-Domain Build System (2-3 days)
### Steps
1. Add per-domain glossary loading.
2. Add build_all_indices orchestration.
3. Build immutable versioned indexes for all three domains.
4. Extend manifest with corpus quality stats.
5. Extend meta.parquet with ranking and grounding metadata.

### Files In Scope
- apps/api/rag/builder.py
- apps/api/rag/glossary.py
- apps/api/rag/scripts/build_all_indices.py

### Deliverables
- rag/build/hospital/<glossary_version>/<index_version>/
- rag/build/finance/<glossary_version>/<index_version>/
- rag/build/ecommerce/<glossary_version>/<index_version>/
- manifest hashes for all three builds

### Exit Criteria
- All three indexes build successfully in one run.
- Each index contains vectors.faiss, meta.parquet, manifest.json, manifest.sha256.
- Build is deterministic under same input and version.

## Phase 3: Retrieval Quality Upgrade (3-5 days)
### Steps
1. Implement MMR in search flow.
2. Add BM25 lexical retriever over normalized text.
3. Add fused scoring: dense + lexical.
4. Add node-level retrieval policy (k, min_score, preferences).
5. Remove production fallback mapping from finance/ecommerce to hospital.

### Files In Scope
- apps/api/rag/index.py
- apps/api/maf/providers/rag_provider.py

### Deliverables
- Dense + MMR retrieval path.
- Hybrid retrieval path.
- Node policy config integrated with inject_rag.

### Exit Criteria
- No cross-domain leakage.
- Retrieval diversity improves versus dense-only baseline.
- Latency remains within acceptable p95 budget.

## Phase 4: Evidence-Bound Contracts (2-4 days)
### Steps
1. Expand stored RAG hit contract in MAF state.
2. Add evidence fields to BA outputs.
3. Add evidence fields to UIUX outputs.
4. Add evidence fields to LeadDev outputs.
5. Ensure composer includes evidence in artifacts.

### Files In Scope
- apps/api/maf/state/contracts.py
- apps/api/maf/providers/rag_provider.py
- apps/api/compose

### Deliverables
- Evidence-aware contracts and state snapshots.
- Artifacts carrying evidence_ids and grounding status.

### Exit Criteria
- BA/UIUX/LeadDev outputs include evidence references.
- Traceability artifacts expose evidence mapping.

## Phase 5: Grounding Gates In Validation (2-3 days)
### Steps
1. Add grounding coverage checks.
2. Add unsupported-item fail conditions.
3. Add dominant-evidence collapse check.
4. Add domain-consistency checks between outputs and evidence.
5. Emit grounding metrics into quality reports.

### Files In Scope
- apps/api/validate
- apps/api/maf

### Deliverables
- quality.json includes rag_grounding section.
- Validation can fail weakly grounded runs.

### Exit Criteria
- Coverage thresholds enforced.
- Unsupported critical items blocked.

## Phase 6: Evaluation And Rollout (2-4 days)
### Steps
1. Create labeled eval queries per domain.
2. Run baseline and upgraded evaluations.
3. Compare Recall@k, MRR, NDCG, redundancy ratio, and grounding coverage.
4. Freeze golden run with pinned versions.
5. Publish rollout report and operational thresholds.

### Files In Scope
- apps/api/rag/eval
- apps/api/rag/scripts/eval_rag.py
- docs/rag

### Deliverables
- eval/hospital_queries.json
- eval/finance_queries.json
- eval/ecommerce_queries.json
- before_vs_after_metrics.json
- rollout summary report

### Exit Criteria
- Measurable quality improvement documented.
- Golden run and pinned hashes archived.

## Implementation Backlog By Area
### Data
- Audit tool
- Normalizer
- Exact and near dedupe
- Quarantine handling

### Retrieval
- MMR
- Hybrid dense + BM25
- Node policy
- Alias cleanup

### Contracts And Artifacts
- RagHitMaf expansion
- Evidence fields in BA/UIUX/LeadDev
- Evidence summary outputs

### Validation
- Grounding fail gates
- Coverage thresholds
- Domain consistency checks

## Recommended Thresholds (Initial)
- BA evidence coverage >= 80%
- UI screens evidence-linked >= 80%
- LeadDev endpoints evidence-linked >= 80%
- Unsupported critical items = 0
- Dominant evidence ratio <= 35% unless justified

## Risk Controls
- Keep all changes feature-flagged per phase.
- Keep backward compatibility for legacy manifest reads.
- Roll out by domain if needed: hospital first, then finance, then ecommerce.

## Definition Of Done (Project)
- Three true domain indexes in production.
- No fallback-based cross-domain retrieval.
- Hybrid + MMR retrieval live and measured.
- BA/UIUX/LeadDev outputs evidence-bound.
- Validation fails weakly grounded outputs.
- Before/after metrics and golden replay bundle published.
