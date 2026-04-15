# Sprint 3B Fixed Result

## Status
- Current state: in progress
- Baseline captured: yes
- Final verification: pending

## Phase A (Trace) Status
- Completed.
- Tracer IDs (`US-C2-2564`, `US-C2-2535`, `US-C2-3270`) traced across raw, normalized, built, and runtime layers.
- Root-cause layer identified: MAF runtime mapping path.

## What Was Fixed
- Phase B:
	- Implemented MAF runtime propagation fixes in `apps/api/maf/providers/rag_provider.py`.
	- Expanded `RagHitMaf` in `apps/api/maf/state/contracts.py` to include tags/snippet/normalized_terms/glossary/model/hash metadata.
	- Fixed upstream slimming in `apps/api/maf/tools/rag.py` so core hit metadata survives into MAF.
	- Added debug enrichment (`story_detail`) in `apps/api/routers/maf.py` for full source story visibility.
- Phase C:
	- Exact duplicate key tightened in `apps/api/rag/scripts/dedupe_exact.py`.
	- Near-duplicate family cap added in `apps/api/rag/scripts/dedupe_near.py`.
- Phase D:
	- Build gate for top-family dominance added in `apps/api/rag/scripts/build_all_indices.py`.
	- Generic-title pressure warning added in build gates.
	- Chunk representation upgraded in `apps/api/rag/builder.py` to structured rich embedding text.

## Metadata Propagation Outcome
- Raw -> normalized: Pass (journey/persona preserved for all tracer IDs)
- Normalized -> built metadata: Pass (meta.parquet has non-null journey/persona for all tracer IDs)
- Built metadata -> runtime hit mapping: Phase B patch applied in MAF path; pending fresh run verification via `/maf/debug/rag/{run_id}/{node}`.

## Duplicate and Title Quality Outcome
- Exact duplicate collapse: implemented with stronger keying (domain/persona/journey/title/content signature)
- Near-duplicate family cap: implemented (`--family-cap`, default 3)
- Generic title rewrite quality: normalization logic unchanged in this pass; representation and dominance controls implemented

## Runtime Outcome (After Fix)
- Null journey in top hits: pending fresh run (old run checkpoints remain unchanged)
- Null persona in top hits: pending fresh run (old run checkpoints remain unchanged)
- Node overlap reduction: pending rebuild + fresh run
- Evidence diversity: pending rebuild + fresh run

## Build and Manifest Outcome
- Active version: TODO
- Manifest hashes: TODO
- Domain health checks: TODO

## Acceptance Checklist
- [ ] Runtime hits expose non-null journey/persona for most top results
- [ ] Node-level evidence is less repetitive
- [ ] Duplicate pressure reduced
- [ ] Generic title pressure reduced
- [ ] Fresh manifests active for all domains
- [ ] Retrieval healthy for hospital/finance/ecommerce

## Evidence Links (Fill)
- Debug run id(s): `b2218b2b-611a-4d61-bdd3-6278562dbe7f`
- Representative before/after response snippets: TODO
- Related report docs: `docs/sprint/complete/sprint 3B complete.md`

## Next Action (Phase B)
- Execute Phase E: rebuild indices with updated chunk representation and dedupe logic, restart backend, then run fresh node-level verification.

## Verification Snapshot
- Sprint 3B tests currently pass: `pytest tests/sprint3b -q` -> 7 passed.
