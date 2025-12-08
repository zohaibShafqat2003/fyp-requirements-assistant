import json
from pathlib import Path
from datetime import datetime
from typing import List, Dict

from .models import StoryDocIndexed


def build_manifest(
    build_dir: Path,
    docs: List[StoryDocIndexed],
    index_type: str,
    index_params: Dict,
    embedding_model: str,
    glossary_version: str,
    corpus_version: str = "hospital-v1",
) -> None:
    by_domain: Dict[str, int] = {}
    for d in docs:
        by_domain[d.domain] = by_domain.get(d.domain, 0) + 1

    unique_hashes = len({d.content_hash for d in docs})

    manifest = {
        "corpus_version": corpus_version,
        "glossary_version": glossary_version,
        "embedding_model": embedding_model,
        "faiss_type": index_type,
        "faiss_params": index_params,
        "stats": {
            "total_docs": len(docs),
            "by_domain": by_domain,
            "unique_hashes": unique_hashes,
        },
        "hash_method": "SHA256",
        "deterministic": True,
        "build_timestamp": datetime.utcnow().isoformat() + "Z",
    }

    path = build_dir / "manifest.json"
    with path.open("w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, sort_keys=True)
