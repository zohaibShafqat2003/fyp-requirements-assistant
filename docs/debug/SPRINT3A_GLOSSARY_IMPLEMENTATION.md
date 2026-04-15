# Sprint 3A Glossary-First Implementation Log

Last updated: 2026-04-15

## Scope Implemented

This change set implements the requested priority path:

1. Build real domain glossaries for hospital, finance, ecommerce.
2. Connect glossary to normalization (`normalize_stories.py`).
3. Connect glossary to query enrichment (`maf/providers/rag_query.py`).
4. Connect glossary to chunk metadata/text enrichment (`rag/builder.py`).

## Files Changed

- `apps/api/rag/data/hospital/domain-glossary.yaml`
- `apps/api/rag/data/hospital/glossary.yaml`
- `apps/api/rag/data/finance/domain-glossary.yaml` (new)
- `apps/api/rag/data/finance/glossary.yaml`
- `apps/api/rag/data/ecommerce/domain-glossary.yaml` (new)
- `apps/api/rag/data/ecommerce/glossary.yaml`
- `apps/api/rag/glossary.py`
- `apps/api/rag/scripts/normalize_stories.py`
- `apps/api/maf/providers/rag_query.py`
- `apps/api/rag/builder.py`

## Phase 1: Glossary Expansion

### 1) Hospital Glossary Expanded

File:
- `apps/api/rag/data/hospital/domain-glossary.yaml`

Changes:
- `glossary_version` bumped to `1.1.0`.
- Canonicals significantly expanded to include appointment/triage/admission/discharge/lab/prescription/pharmacy/invoice/insurance_claim/bed_allocation/vitals/diagnosis and additional operational terms.
- Verbs expanded to include schedule/reschedule/cancel/assign/record/verify/dispense/approve/reject/escalate/transfer/monitor and more.
- Entities expanded with Nurse, Receptionist, Lab Technician, Pharmacist, Billing Officer, Ward, Prescription, Invoice, Insurance Claim, Lab Result, etc.

### 2) Finance Glossary Created

File:
- `apps/api/rag/data/finance/domain-glossary.yaml` (new)

Changes:
- Added full `finance` domain glossary with canonical concepts:
  - account, kyc, loan, credit, payment, transaction, balance, statement, fraud, compliance, plus underwriting/reconciliation/dispute/onboarding/transfer.
- Added verbs:
  - open, verify, approve, reject, transfer, process, calculate, flag, audit, reconcile, etc.
- Added entities:
  - Customer, Account, Loan, Transaction, Compliance Officer, Loan Officer, Auditor, Payment, Statement, Fraud Case.

### 3) Ecommerce Glossary Created

File:
- `apps/api/rag/data/ecommerce/domain-glossary.yaml` (new)

Changes:
- Added full `ecommerce` domain glossary with canonical concepts:
  - product, cart, checkout, order, inventory, shipment, return, refund, payment, discount, plus seller/warehouse/tracking/cancellation.
- Added verbs:
  - browse, add, remove, checkout, pay, ship, deliver, cancel, return, refund, etc.
- Added entities:
  - Customer, Order, Product, Cart, Warehouse, Seller, Shipment, Payment, Refund, Coupon.

## Phase 2: Pipeline Wiring

### A) Glossary Loading Compatibility

File:
- `apps/api/rag/glossary.py`

Changes:
- Updated `load_domain_glossary()` to support both:
  - `data/<domain>/glossary.yaml`
  - `data/<domain>/domain-glossary.yaml`
- This enables all domains to use the same loader behavior without hospital-only fallback logic.

### B) Normalization Uses Glossary

File:
- `apps/api/rag/scripts/normalize_stories.py`

Changes:
- Added glossary cache and runtime loading by canonical domain.
- Added glossary-based keyword extraction.
- Added deterministic journey inference (`_infer_journey`) using domain-specific journey rules.
- Added deterministic persona inference (`_infer_persona`) using domain-specific role cues.
- Added `keywords` and `doc_kind` to normalized output records.
- Added derivation tracking fields (`journey`, `keywords`) in `derived_fields`.

Result:
- Normalized records are now glossary-informed for persona/journey/keywords, not just pass-through fields.

### C) Query Builder Uses Glossary Enrichment

File:
- `apps/api/maf/providers/rag_query.py`

Changes:
- Added domain extraction from state that supports dict/object forms.
- Added extraction of context terms from state (`core_journeys`, `key_personas`) when present.
- Added glossary enrichment (`_glossary_enrichment`) to inject matched canonicals, verbs, entities into query text.
- Updated `build_query_for_step()` to append:
  - domain + brief + step hint + context journeys/personas + glossary expansion block.

Result:
- Per-node RAG queries now carry richer domain-specific vocabulary and should improve recall/diversity.

### D) Builder Enriches Chunk Metadata and Text

File:
- `apps/api/rag/builder.py`

Changes:
- Extended `ChunkInput` with `keywords`.
- `load_stories_as_chunks()` now:
  - reads `keywords` from normalized rows,
  - falls back to glossary normalization terms if missing,
  - prepends metadata-enriched prefix to chunk text:
    - domain, journey, persona, title, keywords.
- Added `keywords` field to `meta.parquet` output rows.

Result:
- Chunks now carry richer contextual signals for retrieval and downstream analysis.

## Expected Behavioral Delta

Before:
- Sparse/absent glossary for finance/ecommerce.
- Generic query terms and weak domain vocabulary.
- Less metadata-rich chunk text.

After:
- Full glossary coverage for all three domains.
- Normalization performs deterministic persona/journey/keyword inference using glossary-aware rules.
- Query construction includes glossary-driven enrichment.
- Built chunks carry explicit metadata cues and keyword payload.

## Quick Validation Executed

Executed local verification snippets after implementation:

- Glossary load counts now resolve as:
  - hospital: canonicals=30, verbs=25, entities=12
  - finance: canonicals=15, verbs=20, entities=10
  - ecommerce: canonicals=14, verbs=20, entities=10
- Query builder test shows glossary-expanded query content and composes successfully.
- Python diagnostics show no file-level errors in changed Python files.

## Rebuild + Backend Connection + Old Build Cleanup

### Rebuild Completed

Command used:

- `python -m rag.scripts.build_all_indices`

New index set built successfully under `rag/build/<domain>/1.1.0/20260414-214514`.

Manifest hashes:

- hospital: `f8f0b981d9ab35c94bf230706d8681df41a95f5e6e8c7b2ab2c0f423c1179377`
- finance: `0e1ac15ce52270f57629c9b6973ee2394fc1eac4bd2b6ad068ebbb0ad26320e8`
- ecommerce: `b12c7f54a6455d6bd21aabc3ad37b9670bcbc7903a306edb9ac9de09060d55aa`

### Backend Connected to New Builds

Backend started on port `8000` with:

- `cd apps/api`
- `.venv\\Scripts\\activate`
- `python -m uvicorn main:app --reload --port 8000`

Runtime evidence confirms loading latest 1.1.0 indices:

- `RAG: Loaded latest index hospital\\1.1.0\\20260414-214514`
- `RAG: Loaded latest index finance\\1.1.0\\20260414-214514`
- `RAG: Loaded latest index ecommerce\\1.1.0\\20260414-214514`

`/rag/ready` verification:

- `ready=true`
- `identity.domain=hospital`
- `identity.glossary_version=1.1.0`
- `identity.index_version=20260414-214514`
- `rag_manifest_hash=f8f0b981d9ab...`

`/rag/search` verification:

- hospital: HTTP 200
- finance: HTTP 200
- ecommerce: HTTP 200

### Old Builds Removed

Deleted old build folders:

- `rag/build/hospital/1.0.0`
- `rag/build/finance/1.0.0`
- `rag/build/ecommerce/1.0.0`

Remaining build tree:

- hospital: `1.1.0/20260414-214514`
- finance: `1.1.0/20260414-214514`
- ecommerce: `1.1.0/20260414-214514`

## Follow-up Verification Commands

Run these after rebuilding and restarting backend:

1. Rebuild indexes for all domains:
- `cd apps/api`
- `c:/Users/DELL/Documents/fyp-requirements-assistant/.venv/Scripts/python.exe -m rag.scripts.build_all_indices`

2. Start backend:
- `python -m uvicorn main:app --reload --port 8000`

3. Verify RAG readiness:
- `GET /rag/ready`

4. Verify domain search quality:
- `POST /rag/search` with domain filters for hospital/finance/ecommerce

5. Verify node-level debug retrieval quality:
- `GET /maf/debug/rag/{run_id}/System_Analyze`

Target:
- fewer generic repeated hits,
- stronger role/journey metadata presence in retrieved evidence,
- better domain-specific retrieval separation.
