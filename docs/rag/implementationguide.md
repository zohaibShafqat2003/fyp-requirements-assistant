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

### Story Quality Remediation (Do This Before Index Build)
Current dataset behavior shows high template repetition and schema drift (for example empty persona values and repeated acceptance criteria). Fix this in Phase 1, not later phases.

#### Required Fixes
1. Canonicalize domain labels to exactly: hospital, finance, ecommerce.
2. Enforce required fields: id, domain, journey, persona, title, body, acceptance_criteria.
3. Reject empty or generic persona values. Keep an allowlist per domain and quarantine unknown values.
4. Create a content signature on normalized title + body + acceptance_criteria and remove exact template clones.
5. Run near-duplicate clustering by domain and journey, then keep one representative and quarantine the rest.
6. Add low-information checks for boilerplate stories (short generic bodies, repeated process flows, repeated acceptance triplets).
7. Keep quarantine outputs explainable by writing reason codes per record.

#### Required Audit Metrics
1. Missing-field counts per field.
2. Empty-persona count and persona distribution per domain.
3. Exact duplicate ratio and near-duplicate ratio.
4. Top repeated title/body/process_flow/acceptance_criteria templates.
5. Domain-label distribution before and after canonicalization.

#### Phase 1 Data Gates
1. Required-field pass rate = 100% for indexable records.
2. Empty persona records in indexable set = 0.
3. Canonical domain labels only = 100%.
4. Exact duplicates in indexable set = 0.
5. Near-duplicate ratio under agreed threshold (start at <= 15% per domain/journey after dedupe).

### 700 Thin Stories: Implementation Verdict And Fix Plan
Yes, stop here first. The issue is corpus inconsistency, not that every story is bad.

#### Current State Summary
1. Around 1998 records are richer structured stories.
2. Around 700 records are thin story-only records.
3. Thin records are concentrated in ecommerce (about 650) and hospital/healthcare (about 50).
4. Finance appears mostly in richer format.

#### Why This Must Be Fixed Before Retrieval Tuning
1. Schema mismatch: RAG expects canonical story objects, not mixed raw formats.
2. Weak retrieval signal: one-line stories carry less semantic context than rich stories.
3. Ranking unfairness: short generic stories can over-match and dominate top hits.
4. Trust risk: evidence citations from thin stories weaken grounding credibility.

#### Data Quality Tiers (Mandatory)
1. Gold: rich and trusted structured stories.
2. Silver: repaired thin stories with derived fields.
3. Quarantine: invalid, noisy, mismatched, or too-weak stories.

#### Required Corpus Layout
apps/api/rag/data/
|- raw/
|  |- stories2000+.jsonl
|- staging/
|  |- all.normalized.jsonl
|  |- duplicates.exact.jsonl
|  |- duplicates.near.jsonl
|  |- quarantine.invalid.jsonl
|  |- quarantine.low_quality.jsonl
|  |- audit_report.json
|- hospital/
|  |- stories.gold.jsonl
|  |- stories.silver.jsonl
|  |- stories.jsonl
|  |- glossary.yaml
|- finance/
|  |- stories.gold.jsonl
|  |- stories.silver.jsonl
|  |- stories.jsonl
|  |- glossary.yaml
|- ecommerce/
	 |- stories.gold.jsonl
	 |- stories.silver.jsonl
	 |- stories.jsonl
	 |- glossary.yaml

#### Thin Record Detection
Mark a record as thin when it contains only story-style text and lacks canonical fields such as persona, title, or body.

Required metadata flags:
1. source_quality = thin
2. schema_variant = story_only

#### Canonical Domain Mapping (Alias Only)
1. healthcare -> hospital
2. e-commerce -> ecommerce

Never map unrelated domains into hospital.

#### Deterministic Repair Rules For Thin Stories
1. body = original story text.
2. persona = extract from pattern As a/an <persona>, I want to ...
3. title = deterministic synthesis from the want-to clause.
4. business_objective = extract from the so-that clause.
5. tags = deterministic tags from domain, journey, and key nouns/verbs.
6. acceptance_criteria handling:
	 a. Preferred safe mode: acceptance_criteria = []
	 b. Optional mode: generated criteria go to draft_acceptance_criteria and must be marked derived_fields.generated = true

Do not present machine-generated acceptance criteria as original evidence.

#### Repaired Thin Story Shape (Canonical)
{
	"schema_version": "story-corpus/v2",
	"id": "US-C3-4235",
	"domain": "ecommerce",
	"journey": "shopping",
	"persona": "shopper",
	"agent": "ba",
	"kind": "story",
	"title": "Manage Orders",
	"body": "As a shopper, I want to manage my orders so that I can accurately track delivery status.",
	"story": "As a shopper, I want to manage my orders so that I can accurately track delivery status.",
	"business_objective": "Track delivery status accurately.",
	"process_flow": [],
	"acceptance_criteria": [],
	"tags": ["ecommerce", "shopping", "orders", "delivery"],
	"source": "C3_P1",
	"source_quality": "thin",
	"completeness_score": 0.45,
	"schema_variant": "story_only_repaired",
	"derived_fields": {
		"title": true,
		"persona": true,
		"business_objective": true,
		"tags": true,
		"acceptance_criteria": false
	}
}

#### Quarantine Rules For Repaired Stories
Move repaired stories to quarantine.low_quality.jsonl if any of these apply:
1. persona cannot be extracted.
2. body is too short or too generic.
3. title generation fails.
4. domain and journey are semantically mismatched.
5. statement is too vague for retrieval value.
6. near-duplicate of stronger gold content.

#### Gold, Silver, Quarantine Promotion Policy
1. Gold requires: title, persona, body, domain, journey, source, reasonable tags, and preferably original acceptance criteria or richer context.
2. Silver keeps repaired but still incomplete stories.
3. Quarantine excludes weak or untrusted stories from indexing.

#### First Build Recommendation
1. Always index all Gold.
2. Optionally include Silver with ranking penalty.
3. Exclude Quarantine entirely.

Recommended score weighting:
1. final_score = retrieval_score * quality_weight
2. Gold weight = 1.00
3. Silver weight = 0.88

#### Story Cleanup Pipeline (Before Index Build)
Phase S1: Audit
1. Script: apps/api/rag/scripts/audit_story_corpus.py
2. Output: thin vs rich counts, domain counts, missing fields, duplicate candidates, journey/persona distribution.

Phase S2: Normalize
1. Script: apps/api/rag/scripts/normalize_story_schema.py
2. Output: canonical domains, normalized casing, repaired thin stories, source_quality assignment.

Phase S3: Dedupe
1. Script: apps/api/rag/scripts/dedupe_story_corpus.py
2. Policy: exact content hash and near-duplicate similarity policy (candidate >= 0.90, strong >= 0.93).

Phase S4: Split And Promote
1. Script: apps/api/rag/scripts/split_story_corpus.py
2. Output per domain: stories.gold.jsonl, stories.silver.jsonl, and final promoted stories.jsonl.

Phase S5: Build
Only run index build after S1-S4 complete and quality gates pass.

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
- apps/api/rag/data/normalized/quarantine.schema.jsonl
- apps/api/rag/data/normalized/quarantine.template_duplicates.jsonl
- apps/api/rag/data/hospital/stories.jsonl
- apps/api/rag/data/finance/stories.jsonl
- apps/api/rag/data/ecommerce/stories.jsonl

### Exit Criteria
- Three clean domain corpora exist.
- Duplicate and quarantine reports are generated.
- Schema validation passes for all indexable records.
- Story quality gates pass before any index build.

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
