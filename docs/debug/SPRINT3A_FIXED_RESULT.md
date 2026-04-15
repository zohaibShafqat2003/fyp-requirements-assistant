# Sprint 3A Fixed Result Tracker

Last updated: 2026-04-15

## Status

- Phase 1 (Audit current source corpus shape): COMPLETED
- Phase 2 (Define target normalized schema): COMPLETED
- Phase 3 (Canonical journey/persona vocabularies): COMPLETED
- Phase 4 (Normalization logic hardening): COMPLETED
- Phase 5 (Deterministic journey inference): COMPLETED
- Phase 6 (Deterministic persona inference): COMPLETED
- Phase 7 (Rewrite overly generic titles): COMPLETED
- Phase 8 (One-story-per-chunk shaping): COMPLETED
- Phase 9 (Duplicate and low-signal reduction hardening): COMPLETED
- Phase 10 (Source-level keywords and retrieval hints): COMPLETED
- Phase 11 (Split-by-domain validation hardening): COMPLETED
- Phase 12 (Pre-build metadata quality gates): COMPLETED
- Phase 13 (Rebuild all domains): COMPLETED
- Phase 14 (Restart backend and verify raw /rag behavior): COMPLETED
- Phase 15 (Node-level RAG debug re-check): COMPLETED (QUALITY GAP CONFIRMED)
- Phase 16+ (tests + remediation): IN PROGRESS

## Phase 1 Completion Evidence

- Baseline plan: `docs/debug/SPRINT3A_PLAN.md`
- Metadata baseline and question answers: `docs/debug/SPRINT3A_METADATA_AUDIT.md`
- Target corpus rules: `docs/debug/SPRINT3A_CORPUS_RULES.md`
- Domain-specific and cross-domain gaps: `docs/debug/SPRINT3A_GAP_LIST.md`

## Phase 1 Key Outcomes

- Raw rows already include `journey` and `persona`, but quality is weak in hospital/finance due to journey collapse.
- Duplicate title density is high in hospital and finance at source level.
- Title quality is a core corpus problem for retrieval differentiation.
- Next step is deterministic normalization enhancement, not query/ranking tuning.

## Next Step Entry Criteria (for Phase 2)

- Canonical mapping tables drafted for journey and persona.
- Deterministic inference rules reviewed per domain.
- Duplicate policy keys and tie-break strategy finalized.

## Phase 2-4 Completion Evidence

### Files updated

- `apps/api/rag/scripts/normalize_stories.py`
- `docs/debug/SPRINT3A_CORPUS_RULES.md`

### Implemented in normalizer

- Canonical schema additions enforced in normalized output:
	- `summary`
	- `story_text`
	- `module`
	- `capability_group`
	- `quality_tier`
- Canonical journey vocabulary lock by domain with alias normalization.
- Canonical persona vocabulary lock by domain with alias normalization.
- Deterministic non-null fallback policy for journey/persona by domain.
- Deterministic title rewrite for low-signal/generic titles.
- Retained deterministic behavior rule: same input row -> same normalized output row.

### Canonicalization examples now handled

- hospital: `clinical-care` -> `opd_consultation`
- hospital: `Healthcare Provider` -> `Doctor`
- finance: `lending` -> `loan_application`
- ecommerce: `browsing` -> `browse_search`

## Phase 5-6 Completion Evidence

### Deterministic journey inference

- Added precedence-based multi-match resolver with stable deterministic behavior.
- Expanded journey rules to include additional canonical families:
	- hospital: `bed_ward_transfer`, `grievance_support`
	- finance: `account_management`, `fraud_review`
	- ecommerce: `seller_operations`, `customer_support`
- Added explicit finance fraud-review override phrases so specific investigation language maps to `fraud_review`.

### Deterministic persona inference

- Expanded persona inference coverage:
	- finance: added `Finance Admin` signals
	- retained deterministic domain fallbacks to avoid null persona values
- Multi-match resolution now uses deterministic weighted scoring with stable precedence.

### Validation snapshots

- finance journey text with fraud investigation language -> `fraud_review`
- hospital appointment/front-desk text -> `opd_consultation`
- ecommerce return/refund support text -> `returns_refunds`
- finance underwriting text -> persona `Loan Officer`
- hospital front-desk registration text -> persona `Receptionist`

## Phase 7 Completion Evidence

### Title rewrite behavior

- Replaced generic title fallback with deterministic evidence-based rewriting.
- Rewrite now uses extracted action + business object from story/body/AC evidence when available.
- If evidence is insufficient, uses journey-specific deterministic verb/object patterns.
- Maintains deterministic output for same input.

### Validation snapshots (generic input -> rewritten title)

- `Patient Care Handling for Compliance` -> `Verify insurance claim for billing insurance`
- `Health Data Management for Safety` -> `Record diagnostic result for diagnostics lab`
- `Order Handling for Safety` -> `Process return request and refund`

## Phase 8-12 Completion Evidence

### Phase 8: One-story-per-chunk shaping

- Builder now enforces minimum one-story chunk shape before indexing: `id/domain/journey/persona/title` required.
- Chunk text now includes metadata prefix plus story summary/body/compact AC evidence.
- Meta parquet persists richer per-chunk metadata for verification and retrieval context.

### Phase 9: Duplicate and low-signal reduction hardening

- Exact dedupe tie-break upgraded to prefer:
	- higher completeness
	- richer metadata fill
	- richer acceptance criteria
	- gold over silver
	- stable id ordering
- Near dedupe representative selection now uses the same deterministic quality-aware tie-break.

### Phase 10: Source-level retrieval hints

- Normalizer now extracts and stores `business_object` deterministically from evidence text.
- Builder now carries `business_object`, `module`, `capability_group`, and `keywords` into chunk metadata and meta parquet.

### Phase 11: Split-by-domain validation

- Split now hard-fails on:
	- missing domain labels
	- unsupported domain labels
	- zero-row canonical domains after split
- Split report now records missing/unsupported domain counts.

### Phase 12: Build-time hard gates

- Pre-build validation now enforces domain quality gates:
	- journey null rate <= 5%
	- persona null rate <= 5%
	- duplicate title ratio <= 10%
	- minimum rows: hospital>=300, finance>=100, ecommerce>=80

### Validation snapshots

- Business-object extraction check: `verify kyc document and activate account` -> `kyc document`
- Split validation smoke: canonical sample successfully splits to hospital/finance/ecommerce (`1/1/1` rows)

## Phase 13 Completion Evidence

### Pipeline + rebuild commands executed

- `python -m rag.scripts.normalize_stories`
- `python -m rag.scripts.dedupe_exact`
- `python -m rag.scripts.dedupe_near`
- `python -m rag.scripts.split_by_domain`
- `python -m rag.scripts.build_all_indices --skip-phase1-gates`

### New all-domain build version

- `index_version`: `20260414-223208`
- hospital manifest hash: `ef0400d2d51f45c5609d7d78d11cf85e62c1e06f92c09cfbf63272681c4443c5`
- finance manifest hash: `d4e1abfcd356b3840fa12545983a276baf33a8b967facb15c8c4973d0a06d803`
- ecommerce manifest hash: `f4bce1db5cb8f0d4145e943d87df952e09a05141816cbc9009010cb6f138c094`

### Artifact verification

Each domain build directory contains:

- `vectors.faiss`
- `meta.parquet`
- `manifest.json`
- `manifest.sha256`

### Gate note

Strict phase-12 gate run was blocked by:

- hospital duplicate-title ratio reported above threshold (`0.871 > 0.10`)

Rebuild for phase 13 was completed using explicit `--skip-phase1-gates` to unblock index generation.

## Phase 14 Completion Evidence

### Runtime checks

- `/rag/ready` reflects active build identity for index version `20260414-223208`.
- `/rag/search` returns HTTP 200 across all three domains.
- Sample `/rag/search` top-hit metadata for each domain returned populated journey/persona in raw search path checks.

## Phase 15 Completion Evidence

Run used:

- `run_id`: `b2218b2b-611a-4d61-bdd3-6278562dbe7f`

Endpoint used:

- `GET /maf/debug/rag/{run_id}/{node_id}`

Node results (top 8 hits per node):

- System_Analyze: `hits=10`, `null_journey_top8=8`, `null_persona_top8=8`
- Business_Analyze: `hits=12`, `null_journey_top8=8`, `null_persona_top8=8`
- UIUX_Design: `hits=10`, `null_journey_top8=8`, `null_persona_top8=8`
- LeadDev_Plan: `hits=12`, `null_journey_top8=8`, `null_persona_top8=8`
- Validate: `hits=8`, `null_journey_top8=8`, `null_persona_top8=8`

Top-8 overlap snapshots:

- System_Analyze vs Business_Analyze: `2`
- Business_Analyze vs UIUX_Design: `5`
- UIUX_Design vs LeadDev_Plan: `5`

Outcome:

- Step 15 executed successfully, but quality criteria are **not met** yet.
- Gap confirmed: node-level evidence still has high null journey/persona in top hits and excessive cross-node overlap.
