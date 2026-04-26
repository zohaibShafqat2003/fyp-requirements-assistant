# Sprint 4 Bad Baseline

Last updated: 2026-04-15

## Baseline Identity

- run_id: 819d9225-9203-4788-a4c3-f86f52995c75
- branch: complete-till-sprint-3
- commit: b87c31c
- benchmark target: apps/api/tests/benchmarks/hospital_management_benchmark_edition.json
- env profile: apps/api/.env.benchmark

## Captured Evidence Files

- docs/debug/SPRINT4_BASELINE_SYSTEM_ANALYZE_STATE_819d9225.generated.json
- docs/debug/SPRINT4_BASELINE_SYSTEM_ANALYZE_DIFF_819d9225.generated.json
- docs/debug/SPRINT4_BASELINE_SYSTEM_ANALYZE_RAG_819d9225.generated.json
- docs/debug/SPRINT4_BASELINE_BUSINESS_ANALYZE_STATE_819d9225.generated.json
- docs/debug/SPRINT4_BASELINE_RUN_TRACE_819d9225.generated.json
- docs/debug/SPRINT4_BASELINE_SUMMARY_819d9225.generated.json

## Debug Endpoint Baseline Sources

- GET /maf/debug/state/{run_id}/System_Analyze
- GET /maf/debug/diff/{run_id}/System_Analyze
- GET /maf/debug/rag/{run_id}/System_Analyze
- GET /maf/debug/state/{run_id}/Business_Analyze
- GET /runs/{run_id}/trace

## System_Analyze Snapshot Summary

From docs/debug/SPRINT4_BASELINE_SUMMARY_819d9225.generated.json:

- domain: hospital
- main_goals count: 8
- key_personas count: 8 (all canonical hospital personas present)
- core_journeys count: 37
- risks count: 8
- assumptions count: 5
- RAG hits attached: 10
- context_pack.rag_manifest_hash: null
- state pins rag_manifest_hash: 32207a39e203a6a9811ee434d6a842f237157e3947885cbc1da2141799da58b1

RAG debug summary:
- k=10, hits_count=10
- Top hit themes include system update/compliance stories plus appointment and record stories.

Diff summary:
- changed fields at System_Analyze: rag_hits, context_pack
- previous node: DDA_Prepare

## Business_Analyze Downstream Baseline

- stories_count: 30
- unique_personas: 8 canonical hospital personas
- unique_journeys: 30
- sample titles are mostly domain-specific and action-oriented

## Baseline Findings Against Sprint 4 Step 2 Checklist

- Generic main_goals: partial issue
  - Goals are useful but mostly capability-bucket phrasing; priority and grounding strength can improve.
- Missing key hospital personas: not observed
  - Canonical persona set is present.
- Weak/over-generic journeys: observed
  - Journey set is over-expanded (37) with mixed granularity and likely over-padding.
- Weak benchmark-constraint reflection: partial issue
  - Some constraints are reflected, but not all are clearly prioritized in goals/assumptions.
- Weak risks: observed
  - risks are broad and not tightly tied to concrete hospital operating failure modes.
- Weak assumptions: observed
  - assumptions are generic environment assumptions, not tightly benchmark-specific.
- Missing/weak RAG references: partial issue
  - rag_hit_ids/titles are present, but context_pack.rag_manifest_hash is null.
- Downstream BA specificity weakness: partial issue
  - BA output quality is reasonable, but context grounding can still be made sharper and less over-broad.

## Trace Snapshot Notes

- event_count: 73
- System_Analyze node completed with latency around 34000 ms
- Trace clearly records tool calls, rag_search, and node-level changed fields

## Baseline Conclusion

System_Analyze is functionally producing a usable context_pack, but quality improvements are still needed in Sprint 4 for:
- journey selection precision (reduce over-expansion)
- goal specificity prioritization
- richer hospital-specific risks and assumptions
- strict RAG manifest propagation in context_pack
- stronger evidence-to-semantics grounding for downstream BA.
