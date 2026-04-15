# Sprint 3 Build Audit

Last updated: 2026-04-14
Status: Updated after Step 7 duplicate-control rebuild

## Objective

Prove that runtime is loading the expected current build and manifest hash per domain, and that node-level usage matches expected pins.

## Runtime Checks

- GET /rag/ready
- GET /maf/debug/rag/{run_id}/System_Analyze
- GET /maf/debug/rag/{run_id}/Business_Analyze
- GET /maf/debug/rag/{run_id}/UIUX_Design
- GET /maf/debug/rag/{run_id}/LeadDev_Plan
- GET /maf/debug/rag/{run_id}/Validate

## Disk Build Inventory

### Hospital

- Build path: apps/api/rag/build/hospital/1.0.0/20260414-211352
- Manifest hash on disk: 400b4a965475831be85c880b3d5276e691e88d047df30f57a6f4825fe5467b2c
- Build timestamp (from /rag/ready identity): 2026-04-14T21:13:52.967467+00:00

Additional legacy root manifest (non-versioned):

- archived to: apps/api/rag/build/_archive_2026-04-14/manifest.json

### Finance

- Build path: apps/api/rag/build/finance/1.0.0/20260414-211352
- Manifest hash on disk: b22d20c9c75d37ceaba4e30b6bf690d76716dfa74697ecff9cf5ea76ef8ccd71
- Build timestamp: 2026-04-14T21:13:52.967467+00:00 (shared index version build)

### Ecommerce

- Build path: apps/api/rag/build/ecommerce/1.0.0/20260414-211352
- Manifest hash on disk: 9ecf6540f12a84f51dabc03b58dd4a441256ef4964fcf4cd93ca558864763528
- Build timestamp: 2026-04-14T21:13:52.967467+00:00 (shared index version build)

## Runtime Identity

- /rag/ready identity:
  - domain: hospital
  - glossary_version: 1.0.0
  - index_version: 20260414-211352
  - total_chunks: 516
  - embedding_model: sentence-transformers/all-MiniLM-L6-v2
  - faiss_index_type: FlatIP
- /rag/ready rag_manifest_hash: 400b4a965475831be85c880b3d5276e691e88d047df30f57a6f4825fe5467b2c
- Loader mode observed: latest hospital loader active for default runtime identity

## Fresh Run Node Evidence

Post-fix direct domain probes:

- POST /rag/search (domain=hospital) -> HTTP 200
  - sample IDs: US-C2-* style (current canonical corpus)
- POST /rag/search (domain=finance) -> HTTP 200
  - sample IDs: US-C1-* style (current canonical corpus)
- POST /rag/search (domain=ecommerce) -> HTTP 200
  - sample IDs: US-C3-* style (current canonical corpus)

Step 7 duplicate-control rebuild notes:

- builder now skips duplicate `chunk_id` entries and exact duplicate content hashes
- rebuild logs reported skipped duplicates:
  - hospital: duplicate_chunk_id=0, duplicate_content=31
  - finance: duplicate_chunk_id=0, duplicate_content=29
  - ecommerce: duplicate_chunk_id=1, duplicate_content=0

Fresh `/maf/hello` smoke runs launched per domain:

- hospital run_id: 6968fda3-47b2-447e-8602-8a2a5e22fbbb
- finance run_id: 62e170b0-8ee8-4afd-9365-792611ea29a6
- ecommerce run_id: 00d2490b-8c69-4b04-8791-fdde716d1db5

Observed blocker in this environment:

- all three runs stopped at checkpoints: NodeA, NodeB
- run status: failed
- run config reports model_id: local-stub
- therefore node-level `/maf/debug/rag/{run_id}/{System_Analyze|Business_Analyze}` returned 404 (no such checkpoints yet)

Inference from runtime evidence:

- build/runtime mismatch at `/rag` layer is fixed (all canonical domains serve)
- full-node MAF debug verification is blocked by pipeline runtime config failure (local-stub)

## Restart Consistency Check

- Backend restart performed: YES
- Hash before restart: c5264ae0a2b22be962db9aecd38ad37b3cd17a96850912d32fc5d045f2008794
- Hash after rebuild+restart: 400b4a965475831be85c880b3d5276e691e88d047df30f57a6f4825fe5467b2c
- Any mismatch: NO (runtime now reports expected new hospital manifest)

## Result

- Build correctness verdict: PASS (versioned builds present for hospital, finance, ecommerce)
- Manifest correctness verdict: PASS for active ready-domain runtime path
- Follow-up fixes required:
  1. Fix full MAF pipeline runtime config so smoke runs progress beyond NodeB
  2. Re-run node-level `/maf/debug/rag/{run_id}/{node}` checks for System_Analyze and Business_Analyze across all domains
