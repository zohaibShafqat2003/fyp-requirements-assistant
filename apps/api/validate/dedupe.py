from __future__ import annotations

from dataclasses import dataclass
from typing import List, Dict, Tuple

import numpy as np

from validate.models import (
    StoryForValidation,
    DuplicatePair,
    DuplicateCluster,
    DedupeResult,
)

# If you already have a shared embedding backend in your RAG layer,
# you can import and reuse it instead of SentenceTransformer.
#
# Example:
# from rag.embedding import get_embedder
#
# For now, we keep a simple internal embedder.


try:
    from sentence_transformers import SentenceTransformer

    _EMBED_MODEL = SentenceTransformer("all-MiniLM-L6-v2")
except Exception:
    # Fallback: very naive embedding if sentence-transformers is not available.
    # This is deterministic but not semantically strong; you should replace
    # it with your real RAG embedding backend in production.
    _EMBED_MODEL = None


def _canonicalize_story(story: StoryForValidation) -> str:
    """
    Build a canonical text representation of a story.

    - lowercased
    - persona/journey/title/story/AC concatenated
    - no heavy NLP on purpose (keep deterministic and transparent)
    """
    parts: List[str] = []

    if story.persona:
        parts.append(f"persona: {story.persona}")
    if story.journey:
        parts.append(f"journey: {story.journey}")

    parts.append(story.title)
    parts.append(story.story)

    if story.ac:
        parts.append("acceptance criteria:")
        parts.extend(story.ac)

    text = "\n".join(parts).strip().lower()
    return " ".join(text.split())  # collapse whitespace


def _embed_texts(texts: List[str]) -> np.ndarray:
    """
    Embed a list of texts into vectors.
    Prefer using the same model as L2 RAG (MiniLM).
    """
    if _EMBED_MODEL is None:
        # Naive, deterministic fallback: character histogram vector
        # NOTE: this is only to avoid runtime crashes if sentence-transformers
        # is not installed. You should replace this with your real embedding backend.
        vectors = []
        alphabet = [chr(c) for c in range(ord("a"), ord("z") + 1)]
        for t in texts:
            v = [t.count(ch) for ch in alphabet]
            vectors.append(v)
        return np.array(vectors, dtype=float)

    embeddings = _EMBED_MODEL.encode(texts, convert_to_numpy=True, normalize_embeddings=True)
    return embeddings.astype(float)


def _cosine_similarity_matrix(vectors: np.ndarray) -> np.ndarray:
    """
    Compute cosine similarity matrix (n x n) for normalized vectors.
    """
    # vectors assumed to be L2-normalized; but we still guard.
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms[norms == 0.0] = 1.0
    normalized = vectors / norms
    sim = np.matmul(normalized, normalized.T)
    return sim


def dedupe_stories(
    stories: List[StoryForValidation],
    candidate_threshold: float = 0.90,
    strong_threshold: float = 0.93,
) -> DedupeResult:
    """
    Main entry point: deduplicate stories using embeddings.

    Returns:
      - merges: list of DuplicatePair (keep_id, drop_id, score, strength)
      - clusters: list of DuplicateCluster
    """

    if len(stories) < 2:
        return DedupeResult(merges=[], clusters=[])

    # 1) Canonicalize all stories
    canonical_texts: Dict[str, str] = {
        s.id: _canonicalize_story(s) for s in stories
    }

    ids_sorted = sorted(canonical_texts.keys())  # deterministic ordering
    texts_ordered = [canonical_texts[i] for i in ids_sorted]

    # 2) Embed all canonical texts
    vectors = _embed_texts(texts_ordered)

    # 3) Cosine similarity matrix
    sim_matrix = _cosine_similarity_matrix(vectors)

    n = len(ids_sorted)
    merges: List[DuplicatePair] = []

    # Simple union-find or representative choice: pick the lexicographically smallest id
    # as representative within a cluster.
    parent: Dict[int, int] = {i: i for i in range(n)}

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i: int, j: int):
        ri, rj = find(i), find(j)
        if ri == rj:
            return
        # keep smaller index as representative for determinism
        if ri < rj:
            parent[rj] = ri
        else:
            parent[ri] = rj

    # 4) Collect pairs above thresholds and unify into clusters
    for i in range(n):
        for j in range(i + 1, n):
            score = float(sim_matrix[i, j])
            if score >= candidate_threshold:
                # union into same cluster
                union(i, j)

    # Build clusters from parent map
    clusters_map: Dict[int, List[int]] = {}
    for i in range(n):
        root = find(i)
        clusters_map.setdefault(root, []).append(i)

    # Create DuplicateCluster objects + merges
    cluster_models: List[DuplicateCluster] = []

    for root_idx, member_indices in clusters_map.items():
        if len(member_indices) == 1:
            # singletons are not interesting as duplicates
            continue

        # Representative is root_idx, but we use smallest index in the cluster for determinism
        representative_idx = min(member_indices)
        representative_id = ids_sorted[representative_idx]

        member_ids: List[str] = []
        scores: List[float] = []

        for idx in member_indices:
            sid = ids_sorted[idx]
            if sid == representative_id:
                continue
            member_ids.append(sid)
            score = float(sim_matrix[representative_idx, idx])
            scores.append(score)

            strength = "strong" if score >= strong_threshold else "candidate"

            merges.append(
                DuplicatePair(
                    keep_id=representative_id,
                    drop_id=sid,
                    score=round(score, 4),
                    strength=strength,
                )
            )

        avg_score = float(sum(scores) / max(len(scores), 1)) if scores else 0.0

        cluster_models.append(
            DuplicateCluster(
                representative_id=representative_id,
                member_ids=member_ids,
                avg_score=round(avg_score, 4),
            )
        )

    # Sort merges and clusters deterministically
    merges_sorted = sorted(
        merges,
        key=lambda m: (m.keep_id, -m.score, m.drop_id),
    )
    clusters_sorted = sorted(
        cluster_models,
        key=lambda c: c.representative_id,
    )

    return DedupeResult(merges=merges_sorted, clusters=clusters_sorted)
