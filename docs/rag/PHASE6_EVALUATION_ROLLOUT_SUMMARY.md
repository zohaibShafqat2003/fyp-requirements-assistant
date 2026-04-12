# Phase 6 Evaluation and Rollout Summary

Date: 2026-03-20
Scope: Baseline vs upgraded retrieval evaluation and golden run pinning

## Artifacts Produced
- Metrics artifact: `docs/rag/before_vs_after_metrics.json`
- Golden pin archive: `docs/rag/golden_run_pins_20260320.json`
- Query sets:
  - `apps/api/rag/eval/hospital_queries.json`
  - `apps/api/rag/eval/finance_queries.json`
  - `apps/api/rag/eval/ecommerce_queries.json`
- Eval runner:
  - `apps/api/rag/scripts/eval_rag.py`

## Evaluation Configuration
- Query count: 15 (5 per domain)
- k: 10
- Baseline mode: dense-only (hybrid=off, MMR=off)
- Upgraded mode: hybrid+MMR (hybrid=on, MMR=on)
- Pinning source: `apps/api/rag/build/build_all_indices_20260319-Phase2B.json`

## Aggregate Results
- Baseline:
  - Recall@10: 0.3333
  - MRR: 0.2389
  - NDCG@10: 0.2620
  - Redundancy ratio: 0.0700
  - Grounding coverage: 1.0000
- Upgraded:
  - Recall@10: 0.3333
  - MRR: 0.2556
  - NDCG@10: 0.2754
  - Redundancy ratio: 0.0567
  - Grounding coverage: 1.0000
- Delta (upgraded - baseline):
  - Recall@10: +0.0000
  - MRR: +0.0167
  - NDCG@10: +0.0134
  - Redundancy ratio: -0.0133 (improved diversity)
  - Grounding coverage: +0.0000

## Golden Run Pin Set
- hospital: `4fcecb0f8fd884d962486db94bebb7bf7c7e1bd7f511194d3ab350eb85aebbd7`
- finance: `5f8cde37e7ae07ab7ddbed7e8855a70aadebe68ad284f8b5f616b7641d96a6e1`
- ecommerce: `3e4a304c9dab7ef8e962e748402779fc0d91e74dd8c2cc0ae1178fd8384e0ea7`

## Rollout Decision
- Ready for controlled rollout with pinned manifests.
- Retrieval quality improved on ranking-sensitive metrics (MRR/NDCG) without grounding regression.
- Recall remained flat on this seed set; keep monitoring with expanded query pools in post-rollout evaluation.

## Exit Criteria Check
- Labeled query sets created for all 3 domains: PASS
- Baseline vs upgraded metrics generated: PASS
- before_vs_after_metrics artifact created: PASS
- Golden pinned manifest archive created: PASS
- Rollout summary report created: PASS

## Re-run Command
From `apps/api`:

```bash
python -m rag.scripts.eval_rag \
  --build-summary rag/build/build_all_indices_20260319-Phase2B.json \
  --output ../../docs/rag/before_vs_after_metrics.json
```
