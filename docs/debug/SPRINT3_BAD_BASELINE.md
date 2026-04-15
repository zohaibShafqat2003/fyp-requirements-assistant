# Sprint 3 Bad Baseline

Last updated: 2026-04-14
Status: Baseline superseded by mismatch fix

## Baseline Summary

- Confirmed issue: runtime currently serves hospital-only index identity
- Confirmed issue: non-hospital retrieval is unavailable in current runtime (404)
- Suspected issue: hospital retrieval quality needs tighter journey/role specificity checks (covered in Step 4+ probes)

Post-fix supersession (same date):

- hospital/finance/ecommerce `/rag/search` now return HTTP 200
- `/rag/ready` now reports hospital index_version `20260414-181642` with total_chunks `547`
- sample hit IDs now reflect current corpus style (`US-*`) instead of old `hosp-story-*`

## Required Evidence Capture

For each node below, record query, k, domain, manifest hash, top-k ids/titles/scores, duplication level, journey coverage, role coverage.

Nodes:

- System_Analyze
- Business_Analyze
- UIUX_Design
- LeadDev_Plan
- Validate

Current evidence status:

- hospital nodes: collected with nonzero hits and consistent manifest hash
- non-hospital nodes: previously observed as zero-hit/null-manifest in a school-domain run
- direct domain probes: finance/ecommerce return 404, hospital returns 200 with populated hits

Current status after fix execution:

- direct domain probes for all canonical domains now return 200
- node-level full-pipeline debug verification is pending due smoke runs failing at NodeB with local-stub model config

## Build/Manifest Snapshot

- Latest build paths on disk:
	- hospital: apps/api/rag/build/hospital/1.0.0/20260414-181642
	- finance: apps/api/rag/build/finance/1.0.0/20260414-181642
	- ecommerce: apps/api/rag/build/ecommerce/1.0.0/20260414-181642
- Latest manifest hash per domain on disk:
	- hospital versioned manifest: c5264ae0a2b22be962db9aecd38ad37b3cd17a96850912d32fc5d045f2008794
	- finance versioned manifest: 969551e77b749e0630be1320de75c30a70ee4d2b5055ec3d457014e4a341991e
	- ecommerce versioned manifest: ad91db9ab8b0cec2e141974ccfb36b9dc9e0a01879f86190b13dff08d215a591
	- legacy root manifest: archived to apps/api/rag/build/_archive_2026-04-14/manifest.json
- GET /rag/ready response identity/hash:
	- identity: hospital / 1.0.0 / 20260414-181642
	- rag_manifest_hash: c5264ae0a2b22be962db9aecd38ad37b3cd17a96850912d32fc5d045f2008794
- Hash observed in fresh node debug evidence:
	- full-node per-agent check is pending due `/maf/hello` smoke runs failing at NodeB

## Observed Weaknesses

- Generic top-k patterns:
	- not yet fully scored in this step; requires fixed query fixture sweep (Step 4)
- Missing journey evidence:
	- runtime domain availability issue resolved; full journey scoring still pending Step 4 probes
- Missing role-specific evidence:
	- not yet measured by role-targeted query fixtures; scheduled for Step 4 probes
- Cross-domain contamination cases:
	- no evidence yet of contamination in current checks
	- primary baseline defect (domain unavailability) has been fixed
- Fail-open dependency symptoms:
	- no fail-open signal from `/rag/search` after rebuild (all domains 200)
	- remaining blocker is pipeline-level run failure before System_Analyze/Business_Analyze checkpoints

## Baseline Runs

- Hospital run_id: 28027d47-7557-47a6-b843-b66f24663154
- Finance run_id: 62e170b0-8ee8-4afd-9365-792611ea29a6 (failed at NodeB)
- Ecommerce run_id: 00d2490b-8c69-4b04-8791-fdde716d1db5 (failed at NodeB)

Supplementary sampled run (from prior golden context):

- School run_id: 99b8df6b-84f5-4433-8dce-72ab5cc957f7
	- node debug snapshots showed zero hits and null manifest hash for major nodes

New smoke run note:

- Hospital run_id: 6968fda3-47b2-447e-8602-8a2a5e22fbbb (failed at NodeB)
- For all three smoke runs above, checkpoints currently stop at: NodeA, NodeB
