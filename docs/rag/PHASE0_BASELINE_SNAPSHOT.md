# Phase 0 Baseline Snapshot

Date: 2026-03-19
Scope: RAG runtime baseline before multi-domain build rollout

## Baseline Summary
- Canonical domains (target): hospital, finance, ecommerce.
- Current runtime index loading: single loaded glossary/index at a time.
- Retrieval path: dense FAISS FlatIP cosine only.
- Re-ranking: MMR not implemented.
- Lexical retrieval: BM25 not implemented.
- Grounding gates in validation: not enforced as release blockers.

## Baseline Policy Risks Identified
- Domain fallback behavior previously allowed cross-domain remap into hospital.
- This could hide missing indexes for finance/ecommerce and cause evidence leakage.

## Baseline Metrics Frozen For Comparison
- Retrieval stack mode: dense-only.
- Cross-domain fallback policy: present (pre-Phase 0), now removed in Phase 0 implementation.
- Index type: FlatIP.
- Build reproducibility controls: manifest hash + checksum verification enabled.

## Notes
- This snapshot is a policy and architecture baseline for before/after comparison.
- Detailed retrieval quality metrics (Recall@k, MRR, NDCG, redundancy) are captured in Phase 6 evaluation artifacts.
