from __future__ import annotations

import hashlib
from time import perf_counter
from typing import Any, Awaitable, Callable

from orchestrator.trace import emit_trace

from maf.providers.rag_query import build_query_for_step, normalize_query
from maf.state.contracts import RagHitMaf, RagHits


RagSearchFn = Callable[..., Awaitable[dict[str, Any]]]
TraceEmitFn = Callable[..., Awaitable[Any]]


def _sha256_hex(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _phase_key(node_id: str) -> str:
    # Minimal phase grouping per spec: SA/BA/UIUX/LeadDev share.
    if node_id in {"System_Analyze", "Business_Analyze", "UIUX_Design", "LeadDev_Plan"}:
        return "phase:core_agents"
    return f"phase:{node_id}"


async def inject_rag(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    state: Any,
    node_id: str,
    domain_id: str,
    settings: Any,
    rag_search_fn: RagSearchFn,
    emit_trace_fn: TraceEmitFn | None = None,
) -> Any:
    """Inject RAG hits into state before a node executes.

    Phase 8 contract:
    - Deterministic query building
    - Manifest hash pinned in state.pins.rag_manifest_hash
    - Stable ordering for hits
    - Emits trace event type="rag_search" (no raw docs)

    Storage:
    - state.rag_hits (latest injection)
    - state.rag_by_step[key] (audit-friendly)
    """

    emit_trace_fn = emit_trace_fn or emit_trace

    mode = str(getattr(settings, "MAF_RAG_MODE", "per_step") or "per_step").strip().lower()
    if mode in {"0", "false", "off", "disabled"}:
        return state

    if mode not in {"per_step", "per_phase"}:
        # Fail closed to deterministic default.
        mode = "per_step"

    k = int(getattr(settings, "MAF_RAG_K", 8))
    min_score = float(getattr(settings, "MAF_RAG_MIN_SCORE", 0.0) or 0.0)

    # Ensure dict exists for older checkpoints.
    rag_by_step = getattr(state, "rag_by_step", None)
    if rag_by_step is None:
        rag_by_step = {}

    key = str(node_id) if mode == "per_step" else _phase_key(str(node_id))

    existing = rag_by_step.get(key) if isinstance(rag_by_step, dict) else None
    if existing is not None:
        # Re-use stored injection for deterministic replay.
        try:
            if isinstance(existing, dict):
                existing = RagHits.model_validate(existing)
            elif not isinstance(existing, RagHits):
                existing = RagHits.model_validate(existing)
        except Exception:
            existing = None

    if isinstance(existing, RagHits):
        state = state.model_copy(update={"rag_hits": existing, "rag_by_step": rag_by_step})
        return state

    cap_chars = int(getattr(settings, "MAF_RAG_QUERY_CAP", 800))
    query = build_query_for_step(state=state, node_id=str(node_id), cap_chars=cap_chars)
    query_norm = normalize_query(query)
    query_hash = _sha256_hex(query_norm)

    t0 = perf_counter()
    out = await rag_search_fn(
        db=db,
        session_id=session_id,
        run_id=run_id,
        node_id=str(node_id),
        domain=domain_id,
        query=query,
        k=k,
        pinned_manifest_hash=getattr(getattr(state, "pins", None), "rag_manifest_hash", None),
    )
    latency_ms = int((perf_counter() - t0) * 1000)

    actual_hash = (out.get("pins") or {}).get("rag_manifest_hash")

    pins = getattr(state, "pins", None)
    pinned = getattr(pins, "rag_manifest_hash", None) if pins is not None else None

    if pinned and actual_hash and str(actual_hash) != str(pinned):
        await emit_trace_fn(
            db=db,
            session_id=session_id,
            run_id=run_id,
            agent="maf",
            type="rag_search",
            data={
                "node_id": str(node_id),
                "query_hash": query_hash,
                "k": k,
                "hits_count": 0,
                "rag_manifest_hash": str(actual_hash),
                "manifest_mismatch": True,
                "expected_manifest_hash": str(pinned),
                "latency_ms": latency_ms,
            },
            latency_ms=latency_ms,
            node_id=str(node_id),
        )
        raise RuntimeError("RAG manifest hash mismatch (pinned vs actual)")

    # Pin on first use.
    if pins is not None and (not pinned) and actual_hash:
        pins = pins.model_copy(update={"rag_manifest_hash": str(actual_hash)})

    hits_raw = list(out.get("hits") or [])

    maf_hits: list[RagHitMaf] = []
    for h in hits_raw[:k]:
        hid = h.get("id")
        score = h.get("score")
        if hid is None or score is None:
            continue
        score_f = float(score)
        if score_f < min_score:
            continue
        maf_hits.append(
            RagHitMaf(
                id=str(hid),
                score=score_f,
                title=(h.get("title") if h.get("title") is not None else None),
                domain=domain_id,
                source=(h.get("source") if h.get("source") is not None else None),
            )
        )

    # Stable ordering.
    maf_hits.sort(key=lambda x: (-float(x.score), str(x.id)))

    rag_hits = RagHits(query=query, k=k, hits=maf_hits)

    # Update state.
    if isinstance(rag_by_step, dict):
        rag_by_step[key] = rag_hits

    update: dict[str, Any] = {"rag_hits": rag_hits, "rag_by_step": rag_by_step}
    if pins is not None:
        update["pins"] = pins

    state = state.model_copy(update=update)

    # Emit a compact rag_search trace event (no raw docs).
    scores = [float(h.score) for h in maf_hits[:3]]
    source_counts: dict[str, int] = {}
    for h in maf_hits:
        src = (h.source or "unknown").strip() or "unknown"
        source_counts[src] = int(source_counts.get(src, 0)) + 1

    await emit_trace_fn(
        db=db,
        session_id=session_id,
        run_id=run_id,
        agent="maf",
        type="rag_search",
        data={
            "node_id": str(node_id),
            "rag_mode": mode,
            "query_hash": query_hash,
            "query_len": len(query),
            "k": k,
            "hits_count": len(maf_hits),
            "top_scores": scores,
            "rag_manifest_hash": str(getattr(getattr(state, "pins", None), "rag_manifest_hash", None) or actual_hash),
            "source_counts": source_counts,
        },
        latency_ms=latency_ms,
        node_id=str(node_id),
    )

    return state
