from __future__ import annotations

from typing import Any, Optional

from af.tools._decorators import ai_function
from af.tools._trace import af_tool_trace
from af.tools.policies import assert_tool_allowed
from maf.tools import rag as maf_rag


@ai_function(name="tool_rag_search")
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
    """AF wrapper for RAG search.

    Contract must match `maf.tools.rag.tool_rag_search` exactly.
    """

    tool_name = "tool_rag_search"
    assert_tool_allowed(tool_name)

    args = {
        "domain": domain,
        "query": query,
        "k": k,
        "pinned_manifest_hash": pinned_manifest_hash,
    }

    async def _call() -> dict[str, Any]:
        return await maf_rag._rag_search_impl(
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

    return await af_tool_trace(
        db=db,
        session_id=session_id,
        run_id=run_id,
        node_id=node_id,
        tool_name=tool_name,
        tool_args=args,
        input_summary={"domain": domain, "k": k, "query_len": len(query)},
        call=_call,
        output_summary_fn=_out_summary,
    )
