from __future__ import annotations

import hashlib
import json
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


def _is_domain_coverage_error(exc: Exception) -> bool:
    """Return True when RAG failure is due to unavailable domain coverage.

    Sprint 2 allows fail-open behavior for domains that are not indexed yet
    so cross-domain regression checks can continue while RAG quality is
    deferred to Sprint 3.
    """
    msg = str(exc or "").lower()
    return (
        "unsupported domain" in msg
        or "is not available in loaded glossary domains" in msg
    )


_DEFAULT_NODE_RETRIEVAL_POLICY: dict[str, dict[str, Any]] = {
    "System_Analyze": {
        "k": 10,
        "min_score": 0.20,
        "preferences": ["requirements", "scope", "constraints"],
    },
    "Business_Analyze": {
        "k": 12,
        "min_score": 0.25,
        "preferences": ["user story", "acceptance criteria", "business rule"],
    },
    "UIUX_Design": {
        "k": 10,
        "min_score": 0.20,
        "preferences": ["ui flow", "screen behavior", "accessibility"],
    },
    "LeadDev_Plan": {
        "k": 12,
        "min_score": 0.25,
        "preferences": ["api", "data model", "architecture", "non functional"],
    },
    "Validate": {
        "k": 8,
        "min_score": 0.30,
        "preferences": ["evidence", "grounding", "traceability"],
    },
}


def _parse_node_policy(settings: Any) -> dict[str, dict[str, Any]]:
    raw = getattr(settings, "MAF_RAG_NODE_POLICY_JSON", None)
    if not raw:
        raw = getattr(settings, "MAF_RAG_NODE_POLICY", None)
    if not raw:
        return _DEFAULT_NODE_RETRIEVAL_POLICY

    try:
        parsed = json.loads(str(raw))
        if isinstance(parsed, dict):
            merged = dict(_DEFAULT_NODE_RETRIEVAL_POLICY)
            for key, value in parsed.items():
                if isinstance(value, dict):
                    merged[str(key)] = value
            return merged
    except Exception:
        pass
    return _DEFAULT_NODE_RETRIEVAL_POLICY


def _resolve_retrieval_policy(settings: Any, node_id: str, base_k: int, base_min_score: float) -> dict[str, Any]:
    policy_map = _parse_node_policy(settings)
    node_policy = policy_map.get(str(node_id), {})
    resolved_k = int(node_policy.get("k", base_k))
    resolved_min_score = float(node_policy.get("min_score", base_min_score))
    preferences = node_policy.get("preferences") or []
    if not isinstance(preferences, list):
        preferences = []
    preferences = [str(p).strip() for p in preferences if str(p).strip()]
    return {
        "k": max(1, resolved_k),
        "min_score": max(0.0, resolved_min_score),
        "preferences": preferences,
    }


def _allowed_rollout_domains(settings: Any) -> set[str]:
    raw = str(getattr(settings, "MAF_RAG_ALLOWED_DOMAINS", "") or "")
    out = {d.strip().lower() for d in raw.split(",") if d.strip()}
    return out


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

    domain_norm = str(domain_id or "").strip().lower()
    enforce_rollout = bool(getattr(settings, "MAF_RAG_ENFORCE_ROLLOUT", False))
    allowed_domains = _allowed_rollout_domains(settings)
    if enforce_rollout and allowed_domains and domain_norm not in allowed_domains:
        raise RuntimeError(
            f"RAG rollout guard blocked domain '{domain_norm}'. "
            f"Allowed domains: {sorted(allowed_domains)}"
        )

    base_k = int(getattr(settings, "MAF_RAG_K", 8))
    base_min_score = float(getattr(settings, "MAF_RAG_MIN_SCORE", 0.0) or 0.0)
    node_policy = _resolve_retrieval_policy(settings, str(node_id), base_k, base_min_score)
    k = int(node_policy["k"])
    min_score = float(node_policy["min_score"])
    preferences: list[str] = list(node_policy.get("preferences") or [])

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
    if preferences:
        query = f"{query}\n\nRetrieval focus: {'; '.join(preferences)}"
    query_norm = normalize_query(query)
    query_hash = _sha256_hex(query_norm)

    t0 = perf_counter()
    try:
        out = await rag_search_fn(
            db=db,
            session_id=session_id,
            run_id=run_id,
            node_id=str(node_id),
            domain=domain_norm,
            query=query,
            k=k,
            pinned_manifest_hash=getattr(getattr(state, "pins", None), "rag_manifest_hash", None),
        )
    except Exception as exc:
        msg = str(exc or "")
        if not _is_domain_coverage_error(exc):
            raise

        # Domain coverage can lag behind DDA routing. Keep pipeline running
        # with explicit warning and deterministic empty evidence for this step.
        rag_hits = RagHits(query=query, k=k, hits=[])
        if isinstance(rag_by_step, dict):
            rag_by_step[key] = rag_hits

        warning = f"RAG skipped at node={node_id}: {msg}"
        warnings = list(getattr(state, "run_warnings", []) or [])
        if warning not in warnings:
            warnings.append(warning)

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
                "hits_count": 0,
                "min_score": min_score,
                "rag_manifest_hash": getattr(getattr(state, "pins", None), "rag_manifest_hash", None),
                "source_counts": {},
                "top_scores": [],
                "domain": domain_norm,
                "skipped": True,
                "skip_reason": "unsupported_domain",
                "warning": warning,
            },
            latency_ms=int((perf_counter() - t0) * 1000),
            node_id=str(node_id),
        )

        return state.model_copy(update={"rag_hits": rag_hits, "rag_by_step": rag_by_step, "run_warnings": warnings})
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
        evidence_id = str(hid)
        raw_tags = h.get("tags")
        tags = raw_tags if isinstance(raw_tags, list) else []
        tags = [str(t).strip() for t in tags if str(t).strip()]
        raw_terms = h.get("normalized_terms_used")
        normalized_terms_used = raw_terms if isinstance(raw_terms, list) else []
        normalized_terms_used = [str(t).strip() for t in normalized_terms_used if str(t).strip()]
        maf_hits.append(
            RagHitMaf(
                id=str(hid),
                score=score_f,
                title=(h.get("title") if h.get("title") is not None else None),
                domain=(h.get("domain") if h.get("domain") is not None else domain_id),
                journey=(h.get("journey") if h.get("journey") is not None else None),
                persona=(h.get("persona") if h.get("persona") is not None else None),
                tags=tags,
                source=(h.get("source") if h.get("source") is not None else None),
                snippet=(h.get("snippet") if h.get("snippet") is not None else None),
                normalized_terms_used=normalized_terms_used,
                glossary_version=(h.get("glossary_version") if h.get("glossary_version") is not None else None),
                embedding_model=(h.get("embedding_model") if h.get("embedding_model") is not None else None),
                content_hash=(h.get("content_hash") if h.get("content_hash") is not None else None),
                evidence_id=evidence_id,
                grounding_status="supported",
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
            "min_score": min_score,
            "preferences": preferences,
            "hits_count": len(maf_hits),
            "top_scores": scores,
            "rag_manifest_hash": str(getattr(getattr(state, "pins", None), "rag_manifest_hash", None) or actual_hash),
            "source_counts": source_counts,
        },
        latency_ms=latency_ms,
        node_id=str(node_id),
    )

    return state
