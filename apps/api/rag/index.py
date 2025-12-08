from pathlib import Path
from typing import Tuple, List

import faiss
import pandas as pd
from sentence_transformers import SentenceTransformer

from .models import RagHit, RagSearchFilters
from .glossary import load_hospital_glossary, normalize_text


DATA_ROOT = Path(__file__).parent / "data"
BUILD_DIR = Path(__file__).parent / "build"

_index = None
_chunks_df = None
_manifest = None
_model = None
_glossary = None


def load_artifacts() -> None:
    global _index, _chunks_df, _manifest, _model, _glossary
    if _index is not None:
        return

    _chunks_df = pd.read_parquet(BUILD_DIR / "chunks.parquet")
    _index = faiss.read_index(str(BUILD_DIR / "vectors.faiss"))

    import json

    with (BUILD_DIR / "manifest.json").open("r", encoding="utf-8") as f:
        _manifest = json.load(f)

    _model = SentenceTransformer(_manifest["embedding_model"])
    _glossary = load_hospital_glossary()


def is_ready() -> bool:
    try:
        load_artifacts()
        return True
    except Exception:
        return False


def _passes_filters(row: pd.Series, filters: RagSearchFilters) -> bool:
    if row["domain"] != filters.domain:
        return False
    if filters.journey and row["journey"] != filters.journey:
        return False
    if filters.persona and row["persona"] != filters.persona:
        return False
    if filters.tags:
        row_tags = set(row["tags"] or [])
        if not row_tags.intersection(set(filters.tags)):
            return False
    if filters.since and row["updated_at"] < filters.since:
        return False
    if filters.until and row["updated_at"] > filters.until:
        return False
    return True


def search(
    query: str,
    filters: RagSearchFilters,
    k: int = 10,
) -> Tuple[List[RagHit], dict]:
    load_artifacts()

    domain = filters.domain
    if domain not in _glossary.list_domains():
        raise ValueError(f"Unknown domain: {domain}")

    norm_query, normalized_terms = normalize_text(query, domain, _glossary)
    q_emb = _model.encode([norm_query])
    faiss.normalize_L2(q_emb)

    # search more than k to give filters some headroom
    total_docs = len(_chunks_df)
    search_k = min(max(k * 3, k), total_docs)
    distances, indices = _index.search(q_emb.astype("float32"), search_k)

    hits: List[RagHit] = []
    for score, idx in zip(distances[0], indices[0]):
        row = _chunks_df.iloc[idx]

        if not _passes_filters(row, filters):
            continue

        snippet = row["body"][:260]

        hit = RagHit(
            id=row["id"],
            title=row["title"],
            score=float(score),
            domain=row["domain"],
            journey=row["journey"],
            persona=row["persona"],
            tags=row["tags"],
            source=row["source"],
            snippet=snippet,
            normalized_terms_used=normalized_terms,
            glossary_version=row["glossary_version"],
            embedding_model=row["embedding_model"],
            content_hash=row["content_hash"],
            updated_at=row["updated_at"],
        )
        hits.append(hit)

        if len(hits) >= k:
            break

    return hits, _manifest
