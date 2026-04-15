from __future__ import annotations

import re
from typing import Any, Optional

from maf.tools.trace_bridge import tool_trace
from rag.models import RagSearchFilters


_SHA256_RE = re.compile(r"^[a-f0-9]{64}$")


async def _rag_search_impl(
    *,
    domain: str,
    query: str,
    k: int,
    pinned_manifest_hash: Optional[str] = None,
) -> dict[str, Any]:
    filters = RagSearchFilters(domain=domain)
    from rag.index import search_with_pinned_index

    hits, _manifest, actual_hash = search_with_pinned_index(
        query=query,
        filters=filters,
        k=k,
        pinned_manifest_hash=pinned_manifest_hash,
    )

    if not actual_hash or not _SHA256_RE.match(actual_hash):
        raise RuntimeError(f"RAG manifest hash unavailable/invalid: {actual_hash!r}")

    slim_hits = [
        {
            "id": h.id,
            "score": getattr(h, "score", None),
            "domain": getattr(h, "domain", None),
            "journey": getattr(h, "journey", None),
            "persona": getattr(h, "persona", None),
            "tags": list(getattr(h, "tags", []) or []),
            "source": getattr(h, "source", None),
            "title": getattr(h, "title", None),
            "snippet": getattr(h, "snippet", None),
            "normalized_terms_used": list(getattr(h, "normalized_terms_used", []) or []),
            "glossary_version": getattr(h, "glossary_version", None),
            "embedding_model": getattr(h, "embedding_model", None),
            "content_hash": getattr(h, "content_hash", None),
        }
        for h in hits[:k]
    ]

    return {
        "hits": slim_hits,
        "pins": {"rag_manifest_hash": actual_hash},
        "counts": {"hits": len(slim_hits)},
    }


async def tool_rag_search(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    domain: str,
    query: str,
    k: int,
    pinned_manifest_hash: Optional[str] = None,
) -> dict[str, Any]:
    """RAG search with optional pinned index hash + trace emission."""
    args = {
        "domain": domain,
        "query": query,
        "k": k,
        "pinned_manifest_hash": pinned_manifest_hash,
    }

    async def _call() -> dict[str, Any]:
        return await _rag_search_impl(
            domain=domain,
            query=query,
            k=k,
            pinned_manifest_hash=pinned_manifest_hash,
        )

    def _out_summary(res: dict[str, Any]) -> dict[str, Any]:
        return {
            "hits": (res.get("counts") or {}).get("hits"),
            "rag_manifest_hash": (res.get("pins") or {}).get("rag_manifest_hash"),
            "top_ids": [h.get("id") for h in (res.get("hits") or [])[:5]],
        }

    return await tool_trace(
        db=db,
        session_id=session_id,
        run_id=run_id,
        node_id=node_id,
        tool_name="tool_rag_search",
        tool_args=args,
        input_summary={"domain": domain, "k": k, "query_len": len(query)},
        call=_call,
        output_summary_fn=_out_summary,
    )
