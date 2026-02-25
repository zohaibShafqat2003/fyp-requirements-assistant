"""MAF Runner.

Phase 3: Deterministic "Hello World" workflow (no LLM) with
persisted Postgres checkpoints and resumability.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any
from datetime import datetime, timezone
import json

from orchestrator.store import emit_run_event
from orchestrator.trace import emit_trace

from db.models import RunDB, SessionDB
from maf.state.checkpoints import (
    get_latest_checkpoint,
    load_state_from_checkpoint,
    save_checkpoint,
    set_af_ref,
    compute_state_sha256,
)
from maf.trace.emit import emit_step_started, emit_step_completed, emit_step_failed
from maf.agents import (
    run_system_analyst_agent,
    run_business_analyst_agent,
    run_validator_agent,
    run_uiux_agent,
    run_leaddev_agent,
    run_gap_agent,
)
from af.runner import run_node as _af_run_node

from maf.tools.dda import tool_dda_prepare as _maf_tool_dda_prepare
from maf.tools.rag import tool_rag_search as _maf_tool_rag_search
from maf.tools.compose import tool_compose_bundle as _maf_tool_compose_bundle
from maf.providers.rag_provider import inject_rag
from maf.state.contracts import ArtifactRef, RagHitMaf, RagHits, UIUXPack, DevPlan, RoutingState, LoopRecord
from maf.state.threads import append_message, load_thread
from maf.workflow import (
    NODE_A,
    NODE_B,
    DDA_PREPARE,
    RAG_SEARCH,
    SYSTEM_ANALYZE,
    BUSINESS_ANALYZE,
    UIUX_DESIGN,
    LEADDEV_PLAN,
    VALIDATE,
    GAP_APPLY,
    COMPOSE,
    new_state,
    node_a,
    node_b,
    RunState,
)


try:
    from db.session import SessionLocal  # type: ignore
except Exception:  # pragma: no cover
    SessionLocal = None  # type: ignore


def _af_tools_enabled() -> bool:
    try:
        from af.config import get_af_settings

        return bool(get_af_settings().AF_TOOLS_ENABLED)
    except Exception:  # pragma: no cover
        return False


def _af_agents_mode() -> str:
    """Return AF agents mode: native|shadow|active.

    Safe default is native to avoid behavior changes.
    """
    try:
        from af.config import get_af_settings

        mode = str(get_af_settings().AF_AGENTS_MODE or "native").strip().lower()
        return mode if mode in {"native", "shadow", "active"} else "native"
    except Exception:  # pragma: no cover
        return "native"


async def _af_shadow_compare(
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    native_v: Any,
    af_v: Any,
) -> None:
    """Emit an af.shadow_compare trace event comparing native vs AF output hashes."""
    try:
        from maf.agents._schema_guard import sha256_of_obj

        native_h = sha256_of_obj(native_v)
        af_h = sha256_of_obj(af_v)
        await emit_trace(
            db=db,
            session_id=session_id,
            run_id=run_id,
            agent="af",
            type="af.shadow_compare",
            data={
                "node_id": node_id,
                "native_sha256": native_h,
                "af_sha256": af_h,
                "equal": native_h == af_h,
            },
            node_id=node_id,
        )
    except Exception:
        pass


async def tool_dda_prepare(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    brief: dict[str, Any],
) -> dict[str, Any]:
    if _af_tools_enabled():
        from af.tools.dda_tools import tool_dda_prepare as _af_tool_dda_prepare

        return await _af_tool_dda_prepare(
            db=db,
            session_id=session_id,
            run_id=run_id,
            node_id=node_id,
            brief=brief,
        )

    return await _maf_tool_dda_prepare(
        db=db,
        session_id=session_id,
        run_id=run_id,
        node_id=node_id,
        brief=brief,
    )


async def tool_rag_search(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    domain: str,
    query: str,
    k: int,
    pinned_manifest_hash: str | None = None,
) -> dict[str, Any]:
    if _af_tools_enabled():
        from af.tools.rag_tools import tool_rag_search as _af_tool_rag_search

        return await _af_tool_rag_search(
            db=db,
            session_id=session_id,
            run_id=run_id,
            node_id=node_id,
            domain=domain,
            query=query,
            k=k,
            pinned_manifest_hash=pinned_manifest_hash,
        )

    return await _maf_tool_rag_search(
        db=db,
        session_id=session_id,
        run_id=run_id,
        node_id=node_id,
        domain=domain,
        query=query,
        k=k,
        pinned_manifest_hash=pinned_manifest_hash,
    )


async def tool_compose_bundle(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    state: dict[str, Any],
) -> dict[str, Any]:
    if _af_tools_enabled():
        from af.tools.compose_tools import tool_compose_bundle as _af_tool_compose_bundle

        return await _af_tool_compose_bundle(
            db=db,
            session_id=session_id,
            run_id=run_id,
            node_id=node_id,
            state=state,
        )

    return await _maf_tool_compose_bundle(
        db=db,
        session_id=session_id,
        run_id=run_id,
        node_id=node_id,
        state=state,
    )


def _default_brief_if_missing(brief: dict[str, Any] | None) -> dict[str, Any]:
    brief = dict(brief or {})
    title = str(brief.get("title") or "MAF Hello")
    scope = str(
        brief.get("scope")
        or "Hello-world run used to validate deterministic workflow execution."
    )

    brief.setdefault("title", title)
    brief.setdefault("scope", scope)
    brief.setdefault("constraints", [])
    if "domain_hint" not in brief:
        brief["domain_hint"] = None
    return brief


def _domain_id_from_domain_pack(domain_pack: dict[str, Any] | None) -> str:
    if not domain_pack:
        return "generic"

    ref = (domain_pack.get("ontology_ref") or "").strip().lower()
    if ref and "-v" in ref:
        return ref.split("-v", 1)[0]
    if ref:
        return ref

    # Fallback: first word from human domain name.
    domain_name = str(domain_pack.get("domain") or "").strip().lower()
    return (domain_name.split() or ["generic"])[0]


@dataclass(frozen=True)
class MafRunResult:
    """Result from MAF runner"""
    ok: bool
    note: str = "maf_completed"
    run_id: str | None = None
    latest_checkpoint_node_id: str | None = None
    final_state: dict[str, Any] | None = None


def _storage_warning(kind: str, filename: str) -> str:
    k = str(kind or "").strip() or "unknown"
    f = str(filename or "").strip() or "unknown"
    return f"storage_upload_failed:{k}:{f}"


def _now_iso() -> str:
    """Get current UTC timestamp in ISO 8601 format"""
    return datetime.now(timezone.utc).isoformat()


def _pinned_run_config_from_brief(brief: dict[str, Any]) -> dict[str, Any]:
    """Return a pinned, non-null run_config dict.

    Determinism + provenance require an explicit run_config even when the
    pipeline is fully deterministic (no LLM). We store this in RunDB.config_json
    so manifest.json can always include it.
    """

    raw = brief.get("run_config")
    raw = raw if isinstance(raw, dict) else {}

    provider = raw.get("provider")
    model_id = raw.get("model_id")
    seed = raw.get("seed")
    temperature = raw.get("temperature")
    if temperature is None:
        temperature = raw.get("temp")

    provider_s = str(provider).strip() if provider is not None else ""
    model_id_s = str(model_id).strip() if model_id is not None else ""

    # Explicit strings even when LLM/provider is disabled or offline.
    # These values are intentionally not null/empty so manifest provenance is unambiguous.
    if not provider_s:
        provider_s = "local"
    if not model_id_s:
        model_id_s = "local-stub"

    seed_i: int
    try:
        seed_i = int(seed) if seed is not None else 0
    except Exception:
        seed_i = 0

    temp_f: float
    try:
        temp_f = float(temperature) if temperature is not None else 0.0
    except Exception:
        temp_f = 0.0

    return {
        "provider": provider_s,
        "model_id": model_id_s,
        "seed": seed_i,
        "temperature": temp_f,
    }


def _ensure_session_and_run_exist(
    db: Any,
    *,
    run_id: str,
    session_id: str,
    brief: dict[str, Any],
) -> None:
    existing_session = db.get(SessionDB, session_id)
    if existing_session is None:
        title = str(brief.get("title") or "MAF Phase 3")
        session = SessionDB(
            id=session_id,
            title=title,
            brief=json.dumps(brief, ensure_ascii=False, separators=(",", ":")),
            status="pending",
        )
        db.add(session)
        db.commit()

    existing_run = db.get(RunDB, run_id)
    pinned = _pinned_run_config_from_brief(brief)
    if existing_run is None:
        config_json = dict(pinned)
        run = RunDB(
            id=run_id,
            session_id=session_id,
            status="pending",
            config_json=config_json,
        )
        db.add(run)
        db.commit()

    # Normalize config_json so Phase 10 provenance is always present.
    # - Backfills missing config_json
    # - Ensures provider/model_id/seed/temperature are present even if partial
    existing_run = db.get(RunDB, run_id)
    if existing_run is not None:
        cfg = getattr(existing_run, "config_json", None)
        cfg = cfg if isinstance(cfg, dict) else {}
        # Fill missing or empty fields with pinned values
        merged = dict(cfg)
        for k, v in pinned.items():
            if merged.get(k) in (None, ""):
                merged[k] = v
        if merged != cfg:
            existing_run.config_json = merged
            db.add(existing_run)
            db.commit()


def _mark_run_status(
    db: Any,
    run_id: str,
    status: str,
    error_message: str | None = None,
) -> None:
    """Non-fatal helper to update RunDB.status after a run finishes."""
    try:
        run_row = db.get(RunDB, run_id)
        if run_row is None:
            return
        run_row.status = status
        run_row.completed_at = datetime.now(timezone.utc)
        if error_message is not None:
            run_row.error_message = error_message
        db.add(run_row)
        db.commit()
    except Exception:
        pass  # non-fatal — don't let a status-write failure abort the run


def _quality_score_from_report(quality_report: dict[str, Any] | None) -> float:
    gs = (quality_report or {}).get("global_summary") or {}
    avg_invest = float(gs.get("avg_invest") or 0.0)
    avg_iso = float(gs.get("avg_iso") or 0.0)
    # Keep consistent with existing validator trace proxy (sum), but normalize to 0–1.
    raw = avg_invest + avg_iso
    return float(_normalize_quality_score_0_1(raw) or 0.0)


_QUALITY_SCORE_RAW_MAX = 11.0  # INVEST max 6 + ISO max 5


def _normalize_quality_score_0_1(score: float | None) -> float | None:
    """Normalize quality score to 0–1.

    Backward-compat: older persisted checkpoints may store raw (0–11) values.
    """
    if score is None:
        return None

    s = float(score)
    if s > 1.0:
        s = s / _QUALITY_SCORE_RAW_MAX

    # Clamp for safety
    if s < 0.0:
        return 0.0
    if s > 1.0:
        return 1.0
    return s


def _gaps_count_from_report(gap_report: dict[str, Any] | None) -> int:
    return len((((gap_report or {}).get("coverage") or {}).get("gaps") or []))


def _quality_thresholds_met(quality_report: dict[str, Any] | None) -> bool:
    gs = (quality_report or {}).get("global_summary") or {}
    return bool(gs.get("thresholds_met")) and str(gs.get("status") or "").lower() == "pass"


def _append_warning(state: RunState, warning: str) -> RunState:
    if warning in (state.run_warnings or []):
        return state
    return state.model_copy(update={"run_warnings": [*(state.run_warnings or []), warning]})


def _routing_snapshot(*, state: RunState, settings: Any) -> dict[str, Any]:
    return {
        "max_iters": int(getattr(settings, "MAF_MAX_ITERS", 2)),
        "min_quality_delta": float(getattr(settings, "MAF_MIN_QUALITY_DELTA", 0.05)),
        "last_decision": (state.routing.last_decision if state.routing is not None else None),
        "last_guard": (state.routing.last_guard if state.routing is not None else None),
        "stop_reason": (state.routing.stop_reason if state.routing is not None else None),
    }


def _decide_after_validate(*, state: RunState, settings: Any) -> tuple[str, str | None, str | None, float | None]:
    """Return (decision, guard, reason, delta). Decision is one of: compose|gap_apply."""

    max_iters = int(getattr(settings, "MAF_MAX_ITERS", 2))
    min_delta = float(getattr(settings, "MAF_MIN_QUALITY_DELTA", 0.05))
    stop_on_regression = bool(getattr(settings, "MAF_STOP_ON_REGRESSION", False))

    # Always compute delta on normalized (0–1) scale, even when resuming from older checkpoints.
    quality_score = _normalize_quality_score_0_1(state.quality_score)
    prev = _normalize_quality_score_0_1(state.quality_score_prev)
    delta: float | None = None
    if quality_score is not None and prev is not None:
        delta = float(quality_score) - float(prev)

    gaps_count = _gaps_count_from_report(state.gap_report)
    pass_quality = _quality_thresholds_met(state.quality_report)

    if pass_quality and gaps_count == 0:
        return "compose", "pass", "quality_pass_and_no_gaps", delta

    # Max-iteration guard: iter_no tracks number of applied gap patches.
    if int(state.iter_no or 0) >= max_iters:
        return "compose", "max_iters", f"iter_no {state.iter_no} >= max_iters {max_iters}", delta

    # Regression guard
    if stop_on_regression and delta is not None and delta < 0:
        return "compose", "regression", f"delta {delta:.4f} < 0", delta

    # Poison-pill stagnation guard (no meaningful improvement)
    if delta is not None and delta < min_delta:
        return "compose", "poison_pill", f"delta {delta:.4f} < min_quality_delta {min_delta}", delta

    # Otherwise, loop if gaps exist or quality failed.
    if gaps_count > 0 or not pass_quality:
        return "gap_apply", None, "attempt_gap_patch", delta

    return "compose", "fallback", "no_loop_needed", delta


async def _emit_guard_decision(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    state: RunState,
    decision: str,
    guard: str | None,
    reason: str | None,
    delta: float | None,
    settings: Any,
) -> None:
    await emit_trace(
        db=db,
        session_id=session_id,
        run_id=run_id,
        agent="runner",
        type="guard_decision",
        data={
            "node_id": node_id,
            "iter_no": int(state.iter_no or 0),
            "max_iters": int(getattr(settings, "MAF_MAX_ITERS", 2)),
            "min_quality_delta": float(getattr(settings, "MAF_MIN_QUALITY_DELTA", 0.05)),
            "quality_score": state.quality_score,
            "quality_score_prev": state.quality_score_prev,
            "delta": (round(float(delta), 6) if delta is not None else None),
            "thresholds_met": bool(((state.quality_report or {}).get("global_summary") or {}).get("thresholds_met")),
            "gaps_count": _gaps_count_from_report(state.gap_report),
            "decision": decision,
            "guard": guard,
            "reason": reason,
        },
        node_id=node_id,
    )


async def run_with_maf(
    *,
    run_id: str,
    session_id: str,
    brief: dict[str, Any],
    settings: Any,
    db: Any | None = None,
) -> MafRunResult:
    """
    Execute MAF workflow (Phase 5: core agents MVP, deterministic).
    
    Args:
        run_id: Unique run identifier
        session_id: Session identifier
        brief: Project brief dictionary
        settings: Application settings with MAF config
    
    Returns:
        MafRunResult with execution status
    
    Behavior:
        - Loads latest checkpoint from Postgres (if any)
        - Executes remaining steps (NodeA -> Compose)
        - Persists checkpoints after each step
        - Emits minimal step_started/step_completed trace events
    """
    # Emit trace: MAF runner selected
    await emit_run_event(
        session_id=session_id,
        type="runner_selected",
        data={
            "ts": _now_iso(),
            "mode": "maf",
            "run_id": run_id,
            "phase": "phase5_core_agents_mvp",
        },
    )
    
    # Emit trace: run started
    await emit_run_event(
        session_id=session_id,
        type="run_started",
        data={
            "ts": _now_iso(),
            "run_id": run_id,
            "use_maf": True,
            "strict_json": bool(getattr(settings, "MAF_STRICT_JSON", True)),
            "max_iters": int(getattr(settings, "MAF_MAX_ITERS", 2)),
            "rag_k": int(getattr(settings, "MAF_RAG_K", 8)),
            "min_quality_delta": float(getattr(settings, "MAF_MIN_QUALITY_DELTA", 0.05)),
        },
    )

    owns_db = False
    if db is None:
        if SessionLocal is None:
            raise RuntimeError(
                "Database session factory (SessionLocal) is unavailable. "
                "If you're running locally, ensure the Postgres driver is installed and DB is configured."
            )
        db = SessionLocal()
        owns_db = True

    try:
        brief = _default_brief_if_missing(brief)
        _ensure_session_and_run_exist(db, run_id=run_id, session_id=session_id, brief=brief)

        _tool_dda_prepare = tool_dda_prepare
        _tool_rag_search = tool_rag_search
        _tool_compose_bundle = tool_compose_bundle

        def _thread_log(
            *,
            agent_name: str,
            role: str,
            content: str | None = None,
            content_json: dict[str, Any] | None = None,
            tool_name: str | None = None,
            tool_call_id: str | None = None,
        ) -> None:
            # Best-effort so unit tests using FakeSession (no execute) keep working.
            if not hasattr(db, "execute"):
                return
            try:
                append_message(
                    db,
                    run_id=run_id,
                    agent_name=agent_name,
                    role=role,
                    content=content,
                    content_json=content_json,
                    tool_name=tool_name,
                    tool_call_id=tool_call_id,
                )
            except Exception:
                return

        _thread_log(
            agent_name="runner",
            role="system",
            content="run_started",
            content_json={"run_id": run_id, "session_id": session_id, "brief": brief},
        )

        latest = get_latest_checkpoint(db, run_id=run_id)

        # Determine starting state.
        if latest is None:
            state = new_state(run_id=run_id, session_id=session_id, brief=brief)
            latest_node_id: str | None = None
        else:
            loaded_state = load_state_from_checkpoint(latest)
            if "session_id" not in loaded_state:
                loaded_state["session_id"] = session_id
            state = RunState.model_validate(loaded_state)

            # For older checkpoints (Phase 3), ensure a usable brief exists.
            if state.brief is None:
                state = state.model_copy(update={"brief": brief})

            latest_node_id = latest.node_id

            # Phase 7: load threads for audit on resume.
            _resumed_threads: dict[str, int] = {}
            try:
                from maf.workflow import WORKFLOW_NODES
                for _agent in WORKFLOW_NODES:
                    _thr = load_thread(db, run_id=run_id, agent_name=_agent)
                    if _thr:
                        _resumed_threads[_agent] = len(_thr)
            except Exception:
                pass

            _thread_log(
                agent_name="runner",
                role="system",
                content="resumed_from_checkpoint",
                content_json={
                    "latest_node_id": latest_node_id,
                    "latest_idx": latest.idx,
                    "state_sha256": latest.state_sha256 or latest.state_hash,
                    "threads_loaded": _resumed_threads,
                },
            )

        def _next_step_after(node_id: str | None, st: RunState) -> str | None:
            if node_id is None:
                return NODE_A
            if node_id == NODE_A:
                return NODE_B
            if node_id == NODE_B:
                return DDA_PREPARE
            if node_id == DDA_PREPARE:
                mode = str(getattr(settings, "MAF_RAG_MODE", "per_step") or "per_step").strip().lower()
                if mode in {"0", "false", "off", "disabled"}:
                    return RAG_SEARCH
                return SYSTEM_ANALYZE
            if node_id == RAG_SEARCH:
                return SYSTEM_ANALYZE
            if node_id == SYSTEM_ANALYZE:
                return BUSINESS_ANALYZE
            if node_id == BUSINESS_ANALYZE:
                return UIUX_DESIGN
            if node_id == UIUX_DESIGN:
                return LEADDEV_PLAN
            if node_id == LEADDEV_PLAN:
                return VALIDATE
            if node_id == GAP_APPLY:
                return VALIDATE
            if node_id == VALIDATE:
                # Prefer persisted routing decision; otherwise recompute deterministically.
                if st.routing is not None and st.routing.last_decision == "gap_apply":
                    return GAP_APPLY
                if st.routing is not None and st.routing.last_decision == "compose":
                    return COMPOSE
                decision, _guard, _reason, _delta = _decide_after_validate(state=st, settings=settings)
                return GAP_APPLY if decision == "gap_apply" else COMPOSE
            if node_id == COMPOSE:
                return None
            raise RuntimeError(f"Unknown checkpoint node_id: {node_id}")

        # Execute steps until completion.
        step = _next_step_after(latest_node_id, state)
        while step is not None:
            await emit_step_started(session_id=session_id, run_id=run_id, step_name=step)

            _thread_log(
                agent_name=str(step),
                role="system",
                content="step_started",
                content_json={"step": step},
            )

            try:
                if step in {SYSTEM_ANALYZE, BUSINESS_ANALYZE, UIUX_DESIGN, LEADDEV_PLAN, VALIDATE, GAP_APPLY}:
                    domain_id = _domain_id_from_domain_pack(state.domain_pack)
                    state = await inject_rag(
                        db=db,
                        session_id=session_id,
                        run_id=run_id,
                        state=state,
                        node_id=str(step),
                        domain_id=domain_id,
                        settings=settings,
                        rag_search_fn=_tool_rag_search,
                        emit_trace_fn=emit_trace,
                    )

                if step == NODE_A:
                    state = node_a(state)
                elif step == NODE_B:
                    state = node_b(state)
                elif step == DDA_PREPARE:
                    _thread_log(agent_name="DDA_Prepare", role="tool", content="tool_started", tool_name="dda_prepare")
                    out = await _tool_dda_prepare(
                        db=db,
                        session_id=session_id,
                        run_id=run_id,
                        node_id=DDA_PREPARE,
                        brief=dict(state.brief or brief),
                    )
                    state = state.model_copy(
                        update={
                            "domain_pack": out.get("domain_pack"),
                            "agent_kit": out.get("agent_kit"),
                        }
                    )
                    _thread_log(
                        agent_name="DDA_Prepare",
                        role="tool",
                        content="tool_completed",
                        tool_name="dda_prepare",
                        content_json={"domain_pack_keys": sorted(list((out.get("domain_pack") or {}).keys()))},
                    )
                elif step == RAG_SEARCH:
                    _thread_log(agent_name="RAG_Search", role="tool", content="tool_started", tool_name="rag_search")
                    domain_id = _domain_id_from_domain_pack(state.domain_pack)
                    query = str((state.brief or {}).get("scope") or "requirements").strip()
                    k = int(getattr(settings, "MAF_RAG_K", 8))
                    out = await _tool_rag_search(
                        db=db,
                        session_id=session_id,
                        run_id=run_id,
                        node_id=RAG_SEARCH,
                        domain=domain_id,
                        query=query,
                        k=k,
                        pinned_manifest_hash=state.pins.rag_manifest_hash,
                    )

                    pins = state.pins.model_copy(
                        update={"rag_manifest_hash": (out.get("pins") or {}).get("rag_manifest_hash")}
                    )

                    maf_hits: list[RagHitMaf] = []
                    for h in (out.get("hits") or []):
                        if h.get("id") is None or h.get("score") is None:
                            raise RuntimeError(f"Invalid RAG hit shape: {h!r}")
                        maf_hits.append(
                            RagHitMaf(
                                id=str(h.get("id")),
                                score=float(h.get("score")),
                                title=(h.get("title") if h.get("title") is not None else None),
                                domain=domain_id,
                                source=(h.get("source") if h.get("source") is not None else None),
                            )
                        )

                    state = state.model_copy(
                        update={
                            "rag_hits": RagHits(query=query, k=k, hits=maf_hits),
                            "pins": pins,
                        }
                    )
                    _thread_log(
                        agent_name="RAG_Search",
                        role="tool",
                        content="tool_completed",
                        tool_name="rag_search",
                        content_json={"domain": domain_id, "query": query, "k": k, "hits": len(maf_hits)},
                    )
                elif step == SYSTEM_ANALYZE:
                    _thread_log(agent_name="System_Analyze", role="system", content="agent_started")
                    rag_hits_dicts: list[dict[str, Any]] = []
                    if state.rag_hits is not None:
                        rag_hits_dicts = [h.model_dump() for h in state.rag_hits.hits]

                    native_context_pack = await run_system_analyst_agent(
                        db=db,
                        session_id=session_id,
                        run_id=run_id,
                        node_id=SYSTEM_ANALYZE,
                        brief=dict(state.brief or brief),
                        domain_pack=(state.domain_pack or None),
                        agent_kit=(state.agent_kit or None),
                        rag_hits=rag_hits_dicts,
                        rag_manifest_hash=state.pins.rag_manifest_hash,
                    )

                    af_res = await _af_run_node(
                        SYSTEM_ANALYZE,
                        db=db,
                        state=state,
                        brief=dict(state.brief or brief),
                        run_id=run_id,
                        session_id=session_id,
                    )
                    if af_res and af_res["mode"] == "shadow" and af_res.get("ok") and isinstance(af_res.get("output"), dict):
                        await _af_shadow_compare(db, session_id, run_id, SYSTEM_ANALYZE, native_context_pack, af_res["output"])

                    context_pack = native_context_pack
                    if af_res and af_res["mode"] == "active" and af_res.get("ok") and isinstance(af_res.get("output"), dict):
                        context_pack = dict(af_res["output"])
                    state = state.model_copy(update={"context_pack": context_pack})
                    _thread_log(
                        agent_name="System_Analyze",
                        role="assistant",
                        content="agent_completed",
                        content_json={"context_pack_keys": sorted(list((context_pack or {}).keys()))},
                    )
                elif step == BUSINESS_ANALYZE:
                    _thread_log(agent_name="Business_Analyze", role="system", content="agent_started")
                    rag_hits_dicts: list[dict[str, Any]] = []
                    if state.rag_hits is not None:
                        rag_hits_dicts = [h.model_dump() for h in state.rag_hits.hits]

                    native_stories = await run_business_analyst_agent(
                        db=db,
                        session_id=session_id,
                        run_id=run_id,
                        node_id=BUSINESS_ANALYZE,
                        context_pack=(state.context_pack or None),
                        agent_kit=(state.agent_kit or None),
                        rag_hits=rag_hits_dicts,
                        rag_manifest_hash=state.pins.rag_manifest_hash,
                    )

                    af_res = await _af_run_node(
                        BUSINESS_ANALYZE,
                        db=db,
                        state=state,
                        brief=dict(state.brief or brief),
                        run_id=run_id,
                        session_id=session_id,
                    )
                    if af_res and af_res["mode"] == "shadow" and af_res.get("ok") and isinstance(af_res.get("output"), list):
                        await _af_shadow_compare(db, session_id, run_id, BUSINESS_ANALYZE, native_stories, af_res["output"])

                    stories = native_stories
                    if af_res and af_res["mode"] == "active" and af_res.get("ok") and isinstance(af_res.get("output"), list):
                        stories = list(af_res["output"])

                    state = state.model_copy(update={"stories": stories})
                    _thread_log(
                        agent_name="Business_Analyze",
                        role="assistant",
                        content="agent_completed",
                        content_json={"stories": len(list(stories or []))},
                    )
                elif step == UIUX_DESIGN:
                    _thread_log(agent_name="UIUX_Design", role="system", content="agent_started")
                    rag_hits_dicts: list[dict[str, Any]] = []
                    if state.rag_hits is not None:
                        rag_hits_dicts = [h.model_dump() for h in state.rag_hits.hits]

                    native_uiux_pack = await run_uiux_agent(
                        db=db,
                        session_id=session_id,
                        run_id=run_id,
                        node_id=UIUX_DESIGN,
                        stories=list(state.stories or []),
                        context_pack=(state.context_pack or None),
                        domain_pack=(state.domain_pack or None),
                        rag_hits=rag_hits_dicts,
                        rag_manifest_hash=state.pins.rag_manifest_hash,
                    )

                    af_res = await _af_run_node(
                        UIUX_DESIGN,
                        db=db,
                        state=state,
                        brief=dict(state.brief or brief),
                        run_id=run_id,
                        session_id=session_id,
                    )
                    if af_res and af_res["mode"] == "shadow" and af_res.get("ok") and isinstance(af_res.get("output"), dict):
                        await _af_shadow_compare(db, session_id, run_id, UIUX_DESIGN, native_uiux_pack, af_res["output"])

                    uiux_pack = native_uiux_pack
                    if af_res and af_res["mode"] == "active" and af_res.get("ok") and isinstance(af_res.get("output"), dict):
                        uiux_pack = dict(af_res["output"])

                    state = state.model_copy(update={"uiux_pack": UIUXPack.model_validate(uiux_pack)})
                    _thread_log(agent_name="UIUX_Design", role="assistant", content="agent_completed")
                elif step == LEADDEV_PLAN:
                    _thread_log(agent_name="LeadDev_Plan", role="system", content="agent_started")
                    rag_hits_dicts: list[dict[str, Any]] = []
                    if state.rag_hits is not None:
                        rag_hits_dicts = [h.model_dump() for h in state.rag_hits.hits]

                    native_dev_plan = await run_leaddev_agent(
                        db=db,
                        session_id=session_id,
                        run_id=run_id,
                        node_id=LEADDEV_PLAN,
                        stories=list(state.stories or []),
                        uiux_pack=(state.uiux_pack.model_dump() if state.uiux_pack is not None else None),
                        context_pack=(state.context_pack or None),
                        domain_pack=(state.domain_pack or None),
                        rag_hits=rag_hits_dicts,
                        rag_manifest_hash=state.pins.rag_manifest_hash,
                    )

                    af_res = await _af_run_node(
                        LEADDEV_PLAN,
                        db=db,
                        state=state,
                        brief=dict(state.brief or brief),
                        run_id=run_id,
                        session_id=session_id,
                    )
                    if af_res and af_res["mode"] == "shadow" and af_res.get("ok") and isinstance(af_res.get("output"), dict):
                        await _af_shadow_compare(db, session_id, run_id, LEADDEV_PLAN, native_dev_plan, af_res["output"])

                    dev_plan = native_dev_plan
                    if af_res and af_res["mode"] == "active" and af_res.get("ok") and isinstance(af_res.get("output"), dict):
                        dev_plan = dict(af_res["output"])

                    state = state.model_copy(update={"dev_plan": DevPlan.model_validate(dev_plan)})
                    _thread_log(agent_name="LeadDev_Plan", role="assistant", content="agent_completed")
                elif step == VALIDATE:
                    _thread_log(agent_name="Validate", role="system", content="agent_started")
                    rag_hits_dicts: list[dict[str, Any]] = []
                    if state.rag_hits is not None:
                        rag_hits_dicts = [h.model_dump() for h in state.rag_hits.hits]
                    domain = None
                    ontology_ref = None
                    if state.domain_pack:
                        domain = state.domain_pack.get("domain")
                        ontology_ref = state.domain_pack.get("ontology_ref")

                    native_quality_report, native_gap_report = await run_validator_agent(
                        db=db,
                        session_id=session_id,
                        run_id=run_id,
                        node_id=VALIDATE,
                        stories=list(state.stories or []),
                        domain=(str(domain) if domain is not None else None),
                        ontology_ref=(str(ontology_ref) if ontology_ref is not None else None),
                        rag_hits=rag_hits_dicts,
                        rag_manifest_hash=state.pins.rag_manifest_hash,
                    )

                    af_res = await _af_run_node(
                        VALIDATE,
                        db=db,
                        state=state,
                        brief=dict(state.brief or brief),
                        run_id=run_id,
                        session_id=session_id,
                    )
                    if af_res and af_res["mode"] == "shadow" and af_res.get("ok") and isinstance(af_res.get("output"), dict):
                        await _af_shadow_compare(
                            db, session_id, run_id, VALIDATE,
                            {"quality_report": native_quality_report, "gap_report": native_gap_report},
                            af_res["output"],
                        )

                    quality_report, gap_report = native_quality_report, native_gap_report
                    if af_res and af_res["mode"] == "active" and af_res.get("ok") and isinstance(af_res.get("output"), dict):
                        qr = af_res["output"].get("quality_report")
                        gr = af_res["output"].get("gap_report")
                        if isinstance(qr, dict) and isinstance(gr, dict):
                            quality_report, gap_report = dict(qr), dict(gr)
                    prev_score = _normalize_quality_score_0_1(state.quality_score)
                    score = _quality_score_from_report(quality_report)

                    state = state.model_copy(
                        update={
                            "quality_report": quality_report,
                            "gap_report": gap_report,
                            "quality_score_prev": prev_score,
                            "quality_score": score,
                            "routing": (state.routing or None),
                        }
                    )

                    decision, guard, reason, delta = _decide_after_validate(state=state, settings=settings)

                    # Update routing snapshot and loop history deterministically.
                    routing = {
                        "max_iters": int(getattr(settings, "MAF_MAX_ITERS", 2)),
                        "min_quality_delta": float(getattr(settings, "MAF_MIN_QUALITY_DELTA", 0.05)),
                        "last_decision": decision,
                        "last_guard": guard,
                        "stop_reason": (reason if decision == "compose" and guard not in (None, "pass") else None),
                    }

                    loop_history = list(state.loop_history or [])
                    loop_history.append(
                        LoopRecord.model_validate(
                            {
                                "iter_no": int(state.iter_no or 0),
                                "decision": decision,
                                "guard": guard,
                                "reason": reason,
                                "quality_score": state.quality_score,
                                "quality_score_prev": state.quality_score_prev,
                                "delta": delta,
                            }
                        )
                    )

                    state = state.model_copy(update={"routing": RoutingState.model_validate(routing), "loop_history": loop_history})

                    if decision == "compose" and guard not in (None, "pass"):
                        state = _append_warning(state, f"best_effort_stop:{guard}")
                        state = state.model_copy(update={"best_effort": True})

                    await _emit_guard_decision(
                        db=db,
                        session_id=session_id,
                        run_id=run_id,
                        node_id=VALIDATE,
                        state=state,
                        decision=decision,
                        guard=guard,
                        reason=reason,
                        delta=delta,
                        settings=settings,
                    )

                    _thread_log(
                        agent_name="Validate",
                        role="assistant",
                        content="agent_completed",
                        content_json={
                            "quality_score": state.quality_score,
                            "gaps_count": _gaps_count_from_report(state.gap_report),
                            "decision": (state.routing.last_decision if state.routing is not None else None),
                        },
                    )

                elif step == GAP_APPLY:
                    _thread_log(agent_name="Gap_Apply", role="system", content="agent_started")
                    rag_hits_dicts: list[dict[str, Any]] = []
                    if state.rag_hits is not None:
                        rag_hits_dicts = [h.model_dump() for h in state.rag_hits.hits]
                    # Apply deterministic patch suggestions based on gap report.

                    native_new_stories, _native_patch = await run_gap_agent(
                        db=db,
                        session_id=session_id,
                        run_id=run_id,
                        node_id=GAP_APPLY,
                        gap_report=(state.gap_report or None),
                        quality_report=(state.quality_report or None),
                        stories=list(state.stories or []),
                        domain_pack=(state.domain_pack or None),
                        max_patches=5,
                        rag_hits=rag_hits_dicts,
                        rag_manifest_hash=state.pins.rag_manifest_hash,
                    )

                    af_res = await _af_run_node(
                        GAP_APPLY,
                        db=db,
                        state=state,
                        brief=dict(state.brief or brief),
                        run_id=run_id,
                        session_id=session_id,
                    )
                    if af_res and af_res["mode"] == "shadow" and af_res.get("ok") and isinstance(af_res.get("output"), dict):
                        af_s = af_res["output"].get("stories")
                        await _af_shadow_compare(
                            db, session_id, run_id, GAP_APPLY,
                            native_new_stories,
                            af_s if isinstance(af_s, list) else af_res["output"],
                        )

                    new_stories = native_new_stories
                    if af_res and af_res["mode"] == "active" and af_res.get("ok") and isinstance(af_res.get("output"), dict):
                        s = af_res["output"].get("stories")
                        if isinstance(s, list):
                            new_stories = list(s)

                    state = state.model_copy(
                        update={
                            "stories": new_stories,
                            "iter_no": int(state.iter_no or 0) + 1,
                        }
                    )
                    _thread_log(
                        agent_name="Gap_Apply",
                        role="assistant",
                        content="agent_completed",
                        content_json={"stories": len(list(new_stories or [])), "iter_no": int(state.iter_no or 0)},
                    )
                elif step == COMPOSE:
                    _thread_log(agent_name="Compose", role="tool", content="tool_started", tool_name="compose_bundle")
                    out = await _tool_compose_bundle(
                        db=db,
                        session_id=session_id,
                        run_id=run_id,
                        node_id=COMPOSE,
                        state=state.model_dump(),
                    )

                    # Best-effort storage: compose returns storage_errors if some uploads failed.
                    storage_errors = list(out.get("storage_errors") or [])
                    for e in storage_errors:
                        if not isinstance(e, dict):
                            continue
                        kind = str(e.get("kind") or "")
                        filename = str(e.get("filename") or "")
                        warning = _storage_warning(kind=kind, filename=filename)
                        state = _append_warning(state, warning)
                        await emit_trace(
                            db=db,
                            session_id=session_id,
                            run_id=run_id,
                            agent="storage",
                            type="storage_upload_failed",
                            data={
                                "node_id": COMPOSE,
                                "kind": kind,
                                "filename": filename,
                                "error": e.get("error"),
                            },
                            node_id=COMPOSE,
                        )

                    artifacts = [ArtifactRef.model_validate(a) for a in (out.get("artifacts") or [])]
                    state = state.model_copy(update={"artifacts": artifacts})
                    _thread_log(
                        agent_name="Compose",
                        role="tool",
                        content="tool_completed",
                        tool_name="compose_bundle",
                        content_json={"artifacts": len(artifacts)},
                    )
                else:
                    raise RuntimeError(f"Unknown step: {step}")
            except Exception as exc:
                if hasattr(db, "rollback"):
                    try:
                        db.rollback()
                    except Exception:
                        pass

                error_type = type(exc).__name__
                error_message = str(exc)

                await emit_step_failed(
                    session_id=session_id,
                    run_id=run_id,
                    step_name=step,
                    error_type=error_type,
                    error_message=error_message,
                )

                await emit_run_event(
                    session_id=session_id,
                    type="run_failed",
                    data={
                        "ts": _now_iso(),
                        "run_id": run_id,
                        "failed_step": step,
                        "error_type": error_type,
                        "error_message": error_message,
                    },
                )

                _thread_log(
                    agent_name=str(step),
                    role="system",
                    content="step_failed",
                    content_json={
                        "step": step,
                        "error_type": error_type,
                        "error_message": error_message,
                    },
                )
                _mark_run_status(db, run_id, "failed", error_message=error_message)
                raise

            state_json = state.model_dump()
            state_sha = compute_state_sha256(state_json)
            await emit_step_completed(
                session_id=session_id,
                run_id=run_id,
                step_name=step,
                state_sha256=state_sha,
            )

            _thread_log(
                agent_name=str(step),
                role="system",
                content="step_completed",
                content_json={"step": step, "state_sha256": state_sha},
            )

            ckpt = save_checkpoint(
                db,
                run_id=run_id,
                session_id=session_id,
                node_id=step,
                state=state_json,
            )
            latest_node_id = ckpt.node_id

            # Phase F — persist deterministic AF checkpoint reference.
            # "afcp:<run_id>:<node_id>:<ckpt.idx>" is stable across restarts.
            try:
                af_cp_id = f"afcp:{run_id}:{step}:{ckpt.idx}"
                set_af_ref(
                    db,
                    run_id=run_id,
                    node_id=step,
                    state_hash=ckpt.state_hash,
                    af_checkpoint_id=af_cp_id,
                    af_state_sha256=state_sha,
                )
            except Exception:
                pass  # non-fatal — supplementary metadata

            # Phase F crash injection: deterministic crash for testing resume.
            _crash_after = (os.getenv("CRASH_AFTER_NODE") or "").strip()
            if _crash_after and _crash_after == step:
                raise RuntimeError(f"Simulated crash after node={step} (CRASH_AFTER_NODE)")

            step = _next_step_after(latest_node_id, state)

        # Emit trace: run completed
        await emit_run_event(
            session_id=session_id,
            type="run_completed",
            data={
                "ts": _now_iso(),
                "run_id": run_id,
                "status": "completed",
                "note": "phase6_full_workflow_graph_routing",
                "latest_checkpoint_node_id": latest_node_id,
                "brief_keys": sorted(list(brief.keys())),
            },
        )

        _mark_run_status(db, run_id, "completed")
        return MafRunResult(
            ok=True,
            run_id=run_id,
            note="phase6_full_workflow_graph_routing_success",
            latest_checkpoint_node_id=latest_node_id,
            final_state=state.model_dump(),
        )
    finally:
        if owns_db:
            db.close()


__all__ = ["run_with_maf", "MafRunResult"]
