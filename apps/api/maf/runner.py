# -*- coding: utf-8 -*-
"""MAF Runner.

Phase 3: Deterministic "Hello World" workflow (no LLM) with
persisted Postgres checkpoints and resumability.

                try:
                    _state_after_failure = state.model_dump() if hasattr(state, "model_dump") else _state_before_step
                    _diff_failed = compute_state_diff_summary(
                        before_state=_state_before_step,
                        after_state=_state_after_failure,
                    )
                    _node_failed_event = make_node_debug_envelope(
                                        _used_af_gap_output = False
                        run_id=run_id,
                        node_id=str(step),
                        event_type="node_failed",
                        started_at=_node_started_at,
                        ended_at=_now_iso(),
                        input_summary=_step_input_summary,
                        rag_refs=_step_rag_refs,
                        state_fields_changed=list(_diff_failed.get("changed_fields") or []),
                        validation_status={
                            "schema_parse_ok": False,
                            "json_normalization_ok": False,
                            "retry_count": 0,
                            "patched_output": False,
                            "guardrail_warning": len(state.run_warnings or []) > _warnings_before,
                        },
                        error_code=error_type,
                        error_message=error_message,
                    )
                    await emit_debug_state_event(run_id, str(step), _node_failed_event)
                    await emit_trace(
                        db=db,
                        session_id=session_id,
                        run_id=run_id,
                        agent=str(step),
                        type="maf.node_failed",
                        data=_node_failed_event,
                        node_id=str(step),
                    )
                except Exception:
                    pass

"""



from __future__ import annotations



import copy

import logging

import time

import os

from dataclasses import dataclass

from typing import Any

from datetime import datetime, timezone

import json



logger = logging.getLogger(__name__)



from orchestrator.store import emit_run_event, emit_debug_state_event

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

    select_stories,

    UIUX_MAX_STORIES,

    UIUX_SCREEN_HARD_LIMIT,

    UIUX_UI_AC_HARD_LIMIT,

)

from af.runner import run_node as _af_run_node



from maf.tools.dda import tool_dda_prepare as _maf_tool_dda_prepare

from maf.tools.rag import tool_rag_search as _maf_tool_rag_search

from maf.tools.compose import tool_compose_bundle as _maf_tool_compose_bundle

from maf.providers.rag_provider import inject_rag

from maf.state.contracts import (
    ArtifactRef,
    RagHitMaf,
    RagHits,
    UIUXPack,
    DevPlan,
    RoutingState,
    LoopRecord,
    CanonicalRoleState,
    RunState,
)

from maf.state.threads import append_message, load_thread
from maf.state.hashing import (
    compute_workflow_version as _compute_workflow_version,
    compute_prompts_version as _compute_prompts_version,
    compute_rules_version as _compute_rules_version,
)
from maf.state.debug_models import make_node_debug_envelope
from maf.state.state_diff import compute_state_diff_summary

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
    get_workflow_descriptor,
    new_state,
    node_a,
    node_b,
)


_UI_NODE_MESSAGES: dict[str, str] = {
    NODE_A:            "Initializing run metadata and deterministic state…",
    NODE_B:            "Preparing core workflow context…",
    DDA_PREPARE:       "Running domain-driven analysis and story extraction…",
    RAG_SEARCH:        "Gathering relevant knowledge context…",
    SYSTEM_ANALYZE:    "Analyzing system scope, constraints, and journeys…",
    BUSINESS_ANALYZE:  "Mapping business journeys, actors, and acceptance rules…",
    UIUX_DESIGN:       "Designing UI flows, screens, and interaction contracts…",
    LEADDEV_PLAN:      "Drafting architecture, endpoints, and implementation plan…",
    VALIDATE:          "Scoring stories against INVEST + ISO 25010 criteria…",
    GAP_APPLY:         "Applying gap corrections from validation feedback…",
    COMPOSE:           "Assembling final requirements bundle and artefacts…",
}


try:
    from db.session import SessionLocal  # type: ignore
except Exception:  # pragma: no cover
    SessionLocal = None  # type: ignore


def _stamp_provenance_pins(state: RunState, db: Any, run_id: str) -> RunState:
    """Compute and stamp workflow/prompts/rules_version onto state.pins.

    Safe: any individual hash failure is silently swallowed so it never blocks
    agent execution. Idempotent: already-set fields are left unchanged.
    """
    from pathlib import Path as _Path

    pins = state.pins
    updates: dict[str, str] = {}

    if pins.workflow_version is None:
        try:
            updates["workflow_version"] = _compute_workflow_version(get_workflow_descriptor())
        except Exception:
            pass

    if pins.prompts_version is None:
        try:
            _api_root = _Path(__file__).resolve().parent.parent
            updates["prompts_version"] = _compute_prompts_version(_api_root / "prompts" / "v1")
        except Exception:
            pass

    if pins.rules_version is None:
        try:
            _repo_root = _Path(__file__).resolve().parents[3]
            _api_root = _Path(__file__).resolve().parent.parent
            _run_record = db.get(RunDB, run_id) if hasattr(db, "get") else None
            _cfg = (getattr(_run_record, "config_json", None) or {}) if _run_record else {}
            _thresholds = _cfg.get("thresholds") if isinstance(_cfg, dict) and isinstance(_cfg.get("thresholds"), dict) else {}
            updates["rules_version"] = _compute_rules_version(
                _repo_root / "RULES.md",
                thresholds=_thresholds,
                domain_catalogs={
                    "validate_ambiguity_py": _api_root / "validate" / "ambiguity.py",
                    "validate_rules_py": _api_root / "validate" / "rules.py",
                },
            )
        except Exception:
            pass

    if not updates:
        return state
    return state.model_copy(update={"pins": pins.model_copy(update=updates)})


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
    role_state: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if _af_tools_enabled():
        from af.tools.dda_tools import tool_dda_prepare as _af_tool_dda_prepare

        return await _af_tool_dda_prepare(
            db=db,
            session_id=session_id,
            run_id=run_id,
            node_id=node_id,
            brief=brief,
            role_state=role_state,
        )

    return await _maf_tool_dda_prepare(
        db=db,
        session_id=session_id,
        run_id=run_id,
        node_id=node_id,
        brief=brief,
        role_state=role_state,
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

    """Fill in missing structural keys — but never inject hello-world content.



    The *router* is responsible for deciding whether to use the caller's

    brief or the HELLO fallback.  This helper only ensures the dict has

    the minimum keys the pipeline expects so downstream nodes don't KeyError.

    """

    brief = dict(brief or {})

    brief.setdefault("title", "Untitled")

    brief.setdefault("scope", "")

    brief.setdefault("constraints", [])

    if "domain_hint" not in brief:

        brief["domain_hint"] = None

    return brief





def _domain_id_from_domain_pack(domain_pack: dict[str, Any] | None) -> str:

    if not domain_pack:

        return "generic"



    # Prefer explicit domain_id slug (populated by detector since Phase 1)

    explicit = (domain_pack.get("domain_id") or "").strip().lower()

    if explicit:

        return explicit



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





def _quality_score_from_report(

    quality_report: dict[str, Any] | None,

    gap_report: dict[str, Any] | None = None,

) -> float:

    gs = (quality_report or {}).get("global_summary") or {}

    avg_invest = float(gs.get("avg_invest") or 0.0)

    avg_iso = float(gs.get("avg_iso") or 0.0)

    # Detect pre-normalized (0–1) scores returned by AF LLMs.

    # Native validator uses raw scales: INVEST 0–6, ISO 0–5 (sum max 11).

    # If both values are ≤ 1.0 they are already on a 0–1 scale — average

    # them instead of summing then dividing by 11.

    if avg_invest <= 1.0 and avg_iso <= 1.0:

        base = (avg_invest + avg_iso) / 2.0

    else:

        raw = avg_invest + avg_iso

        base = float(_normalize_quality_score_0_1(raw) or 0.0)



    # ── Gap severity penalty ─────────────────────────────────────────────

    # Subtract a penalty per coverage gap so score reflects completeness,

    # not just per-story writing quality.  Values chosen so that even one

    # high-severity gap visibly depresses the score (≤0.90).

    penalty = 0.0

    if gap_report:

        gaps = ((gap_report.get("coverage") or {}).get("gaps") or [])

        for g in gaps:

            sev = str(g.get("severity") or "").lower()

            if sev == "high":

                penalty += 0.10

            elif sev == "medium":

                penalty += 0.05

            elif sev == "low":

                penalty += 0.02

    return max(0.0, round(base - penalty, 6))





_QUALITY_SCORE_RAW_MAX = 11.0  # INVEST max 6 + ISO max 5





def _norm_validate_status(raw: str) -> str:

    """Normalise story-score status strings to canonical lowercase tokens.



    Handles LLM format drift: 'Passed', 'PASS', 'warned', 'Failed', etc.

    Returns '' for unrecognised values so downstream counts are never inflated.

    """

    v = str(raw).strip().lower()

    if v in ("pass", "passed"):

        return "pass"

    if v in ("warn", "warning", "warned"):

        return "warn"

    if v in ("fail", "failed"):

        return "fail"

    return ""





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


def _repair_story_personas_to_allowed(
    stories: list[dict[str, Any]],
    *,
    allowed_roles: list[str],
    domain_id: str | None = None,
) -> tuple[list[dict[str, Any]], int, int]:
    """Canonicalize story personas toward allowed roles and drop unresolved ones."""
    if not allowed_roles:
        return stories, 0, 0

    from maf.agents.normalize_guard import resolve_persona_to_canonical

    allowed = sorted({str(r).strip() for r in allowed_roles if str(r).strip()})
    if not allowed:
        return stories, 0, 0

    kept: list[dict[str, Any]] = []
    repaired = 0
    dropped = 0
    for st in stories:
        persona = str((st.get("persona") or "")).strip()
        if not persona:
            kept.append(st)
            continue

        resolved, was_mapped, reason = resolve_persona_to_canonical(
            raw_role=persona,
            allowed_roles=allowed,
            domain_id=domain_id,
        )
        if resolved in allowed:
            if was_mapped:
                _patched = dict(st)
                _patched["persona"] = resolved
                kept.append(_patched)
                repaired += 1
                logger.info(
                    "repair_persona_alias: story=%s '%s' -> '%s' reason=%s",
                    st.get("id"),
                    persona,
                    resolved,
                    reason,
                )
            else:
                kept.append(st)
            continue

        dropped += 1
        logger.warning(
            "drop_unresolved_persona: story=%s persona=%s reason=%s allowed=%s",
            st.get("id"),
            persona,
            reason,
            allowed,
        )

    return kept, repaired, dropped





def _routing_snapshot(*, state: RunState, settings: Any) -> dict[str, Any]:

    return {

        "max_iters": int(getattr(settings, "MAF_MAX_ITERS", 2)),

        "min_quality_delta": float(getattr(settings, "MAF_MIN_QUALITY_DELTA", 0.05)),

        "last_decision": (state.routing.last_decision if state.routing is not None else None),

        "last_guard": (state.routing.last_guard if state.routing is not None else None),

        "stop_reason": (state.routing.stop_reason if state.routing is not None else None),

    }





def _high_severity_gap_count(gap_report: dict[str, Any] | None) -> int:

    """Count gaps with severity == 'high'."""

    gaps = (((gap_report or {}).get("coverage") or {}).get("gaps") or [])

    return sum(1 for g in gaps if str(g.get("severity") or "").lower() == "high")





def _apply_dedupe_merges(

    stories: list[dict[str, Any]],

    gap_report: dict[str, Any] | None,

) -> list[dict[str, Any]]:

    """Remove drop_id stories flagged by dedupe merges.



    Applied after validation so that both the gap-apply loop and the compose

    step always operate on a duplicate-free story list.

    """

    merges = (((gap_report or {}).get("dedupe") or {}).get("merges") or [])

    if not merges:

        return stories

    drop_ids: set[str] = set()

    for m in merges:

        did = str(m.get("drop_id") or "") if isinstance(m, dict) else str(getattr(m, "drop_id", ""))

        if did:

            drop_ids.add(did)

    if not drop_ids:

        return stories

    return [s for s in stories if str(s.get("id") or "") not in drop_ids]





def _count_governance_high_violations(state: RunState) -> int:

    """Phase 7A: count high-severity governance violations in state.run_warnings."""

    count = 0

    for w in (state.run_warnings or []):

        if any(tag in str(w) for tag in (

            "7a_persona_not_in_allowed_roles",

            "7a_context_pack_domain_mismatch",

            "7a_endpoint_authz_role_not_allowed",

        )):

            count += 1

    return count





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

    high_gaps = _high_severity_gap_count(state.gap_report)

    pass_quality = _quality_thresholds_met(state.quality_report)



    # ── Coverage gate: high-severity gaps block compose regardless of score ───

    coverage_ok = high_gaps == 0

    # Phase 7A: governance gate — high persona/domain violations block clean pass

    _gov_high = _count_governance_high_violations(state)

    if _gov_high > 0:

        import logging as _lg

        _lg.getLogger(__name__).warning(

            "7a_governance_violations_blocking_compose: count=%d", _gov_high,

        )

        coverage_ok = False



    if pass_quality and gaps_count == 0 and coverage_ok:

        return "compose", "pass", "quality_pass_and_no_gaps", delta



    # Max-iteration guard: iter_no tracks number of applied gap patches.

    if int(state.iter_no or 0) >= max_iters:

        return "compose", "max_iters", f"iter_no {state.iter_no} >= max_iters {max_iters}", delta



    # Regression guard

    if stop_on_regression and delta is not None and delta < 0:

        return "compose", "regression", f"delta {delta:.4f} < 0", delta



    # Poison-pill stagnation guard (no meaningful improvement)

    # BUT: if high-severity gaps remain, keep looping even if delta is small

    if delta is not None and delta < min_delta and coverage_ok:

        return "compose", "poison_pill", f"delta {delta:.4f} < min_quality_delta {min_delta}", delta



    # Otherwise, loop if gaps exist or quality failed.

    if gaps_count > 0 or not pass_quality or not coverage_ok:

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

    rich_brief: dict[str, Any] | None = None,

    role_state: dict[str, Any] | None = None,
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

            # Inject structured V2 fields when present.
            if rich_brief and rich_brief.get("schema_version") == "v2":
                _rb_patch: dict[str, Any] = {}
                if rich_brief.get("roles"):
                    _rb_patch["rich_roles"] = list(rich_brief["roles"])
                if rich_brief.get("capabilities"):
                    _rb_patch["rich_capabilities"] = list(rich_brief["capabilities"])
                if rich_brief.get("quality_flags"):
                    _rb_patch["rich_quality_flags"] = dict(rich_brief["quality_flags"])
                if rich_brief.get("output_pack"):
                    _rb_patch["output_pack"] = rich_brief["output_pack"]
                if rich_brief.get("depth"):
                    _rb_patch["depth"] = rich_brief["depth"]
                if rich_brief.get("max_stories"):
                    _rb_patch["max_stories"] = int(rich_brief["max_stories"])
                if rich_brief.get("primary_objective"):
                    _rb_patch["primary_objective"] = rich_brief["primary_objective"]
                _rb_patch["rich_brief_schema_version"] = rich_brief.get("schema_version", "v2")
                if _rb_patch:
                    state = state.model_copy(update=_rb_patch)

            # Apply canonical role governance state from router.
            if role_state:
                _canonical_roles = list(role_state.get("canonical_roles") or [])
                state = state.model_copy(
                    update={
                        "role_state": CanonicalRoleState(**role_state),
                        "allowed_roles": _canonical_roles,
                    }
                )
                if _canonical_roles:
                    state = state.model_copy(update={"rich_roles": _canonical_roles})

            latest_node_id = None

        else:

            loaded_state = load_state_from_checkpoint(latest)
            if "session_id" not in loaded_state:
                loaded_state["session_id"] = session_id
            state = RunState.model_validate(loaded_state)

            # For older checkpoints, ensure a usable brief exists.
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



        # ── Stamp provenance hashes onto state.pins at run start ─────────────

        state = _stamp_provenance_pins(state, db, run_id)

        _thread_log(

            agent_name="runner",

            role="system",

            content="pins_bootstrapped",

            content_json={

                "workflow_version": state.pins.workflow_version,

                "prompts_version": state.pins.prompts_version,

                "rules_version": state.pins.rules_version,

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

            _node_started_at = _now_iso()
            _node_started_mono = time.monotonic()
            _state_before_step = state.model_dump()
            _warnings_before = len(state.run_warnings or [])
            _rag_hits = list(state.rag_hits.hits) if state.rag_hits else []
            _step_rag_refs = {
                "query": (state.rag_hits.query if state.rag_hits else None),
                "k": (state.rag_hits.k if state.rag_hits else None),
                "hits_count": len(_rag_hits),
                "hit_ids": [getattr(h, "id", None) for h in _rag_hits if getattr(h, "id", None) is not None],
            }
            _step_input_summary = {
                "stories": len(state.stories or []),
                "rag_hits": len(state.rag_hits.hits) if state.rag_hits else 0,
                "domain": str(
                    (state.context_pack or {}).get("domain")
                    or (state.domain_pack or {}).get("domain")
                    or ""
                ),
                "iter_no": int(state.iter_no or 0),
                "screens": len(state.uiux_pack.screens) if state.uiux_pack else 0,
                "endpoints": len(state.dev_plan.api_endpoints) if state.dev_plan else 0,
            }

            await emit_step_started(session_id=session_id, run_id=run_id, step_name=step)

            try:
                _node_started_event = make_node_debug_envelope(
                    run_id=run_id,
                    node_id=str(step),
                    event_type="node_started",
                    started_at=_node_started_at,
                    input_summary=_step_input_summary,
                    rag_refs=_step_rag_refs,
                )
                await emit_debug_state_event(run_id, str(step), _node_started_event)
                await emit_trace(
                    db=db,
                    session_id=session_id,
                    run_id=run_id,
                    agent=str(step),
                    type="maf.node_started",
                    data=_node_started_event,
                    node_id=str(step),
                )
            except Exception:
                pass



            _thread_log(

                agent_name=str(step),

                role="system",

                content="step_started",

                content_json={"step": step},

            )



            try:

                _dbg_idx = _STEP_SEQUENCE.index(step) if step in _STEP_SEQUENCE else 0

                await emit_debug_state_event(run_id, str(step), {

                    "run_id": run_id,

                    "node_id": str(step),

                    "status": "running",

                    "progress": _dbg_idx / _TOTAL_STEPS,

                    "inputs_summary": {

                        "stories": len(state.stories or []),

                        "rag_hits": len(state.rag_hits.hits) if state.rag_hits else 0,

                        "domain": str(

                            (state.context_pack or {}).get("domain")

                            or (state.domain_pack or {}).get("domain")

                            or ""

                        ),

                        "iter_no": int(state.iter_no or 0),

                        "screens": len(state.uiux_pack.screens) if state.uiux_pack else 0,

                        "endpoints": len(state.dev_plan.api_endpoints) if state.dev_plan else 0,

                        "nfrs": len(state.dev_plan.nfr_controls) if state.dev_plan else 0,

                    },

                    "rag_evidence": len(state.rag_hits.hits) if state.rag_hits else 0,

                    "working": {"current_task": f"Executing {step}"},

                    "latest_partial": None,

                    "ts": _now_iso(),

                })

            except Exception:

                pass  # non-fatal



            try:

                _ui_idx = _STEP_SEQUENCE.index(step) if step in _STEP_SEQUENCE else 0

                _ui_next = _STEP_SEQUENCE[_ui_idx + 1] if _ui_idx + 1 < _TOTAL_STEPS else None

                await emit_trace(

                    db=db,

                    session_id=session_id,

                    run_id=run_id,

                    agent=str(step),

                    type="ui.node.progress",

                    data={

                        "node_id": str(step),

                        "agent": str(step),

                        "message": _UI_NODE_MESSAGES.get(step, f"Executing {step}…"),

                        "progress": {"done": _ui_idx, "total": _TOTAL_STEPS},

                        "next": {"node_id": str(_ui_next), "agent": str(_ui_next)} if _ui_next else None,

                    },

                    node_id=str(step),

                )

            except Exception:

                pass  # non-fatal — lightweight UI event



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

                        role_state=(state.role_state.model_dump() if state.role_state else None),

                    )

                    state = state.model_copy(
                        update={
                            "domain_pack": out.get("domain_pack"),
                            "agent_kit": out.get("agent_kit"),
                            "rich_roles": out.get("rich_roles") or state.rich_roles,
                        }
                    )




                    _dda_roles = sorted(
                        str(a.get("role") or "")
                        for a in ((state.agent_kit or {}).get("agents") or [])
                        if str(a.get("role") or "").strip()
                    )
                    _allowed_roles = sorted(r for r in (state.allowed_roles or []) if str(r).strip())
                    if _allowed_roles and _dda_roles != _allowed_roles:
                        logger.warning(
                            "dda_agent_roles_not_equal_to_canonical_roles: dda=%s allowed=%s",
                            _dda_roles,
                            _allowed_roles,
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

                        # ── Canonicalize AF SA output so downstream BA gets clean inputs ──

                        from maf.agents.system_analyst import canonicalize_journeys as _canon_j

                        from maf.agents.normalize_guard import _resolve_persona

                        _af_cj = list(context_pack.get("core_journeys") or [])

                        if _af_cj:

                            context_pack["core_journeys"] = _canon_j(_af_cj)

                        _af_kp = list(context_pack.get("key_personas") or [])

                        if _af_kp:

                            _allowed_persona_map = {

                                str(r).strip().lower(): str(r).strip()

                                for r in (state.rich_roles or [])

                                if str(r).strip()

                            } or None

                            _seen_p: set[str] = set()

                            _clean_p: list[str] = []

                            for _rp in _af_kp:

                                _cp, _ = _resolve_persona(_rp.strip(), allowed_personas=_allowed_persona_map)

                                if _cp.lower() not in _seen_p:

                                    _seen_p.add(_cp.lower())

                                    _clean_p.append(_cp)

                            context_pack["key_personas"] = sorted(_clean_p)

                        # ── Phase 2: Domain reconciliation guard ─────────────────
                        # AF SA cannot change the canonical domain the DDA determined.
                        _canonical_domain_id = _domain_id_from_domain_pack(state.domain_pack)
                        _af_domain = (context_pack.get("domain") or "").strip().lower()
                        if _af_domain and _af_domain != _canonical_domain_id:
                            logger.warning(
                                "af_context_pack_domain_drift: AF returned domain='%s', "
                                "canonical domain_id='%s' — forcing canonical",
                                _af_domain, _canonical_domain_id,
                            )
                            context_pack["domain"] = _canonical_domain_id

                        # Ensure ALL canonical roles are present in key_personas
                        _canonical_roles = set(state.rich_roles or [])
                        if _canonical_roles:
                            _existing_kp = set(context_pack.get("key_personas") or [])
                            _missing = _canonical_roles - _existing_kp
                            if _missing:
                                logger.warning(
                                    "af_context_pack_missing_canonical_roles: adding %s",
                                    sorted(_missing),
                                )
                                context_pack["key_personas"] = sorted(_existing_kp | _canonical_roles)

                    state = state.model_copy(update={"context_pack": context_pack})

                    _thread_log(

                        agent_name="System_Analyze",

                        role="assistant",

                        content="agent_completed",

                        content_json={"context_pack_keys": sorted(list((context_pack or {}).keys()))},

                    )

                elif step == BUSINESS_ANALYZE:

                    # ── Rich inputs_summary thread log (replaces bare "agent_started") ──────

                    _ba_cp = state.context_pack or {}

                    _ba_journeys: list[str] = list((_ba_cp.get("core_journeys")) or [])

                    _ba_personas: list[str] = list((_ba_cp.get("key_personas")) or [])

                    _ba_rag_ids: list[str] = list((_ba_cp.get("rag_hit_ids")) or [])

                    _ba_dp_journey: str = str(((state.domain_pack or {}).get("journey")) or "").strip()

                    _thread_log(

                        agent_name="Business_Analyze",

                        role="system",

                        content="inputs_summary",

                        content_json={

                            "journeys_count": len(_ba_journeys),

                            "journeys": _ba_journeys,

                            "personas_count": len(_ba_personas),

                            "personas": _ba_personas,

                            "rag_hit_ids": _ba_rag_ids[:20],

                            "domain": _ba_cp.get("domain"),

                            "context_pack_keys": sorted(_ba_cp.keys()),

                            "dp_journey": _ba_dp_journey,

                            "main_goals": (_ba_cp.get("main_goals") or [])[:5],

                            "rag_manifest_hash": state.pins.rag_manifest_hash,

                        },

                    )

                    # ── User message: brief + coverage expectations ───────────────────────

                    _ba_brief = dict(state.brief or brief)

                    _ba_target = max(len(_ba_journeys) * 2, 12)

                    _thread_log(

                        agent_name="Business_Analyze",

                        role="user",

                        content="prompt_context",

                        content_json={

                            "title": _ba_brief.get("title"),

                            "scope_preview": str(_ba_brief.get("scope") or "")[:200],

                            "coverage_contract": {

                                "target_stories": _ba_target,

                                "min_journeys": min(len(_ba_journeys), 6),

                                "max_per_journey": 3,

                                "journey_ids": _ba_journeys,

                            },

                        },

                    )

                    # ── Diagnostic emit_trace: proves which impl is executing ──────────────

                    await emit_trace(

                        db=db,

                        session_id=session_id,

                        run_id=run_id,

                        agent="runner",

                        type="runner.ba_debug_inputs",

                        data={

                            "node_id": BUSINESS_ANALYZE,

                            "ba_impl": "AF" if _af_agents_mode() == "active" else "DET",

                            "af_agents_mode": _af_agents_mode(),

                            "core_journeys_count": len(_ba_journeys),

                            "core_journeys": _ba_journeys,

                            "dp_journey": _ba_dp_journey,

                            "context_pack_keys": sorted(_ba_cp.keys()),

                        },

                        node_id=BUSINESS_ANALYZE,

                    )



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



                    # ── BA Normalization Guard ─────────────────────────────────────────────

                    # Centralised persona + journey canonicalization with audit trail.

                    from maf.agents.normalize_guard import normalize_ba_output

                    _norm_personas = list((_ba_cp.get("key_personas")) or [])

                    # Merge user-selected roles so the guard never remaps them to catalog roles.

                    _norm_user_roles = list(state.rich_roles or [])

                    _norm_allowed = list(

                        dict.fromkeys(

                            [p for p in _norm_personas if p]

                            + [r for r in _norm_user_roles if r]

                        )

                    )

                    _norm_result = normalize_ba_output(

                        stories,

                        allowed_personas=_norm_allowed or None,

                    )

                    stories = _norm_result.stories   # modified in-place, but be explicit



                    # ── Auto-link NFR IDs ──────────────────────────────────────────────────

                    # Backfill stories with empty linked_nfr_ids via keyword rules.

                    from maf.agents._schema_guard import auto_link_nfr_ids

                    auto_link_nfr_ids(stories)

                    if _norm_result.run_warnings:

                        state = state.model_copy(

                            update={"run_warnings": list(state.run_warnings or []) + _norm_result.run_warnings}

                        )

                        await emit_trace(

                            db=db,

                            session_id=session_id,

                            run_id=run_id,

                            agent="runner",

                            type="runner.ba_normalization_guard",

                            data={

                                "node_id": BUSINESS_ANALYZE,

                                "persona_mappings": _norm_result.persona_mappings,

                                "journey_mappings": _norm_result.journey_mappings,

                                "warnings": _norm_result.run_warnings,

                            },

                            node_id=BUSINESS_ANALYZE,

                        )



                    # ── Journey distribution for audit ────────────────────────────────────

                    _journey_dist: dict[str, int] = {}

                    for _s in (stories or []):

                        _jk = str((_s.get("journey") or "unknown")).strip()

                        _journey_dist[_jk] = _journey_dist.get(_jk, 0) + 1



                    # ── Hard coverage guard ───────────────────────────────────────────────

                    # If BA returned only 1 unique journey that equals domain_pack.journey

                    # (i.e. LLM collapsed to DDA hint), record a run_warning and fall back

                    # to the deterministic native stories which DO spread across journeys.

                    _ba_unique_journeys = len(_journey_dist)

                    _ba_collapsed = (

                        _ba_unique_journeys <= 1

                        and bool(_ba_dp_journey)

                        and set(_journey_dist.keys()) == {_ba_dp_journey}

                    )

                    if _ba_collapsed and native_stories:

                        _warn = (

                            f"BA coverage collapse: all stories = '{_ba_dp_journey}' "

                            f"(domain_pack.journey). Falling back to deterministic native stories."

                        )

                        state = state.model_copy(

                            update={"run_warnings": list(state.run_warnings or []) + [_warn]}

                        )

                        await emit_trace(

                            db=db,

                            session_id=session_id,

                            run_id=run_id,

                            agent="runner",

                            type="runner.ba_coverage_fallback",

                            data={

                                "node_id": BUSINESS_ANALYZE,

                                "collapsed_to": _ba_dp_journey,

                                "af_stories": len(stories or []),

                                "native_stories": len(native_stories),

                                "action": "fallback_to_native",

                            },

                            node_id=BUSINESS_ANALYZE,

                        )

                        stories = native_stories

                        # Recompute distribution for the log

                        _journey_dist = {}

                        for _s in stories:

                            _jk = str((_s.get("journey") or "unknown")).strip()

                            _journey_dist[_jk] = _journey_dist.get(_jk, 0) + 1



                    # Capture baseline before the validate/gap loop so _AF_STORY_FLOOR

                    # never drifts downward as dedupe shrinks the list on later iterations.

                    state = state.model_copy(update={

                        "stories": stories,

                        "baseline_story_count": len(stories),

                    })

                    # ── Hard coverage guard ───────────────────────────────────────────────

                    # Raises RuntimeError if coverage is still insufficient after

                    # the collapse-fallback.  This prevents silent degradation into

                    # downstream UIUX / LeadDev nodes that would mirror bad stories.

                    _final_unique_j = sorted({str(s.get("journey") or "") for s in (stories or []) if s.get("journey")})

                    _cp_journeys = list((_ba_cp.get("core_journeys")) or [])

                    _min_required = min(6, len(_cp_journeys)) if _cp_journeys else 2

                    if len(_final_unique_j) < _min_required:

                        _guard_msg = (

                            f"BA coverage violation: got {len(_final_unique_j)} unique journeys "

                            f"({_final_unique_j}), required at least {_min_required} "

                            f"from context_pack.core_journeys ({_cp_journeys[:6]})."

                        )

                        await emit_trace(

                            db=db,

                            session_id=session_id,

                            run_id=run_id,

                            agent="runner",

                            type="runner.ba_coverage_violation",

                            data={

                                "node_id": BUSINESS_ANALYZE,

                                "unique_journeys": _final_unique_j,

                                "required": _min_required,

                                "cp_journeys": _cp_journeys[:12],

                            },

                            node_id=BUSINESS_ANALYZE,

                        )

                        raise RuntimeError(_guard_msg)

                    _thread_log(

                        agent_name="Business_Analyze",

                        role="assistant",

                        content="agent_completed",

                        content_json={

                            "stories_count": len(list(stories or [])),

                            "unique_journeys": len(_journey_dist),

                            "journey_distribution": _journey_dist,

                            "unique_personas": len({str(s.get("persona") or "") for s in (stories or [])}),

                            "af_mode": (af_res or {}).get("mode"),

                            "coverage_collapse_fallback": _ba_collapsed,

                        },

                    )

                    # ── Push an immediate UI counter update so Run Intelligence shows

                    # the real story count right after BA finishes (not waiting for UIUX start). ──

                    try:

                        _dbg_ba_idx = _STEP_SEQUENCE.index(BUSINESS_ANALYZE) if BUSINESS_ANALYZE in _STEP_SEQUENCE else 0

                        await emit_debug_state_event(run_id, BUSINESS_ANALYZE, {

                            "run_id": run_id,

                            "node_id": BUSINESS_ANALYZE,

                            "status": "completed",

                            "progress": (_dbg_ba_idx + 1) / _TOTAL_STEPS,

                            "inputs_summary": {

                                "stories": len(state.stories or []),

                                "rag_hits": len(state.rag_hits.hits) if state.rag_hits else 0,

                                "domain": str(

                                    (state.context_pack or {}).get("domain")

                                    or (state.domain_pack or {}).get("domain")

                                    or ""

                                ),

                                "iter_no": int(state.iter_no or 0),

                                "screens": 0,

                                "endpoints": 0,

                                "nfrs": 0,

                            },

                            "rag_evidence": len(state.rag_hits.hits) if state.rag_hits else 0,

                            "working": {"current_task": "Business Analyst completed"},

                            "latest_partial": None,

                            "ts": _now_iso(),

                        })

                    except Exception:

                        pass  # non-fatal

                elif step == UIUX_DESIGN:

                    _thread_log(agent_name="UIUX_Design", role="system", content="step_started")



                    # ── Story Selector: select diversity-preserving subset ─────────────────────

                    _all_stories_for_uiux = list(state.stories or [])

                    _uiux_stories = select_stories(_all_stories_for_uiux, max_stories=UIUX_MAX_STORIES)

                    _sel_journeys = sorted({str(s.get("journey") or "") for s in _uiux_stories} - {""})

                    _thread_log(

                        agent_name="UIUX_Design",

                        role="system",

                        content="inputs_summary",

                        content_json={

                            "total_stories": len(_all_stories_for_uiux),

                            "selected_stories": len(_uiux_stories),

                            "selected_journeys": len(_sel_journeys),

                            "journey_list": _sel_journeys,

                            "max_stories": UIUX_MAX_STORIES,

                        },

                    )



                    rag_hits_dicts: list[dict[str, Any]] = []

                    if state.rag_hits is not None:

                        rag_hits_dicts = [h.model_dump() for h in state.rag_hits.hits]



                    # Run deterministic UIUX agent with selected stories

                    native_uiux_pack = await run_uiux_agent(

                        db=db,

                        session_id=session_id,

                        run_id=run_id,

                        node_id=UIUX_DESIGN,

                        stories=_uiux_stories,

                        context_pack=(state.context_pack or None),

                        domain_pack=(state.domain_pack or None),

                        rag_hits=rag_hits_dicts,

                        rag_manifest_hash=state.pins.rag_manifest_hash,

                    )



                    # Run AF UIUX agent with selected-stories state

                    _state_for_uiux = state.model_copy(update={"stories": _uiux_stories})

                    af_res = await _af_run_node(

                        UIUX_DESIGN,

                        db=db,

                        state=_state_for_uiux,

                        brief=dict(state.brief or brief),

                        run_id=run_id,

                        session_id=session_id,

                    )

                    if af_res and af_res["mode"] == "shadow" and af_res.get("ok") and isinstance(af_res.get("output"), dict):

                        await _af_shadow_compare(db, session_id, run_id, UIUX_DESIGN, native_uiux_pack, af_res["output"])



                    uiux_pack = native_uiux_pack

                    if af_res and af_res["mode"] == "active" and af_res.get("ok") and isinstance(af_res.get("output"), dict):

                        uiux_pack = dict(af_res["output"])

                    # Canonicalize UI permission roles to brief-governed canonical roles.
                    _allowed_permission_map = {
                        str(r).strip().lower(): str(r).strip()
                        for r in (state.rich_roles or [])
                        if str(r).strip()
                    }
                    if _allowed_permission_map and isinstance(uiux_pack, dict):
                        from maf.agents.normalize_guard import _resolve_persona

                        _screens_tmp = uiux_pack.get("screens") or []
                        for _sc in _screens_tmp:
                            if not isinstance(_sc, dict):
                                continue
                            _raw_permissions = list(_sc.get("permissions_required") or [])
                            if not _raw_permissions:
                                continue
                            _clean_permissions: list[str] = []
                            _seen_permissions: set[str] = set()
                            for _raw_role in _raw_permissions:
                                _role_text = str(_raw_role or "").strip()
                                if not _role_text:
                                    continue
                                _canon_role, _ = _resolve_persona(
                                    _role_text,
                                    allowed_personas=_allowed_permission_map,
                                )
                                _canon_key = _canon_role.strip().lower()
                                if _canon_key not in _allowed_permission_map:
                                    logger.warning(
                                        "uiux_permission_role_dropped_not_allowed: screen=%s role=%s",
                                        _sc.get("screen_id"),
                                        _role_text,
                                    )
                                    continue
                                _canon_display = _allowed_permission_map[_canon_key]
                                if _canon_key in _seen_permissions:
                                    continue
                                _seen_permissions.add(_canon_key)
                                _clean_permissions.append(_canon_display)
                            _sc["permissions_required"] = _clean_permissions



                    # ── Rebuild top-level ui_acceptance_criteria from screens if empty ────────

                    _screens_list = uiux_pack.get("screens") or []

                    _top_ui_ac = uiux_pack.get("ui_acceptance_criteria") or {}

                    if not _top_ui_ac and _screens_list:

                        _rebuilt: dict[str, list[str]] = {}

                        for _sc in _screens_list:

                            _sname = _sc.get("name") if isinstance(_sc, dict) else getattr(_sc, "name", None)

                            _sac = _sc.get("ui_acceptance_criteria") if isinstance(_sc, dict) else getattr(_sc, "ui_acceptance_criteria", [])

                            if _sname and _sac:

                                _rebuilt[_sname] = list(_sac)

                        if _rebuilt:

                            uiux_pack["ui_acceptance_criteria"] = {k: _rebuilt[k] for k in sorted(_rebuilt)}



                    # ── UIUX validator guard ──────────────────────────────────────────────────

                    # Count total UI ACs by summing across all screens (authoritative source)

                    _ui_ac_total = sum(

                        len((_sc.get("ui_acceptance_criteria") if isinstance(_sc, dict) else getattr(_sc, "ui_acceptance_criteria", [])) or [])

                        for _sc in _screens_list

                    )

                    _screens_without_journey = [

                        (s.get("name") if isinstance(s, dict) else getattr(s, "name", "?"))

                        for s in _screens_list

                        if not (s.get("journey") if isinstance(s, dict) else getattr(s, "journey", None))

                    ]



                    if len(_screens_list) > UIUX_SCREEN_HARD_LIMIT:

                        await emit_trace(

                            db=db, session_id=session_id, run_id=run_id,

                            agent="maf", type="uiux.guard.screens_over_limit",

                            data={"screen_count": len(_screens_list), "limit": UIUX_SCREEN_HARD_LIMIT},

                            node_id=UIUX_DESIGN,

                        )

                        raise RuntimeError(

                            f"UIUX guard: {len(_screens_list)} screens exceeds hard limit of {UIUX_SCREEN_HARD_LIMIT}"

                        )



                    if _ui_ac_total > UIUX_UI_AC_HARD_LIMIT:

                        await emit_trace(

                            db=db, session_id=session_id, run_id=run_id,

                            agent="maf", type="uiux.guard.ui_ac_over_limit",

                            data={"ui_ac_count": _ui_ac_total, "limit": UIUX_UI_AC_HARD_LIMIT},

                            node_id=UIUX_DESIGN,

                        )

                        raise RuntimeError(

                            f"UIUX guard: {_ui_ac_total} ui_ac items exceeds hard limit of {UIUX_UI_AC_HARD_LIMIT}"

                        )



                    if _screens_without_journey:

                        await emit_trace(

                            db=db, session_id=session_id, run_id=run_id,

                            agent="maf", type="uiux.guard.screens_unmapped_journey",

                            data={"unmapped": _screens_without_journey, "count": len(_screens_without_journey)},

                            node_id=UIUX_DESIGN,

                        )

                        # Warn only — do not fail; post-processing in AF agent should have assigned journeys



                    state = state.model_copy(update={"uiux_pack": UIUXPack.model_validate(uiux_pack)})

                    _thread_log(

                        agent_name="UIUX_Design",

                        role="assistant",

                        content="agent_completed",

                        content_json={

                            "screen_count": len(_screens_list),

                            "ui_ac_count": _ui_ac_total,

                            "screens_without_journey": len(_screens_without_journey),

                            "selected_stories": len(_uiux_stories),

                            "selected_journeys": len(_sel_journeys),

                        },

                    )

                elif step == LEADDEV_PLAN:

                    # ── B) Debug snapshot at step start ──────────────────────

                    _ld_stories = list(state.stories or [])

                    _ld_screens = list((state.uiux_pack.screens if state.uiux_pack else []) or [])

                    _ld_rag_query = state.rag_hits.query if state.rag_hits else None

                    _ld_rag_hit_ids = [h.id for h in (state.rag_hits.hits if state.rag_hits else [])]

                    _ld_cp = state.context_pack or {}

                    _ld_unique_journeys = sorted({str(s.get("journey") or "") for s in _ld_stories} - {""})

                    _ld_unique_personas = sorted({str(s.get("persona") or "") for s in _ld_stories} - {""})



                    _thread_log(

                        agent_name="LeadDev_Plan",

                        role="system",

                        content="step_started",

                        content_json={

                            "run_id": run_id,

                            "node_id": LEADDEV_PLAN,

                            "pins": {

                                "workflow_version": state.pins.workflow_version,

                                "prompts_version": state.pins.prompts_version,

                                "rules_version": state.pins.rules_version,

                                "rag_manifest_hash": state.pins.rag_manifest_hash,

                            },

                            "stories_count": len(_ld_stories),

                            "screens_count": len(_ld_screens),

                            "rag_query": _ld_rag_query,

                            "rag_hit_ids": _ld_rag_hit_ids[:20],

                            "schema": "DevPlan",

                            "schema_version": "v2",

                        },

                    )



                    # ── A) Persist the user message: compiled prompt context ─

                    _thread_log(

                        agent_name="LeadDev_Plan",

                        role="user",

                        content="prompt_context",

                        content_json={

                            "brief_title": (state.brief or {}).get("title"),

                            "domain": _ld_cp.get("domain"),

                            "core_journeys": list(_ld_cp.get("core_journeys") or []),

                            "stories_count": len(_ld_stories),

                            "screens_count": len(_ld_screens),

                            "screen_names": [s.name for s in _ld_screens][:20],

                            "ui_contracts_expected": len(_ld_screens),

                            "unique_personas": _ld_unique_personas,

                            "unique_journeys": _ld_unique_journeys,

                            "uiux_pack_keys": sorted((state.uiux_pack.model_dump() if state.uiux_pack else {}).keys()),

                        },

                    )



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

                        # Canonicalize endpoint authz roles to brief-governed canonical roles.
                        _allowed_authz_map = {
                            str(r).strip().lower(): str(r).strip()
                            for r in (state.rich_roles or [])
                            if str(r).strip()
                        }
                        if _allowed_authz_map:
                            from maf.agents.normalize_guard import _resolve_persona

                            _pseudo_auth_tokens = {
                                "authenticated",
                                "authenticated_user",
                                "logged_in",
                                "any_authenticated",
                                "public",
                                "anonymous",
                                "unauthenticated",
                                "guest",
                            }

                            def _clean_endpoint_authz(_ep: dict[str, Any]) -> None:
                                _raw_roles = list(_ep.get("authz") or _ep.get("authz_roles") or [])
                                if not _raw_roles:
                                    return
                                _clean_roles: list[str] = []
                                _seen_roles: set[str] = set()
                                for _raw_role in _raw_roles:
                                    _role_text = str(_raw_role or "").strip()
                                    if not _role_text:
                                        continue
                                    _low = _role_text.lower()
                                    if _low in _pseudo_auth_tokens:
                                        continue
                                    _canon, _ = _resolve_persona(_role_text, allowed_personas=_allowed_authz_map)
                                    _ck = _canon.strip().lower()
                                    if _ck not in _allowed_authz_map:
                                        logger.warning(
                                            "leaddev_endpoint_authz_role_dropped_not_allowed: endpoint=%s role=%s",
                                            _ep.get("endpoint_id") or _ep.get("id"),
                                            _role_text,
                                        )
                                        continue
                                    _display = _allowed_authz_map[_ck]
                                    if _ck in _seen_roles:
                                        continue
                                    _seen_roles.add(_ck)
                                    _clean_roles.append(_display)
                                _ep["authz"] = _clean_roles

                            for _ep in (dev_plan.get("endpoints") or []):
                                if isinstance(_ep, dict):
                                    _clean_endpoint_authz(_ep)
                            for _ep in (dev_plan.get("api_endpoints") or []):
                                if isinstance(_ep, dict):
                                    _clean_endpoint_authz(_ep)

                        # Safety net: if the LLM didn't generate ui_contracts (e.g. schema

                        # non-compliance on first run), fall back to the native plan's contracts

                        # so the traceability graph always has Screen→API edges.

                        if not dev_plan.get("ui_contracts"):

                            dev_plan["ui_contracts"] = native_dev_plan.get("ui_contracts", [])

                    # Canonicalize endpoint authz roles for both native and AF-active plans.
                    _allowed_authz_map_all = {
                        str(r).strip().lower(): str(r).strip()
                        for r in (state.rich_roles or [])
                        if str(r).strip()
                    }
                    if _allowed_authz_map_all:
                        from maf.agents.normalize_guard import _resolve_persona

                        _pseudo_auth_tokens_all = {
                            "authenticated",
                            "authenticated_user",
                            "logged_in",
                            "any_authenticated",
                            "public",
                            "anonymous",
                            "unauthenticated",
                            "guest",
                            "system",
                        }

                        def _clean_endpoint_authz_all(_ep: dict[str, Any]) -> None:
                            _raw_roles = list(_ep.get("authz") or _ep.get("authz_roles") or [])
                            if not _raw_roles:
                                return
                            _clean_roles: list[str] = []
                            _seen_roles: set[str] = set()
                            for _raw_role in _raw_roles:
                                _role_text = str(_raw_role or "").strip()
                                if not _role_text:
                                    continue
                                _low = _role_text.lower()
                                if _low in _pseudo_auth_tokens_all:
                                    continue
                                _canon, _ = _resolve_persona(_role_text, allowed_personas=_allowed_authz_map_all)
                                _ck = _canon.strip().lower()
                                if _ck not in _allowed_authz_map_all:
                                    logger.warning(
                                        "leaddev_endpoint_authz_role_dropped_not_allowed: endpoint=%s role=%s",
                                        _ep.get("endpoint_id") or _ep.get("id"),
                                        _role_text,
                                    )
                                    continue
                                _display = _allowed_authz_map_all[_ck]
                                if _ck in _seen_roles:
                                    continue
                                _seen_roles.add(_ck)
                                _clean_roles.append(_display)
                            _ep["authz"] = _clean_roles

                        for _ep in (dev_plan.get("endpoints") or []):
                            if isinstance(_ep, dict):
                                _clean_endpoint_authz_all(_ep)
                        for _ep in (dev_plan.get("api_endpoints") or []):
                            if isinstance(_ep, dict):
                                _clean_endpoint_authz_all(_ep)



                    state = state.model_copy(update={"dev_plan": DevPlan.model_validate(dev_plan)})



                    # ── A) Persist the assistant output with full stats ───────

                    _dp = state.dev_plan

                    _thread_log(

                        agent_name="LeadDev_Plan",

                        role="assistant",

                        content="agent_completed",

                        content_json={

                            "endpoints_count": len(_dp.api_endpoints) if _dp else 0,

                            "data_models_count": len(_dp.data_models) if _dp else 0,

                            "tasks_count": len(_dp.tasks) if _dp else 0,

                            "ui_contracts_count": len(_dp.ui_contracts) if _dp else 0,

                            "nfr_controls_count": len(_dp.nfr_controls) if _dp else 0,

                            "deployment_notes_count": len(_dp.deployment_notes) if _dp else 0,

                            "architecture_notes_count": len(_dp.architecture_notes) if _dp else 0,

                            "has_error_envelope": bool(_dp.error_envelope) if _dp else False,

                            "endpoints_with_authz": sum(1 for e in (_dp.api_endpoints if _dp else []) if e.authz),

                            "models_with_fields": sum(1 for m in (_dp.data_models if _dp else []) if m.fields),

                            "models_with_relations": sum(1 for m in (_dp.data_models if _dp else []) if m.relations),

                            "tasks_with_deps": sum(1 for t in (_dp.tasks if _dp else []) if t.depends_on),

                            "af_mode": (af_res or {}).get("mode"),

                        },

                    )



                    # ── DevPlan completeness guard (warn, not fail) ──────────

                    from validate.rules import check_dev_plan_completeness

                    _dp_warnings = check_dev_plan_completeness(dev_plan)

                    if _dp_warnings:

                        _thread_log(

                            agent_name="LeadDev_Plan",

                            role="system",

                            content="dev_plan_completeness_warnings",

                            content_json={

                                "warning_count": len(_dp_warnings),

                                "warnings": _dp_warnings,

                            },

                        )

                        await emit_trace(

                            db=db,

                            session_id=session_id,

                            run_id=run_id,

                            agent="runner",

                            type="runner.dev_plan_completeness",

                            data={

                                "node_id": LEADDEV_PLAN,

                                "warnings": _dp_warnings,

                            },

                            node_id=LEADDEV_PLAN,

                        )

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



                    _core_journeys_for_validator: list[str] = list(

                        (state.context_pack or {}).get("core_journeys") or []

                    )

                    _thread_log(

                        agent_name="Validate",

                        role="system",

                        content="inputs_summary",

                        content_json={

                            "stories_count": len(list(state.stories or [])),

                            "core_journeys_count": len(_core_journeys_for_validator),

                            "core_journeys": _core_journeys_for_validator,

                            "domain": str(domain) if domain is not None else None,

                            "ontology_ref": str(ontology_ref) if ontology_ref is not None else None,

                        },

                    )

                    native_quality_report, native_gap_report = await run_validator_agent(

                        db=db,

                        session_id=session_id,

                        run_id=run_id,

                        node_id=VALIDATE,

                        stories=list(state.stories or []),

                        domain=(str(domain) if domain is not None else None),

                        ontology_ref=(str(ontology_ref) if ontology_ref is not None else None),

                        core_journeys=_core_journeys_for_validator or None,

                        rag_hits=rag_hits_dicts,

                        rag_manifest_hash=state.pins.rag_manifest_hash,

                        dev_plan=(state.dev_plan.model_dump() if state.dev_plan is not None else None),

                        uiux_pack=(state.uiux_pack.model_dump() if state.uiux_pack is not None else None),

                        key_personas=list((state.context_pack or {}).get("key_personas") or []),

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



                    # Deep-copy native outputs so downstream mutations (story_scores filter,

                    # global_summary recount) never corrupt the original objects used

                    # in shadow_compare or future loop iterations.

                    quality_report = copy.deepcopy(native_quality_report)

                    gap_report = native_gap_report

                    if af_res and af_res["mode"] == "active" and af_res.get("ok") and isinstance(af_res.get("output"), dict):

                        qr = af_res["output"].get("quality_report")

                        # Structural + type validation: reject AF output that is missing

                        # required keys, or has wrong types for global_summary / story_scores.

                        # LLMs frequently hallucinate structure (NFR-keyed maps, empty dicts)

                        # that break downstream consumers.

                        _qr_valid = (

                            isinstance(qr, dict)

                            and isinstance(qr.get("global_summary"), dict)

                            and isinstance(qr.get("story_scores"), list)

                            and all(

                                isinstance(sq, dict) and "story_id" in sq and "status" in sq

                                for sq in qr["story_scores"]

                            )

                        )

                        # gap_report is always native in active mode — the LLM cannot run

                        # compute_coverage() deterministically. AF gap_report is intentionally ignored.

                        gap_report = native_gap_report

                        if _qr_valid:

                            quality_report = copy.deepcopy(qr)

                            # Normalize story_id → str and status values before any

                            # membership tests (handles UUID objects or numeric IDs).

                            for _sq in quality_report["story_scores"]:

                                _sq["story_id"] = str(_sq.get("story_id") or "")

                                _sq["status"] = _norm_validate_status(_sq.get("status") or "")

                        else:

                            logger.warning(

                                "AF validator quality_report rejected (bad structure/types): "

                                "qr_keys=%s — using native output",

                                list((qr or {}).keys())[:6],

                            )



                    # ── Dedupe first — stories are the ground truth ──────────

                    # Patch counts AFTER dedupe so total_stories reflects the

                    # actual post-dedupe list, not the pre-dedupe snapshot.

                    deduped_stories = _apply_dedupe_merges(

                        list(state.stories or []),

                        gap_report,

                    )

                    # Non-empty IDs only — prevents "" from matching malformed scores

                    _kept_ids = {

                        sid for sid in

                        (str(s.get("id") or "") for s in deduped_stories)

                        if sid

                    }



                    # ── Filter story_scores to kept stories ──────────────────

                    _ss_raw = quality_report.get("story_scores") or []

                    _filtered_ss = [

                        sq for sq in _ss_raw

                        if isinstance(sq, dict) and str(sq.get("story_id") or "") in _kept_ids

                    ]

                    quality_report["story_scores"] = _filtered_ss



                    # ── Recompute global_summary from filtered scores ─────────

                    # Strict alias map handles LLM status drift (PASS/Pass/passed).

                    _gs_patch = quality_report.get("global_summary")

                    if isinstance(_gs_patch, dict):

                        _gs_patch["total_stories"] = len(deduped_stories)

                        _gs_patch["passed"] = sum(

                            1 for sq in _filtered_ss

                            if _norm_validate_status(sq.get("status", "")) == "pass"

                        )

                        _gs_patch["warned"] = sum(

                            1 for sq in _filtered_ss

                            if _norm_validate_status(sq.get("status", "")) == "warn"

                        )

                        _gs_patch["failed"] = sum(

                            1 for sq in _filtered_ss

                            if _norm_validate_status(sq.get("status", "")) == "fail"

                        )



                    prev_score = _normalize_quality_score_0_1(state.quality_score)

                    score = _quality_score_from_report(quality_report, gap_report=gap_report)



                    state = state.model_copy(
                        update={
                            "stories": deduped_stories,
                            "quality_report": quality_report,
                            "gap_report": gap_report,
                            "quality_score_prev": prev_score,
                            "quality_score": score,
                            "routing": (state.routing or None),
                        }
                    )

                    _allowed_set = set(state.allowed_roles or [])
                    if _allowed_set:
                        from validate.cross_checks import run_governance_checks

                        _gov = run_governance_checks(
                            state_dict=state.model_dump(),
                            stories=list(state.stories or []),
                            uiux_pack=(state.uiux_pack.model_dump() if state.uiux_pack else None),
                            dev_plan=(state.dev_plan.model_dump() if state.dev_plan else None),
                            allowed_roles=_allowed_set,
                        )
                        if _gov:
                            _high = [v for v in _gov if (v.get("severity") == "high")]
                            if _high:
                                logger.warning("governance_hard_gate: %d high violations", len(_high))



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



                    # ── Coverage report thread log ────────────────────────────

                    _coverage_obj = (state.gap_report or {}).get("coverage") or {}

                    _cov_raw = _coverage_obj.get("summary") if isinstance(_coverage_obj, dict) else None

                    _cov_summary: dict[str, Any] = dict(_cov_raw) if isinstance(_cov_raw, dict) else {}

                    # AF fallback: some LLM outputs place summary fields directly

                    # under "coverage" instead of nesting under "coverage.summary".

                    if not _cov_summary and isinstance(_coverage_obj, dict):

                        _fb_keys = {

                            "journeys_covered", "journeys_missing", "roles_covered",

                            "roles_missing", "nfr_categories_covered", "nfr_categories_missing",

                        }

                        _fb = {k: v for k, v in _coverage_obj.items() if k in _fb_keys}

                        if _fb:

                            _cov_summary = _fb

                    _persona_mismatches = sum(

                        1

                        for sq in ((state.quality_report or {}).get("story_scores") or [])

                        for note in (sq.get("notes") or [])

                        if "Persona mismatch" in note

                    )

                    _dup_merges = ((state.gap_report or {}).get("dedupe") or {}).get("merges") or []

                    _thread_log(

                        agent_name="Validate",

                        role="assistant",

                        content="agent_completed",

                        content_json={

                            "quality_score": state.quality_score,

                            "gaps_count": _gaps_count_from_report(state.gap_report),

                            "decision": (state.routing.last_decision if state.routing is not None else None),

                            "coverage_report": {

                                "journeys_covered": _cov_summary.get("journeys_covered", []),

                                "journeys_missing": _cov_summary.get("journeys_missing", []),

                                "journeys_covered_count": len(_cov_summary.get("journeys_covered") or []),

                                "journeys_missing_count": len(_cov_summary.get("journeys_missing") or []),

                                "roles_covered": _cov_summary.get("roles_covered", []),

                                "roles_missing": _cov_summary.get("roles_missing", []),

                                "nfr_covered": _cov_summary.get("nfr_categories_covered", []),

                                "nfr_missing": _cov_summary.get("nfr_categories_missing", []),

                            },

                            "persona_mismatch_count": _persona_mismatches,

                            "duplicate_pair_count": len(_dup_merges),

                        },

                    )



                elif step == GAP_APPLY:

                    _thread_log(agent_name="Gap_Apply", role="system", content="agent_started")

                    rag_hits_dicts: list[dict[str, Any]] = []

                    if state.rag_hits is not None:

                        rag_hits_dicts = [h.model_dump() for h in state.rag_hits.hits]



                    # Respect max_stories from RichBrief intake; default 50 if not set.

                    _gap_max_stories = int(state.max_stories or 50)



                    # Dynamic AF acceptance floor derived from the baseline story count

                    # captured once after BUSINESS_ANALYZE.  This never drifts downward

                    # across dedupe iterations because it is fixed at baseline time.

                    _baseline = int(state.baseline_story_count or len(list(state.stories or [])))

                    _AF_STORY_FLOOR = max(5, int(0.8 * _baseline))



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

                        max_stories=_gap_max_stories,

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

                        if isinstance(s, list) and len(s) >= _AF_STORY_FLOOR:

                            # Accept AF stories — count meets the dynamic baseline floor.

                            _af_gap_stories = list(s)
                            from maf.agents.normalize_guard import normalize_ba_output

                            _gap_cp = state.context_pack or {}
                            _norm_allowed = list(
                                dict.fromkeys(
                                    [p for p in list((_gap_cp.get("key_personas") or [])) if p]
                                    + [r for r in list(state.rich_roles or []) if r]
                                )
                            )
                            _gap_norm = normalize_ba_output(
                                _af_gap_stories,
                                allowed_personas=_norm_allowed or None,
                            )
                            new_stories = _gap_norm.stories
                            _used_af_gap_output = True

                        elif isinstance(s, list):

                            logger.warning(

                                "Gap_Apply AF returned %d stories vs floor %d — ignoring AF (likely partial)",

                                len(s), _AF_STORY_FLOOR,

                            )

                    _gap_allowed_roles = [
                        str(r).strip()
                        for r in (state.rich_roles or state.allowed_roles or [])
                        if str(r).strip()
                    ]
                    if _used_af_gap_output and _gap_allowed_roles:
                        new_stories, _repair_count, _drop_count = _repair_story_personas_to_allowed(
                            new_stories,
                            allowed_roles=_gap_allowed_roles,
                            domain_id=state.domain_id,
                        )
                        if _repair_count:
                            state = _append_warning(state, f"gap_apply_repair_persona_alias_count:{_repair_count}")
                        if _drop_count:
                            state = _append_warning(state, f"gap_apply_drop_unresolved_persona_count:{_drop_count}")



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



            try:

                _dbg_done_idx = (_STEP_SEQUENCE.index(step) + 1) if step in _STEP_SEQUENCE else _TOTAL_STEPS

                await emit_debug_state_event(run_id, str(step), {

                    "run_id": run_id,

                    "node_id": str(step),

                    "status": "completed",

                    "progress": _dbg_done_idx / _TOTAL_STEPS,

                    "inputs_summary": None,

                    "rag_evidence": len(state.rag_hits.hits) if state.rag_hits else 0,

                    "working": {"current_task": None},

                    "latest_partial": {"state_sha256": state_sha},

                    "ts": _now_iso(),

                })

            except Exception:

                pass  # non-fatal



            ckpt = save_checkpoint(

                db,

                run_id=run_id,

                session_id=session_id,

                node_id=step,

                state=state_json,

            )

            latest_node_id = ckpt.node_id

            try:
                _diff_completed = compute_state_diff_summary(
                    before_state=_state_before_step,
                    after_state=state_json,
                )
                _latency_ms = max(0, int((time.monotonic() - _node_started_mono) * 1000))
                _guardrail_warning = len(state.run_warnings or []) > _warnings_before
                _node_completed_event = make_node_debug_envelope(
                    run_id=run_id,
                    node_id=str(step),
                    event_type="node_completed",
                    checkpoint_idx=int(ckpt.idx),
                    started_at=_node_started_at,
                    ended_at=_now_iso(),
                    input_summary=_step_input_summary,
                    rag_refs=_step_rag_refs,
                    output_summary={
                        "state_sha256": state_sha,
                        "warnings": len(state.run_warnings or []),
                        "latency_ms": _latency_ms,
                        "prompt_tokens_estimate": None,
                        "output_tokens_estimate": None,
                    },
                    state_fields_changed=list(_diff_completed.get("changed_fields") or []),
                    validation_status={
                        "schema_parse_ok": True,
                        "json_normalization_ok": True,
                        "retry_count": 0,
                        "patched_output": False,
                        "guardrail_warning": _guardrail_warning,
                    },
                )
                await emit_debug_state_event(run_id, str(step), _node_completed_event)
                await emit_trace(
                    db=db,
                    session_id=session_id,
                    run_id=run_id,
                    agent=str(step),
                    type="maf.node_completed",
                    data=_node_completed_event,
                    node_id=str(step),
                )
            except Exception:
                pass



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

