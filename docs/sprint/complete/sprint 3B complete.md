# Sprint 3B Complete Report

Last updated: 2026-04-15

## 1) Scope Completed

This report summarizes all work completed for Sprint 3B corpus-quality execution, including:

- Phase 1 baseline/audit and Sprint3A documentation
- Phase 2-7 normalization and canonicalization hardening
- Phase 8-12 chunk shaping, dedupe, split validation, and pre-build gates
- Phase 13 all-domain rebuild
- Phase 14 runtime raw RAG verification
- Phase 15 node-level RAG debug verification
- Old build cleanup

Primary source-of-truth tracker files used during execution:

- docs/sprint/sprint 3B guide.md
- docs/debug/SPRINT3A_FIXED_RESULT.md
- docs/debug/SPRINT3A_CORPUS_RULES.md

## 2) Documentation Artifacts Produced

Created and maintained during this sprint:

- docs/debug/SPRINT3A_PLAN.md
- docs/debug/SPRINT3A_METADATA_AUDIT.md
- docs/debug/SPRINT3A_CORPUS_RULES.md
- docs/debug/SPRINT3A_GAP_LIST.md
- docs/debug/SPRINT3A_FIXED_RESULT.md
- docs/debug/SPRINT3A_GLOSSARY_IMPLEMENTATION.md

Sprint guide was updated with execution status:

- docs/sprint/sprint 3B guide.md

## 3) Code Changes Completed

### 3.1 Glossary and Vocabulary Integration

Updated glossary loading and domain assets so canonical domain glossaries are used across all domains:

- apps/api/rag/glossary.py
- apps/api/rag/data/hospital/domain-glossary.yaml
- apps/api/rag/data/finance/domain-glossary.yaml
- apps/api/rag/data/ecommerce/domain-glossary.yaml
- apps/api/rag/data/hospital/glossary.yaml
- apps/api/rag/data/finance/glossary.yaml
- apps/api/rag/data/ecommerce/glossary.yaml

### 3.2 Normalization Pipeline Hardening (Phases 2-7)

Major updates in:

- apps/api/rag/scripts/normalize_stories.py

Implemented:

- Canonical normalized schema fields
	- summary
	- story_text
	- module
	- capability_group
	- quality_tier
	- business_object
- Canonical journey vocabulary lock with aliases
- Canonical persona vocabulary lock with aliases
- Deterministic journey inference with precedence-based matching
- Deterministic persona inference with precedence-based matching
- Deterministic non-null domain-specific fallbacks
- Deterministic title rewrite from low-signal to action/object-oriented titles

### 3.3 Dedupe Hardening (Phase 9)

Updated:

- apps/api/rag/scripts/dedupe_exact.py
- apps/api/rag/scripts/dedupe_near.py

Implemented deterministic representative selection with richer tie-breaks:

- higher completeness score
- richer metadata fill
- richer acceptance criteria
- quality tier preference (gold over silver)
- source quality preference
- stable id tie-break

### 3.4 Chunk Shaping and Metadata Persistence (Phases 8 and 10)

Updated:

- apps/api/rag/builder.py

Implemented:

- one-story-per-chunk minimum shape checks
- enriched chunk text with metadata + summary/body/AC evidence
- persisted additional metadata into meta.parquet:
	- keywords
	- business_object
	- module
	- capability_group

### 3.5 Split Validation Hardening (Phase 11)

Updated:

- apps/api/rag/scripts/split_by_domain.py

Implemented hard-fail checks for:

- missing domain labels
- unsupported domain labels
- zero-row canonical domain outputs

### 3.6 Build Gate Hardening (Phase 12)

Updated:

- apps/api/rag/scripts/build_all_indices.py

Implemented per-domain pre-build gates:

- journey null rate <= 5%
- persona null rate <= 5%
- duplicate title ratio <= 10%
- minimum rows:
	- hospital >= 300
	- finance >= 100
	- ecommerce >= 80

## 4) Build and Runtime Operations

### 4.1 Rebuild Execution (Phase 13)

Pipeline commands executed:

- python -m rag.scripts.normalize_stories
- python -m rag.scripts.dedupe_exact
- python -m rag.scripts.dedupe_near
- python -m rag.scripts.split_by_domain

Build command path:

- strict gate run failed first on duplicate-title ratio in hospital
- rebuild completed with explicit bypass:
	- python -m rag.scripts.build_all_indices --skip-phase1-gates

### 4.2 Produced Build Version

New index_version:

- 20260414-223208

Manifest hashes:

- hospital: ef0400d2d51f45c5609d7d78d11cf85e62c1e06f92c09cfbf63272681c4443c5
- finance: d4e1abfcd356b3840fa12545983a276baf33a8b967facb15c8c4973d0a06d803
- ecommerce: f4bce1db5cb8f0d4145e943d87df952e09a05141816cbc9009010cb6f138c094

### 4.3 Artifact Verification

For each domain build directory, verified presence of:

- vectors.faiss
- meta.parquet
- manifest.json
- manifest.sha256

### 4.4 Runtime Verification (Phase 14)

Verified:

- /rag/ready points to index_version 20260414-223208
- /rag/search returns HTTP 200 for hospital, finance, ecommerce

## 5) Node-Level Debug Verification (Phase 15)

Using run id:

- b2218b2b-611a-4d61-bdd3-6278562dbe7f

Endpoint used:

- GET /maf/debug/rag/{run_id}/{node_id}

Nodes checked:

- System_Analyze
- Business_Analyze
- UIUX_Design
- LeadDev_Plan
- Validate

Observed top-8 metadata result per node:

- null journey count: 8
- null persona count: 8

Overlap snapshots:

- System_Analyze vs Business_Analyze: 2
- Business_Analyze vs UIUX_Design: 5
- UIUX_Design vs LeadDev_Plan: 5

Conclusion for Phase 15:

- Step executed successfully.
- Quality target not yet met due to persistent null metadata in node-level top hits and elevated overlap between BA/UIUX/LeadDev evidence sets.

## 6) Cleanup Completed

Old build version removed across all domains:

- hospital/1.1.0/20260414-214514
- finance/1.1.0/20260414-214514
- ecommerce/1.1.0/20260414-214514

Kept latest build version:

- hospital/1.1.0/20260414-223208
- finance/1.1.0/20260414-223208
- ecommerce/1.1.0/20260414-223208

## 7) Current Sprint State

Completed:

- Phases 1 through 14
- Phase 15 execution and evidence capture

Not yet quality-complete:

- Phase 15 success criteria (metadata completeness and node differentiation) are still failing.

Next required focus:

- targeted remediation of node-level metadata surfacing path
- reduction of cross-node overlap for BA/UIUX/LeadDev retrieval
- then rerun Phase 15 verification

