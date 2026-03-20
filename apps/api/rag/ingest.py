import json
import hashlib
from pathlib import Path
from datetime import datetime
from typing import List

import pandas as pd
import faiss

from .models import StoryDocRaw, StoryDocIndexed
from .glossary import get_domain_glossary, normalize_text
from .manifest import build_manifest


DATA_ROOT = Path(__file__).parent / "data"
BUILD_DIR = Path(__file__).parent / "build"

EMBEDDING_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"


def compute_content_hash(story: StoryDocRaw) -> str:
    key = "|".join(
        [
            story.domain,
            story.journey,
            story.persona,
            story.title,
            story.body,
        ]
    )
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def load_stories(path: Path) -> List[StoryDocRaw]:
    items: List[StoryDocRaw] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            data = json.loads(line)
            items.append(StoryDocRaw(**data))
    return items


def ingest() -> None:
    BUILD_DIR.mkdir(parents=True, exist_ok=True)

    # v1: only hospital domain
    domain_name = "hospital"
    stories_path = DATA_ROOT / domain_name / "stories.jsonl"

    glossary = get_domain_glossary(domain_name)
    glossary_version = glossary.glossary_version

    raw_stories = load_stories(stories_path)

    seen_hashes = set()
    indexed_docs: List[StoryDocIndexed] = []
    texts_for_embedding: List[str] = []

    now = datetime.utcnow()

    for story in raw_stories:
        # ensure domain is set
        if not story.domain:
            story.domain = domain_name

        if story.created_at is None:
            story.created_at = now
        if story.updated_at is None:
            story.updated_at = now

        normalized_body, _ = normalize_text(
            story.body,
            domain_name,
            glossary,
        )
        content_hash = compute_content_hash(story)

        if content_hash in seen_hashes:
            continue
        seen_hashes.add(content_hash)

        indexed = StoryDocIndexed(
            id=story.id,
            domain=story.domain,
            journey=story.journey,
            persona=story.persona,
            title=story.title,
            tags=story.tags,
            source=story.source,
            body=normalized_body,
            business_objective=story.business_objective,
            process_flow=story.process_flow,
            acceptance_criteria=story.acceptance_criteria,
            content_hash=content_hash,
            glossary_version=glossary_version,
            embedding_model=EMBEDDING_MODEL_NAME,
            created_at=story.created_at,
            updated_at=story.updated_at,
            policy_flags={"phi_redacted": True},
        )
        indexed_docs.append(indexed)
        texts_for_embedding.append(normalized_body)

    if not indexed_docs:
        raise RuntimeError("No documents found to index for hospital domain")

    # 2) Embed (lazy import to avoid loading PyTorch at startup)
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer(EMBEDDING_MODEL_NAME)
    embeddings = model.encode(texts_for_embedding, convert_to_numpy=True)

    # 3) Build FAISS index (FlatIP with cosine sim)
    import numpy as np

    embeddings = embeddings.astype("float32")
    faiss.normalize_L2(embeddings)
    dim = embeddings.shape[1]
    index = faiss.IndexFlatIP(dim)
    index.add(embeddings)

    # 4) Save chunks.parquet
    df = pd.DataFrame([doc.dict() for doc in indexed_docs])
    chunks_path = BUILD_DIR / "chunks.parquet"
    df.to_parquet(chunks_path, index=False)

    # 5) Save vectors.faiss
    faiss.write_index(index, str(BUILD_DIR / "vectors.faiss"))

    # 6) Save manifest.json
    build_manifest(
        build_dir=BUILD_DIR,
        docs=indexed_docs,
        index_type="FlatIP",
        index_params={"k_default": 10},
        embedding_model=EMBEDDING_MODEL_NAME,
        glossary_version=glossary_version,
        corpus_version=f"{domain_name}-v1",
    )


if __name__ == "__main__":
    ingest()
