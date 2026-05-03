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
import re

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
from maf.agents.uiux_agent import summarize_uiux_pack
from maf.agents.uiux_repair import (
    backfill_unmapped_stories_into_existing_screens,
    repair_uiux_pack_from_stories,
)
from maf.agents.uiux_validator import validate_uiux_pack
from maf.agents.leaddev_readiness import (
    add_missing_endpoints_from_ui_contracts,
    add_patch_delete_endpoints,
    canonicalize_dev_plan_endpoints,
    check_leaddev_source_alignment,
    enforce_system_internal_role_scope,
    ensure_model_relations,
    ensure_required_models,
    enrich_sensitive_field_constraints,
    harden_audit_endpoints_system_internal,
    normalize_ui_contract_api_paths,
    repair_ui_contract_call_aliases,
    repair_nfr_controls_categories,
    recategorize_system_settings_tasks,
    repair_devplan_story_refs,
    repair_ui_contract_permissions,
    repair_task_dependencies,
    repair_missing_response_schemas,
    repair_soft_delete_fields,
    summarize_leaddev_readiness,
)
from composer.leaddev_traceability import build_traceability_summary

from af.runner import run_node as _af_run_node


BA_SOURCE_NATIVE = "native"
BA_SOURCE_LLM = "llm"
BA_SOURCE_NATIVE_FALLBACK = "native_fallback"
BA_SOURCE_SHADOW_NATIVE = "shadow_native"

BA_FALLBACK_NONE = "none"
BA_FALLBACK_AF_DISABLED = "af_disabled"
BA_FALLBACK_AF_RUNTIME_ERROR = "af_runtime_error"
BA_FALLBACK_AF_SCHEMA_ERROR = "af_schema_error"
BA_FALLBACK_AF_EMPTY_OUTPUT = "af_empty_output"
BA_FALLBACK_AF_STORY_COUNT_FLOOR_FAILED = "af_story_count_floor_failed"
BA_FALLBACK_AF_ROLE_GOVERNANCE_FAILED = "af_role_governance_failed"
BA_FALLBACK_AF_QUALITY_GATE_FAILED = "af_quality_gate_failed"
BA_FALLBACK_AF_CRITICAL_FLOW_MISSING = "af_critical_flow_missing"
BA_FALLBACK_AF_NFR_LEAKAGE = "af_nfr_leakage"

LEADDEV_SOURCE_NATIVE = "native"
LEADDEV_SOURCE_LLM = "llm"
LEADDEV_SOURCE_NATIVE_FALLBACK = "native_fallback"
LEADDEV_SOURCE_SHADOW_NATIVE = "shadow_native"

LEADDEV_FALLBACK_NONE = None
LEADDEV_FALLBACK_AF_DISABLED = "af_disabled"
LEADDEV_FALLBACK_AF_RUNTIME_ERROR = "af_runtime_error"
LEADDEV_FALLBACK_AF_SCHEMA_ERROR = "af_schema_error"
LEADDEV_FALLBACK_AF_EMPTY_OUTPUT = "af_empty_output"
LEADDEV_FALLBACK_AF_COMPLETENESS_FAILED = "af_completeness_failed"
LEADDEV_FALLBACK_AF_ROLE_GOVERNANCE_FAILED = "af_role_governance_failed"



from maf.tools.dda import tool_dda_prepare as _maf_tool_dda_prepare

from maf.tools.rag import tool_rag_search as _maf_tool_rag_search

from maf.tools.compose import tool_compose_bundle as _maf_tool_compose_bundle

from maf.providers.rag_provider import inject_rag

from maf.state.contracts import (
    ArtifactRef,
    GapPatchEvaluation,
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
from maf.agents.journey_resolver import (
    build_ba_journey_catalog,
    normalize_af_journeys as _resolve_af_journeys,
)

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
from maf.utils.nfr_quarantine import (
    quarantine_nfr_like_stories,
    quarantine_nfr_like_stories_with_reasons,
    merge_dedupe_derived_nfrs,
)
from maf.utils.persona_resolver import choose_allowed_persona_for_flow
from maf.utils.story_governance import (
    add_missing_persona_story,
    repair_unexpected_story_personas,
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


def _ba_mode_from_af_mode(raw_mode: str | None) -> str:
    mode = str(raw_mode or "").strip().lower()
    if mode == "active":
        return "active"
    if mode == "shadow":
        return "shadow"
    return "off"


def _normalize_ba_source_decision(
    ba_source: str | None,
    ba_fallback_reason: str | None,
) -> tuple[str, str | None]:
    _source_raw = str(ba_source or "").strip().lower()
    _fallback_raw = str(ba_fallback_reason or "").strip().lower()
    _source_map = {
        "native_only": BA_SOURCE_NATIVE,
        "af_llm": BA_SOURCE_LLM,
        "af_fallback_to_native": BA_SOURCE_NATIVE_FALLBACK,
        "af_shadow_only": BA_SOURCE_SHADOW_NATIVE,
        BA_SOURCE_NATIVE: BA_SOURCE_NATIVE,
        BA_SOURCE_LLM: BA_SOURCE_LLM,
        BA_SOURCE_NATIVE_FALLBACK: BA_SOURCE_NATIVE_FALLBACK,
        BA_SOURCE_SHADOW_NATIVE: BA_SOURCE_SHADOW_NATIVE,
    }
    _fallback_map = {
        "": BA_FALLBACK_NONE,
        "none": BA_FALLBACK_NONE,
        "af_not_called": BA_FALLBACK_AF_DISABLED,
        "af_exception": BA_FALLBACK_AF_RUNTIME_ERROR,
        "af_contract_invalid": BA_FALLBACK_AF_SCHEMA_ERROR,
        "af_schema_invalid": BA_FALLBACK_AF_SCHEMA_ERROR,
        "af_normalization_failed": BA_FALLBACK_AF_SCHEMA_ERROR,
        "af_empty_output": BA_FALLBACK_AF_EMPTY_OUTPUT,
        "af_quality_failed": BA_FALLBACK_AF_QUALITY_GATE_FAILED,
        "af_coverage_failed": BA_FALLBACK_AF_STORY_COUNT_FLOOR_FAILED,
        BA_FALLBACK_NONE: BA_FALLBACK_NONE,
        BA_FALLBACK_AF_DISABLED: BA_FALLBACK_AF_DISABLED,
        BA_FALLBACK_AF_RUNTIME_ERROR: BA_FALLBACK_AF_RUNTIME_ERROR,
        BA_FALLBACK_AF_SCHEMA_ERROR: BA_FALLBACK_AF_SCHEMA_ERROR,
        BA_FALLBACK_AF_EMPTY_OUTPUT: BA_FALLBACK_AF_EMPTY_OUTPUT,
        BA_FALLBACK_AF_STORY_COUNT_FLOOR_FAILED: BA_FALLBACK_AF_STORY_COUNT_FLOOR_FAILED,
        BA_FALLBACK_AF_ROLE_GOVERNANCE_FAILED: BA_FALLBACK_AF_ROLE_GOVERNANCE_FAILED,
        BA_FALLBACK_AF_QUALITY_GATE_FAILED: BA_FALLBACK_AF_QUALITY_GATE_FAILED,
        BA_FALLBACK_AF_CRITICAL_FLOW_MISSING: BA_FALLBACK_AF_CRITICAL_FLOW_MISSING,
        BA_FALLBACK_AF_NFR_LEAKAGE: BA_FALLBACK_AF_NFR_LEAKAGE,
    }
    source_norm = _source_map.get(_source_raw, BA_SOURCE_NATIVE)
    if source_norm == BA_SOURCE_LLM:
        return source_norm, None
    fallback_norm = _fallback_map.get(_fallback_raw, BA_FALLBACK_AF_QUALITY_GATE_FAILED)
    return source_norm, fallback_norm


def _ba_candidate_summary(
    stories: list[dict[str, Any]] | None,
    derived_nfrs: list[dict[str, Any]] | None,
) -> dict[str, Any]:
    s_list = list(stories or [])
    d_list = list(derived_nfrs or [])
    journeys = sorted({str(s.get("journey") or "").strip() for s in s_list if str(s.get("journey") or "").strip()})
    personas = sorted({str(s.get("persona") or "").strip() for s in s_list if str(s.get("persona") or "").strip()})
    titles = [str(s.get("title") or "").strip() for s in s_list if str(s.get("title") or "").strip()]
    return {
        "story_count": len(s_list),
        "derived_nfrs_count": len(d_list),
        "unique_journeys": len(journeys),
        "unique_personas": len(personas),
        "journeys": journeys,
        "personas": personas,
        "titles_sample": titles[:5],
    }


def _ba_candidate_compare(native_summary: dict[str, Any], af_summary: dict[str, Any]) -> dict[str, Any]:
    return {
        "native_story_count": int(native_summary.get("story_count") or 0),
        "af_story_count": int(af_summary.get("story_count") or 0),
        "native_unique_journeys": int(native_summary.get("unique_journeys") or 0),
        "af_unique_journeys": int(af_summary.get("unique_journeys") or 0),
        "native_unique_personas": int(native_summary.get("unique_personas") or 0),
        "af_unique_personas": int(af_summary.get("unique_personas") or 0),
    }


def normalize_af_journeys(
    stories: list[dict[str, Any]] | None,
    allowed_journeys: set[str] | None,
) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    context_pack = {"core_journeys": sorted(set(allowed_journeys or set()))}
    catalog = build_ba_journey_catalog(context_pack, [])
    fixed, errors, repairs, _debug = _resolve_af_journeys(stories, catalog, allowed_journeys)
    return fixed, errors, repairs


def _ba_normalization_errors(norm_result: Any) -> list[str]:
    # Persona remaps are still treated as strict normalization errors.
    # Journey remaps are handled separately via normalize_af_journeys() so
    # repairable aliases do not force AF fallback.
    errors: list[str] = []
    for raw, mapped in sorted(dict(getattr(norm_result, "persona_mappings", {}) or {}).items()):
        errors.append(f"invalid_persona:{raw}->{mapped}")
    return errors


def _ba_quality_signals(stories: list[dict[str, Any]] | None) -> dict[str, int]:
    weak_story = 0
    weak_flow = 0
    weak_ac = 0
    for story in list(stories or []):
        text = str(story.get("story") or "").strip().lower()
        if (not text.startswith("as a ")) or (" i want to " not in text) or (" so that " not in text):
            weak_story += 1
        flow = list(story.get("flow") or [])
        if len(flow) < 3:
            weak_flow += 1
        ac = list(story.get("ac") or [])
        if len(ac) < 3:
            weak_ac += 1
    return {
        "weak_story": weak_story,
        "weak_flow": weak_flow,
        "weak_ac": weak_ac,
    }


def _ba_safe_ratio(numerator: int, denominator: int) -> float:
    if denominator <= 0:
        return 1.0
    return max(0.0, min(1.0, float(numerator) / float(denominator)))


def _ba_story_traceability_score(story: dict[str, Any]) -> float:
    score = 0.0
    entities = list(story.get("entities") or [])
    trace_hints = dict(story.get("trace_hints") or {})
    links = dict(story.get("links") or {})
    if entities:
        score += 0.25
    if trace_hints:
        score += 0.25
    if list(trace_hints.get("screen_hints") or []):
        score += 0.15
    if list(trace_hints.get("api_hints") or []):
        score += 0.15
    if list(trace_hints.get("entity_hints") or []):
        score += 0.10
    if list(links.get("rag_hit_ids") or []):
        score += 0.10
    return max(0.0, min(1.0, score))


def _ba_story_evidence_score(story: dict[str, Any]) -> float:
    links = dict(story.get("links") or {})
    rag_ids = [str(x).strip() for x in list(links.get("rag_hit_ids") or []) if str(x).strip()]
    evidence = [str(x).strip() for x in list(story.get("evidence_ids") or []) if str(x).strip()]
    total = len(set(rag_ids + evidence))
    if total <= 0:
        return 0.0
    if total == 1:
        return 0.5
    if total == 2:
        return 0.8
    return 1.0


def _ba_story_specificity_score(story: dict[str, Any]) -> float:
    points = 0.0
    story_text = str(story.get("story") or "").strip().lower()
    if story_text.startswith("as a ") and " i want to " in story_text and " so that " in story_text:
        points += 0.4
    flow = list(story.get("flow") or [])
    if len(flow) >= 3:
        points += 0.3
    ac = list(story.get("ac") or [])
    if len(ac) >= 3:
        points += 0.3
    return max(0.0, min(1.0, points))


def _ba_ac_diversity_score(stories: list[dict[str, Any]]) -> float:
    ac_lines: list[str] = []
    for story in stories:
        for ac in list(story.get("ac") or []):
            text = str(ac or "").strip().lower()
            if text:
                ac_lines.append(text)
    if not ac_lines:
        return 0.0
    unique = len(set(ac_lines))
    return _ba_safe_ratio(unique, len(ac_lines))


def _ba_preview(stories: list[dict[str, Any]] | None) -> dict[str, Any]:
    items = list(stories or [])
    titles = [str(s.get("title") or "").strip() for s in items if str(s.get("title") or "").strip()]
    first_story: dict[str, Any] | None = None
    if items:
        first = dict(items[0] or {})
        first_story = {
            "title": str(first.get("title") or ""),
            "story": str(first.get("story") or ""),
            "journey": str(first.get("journey") or ""),
            "persona": str(first.get("persona") or ""),
            "ac": list(first.get("ac") or [])[:3],
        }
    return {
        "titles": titles[:5],
        "first_story": first_story,
    }


def _ba_grounding_summary(stories: list[dict[str, Any]] | None) -> dict[str, Any]:
    s_list = list(stories or [])
    with_evidence = 0
    total_evidence = 0
    for story in s_list:
        evidence_ids = [str(x).strip() for x in list(story.get("evidence_ids") or []) if str(x).strip()]
        if not evidence_ids:
            links = dict(story.get("links") or {})
            evidence_ids = [str(x).strip() for x in list(links.get("rag_hit_ids") or []) if str(x).strip()]
        if evidence_ids:
            with_evidence += 1
            total_evidence += len(evidence_ids)
    count = len(s_list)
    return {
        "stories_with_evidence": with_evidence,
        "stories_without_evidence": max(0, count - with_evidence),
        "avg_evidence_per_story": round((float(total_evidence) / float(count)) if count else 0.0, 4),
    }


def _ba_trace_summary(stories: list[dict[str, Any]] | None) -> dict[str, Any]:
    s_list = list(stories or [])
    api = 0
    entity = 0
    screen = 0
    for story in s_list:
        hints = dict(story.get("trace_hints") or {})
        if list(hints.get("api_hints") or []):
            api += 1
        if list(hints.get("entity_hints") or []):
            entity += 1
        if list(hints.get("screen_hints") or []):
            screen += 1
    return {
        "stories_with_api_hints": api,
        "stories_with_entity_hints": entity,
        "stories_with_screen_hints": screen,
        "story_count": len(s_list),
    }


def _ba_compute_quality_breakdown(
    *,
    stories: list[dict[str, Any]] | None,
    derived_nfrs: list[dict[str, Any]] | None,
    allowed_journeys: set[str] | None,
    allowed_personas: set[str] | None,
) -> dict[str, float]:
    s_list = list(stories or [])
    d_list = list(derived_nfrs or [])
    total = len(s_list)

    valid_journey_count = 0
    valid_persona_count = 0
    schema_ok_count = 0
    nfr_clean_count = 0
    specificity_scores: list[float] = []
    traceability_scores: list[float] = []
    evidence_scores: list[float] = []

    from maf.agents.business_analyst import looks_like_nfr_story

    for story in s_list:
        journey = str(story.get("journey") or "").strip()
        persona = str(story.get("persona") or "").strip()
        if allowed_journeys:
            if journey in allowed_journeys:
                valid_journey_count += 1
        else:
            if journey:
                valid_journey_count += 1
        if allowed_personas:
            if persona in allowed_personas:
                valid_persona_count += 1
        else:
            if persona:
                valid_persona_count += 1
        if _ba_story_schema_valid([story]):
            schema_ok_count += 1
        if not looks_like_nfr_story(
            str(story.get("title") or ""),
            str(story.get("journey") or ""),
            list(story.get("tags") or []),
            str(story.get("story") or ""),
        ):
            nfr_clean_count += 1
        specificity_scores.append(_ba_story_specificity_score(story))
        traceability_scores.append(_ba_story_traceability_score(story))
        evidence_scores.append(_ba_story_evidence_score(story))

    coverage = 1.0
    if allowed_journeys:
        present = {str(s.get("journey") or "").strip() for s in s_list if str(s.get("journey") or "").strip()}
        coverage = _ba_safe_ratio(len(present & set(allowed_journeys)), len(set(allowed_journeys)))
    governance = min(
        _ba_safe_ratio(valid_journey_count, total if total > 0 else 1),
        _ba_safe_ratio(valid_persona_count, total if total > 0 else 1),
    )
    schema = _ba_safe_ratio(schema_ok_count, total if total > 0 else 1)
    nfr_separation = _ba_safe_ratio(nfr_clean_count + len(d_list), (total + len(d_list)) if (total + len(d_list)) > 0 else 1)
    ac_diversity = _ba_ac_diversity_score(s_list)
    story_specificity = (
        sum(specificity_scores) / len(specificity_scores) if specificity_scores else 0.0
    )
    traceability = (
        sum(traceability_scores) / len(traceability_scores) if traceability_scores else 0.0
    )
    evidence_quality = (
        sum(evidence_scores) / len(evidence_scores) if evidence_scores else 0.0
    )
    return {
        "coverage": round(coverage, 4),
        "governance": round(governance, 4),
        "schema": round(schema, 4),
        "nfr_separation": round(nfr_separation, 4),
        "ac_diversity": round(ac_diversity, 4),
        "story_specificity": round(story_specificity, 4),
        "traceability": round(traceability, 4),
        "evidence_quality": round(evidence_quality, 4),
    }


def _ba_quality_aggregate_score(breakdown: dict[str, float]) -> float:
    weights = {
        "coverage": 0.15,
        "governance": 0.15,
        "schema": 0.10,
        "nfr_separation": 0.10,
        "ac_diversity": 0.15,
        "story_specificity": 0.15,
        "traceability": 0.10,
        "evidence_quality": 0.10,
    }
    total = 0.0
    for key, w in weights.items():
        total += float(breakdown.get(key, 0.0)) * w
    return round(max(0.0, min(1.0, total)), 4)


def _ba_quality_errors(
    *,
    native_breakdown: dict[str, float],
    af_breakdown: dict[str, float],
    native_score: float,
    af_score: float,
    threshold: float,
) -> list[str]:
    errors: list[str] = []
    hard_thresholds = {
        "coverage": 0.95,
        "governance": 0.95,
        "schema": 1.0,
        "nfr_separation": 0.95,
        "ac_diversity": 0.60,
        "story_specificity": 0.70,
        "traceability": 0.60,
        "evidence_quality": 0.60,
    }
    error_name = {
        "coverage": ("coverage_below_threshold", "coverage_below_native"),
        "governance": ("governance_violation_detected", "governance_below_native"),
        "schema": ("af_schema_invalid", "schema_below_native"),
        "nfr_separation": ("nfr_separation_failed", "nfr_separation_below_native"),
        "ac_diversity": ("ac_diversity_below_threshold", "ac_diversity_below_native"),
        "story_specificity": ("story_specificity_below_threshold", "story_specificity_below_native"),
        "traceability": ("traceability_below_native", "traceability_below_native"),
        "evidence_quality": ("evidence_quality_below_native", "evidence_quality_below_native"),
    }
    for key, minimum in hard_thresholds.items():
        af_val = float(af_breakdown.get(key, 0.0))
        native_val = float(native_breakdown.get(key, 0.0))
        low_token, native_token = error_name[key]
        if af_val < minimum:
            errors.append(low_token)
        if af_val + 1e-9 < native_val:
            errors.append(native_token)
    if (af_score - native_score) < -abs(float(threshold)):
        errors.append("quality_delta_below_threshold")
    return sorted(set(errors))


def _ba_malformed_story_rate(*, malformed_dropped_count: int, af_story_count: int) -> float:
    dropped = max(0, int(malformed_dropped_count or 0))
    kept = max(0, int(af_story_count or 0))
    denom = dropped + kept
    if denom <= 0:
        return 0.0
    return round(float(dropped) / float(denom), 4)


def _ba_nfr_leak_count_from_status_or_stories(
    *,
    af_agent_status: dict[str, Any] | None,
    stories: list[dict[str, Any]] | None,
) -> int:
    status = dict(af_agent_status or {})
    quality_signals = dict(status.get("quality_signals") or {})
    if "nfr_leak" in quality_signals:
        try:
            return max(0, int(quality_signals.get("nfr_leak") or 0))
        except Exception:
            return 0

    from maf.agents.business_analyst import looks_like_nfr_story

    leak_count = 0
    for story in list(stories or []):
        if looks_like_nfr_story(
            str(story.get("title") or ""),
            str(story.get("journey") or ""),
            list(story.get("tags") or []),
            str(story.get("story") or ""),
        ):
            leak_count += 1
    return leak_count


def _ba_runner_hard_gate_errors(
    *,
    diagnostic_errors: list[str] | None,
    malformed_dropped_count: int,
    af_story_count: int,
    critical_missing_flows: list[str] | None,
    nfr_leak_count: int,
) -> tuple[list[str], dict[str, Any]]:
    # Hard gates are absolute-threshold checks plus explicit BA runner safety gates.
    hard_error_tokens = {
        "coverage_below_threshold",
        "governance_violation_detected",
        "af_schema_invalid",
        "nfr_separation_failed",
        "quality_delta_below_threshold",
    }
    hard_errors = [e for e in list(diagnostic_errors or []) if str(e) in hard_error_tokens]

    malformed_rate = _ba_malformed_story_rate(
        malformed_dropped_count=malformed_dropped_count,
        af_story_count=af_story_count,
    )
    # Hybrid malformed gate: tiny cleanup drops are tolerated.
    # Escalate only when malformed rate is materially high AND
    # critical coverage is already failing.
    if malformed_rate > 0.05 and bool(list(critical_missing_flows or [])):
        hard_errors.append("malformed_story_rate_exceeded")
    if list(critical_missing_flows or []):
        hard_errors.append("critical_flow_missing")
    if int(nfr_leak_count or 0) > 0:
        hard_errors.append("nfr_leakage_detected")

    return sorted(set(hard_errors)), {
        "malformed_story_dropped_count": int(malformed_dropped_count or 0),
        "af_story_count": int(af_story_count or 0),
        "malformed_story_rate": float(malformed_rate),
        "critical_flow_missing_count": len(list(critical_missing_flows or [])),
        "nfr_leak_count": int(nfr_leak_count or 0),
    }


def _ba_select_winner_with_tolerance(
    *,
    native_score: float,
    af_score: float,
    threshold: float,
    hard_gate_errors: list[str] | None,
) -> str:
    if list(hard_gate_errors or []):
        return "native"
    score_gap_native_over_af = float(native_score or 0.0) - float(af_score or 0.0)
    return "af" if score_gap_native_over_af <= float(threshold or 0.0) else "native"


DOMAIN_FORBIDDEN_PHRASES: dict[str, set[str]] = {
    "finance": {
        "patient admission",
        "patient discharge",
        "inpatient care",
        "outpatient consultation",
        "provider slots",
        "provider availability",
        "care location",
        "clinical tasks",
        "clinical note",
        "doctor consultation",
        "nurse triage",
        "ward rounds",
        "bed placement",
        "pharmacy dispensing",
        "lab result",
        "medical record",
        "patient invoice",
        "patient payment",
    },
    "ecommerce": {
        "patient admission",
        "patient discharge",
        "inpatient care",
        "outpatient consultation",
        "clinical tasks",
        "doctor consultation",
        "medical record",
        "lab result",
        "ward",
        "bed placement",
        "loan approval",
        "collateral verification",
        "kyc approval",
        "aml screening",
        "regulatory report",
        "branch teller",
        "credit officer",
    },
}

DOMAIN_AF_PREFERENCE_DOMAINS: set[str] = {"finance", "ecommerce"}

DOMAIN_AF_SCORE_TOLERANCE: dict[str, float] = {
    "finance": 0.10,
    "ecommerce": 0.10,
}


def _normalize_domain_id_for_quality(state: RunState | None, fallback: str | None = None) -> str:
    domain_pack = (state.domain_pack or {}) if state is not None and isinstance(state.domain_pack, dict) else {}
    candidates = [
        getattr(state, "domain_id", None) if state is not None else None,
        domain_pack.get("domain_id"),
        fallback,
    ]
    for value in candidates:
        text = str(value or "").strip().lower()
        if not text:
            continue
        if text in {"e-commerce", "e_commerce", "commerce"}:
            return "ecommerce"
        return text
    return ""


def _story_text_for_domain_quality(story: dict[str, Any]) -> str:
    parts: list[str] = []
    for key in ["title", "story", "objective", "business_value", "journey", "primary_action"]:
        value = str(story.get(key) or "").strip()
        if value:
            parts.append(value)
    for key in ["flow", "ac", "tags", "preconditions", "postconditions"]:
        for item in list(story.get(key) or []):
            text = str(item or "").strip()
            if text:
                parts.append(text)
    return " ".join(parts).lower()


def _ba_domain_contamination_report(
    stories: list[dict[str, Any]] | None,
    domain_id: str,
) -> dict[str, Any]:
    domain = str(domain_id or "").strip().lower()
    phrases = DOMAIN_FORBIDDEN_PHRASES.get(domain, set())
    issues: list[dict[str, Any]] = []
    for story in list(stories or []):
        text = _story_text_for_domain_quality(story)
        matched = sorted([phrase for phrase in phrases if phrase in text])
        if matched:
            issues.append({
                "story_id": story.get("id"),
                "title": str(story.get("title") or ""),
                "persona": str(story.get("persona") or ""),
                "journey": str(story.get("journey") or ""),
                "matched_phrases": matched,
                "severity": "warn",
            })
    return {
        "summary": {
            "domain": domain,
            "story_count": len(list(stories or [])),
            "issue_count": len(issues),
            "status": "pass" if not issues else "warn",
        },
        "issues": issues[:20],
    }


def _ba_should_prefer_af_for_domain_alignment(
    *,
    domain_id: str,
    af_schema_valid: bool,
    af_story_count: int,
    native_story_count: int,
    af_score: float,
    native_score: float,
    native_contamination_count: int,
    af_contamination_count: int,
    hard_errors: list[str] | None,
) -> tuple[bool, dict[str, Any]]:
    domain = str(domain_id or "").strip().lower()
    decision = {
        "domain": domain,
        "enabled_domain": domain in DOMAIN_AF_PREFERENCE_DOMAINS,
        "af_schema_valid": bool(af_schema_valid),
        "af_story_count": int(af_story_count or 0),
        "native_story_count": int(native_story_count or 0),
        "af_score": float(af_score or 0.0),
        "native_score": float(native_score or 0.0),
        "score_gap": round(float(native_score or 0.0) - float(af_score or 0.0), 4),
        "native_contamination_count": int(native_contamination_count or 0),
        "af_contamination_count": int(af_contamination_count or 0),
        "override_applied": False,
        "reason": "not_evaluated",
    }

    if domain not in DOMAIN_AF_PREFERENCE_DOMAINS:
        decision["reason"] = "domain_not_enabled"
        return False, decision
    if not af_schema_valid:
        decision["reason"] = "af_schema_invalid"
        return False, decision
    if af_story_count <= 0:
        decision["reason"] = "af_empty"
        return False, decision
    if native_contamination_count <= af_contamination_count:
        decision["reason"] = "native_not_more_contaminated"
        return False, decision

    # Coverage shortfall can be caused by contaminated/irrelevant journey catalogs
    # in finance/ecommerce fallback scenarios; do not block the semantic override on
    # coverage alone. Keep strict blockers for schema/governance/NFR isolation.
    blocking_errors = {
        "governance_violation_detected",
        "af_schema_invalid",
        "nfr_separation_failed",
    }
    present_blockers = sorted(set(hard_errors or []) & blocking_errors)
    if present_blockers:
        decision["reason"] = f"af_blocking_errors:{','.join(present_blockers)}"
        return False, decision

    tolerance = float(DOMAIN_AF_SCORE_TOLERANCE.get(domain, 0.08))
    score_gap = float(native_score or 0.0) - float(af_score or 0.0)
    if score_gap > tolerance:
        decision["reason"] = "af_score_too_low"
        return False, decision

    decision["override_applied"] = True
    decision["reason"] = "native_domain_contaminated_af_valid"
    return True, decision


def _apply_nfr_quarantine_stage(
    *,
    stories: list[dict[str, Any]] | None,
    derived_nfrs: list[dict[str, Any]] | None,
    allowed_journeys: set[str] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str], list[dict[str, str]]]:
    clean_stories, routed_nfrs, routed_ids, routed_items = quarantine_nfr_like_stories_with_reasons(
        stories,
        allowed_journeys=allowed_journeys,
    )
    merged_nfrs = merge_dedupe_derived_nfrs(list(derived_nfrs or []), routed_nfrs)
    return clean_stories, merged_nfrs, routed_ids, routed_items


def _ba_compute_story_quality_samples(
    *,
    native_stories: list[dict[str, Any]] | None,
    af_stories: list[dict[str, Any]] | None,
    limit: int = 3,
) -> list[dict[str, Any]]:
    n_list = list(native_stories or [])
    a_list = list(af_stories or [])
    out: list[dict[str, Any]] = []
    max_len = min(max(len(n_list), len(a_list)), limit)
    for idx in range(max_len):
        n_story = dict(n_list[idx] if idx < len(n_list) else {})
        a_story = dict(a_list[idx] if idx < len(a_list) else {})
        n_scores = {
            "ac_diversity": _ba_ac_diversity_score([n_story]) if n_story else 0.0,
            "specificity": _ba_story_specificity_score(n_story) if n_story else 0.0,
        }
        a_scores = {
            "ac_diversity": _ba_ac_diversity_score([a_story]) if a_story else 0.0,
            "specificity": _ba_story_specificity_score(a_story) if a_story else 0.0,
        }
        reasons: list[str] = []
        if a_scores["ac_diversity"] + 1e-9 < n_scores["ac_diversity"]:
            reasons.append("ac_diversity_below_native")
        if a_scores["specificity"] + 1e-9 < n_scores["specificity"]:
            reasons.append("story_specificity_below_native")
        out.append(
            {
                "slot": idx,
                "native_title": str(n_story.get("title") or ""),
                "af_title": str(a_story.get("title") or ""),
                "native_scores": n_scores,
                "af_scores": a_scores,
                "winner": "af" if sum(a_scores.values()) >= sum(n_scores.values()) else "native",
                "reasons": reasons,
            }
        )
    return out


def _ba_adapt_af_output(output: Any) -> tuple[list[dict[str, Any]], list[dict[str, Any]], bool]:
    if isinstance(output, list):
        return list(output), [], True
    if not isinstance(output, dict):
        return [], [], False
    stories = output.get("stories")
    if stories is None:
        return [], [], False
    if not isinstance(stories, list):
        return [], [], False
    derived_nfrs = output.get("derived_nfrs")
    if derived_nfrs is None:
        derived_nfrs_list: list[dict[str, Any]] = []
    elif isinstance(derived_nfrs, list):
        derived_nfrs_list = list(derived_nfrs)
    else:
        return [], [], False
    return list(stories), derived_nfrs_list, True


def _ba_story_schema_valid(stories: list[dict[str, Any]] | None) -> bool:
    required_keys = ("id", "title", "story", "journey", "persona", "flow", "ac")
    for story in list(stories or []):
        if not isinstance(story, dict):
            return False
        for key in required_keys:
            if key not in story:
                return False
        if not isinstance(story.get("flow"), list):
            return False
        if not isinstance(story.get("ac"), list):
            return False
    return True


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

def _is_missing_context_value(value: Any) -> bool:

    if value is None:

        return True

    if isinstance(value, str):

        return not value.strip()

    if isinstance(value, (list, tuple, set, dict)):

        return len(value) == 0

    return False


def _seq_count(value: Any) -> int:

    return len(value) if isinstance(value, (list, tuple)) else 0


def sanitize_context_pack_personas(
    context_pack: dict[str, Any],
    allowed_roles: list[str],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Force context_pack.key_personas to exactly match allowed_roles.

    Only called when allowed_roles is non-empty (i.e. the user selected roles).
    Returns the patched context_pack dict and a sanitize report.
    """
    if not context_pack or not allowed_roles:
        return dict(context_pack or {}), {
            "status": "skipped",
            "removed_unselected_personas": [],
            "added_missing_selected_roles": [],
            "final_personas": list((context_pack or {}).get("key_personas") or []),
            "final_count": len(list((context_pack or {}).get("key_personas") or [])),
        }

    cp = dict(context_pack)
    allowed = [str(r).strip() for r in allowed_roles if str(r).strip()]
    allowed_set = set(allowed)

    raw_personas = [str(p).strip() for p in list(cp.get("key_personas") or []) if str(p).strip()]
    removed = sorted(set(raw_personas) - allowed_set)
    added = sorted(allowed_set - set(raw_personas))

    cp["key_personas"] = allowed

    status = "pass" if not removed and not added else "repaired"
    return cp, {
        "status": status,
        "removed_unselected_personas": removed,
        "added_missing_selected_roles": added,
        "final_personas": allowed,
        "final_count": len(allowed),
    }


def ba_persona_coverage_gate(
    *,
    stories: list[dict[str, Any]] | None,
    allowed_roles: list[str],
    depth: str | None,
    max_stories: int | None,
) -> tuple[bool, dict[str, Any]]:
    """Check that story personas match allowed_roles.

    Strict mode (detailed depth + budget >= role count) requires every selected
    role to appear in at least one story.  Unexpected personas always fail.
    """
    allowed = [str(r).strip() for r in (allowed_roles or []) if str(r).strip()]
    if not allowed:
        return True, {"status": "pass", "allowed_role_count": 0, "strict": False}

    allowed_set = set(allowed)
    used = sorted({
        str(s.get("persona") or "").strip()
        for s in (stories or [])
        if str(s.get("persona") or "").strip()
    })
    used_set = set(used)
    unexpected = sorted(used_set - allowed_set)
    missing = sorted(allowed_set - used_set)

    strict = (
        str(depth or "").lower() == "detailed"
        and int(max_stories or 0) >= len(allowed)
    )
    ok = not unexpected and (not strict or not missing)

    return ok, {
        "status": "pass" if ok else "fail",
        "allowed_roles": allowed,
        "used_personas": used,
        "missing_personas": missing,
        "unexpected_personas": unexpected,
        "strict": strict,
        "allowed_role_count": len(allowed),
        "used_persona_count": len(used),
        "missing_persona_count": len(missing),
        "unexpected_persona_count": len(unexpected),
    }


def collect_required_flows(capabilities: list[dict[str, Any]] | None) -> list[str]:
    """Flatten selected_flows + custom_flows from all capability modules."""
    flows: list[str] = []
    for cap in (capabilities or []):
        if not isinstance(cap, dict):
            continue
        for flow in list(cap.get("selected_flows") or []) + list(cap.get("custom_flows") or []):
            clean = str(flow).strip()
            if clean and clean not in flows:
                flows.append(clean)
    return flows


def ba_flow_coverage_gate(
    *,
    stories: list[dict[str, Any]] | None,
    required_flows: list[str],
    depth: str | None,
) -> tuple[bool, dict[str, Any]]:
    """Check that every required flow appears in selected_flow_refs of at least one story.

    Coverage is measured at the story-set level — individual governance/audit
    stories may omit selected_flow_refs.  In detailed mode 100% coverage is
    required; otherwise >=80%.
    """
    required = [str(f).strip() for f in (required_flows or []) if str(f).strip()]
    if not required:
        return True, {"status": "pass", "required_flows": [], "coverage_ratio": 1.0, "strict": False}

    required_set = set(required)
    covered: set[str] = set()
    for story in (stories or []):
        for flow in list(story.get("selected_flow_refs") or []):
            clean = str(flow).strip()
            if clean:
                covered.add(clean)

    missing = sorted(required_set - covered)
    coverage_ratio = round(len(covered & required_set) / len(required_set), 4)

    strict = str(depth or "").lower() == "detailed"
    ok = not missing if strict else coverage_ratio >= 0.80

    return ok, {
        "status": "pass" if ok else "fail",
        "required_flows": required,
        "covered_flows": sorted(covered & required_set),
        "missing_flows": missing,
        "coverage_ratio": coverage_ratio,
        "strict": strict,
        "required_flow_count": len(required),
        "covered_flow_count": len(covered & required_set),
        "missing_flow_count": len(missing),
    }


def _effective_ba_story_budget(
    *,
    state: RunState,
    stories: list[dict[str, Any]] | None,
    ba_target: int | None = None,
) -> int:
    try:
        explicit = int(state.max_stories or 0)
    except Exception:
        explicit = 0

    if explicit > 0:
        return explicit

    depth = str(state.depth or "").strip().lower()
    story_count = len(list(stories or []))

    if depth == "detailed":
        return max(story_count, int(ba_target or 0), 12)

    return max(story_count, int(ba_target or 0), 8)


def _flow_tokens(text: str) -> set[str]:
    return {t for t in re.split(r"[^a-z0-9]+", str(text or "").lower()) if t and len(t) > 2}


def _build_ba_flow_capability_index(
    capabilities: list[dict[str, Any]] | None,
) -> dict[str, dict[str, Any]]:
    index: dict[str, dict[str, Any]] = {}
    for cap in list(capabilities or []):
        if not isinstance(cap, dict):
            continue
        cap_name = str(cap.get("label") or cap.get("module_id") or "").strip()
        cap_entities = [
            str(x).strip()
            for x in list(cap.get("entities") or [])
            if str(x).strip()
        ]
        cap_journey = str(cap.get("module_id") or "").strip() or "general_workflow"
        flows = [
            str(x).strip()
            for x in (list(cap.get("selected_flows") or []) + list(cap.get("custom_flows") or []))
            if str(x).strip()
        ]
        for flow in flows:
            if flow not in index:
                index[flow] = {
                    "capability_name": cap_name,
                    "entities": cap_entities,
                    "journey_hint": cap_journey,
                }
            else:
                existing = index[flow]
                if not existing.get("capability_name") and cap_name:
                    existing["capability_name"] = cap_name
                if not list(existing.get("entities") or []) and cap_entities:
                    existing["entities"] = cap_entities
    return index


def _story_text_blob_for_flow_match(story: dict[str, Any]) -> str:
    parts: list[str] = []
    for key in ("title", "story", "objective", "journey", "capability_name"):
        val = str(story.get(key) or "").strip()
        if val:
            parts.append(val)
    for key in ("flow", "ac", "tags", "selected_flow_refs"):
        for item in list(story.get(key) or []):
            text = str(item or "").strip()
            if text:
                parts.append(text)
    return " ".join(parts).lower()


def _repair_selected_flow_refs_and_metadata(
    *,
    stories: list[dict[str, Any]],
    capabilities: list[dict[str, Any]] | None,
    required_flows: list[str],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    required = [str(f).strip() for f in list(required_flows or []) if str(f).strip()]
    if not required:
        return list(stories or []), {
            "status": "skipped",
            "required_flow_count": 0,
            "patched_story_count": 0,
            "flows_added_count": 0,
            "capability_name_filled_count": 0,
            "entities_filled_count": 0,
            "missing_flows_after_repair": [],
        }

    flow_index = _build_ba_flow_capability_index(capabilities)
    required_tokens = {flow: _flow_tokens(flow) for flow in required}

    patched_story_count = 0
    flows_added_count = 0
    capability_name_filled_count = 0
    entities_filled_count = 0
    changes: list[dict[str, Any]] = []
    repaired: list[dict[str, Any]] = []

    covered: set[str] = set()
    for story in list(stories or []):
        for flow in list(story.get("selected_flow_refs") or []):
            clean = str(flow).strip()
            if clean:
                covered.add(clean)

    missing = [flow for flow in required if flow not in covered]

    for story in list(stories or []):
        item = dict(story or {})
        before_refs = [str(x).strip() for x in list(item.get("selected_flow_refs") or []) if str(x).strip()]
        refs = list(dict.fromkeys(before_refs))
        blob_tokens = _flow_tokens(_story_text_blob_for_flow_match(item))

        best_missing_flow = ""
        best_score = 0
        for flow in list(missing):
            overlap = len(blob_tokens & required_tokens.get(flow, set()))
            if overlap > best_score:
                best_score = overlap
                best_missing_flow = flow

        if best_missing_flow and best_missing_flow not in refs:
            refs.append(best_missing_flow)
            flows_added_count += 1
            missing = [flow for flow in missing if flow != best_missing_flow]

        if refs != before_refs:
            item["selected_flow_refs"] = refs

        if refs:
            flow_meta = flow_index.get(refs[0], {})
            cap_name = str(item.get("capability_name") or "").strip()
            if not cap_name and str(flow_meta.get("capability_name") or "").strip():
                item["capability_name"] = str(flow_meta.get("capability_name") or "").strip()
                capability_name_filled_count += 1

            entities = [str(x).strip() for x in list(item.get("entities") or []) if str(x).strip()]
            if not entities:
                meta_entities = [str(x).strip() for x in list(flow_meta.get("entities") or []) if str(x).strip()]
                if meta_entities:
                    item["entities"] = sorted(set(meta_entities))
                    entities_filled_count += 1

        if refs != before_refs:
            patched_story_count += 1
            changes.append(
                {
                    "story_id": item.get("id"),
                    "flow_refs_before": before_refs,
                    "flow_refs_after": refs,
                }
            )
        repaired.append(item)

    covered_after: set[str] = set()
    for story in repaired:
        for flow in list(story.get("selected_flow_refs") or []):
            clean = str(flow).strip()
            if clean:
                covered_after.add(clean)
    missing_after = [flow for flow in required if flow not in covered_after]

    return repaired, {
        "status": "pass" if not missing_after else "partial",
        "required_flow_count": len(required),
        "patched_story_count": patched_story_count,
        "flows_added_count": flows_added_count,
        "capability_name_filled_count": capability_name_filled_count,
        "entities_filled_count": entities_filled_count,
        "missing_flows_after_repair": missing_after,
        "changes": changes[:40],
    }


def _repair_generic_role_mentions(
    *,
    stories: list[dict[str, Any]],
    allowed_roles: list[str],
    domain_id: str,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    allowed = _dedupe_trimmed_roles(allowed_roles)
    if not allowed:
        return list(stories or []), {"status": "skipped", "repaired_count": 0, "changes": []}

    allowed_keys = {_role_key(role): role for role in allowed}
    generic_terms = sorted(set(GENERIC_ROLE_TERMS) | set(_GENERIC_NON_CANONICAL_ROLE_TERMS))
    repaired: list[dict[str, Any]] = []
    changes: list[dict[str, Any]] = []

    for story in list(stories or []):
        item = dict(story or {})
        old_persona = str(item.get("persona") or "").strip()
        persona_key = _role_key(old_persona)
        current_persona = allowed_keys.get(persona_key, "")

        flow_hint = ""
        flow_refs = [str(x).strip() for x in list(item.get("selected_flow_refs") or []) if str(x).strip()]
        if flow_refs:
            flow_hint = flow_refs[0]
        if not flow_hint:
            flow_hint = str(item.get("title") or item.get("objective") or "").strip()
        journey = str(item.get("journey") or "").strip()

        if not current_persona:
            resolved = choose_allowed_persona_for_flow(
                domain=_normalize_domain_alias(domain_id),
                flow=flow_hint,
                journey=journey,
                allowed_roles=allowed,
                journey_persona_map=None,
            )
            if resolved:
                current_persona = resolved

        if current_persona and current_persona != old_persona:
            item["persona"] = current_persona
            item["story"] = _replace_story_as_a_persona(str(item.get("story") or ""), current_persona)
            title_before = str(item.get("title") or "")
            if old_persona and title_before.startswith(old_persona):
                item["title"] = title_before.replace(old_persona, current_persona, 1)
            changes.append(
                {
                    "story_id": item.get("id"),
                    "change": "persona_repaired",
                    "from": old_persona,
                    "to": current_persona,
                }
            )

        actor = str(item.get("persona") or current_persona or "").strip()
        if actor:
            flow_updates: list[str] = []
            ac_updates: list[str] = []
            for line in list(item.get("flow") or []):
                line_text = str(line or "")
                for term in generic_terms:
                    for verb in _ACTOR_VERBS:
                        pattern = rf"\b{re.escape(term)}\b\s+{re.escape(verb)}\b"
                        line_text = re.sub(pattern, f"{actor} {verb}", line_text, flags=re.IGNORECASE)
                flow_updates.append(line_text)
            for line in list(item.get("ac") or []):
                line_text = str(line or "")
                for term in generic_terms:
                    for verb in _ACTOR_VERBS:
                        pattern = rf"\b{re.escape(term)}\b\s+{re.escape(verb)}\b"
                        line_text = re.sub(pattern, f"{actor} {verb}", line_text, flags=re.IGNORECASE)
                ac_updates.append(line_text)
            item["flow"] = flow_updates
            item["ac"] = ac_updates

        repaired.append(item)

    return repaired, {
        "status": "pass",
        "repaired_count": len(changes),
        "changes": changes[:40],
    }


def _build_ba_multipurpose_pairings(
    *,
    missing_personas: list[str],
    missing_flows: list[str],
    domain_id: str,
) -> list[dict[str, Any]]:
    personas = [str(p).strip() for p in list(missing_personas or []) if str(p).strip()]
    flows = [str(f).strip() for f in list(missing_flows or []) if str(f).strip()]
    if not personas:
        return []

    pairings: list[dict[str, Any]] = [{"persona": persona, "flows": []} for persona in personas]
    by_persona: dict[str, list[str]] = {persona: [] for persona in personas}
    for flow in flows:
        resolved = choose_allowed_persona_for_flow(
            domain=_normalize_domain_alias(domain_id),
            flow=flow,
            journey="",
            allowed_roles=personas,
            journey_persona_map=None,
        )
        target = resolved if resolved in by_persona else personas[0]
        by_persona[target].append(flow)

    for pairing in pairings:
        persona = str(pairing.get("persona") or "")
        pairing["flows"] = list(by_persona.get(persona) or [])[:2]

    remaining = [flow for flow in flows if flow not in {f for p in pairings for f in list(p.get("flows") or [])}]
    idx = 0
    while remaining and pairings:
        flow = remaining.pop(0)
        target = pairings[idx % len(pairings)]
        current = list(target.get("flows") or [])
        if flow not in current and len(current) < 2:
            current.append(flow)
            target["flows"] = current
        idx += 1

    return pairings


def _add_multipurpose_governance_stories(
    *,
    stories: list[dict[str, Any]],
    missing_personas: list[str],
    missing_flows: list[str],
    repair_story_cap: int,
    domain_id: str,
    allowed_roles: list[str],
    capabilities: list[dict[str, Any]] | None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    base_stories = list(stories or [])
    budget_remaining = max(0, int(repair_story_cap) - len(base_stories))
    if budget_remaining <= 0 or not missing_personas:
        return base_stories, {
            "status": "skipped",
            "repair_story_cap": int(repair_story_cap),
            "budget_remaining": budget_remaining,
            "added_count": 0,
            "pairings": [],
        }

    flow_index = _build_ba_flow_capability_index(capabilities)
    pairings = _build_ba_multipurpose_pairings(
        missing_personas=missing_personas,
        missing_flows=missing_flows,
        domain_id=domain_id,
    )

    added: list[dict[str, Any]] = []
    new_stories = list(base_stories)
    for pairing in pairings:
        if len(added) >= budget_remaining:
            break
        persona = str(pairing.get("persona") or "").strip()
        flow_bundle = [str(x).strip() for x in list(pairing.get("flows") or []) if str(x).strip()]
        primary_flow = flow_bundle[0] if flow_bundle else ""
        journey_hint = "general_workflow"
        capability_name = ""
        entity_set: set[str] = set()
        if primary_flow:
            meta = dict(flow_index.get(primary_flow) or {})
            journey_hint = str(meta.get("journey_hint") or "general_workflow").strip() or "general_workflow"
            capability_name = str(meta.get("capability_name") or "").strip()
        for flow in flow_bundle:
            meta = dict(flow_index.get(flow) or {})
            for entity in list(meta.get("entities") or []):
                clean = str(entity).strip()
                if clean:
                    entity_set.add(clean)
            if not capability_name and str(meta.get("capability_name") or "").strip():
                capability_name = str(meta.get("capability_name") or "").strip()

        synthetic = add_missing_persona_story(
            persona=persona,
            domain=domain_id,
            journey=journey_hint,
            flow=primary_flow or journey_hint,
            allowed_roles=allowed_roles,
        )
        synthetic_refs = list(dict.fromkeys([str(x).strip() for x in (flow_bundle or [primary_flow]) if str(x).strip()]))
        if synthetic_refs:
            synthetic["selected_flow_refs"] = synthetic_refs
        if capability_name:
            synthetic["capability_name"] = capability_name
        if entity_set:
            synthetic["entities"] = sorted(entity_set)
        tags = [str(x).strip() for x in list(synthetic.get("tags") or []) if str(x).strip()]
        if "flow_coverage_repair" not in tags:
            tags.append("flow_coverage_repair")
        synthetic["tags"] = sorted(set(tags))

        new_stories.append(synthetic)
        added.append(
            {
                "story_id": synthetic.get("id"),
                "persona": persona,
                "flow_bundle": synthetic_refs,
                "capability_name": capability_name,
            }
        )

    return new_stories, {
        "status": "pass" if added else "skipped",
        "repair_story_cap": int(repair_story_cap),
        "budget_remaining": budget_remaining,
        "added_count": len(added),
        "added": added,
        "pairings": pairings,
    }


def _context_pack_debug_summary(context_pack: dict[str, Any] | None) -> dict[str, Any]:

    cp = dict(context_pack or {})

    return {

        "context_pack_domain": cp.get("domain"),

        "context_pack_keys": sorted(cp.keys()),

        "main_goals_count": _seq_count(cp.get("main_goals")),

        "key_personas_count": _seq_count(cp.get("key_personas")),

        "core_journeys_count": _seq_count(cp.get("core_journeys")),

        "risks_count": _seq_count(cp.get("risks")),

        "assumptions_count": _seq_count(cp.get("assumptions")),

        "rag_hit_ids_count": _seq_count(cp.get("rag_hit_ids")),

        "rag_hit_titles_count": _seq_count(cp.get("rag_hit_titles")),

        "rag_manifest_hash_present": bool(cp.get("rag_manifest_hash")),

    }


def _repair_context_pack_from_native(

    *,

    preferred: dict[str, Any] | None,

    fallback: dict[str, Any] | None,

    pinned_rag_manifest_hash: str | None,

) -> tuple[dict[str, Any], list[str]]:

    repaired = dict(preferred or {})

    native = dict(fallback or {})

    filled_fields: list[str] = []

    required_fields = (

        "domain",

        "main_goals",

        "key_personas",

        "core_journeys",

        "risks",

        "assumptions",

        "rag_hit_ids",

        "rag_hit_titles",

        "version",

    )

    for field in required_fields:

        if _is_missing_context_value(repaired.get(field)) and not _is_missing_context_value(native.get(field)):

            repaired[field] = copy.deepcopy(native.get(field))

            filled_fields.append(field)

    if _is_missing_context_value(repaired.get("rag_manifest_hash")):

        if not _is_missing_context_value(native.get("rag_manifest_hash")):

            repaired["rag_manifest_hash"] = native.get("rag_manifest_hash")

            filled_fields.append("rag_manifest_hash")

        elif not _is_missing_context_value(pinned_rag_manifest_hash):

            repaired["rag_manifest_hash"] = pinned_rag_manifest_hash

            filled_fields.append("rag_manifest_hash")

    return repaired, filled_fields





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


def _extract_official_quality_score(quality_report: dict[str, Any] | None) -> float:
    gs = (quality_report or {}).get("global_summary") or {}
    official = gs.get("official_quality_score")
    if official is not None:
        try:
            return round(float(official), 6)
        except Exception:
            pass
    avg_invest = float(gs.get("avg_invest") or 0.0)
    avg_iso = float(gs.get("avg_iso") or 0.0)
    return round(float(_normalize_quality_score_0_1(avg_invest + avg_iso) or 0.0), 6)


def _story_metadata_score(stories: list[dict[str, Any]]) -> float:
    if not stories:
        return 1.0

    total = len(stories)
    score = 0.0
    for s in stories:
        points = 0
        if str(s.get("capability_name") or "").strip():
            points += 1
        if list(s.get("selected_flow_refs") or []):
            points += 1
        if list(s.get("evidence_ids") or []):
            points += 1

        trace = dict(s.get("trace_hints") or {})
        if list(trace.get("api_hints") or []):
            points += 1
        if list(trace.get("screen_hints") or []):
            points += 1
        if list(trace.get("entity_hints") or []):
            points += 1

        score += points / 6.0

    return round(score / total, 6)


def _story_fail_count_from_quality(quality_report: dict[str, Any] | None) -> int:
    count = 0
    for sq in list((quality_report or {}).get("story_scores") or []):
        status = str((sq or {}).get("status") or "").strip().lower()
        blocker = bool((sq or {}).get("blocker"))
        if status == "fail" or blocker:
            count += 1
    return count


def _should_route_to_gap_apply(
    *,
    gaps_count: int,
    high_gap_count: int,
    story_fail_count: int,
    governance_high_count: int = 0,
) -> bool:
    return bool(
        gaps_count > 0
        or high_gap_count > 0
        or story_fail_count > 0
        or governance_high_count > 0
    )


def _has_gap_work(
    *,
    gap_report: dict[str, Any] | None,
    quality_report: dict[str, Any] | None,
) -> bool:
    coverage = ((gap_report or {}).get("coverage") or {})
    gaps = list(coverage.get("gaps") or [])
    if gaps:
        return True
    return _story_fail_count_from_quality(quality_report) > 0


QUALITY_DIP_TOLERANCE_WHEN_CLOSING_ALL_GAPS = -0.025
MIN_METADATA_DELTA_WHEN_CLOSING_ALL_GAPS = 0.0


def _evaluate_gap_patch(
    *,
    pre_quality: dict[str, Any] | None,
    post_quality: dict[str, Any] | None,
    pre_gap_report: dict[str, Any] | None,
    post_gap_report: dict[str, Any] | None,
    pre_stories: list[dict[str, Any]] | None = None,
    post_stories: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    pre_score = _extract_official_quality_score(pre_quality)
    post_score = _extract_official_quality_score(post_quality)
    pre_gaps = _gaps_count_from_report(pre_gap_report)
    post_gaps = _gaps_count_from_report(post_gap_report)
    post_high = _high_severity_gap_count(post_gap_report)
    delta = round(float(post_score) - float(pre_score), 6)
    pre_meta = _story_metadata_score(list(pre_stories or []))
    post_meta = _story_metadata_score(list(post_stories or []))
    metadata_delta = round(post_meta - pre_meta, 6)
    rejected: list[str] = []

    if delta < -0.02:
        rejected.append(f"quality_regression:{delta}")
    if post_gaps > pre_gaps:
        rejected.append("gap_count_increased")
    if post_high > 0:
        rejected.append("remaining_high_severity_gaps")
    if metadata_delta < -0.05:
        rejected.append(f"metadata_regression:{metadata_delta}")
    if pre_gaps > 0 and post_gaps >= pre_gaps and delta <= 0:
        rejected.append("gap_patch_no_effect")

    closed_all_gaps = bool(pre_gaps > 0 and post_gaps == 0)
    quality_dip_within_tolerance = bool(delta >= QUALITY_DIP_TOLERANCE_WHEN_CLOSING_ALL_GAPS)
    metadata_safe_for_tolerance = bool(metadata_delta >= MIN_METADATA_DELTA_WHEN_CLOSING_ALL_GAPS)
    quality_dip_tolerance_applied = False
    if closed_all_gaps and quality_dip_within_tolerance and metadata_safe_for_tolerance and post_high == 0:
        before = len(rejected)
        rejected = [r for r in rejected if not str(r).startswith("quality_regression:")]
        quality_dip_tolerance_applied = len(rejected) != before
    patch_accepted = len(rejected) == 0

    return {
        "patch_accepted": patch_accepted,
        "previous_quality_score": pre_score,
        "new_quality_score": post_score,
        "quality_delta": delta,
        "previous_gaps_count": pre_gaps,
        "new_gaps_count": post_gaps,
        "remaining_high_gaps": post_high,
        "pre_metadata_score": pre_meta,
        "post_metadata_score": post_meta,
        "metadata_delta": metadata_delta,
        "closed_all_gaps": closed_all_gaps,
        "quality_dip_tolerance_applied": quality_dip_tolerance_applied,
        "quality_dip_within_tolerance": quality_dip_within_tolerance,
        "metadata_safe_for_tolerance": metadata_safe_for_tolerance,
        "rejected_reasons": rejected,
    }


def _build_validate_reason_summary(
    *,
    quality_report: dict[str, Any] | None,
    gap_report: dict[str, Any] | None,
    quality_delta: float | None,
) -> dict[str, Any]:
    story_scores = list((quality_report or {}).get("story_scores") or [])
    reason_counts: dict[str, int] = {}
    fail_count = 0
    warn_count = 0

    for sq in story_scores:
        status = _norm_validate_status(str((sq or {}).get("status") or ""))
        if status == "fail":
            fail_count += 1
        elif status == "warn":
            warn_count += 1

        for reason in list((sq or {}).get("reasons") or []):
            code = str((reason or {}).get("code") or "").strip()
            if not code:
                continue
            reason_counts[code] = int(reason_counts.get(code, 0)) + 1

    top_reason_codes = [
        {"code": code, "count": count}
        for code, count in sorted(reason_counts.items(), key=lambda item: (-item[1], item[0].lower()))[:8]
    ]

    repair_advice = dict((quality_report or {}).get("repair_advice") or {})
    _story_fix_count = len(list(repair_advice.get("story_fix_plan") or []))
    _gap_fix_count = len(list(repair_advice.get("gap_fix_plan") or []))
    score = _extract_official_quality_score(quality_report)
    semantic_reason_codes = {
        "persona_objective_role_drift",
        "persona_flow_role_drift",
        "persona_subject_domain_drift",
    }
    semantic_drift_count = sum(int(reason_counts.get(code) or 0) for code in semantic_reason_codes)
    return {
        "story_fail_count": fail_count,
        "story_warn_count": warn_count,
        "top_reason_codes": top_reason_codes,
        "repair_advice_count": int(_story_fix_count + _gap_fix_count),
        "official_quality_score": score,
        "quality_delta": (round(float(quality_delta), 6) if quality_delta is not None else None),
        "high_gap_count": _high_severity_gap_count(gap_report),
        "semantic_drift_count": int(semantic_drift_count),
    }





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


def _score_semantics_payload() -> dict[str, str]:
    return {
        "official_quality_score": "base_deterministic_story_quality",
        "coverage_adjusted_score": "base_score_adjusted_by_gap/severity logic",
        "legacy_quality_score_alias": "coverage_adjusted_score",
    }





def _gaps_count_from_report(gap_report: dict[str, Any] | None) -> int:

    return len((((gap_report or {}).get("coverage") or {}).get("gaps") or []))





def _quality_thresholds_met(quality_report: dict[str, Any] | None) -> bool:

    gs = (quality_report or {}).get("global_summary") or {}

    return bool(gs.get("thresholds_met")) and str(gs.get("status") or "").lower() == "pass"





def _append_warning(state: RunState, warning: str) -> RunState:

    if warning in (state.run_warnings or []):

        return state

    return state.model_copy(update={"run_warnings": [*(state.run_warnings or []), warning]})


_FALLBACK_CANONICAL_ROLES: set[str] = {
    "Patient",
    "Doctor",
    "Nurse",
    "Receptionist",
    "Lab Technician",
    "Pharmacist",
    "Billing Officer",
    "Hospital Admin",
}

_GENERIC_NON_CANONICAL_ROLE_TERMS: set[str] = {
    "Caregiver",
    "Admin",
    "Clerk",
    "Staff",
    "Medical Staff",
}

GENERIC_ROLE_TERMS: set[str] = {
    "User",
    "Admin",
    "Staff",
    "Agent",
    "Officer",
    "Loan Officer",
    "Compliance Officer",
    "Auditor",
    "Clerk",
}

_ACTOR_VERBS: tuple[str, ...] = (
    "logs",
    "accesses",
    "enters",
    "selects",
    "confirms",
    "reviews",
    "submits",
    "updates",
    "performs",
)


DOMAIN_ROLE_FLOW_FORBIDDEN: dict[str, dict[str, set[str]]] = {
    "finance": {
        "Customer": {
            "loan approval",
            "approve loan",
            "collateral verification",
            "risk score calculation",
            "credit history review",
            "credit officer recommendation",
            "maker-checker payment approval",
            "failed transaction reversal",
            "account status update",
            "cash withdrawal processing",
            "cash deposit processing",
            "installment payment posting",
            "loan disbursement posting",
            "disbursement approval",
            "account restriction",
            "compliance officer decision",
            "regulatory report preparation",
        },
        "Internal Auditor": {
            "loan approval",
            "disbursement approval",
            "cash deposit processing",
            "cash withdrawal processing",
            "account status update",
            "collateral verification",
            "maker-checker payment approval",
        },
        "Compliance Officer": {
            "cash deposit processing",
            "cash withdrawal processing",
            "loan disbursement posting",
            "account opening",
        },
        "Finance Admin": {
            "loan approval",
            "cash deposit processing",
            "cash withdrawal processing",
            "credit assessment",
            "collateral verification",
        },
    },
    "ecommerce": {
        "Customer": {
            "product approval",
            "product rejection",
            "product delisting",
            "product stock update",
            "product category assignment",
            "catalog quality review",
            "seller product listing creation",
            "courier assignment",
            "dispatch confirmation",
            "delivery attempt logging",
            "delivery exception escalation",
            "handover to courier",
            "proof of delivery upload",
            "inventory reservation",
            "inventory release",
            "stock reconciliation",
            "order picking assignment",
            "item picking confirmation",
            "packing verification",
            "shipment label generation",
            "refund approval",
            "refund posting",
            "returned item inspection",
            "return closure",
            "seller payout approval",
            "seller payout calculation",
            "commission deduction",
            "settlement adjustment",
            "payout hold due to dispute",
            "tax invoice generation",
            "seller balance inquiry",
            "fraud risk scoring",
            "suspicious order flagging",
            "manual fraud review",
            "payment capture",
            "payment authorization",
            "payment gateway configuration",
            "role-based access control",
            "seller account administration",
            "promotion configuration",
            "shipping zone configuration",
            "platform performance dashboard",
            "operational reporting",
        },
        "Seller": {
            "refund approval",
            "refund posting",
            "seller payout approval",
            "payment capture",
            "manual fraud review",
            "fraud risk scoring",
            "payment gateway configuration",
            "role-based access control",
            "warehouse picking",
            "order picking assignment",
            "stock reconciliation",
        },
        "Warehouse Operator": {
            "refund approval",
            "refund posting",
            "payment capture",
            "payment authorization",
            "manual fraud review",
            "seller payout approval",
            "promotion configuration",
            "payment gateway configuration",
            "support ticket closure",
        },
        "Delivery Coordinator": {
            "refund approval",
            "refund posting",
            "payment capture",
            "product approval",
            "product delisting",
            "seller payout approval",
            "manual fraud review",
        },
        "Support Agent": {
            "refund posting",
            "seller payout approval",
            "payment capture",
            "payment gateway configuration",
            "product approval",
            "product delisting",
            "order picking assignment",
            "stock reconciliation",
        },
        "Payment Officer": {
            "product approval",
            "product delisting",
            "order picking assignment",
            "item picking confirmation",
            "packing verification",
            "support ticket closure",
            "manual fraud review",
            "catalog quality review",
        },
        "Fraud Analyst": {
            "order placement",
            "add item to cart",
            "product approval",
            "product stock update",
            "refund posting",
            "seller payout approval",
            "payment gateway configuration",
            "warehouse picking",
        },
        "Catalog Manager": {
            "refund approval",
            "refund posting",
            "payment capture",
            "seller payout approval",
            "order picking assignment",
            "manual fraud review",
            "payment gateway configuration",
            "role-based access control",
        },
        "E-commerce Admin": {
            "add item to cart",
            "order placement",
            "order picking assignment",
            "item picking confirmation",
            "packing verification",
            "payment capture",
            "refund posting",
        },
    },
}

DOMAIN_JOURNEY_REMAP: dict[str, dict[str, str]] = {
    "finance": {
        "patient_onboarding": "customer_onboarding_kyc",
        "appointment_management": "relationship_meeting_management",
    },
    "ecommerce": {
        "lab_management": "warehouse_operations",
        "transaction_processing": "payment_and_settlement",
        "reporting_analytics": "administration_audit",
        "browsing": "customer_shopping",
        "checkout": "cart_checkout",
        "postpurchase": "postpurchase_returns_delivery",
        "identity_and_access_management": "administration_access_control",
    },
}

ECOMMERCE_FLOW_OWNER_MAP: dict[str, str] = {
    "seller product listing creation": "Seller",
    "product image upload": "Seller",
    "product price update": "Seller",
    "product stock update": "Seller",
    "product category assignment": "Catalog Manager",
    "catalog quality review": "Catalog Manager",
    "product approval": "Catalog Manager",
    "product rejection": "Catalog Manager",
    "product rejection with reason": "Catalog Manager",
    "product delisting": "Catalog Manager",
    "customer registration": "Customer",
    "customer login": "Customer",
    "profile update": "Customer",
    "address book management": "Customer",
    "product browsing": "Customer",
    "product search": "Customer",
    "product filtering": "Customer",
    "product detail viewing": "Customer",
    "wishlist management": "Customer",
    "add item to cart": "Customer",
    "remove item from cart": "Customer",
    "cart quantity update": "Customer",
    "coupon application": "Customer",
    "shipping option selection": "Customer",
    "checkout validation": "Customer",
    "order placement": "Customer",
    "order confirmation generation": "Customer",
    "payment method selection": "Payment Officer",
    "payment authorization": "Payment Officer",
    "payment capture": "Payment Officer",
    "payment failure handling": "Payment Officer",
    "payment receipt generation": "Payment Officer",
    "refund eligibility validation": "Payment Officer",
    "refund approval": "Payment Officer",
    "refund posting": "Payment Officer",
    "seller payout approval": "Payment Officer",
    "seller payout calculation": "Payment Officer",
    "commission deduction": "Payment Officer",
    "settlement statement generation": "Payment Officer",
    "settlement adjustment": "Payment Officer",
    "tax invoice generation": "Payment Officer",
    "seller balance inquiry": "Seller",
    "fraud risk scoring": "Fraud Analyst",
    "suspicious order flagging": "Fraud Analyst",
    "manual fraud review": "Fraud Analyst",
    "order picking assignment": "Warehouse Operator",
    "item picking confirmation": "Warehouse Operator",
    "packing verification": "Warehouse Operator",
    "shipment label generation": "Warehouse Operator",
    "inventory reservation": "Warehouse Operator",
    "inventory release on cancellation": "Warehouse Operator",
    "stock reconciliation": "Warehouse Operator",
    "handover to courier": "Delivery Coordinator",
    "courier assignment": "Delivery Coordinator",
    "dispatch confirmation": "Delivery Coordinator",
    "delivery status update": "Delivery Coordinator",
    "delivery attempt logging": "Delivery Coordinator",
    "failed delivery handling": "Delivery Coordinator",
    "customer delivery notification": "Delivery Coordinator",
    "proof of delivery upload": "Delivery Coordinator",
    "delivery exception escalation": "Delivery Coordinator",
    "return request submission": "Customer",
    "return reason capture": "Customer",
    "return pickup scheduling": "Delivery Coordinator",
    "returned item inspection": "Warehouse Operator",
    "return eligibility review": "Support Agent",
    "replacement request processing": "Support Agent",
    "return closure": "Support Agent",
    "support ticket creation": "Customer",
    "order dispute logging": "Support Agent",
    "refund dispute escalation": "Support Agent",
    "seller dispute response": "Seller",
    "customer complaint response": "Support Agent",
    "support sla tracking": "Support Agent",
    "ticket closure": "Support Agent",
    "customer satisfaction capture": "Customer",
    "role-based access control": "E-commerce Admin",
    "seller account administration": "E-commerce Admin",
    "category administration": "E-commerce Admin",
    "promotion configuration": "E-commerce Admin",
    "shipping zone configuration": "E-commerce Admin",
    "payment gateway configuration": "E-commerce Admin",
    "audit log review": "E-commerce Admin",
    "platform performance dashboard": "E-commerce Admin",
    "operational reporting": "E-commerce Admin",
}

ACTION_VERBS: tuple[str, ...] = (
    "accesses",
    "logs",
    "navigates",
    "selects",
    "updates",
    "reviews",
    "approves",
    "rejects",
    "uploads",
    "assigns",
    "confirms",
    "submits",
    "performs",
    "generates",
    "closes",
    "posts",
    "captures",
    "edits",
    "configures",
)


def _role_key(value: str) -> str:
    return " ".join(str(value or "").strip().lower().split())


def _dedupe_trimmed_roles(values: list[str] | tuple[str, ...] | set[str] | None) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for value in list(values or []):
        role = str(value or "").strip()
        if not role:
            continue
        key = _role_key(role)
        if key in seen:
            continue
        seen.add(key)
        out.append(" ".join(role.split()))
    return out


def _normalize_role_list(roles: Any) -> list[str]:
    return _dedupe_trimmed_roles(list(roles or []) if isinstance(roles, list) else [])


def _resolve_user_allowed_roles(state: RunState) -> list[str]:
    """Resolve user-authoritative roles with strict precedence."""
    rich_roles = _dedupe_trimmed_roles(getattr(state, "rich_roles", None))
    if rich_roles:
        return rich_roles

    brief_roles = _dedupe_trimmed_roles((state.brief or {}).get("roles") if isinstance(state.brief, dict) else None)
    if brief_roles:
        return brief_roles

    allowed_roles = _dedupe_trimmed_roles(getattr(state, "allowed_roles", None))
    if allowed_roles:
        return allowed_roles

    role_state = getattr(state, "role_state", None)
    canonical_roles = _dedupe_trimmed_roles(getattr(role_state, "canonical_roles", None))
    if canonical_roles:
        return canonical_roles

    return []


def _resolve_story_allowed_roles(state: RunState) -> list[str]:
    resolved = _resolve_user_allowed_roles(state)
    if resolved:
        return resolved
    return sorted(_FALLBACK_CANONICAL_ROLES)


def _preserve_user_roles_in_role_state(state: RunState) -> RunState:
    allowed_roles = _resolve_user_allowed_roles(state)
    if not allowed_roles:
        return state

    role_state = getattr(state, "role_state", None)
    if role_state is None:
        return state.model_copy(update={"allowed_roles": allowed_roles, "rich_roles": allowed_roles})

    requested_roles = _dedupe_trimmed_roles(getattr(role_state, "requested_roles", None) or allowed_roles)
    updated_role_state = role_state.model_copy(
        update={
            "canonical_roles": allowed_roles,
            "requested_roles": requested_roles,
            "source": "brief",
            "alias_map_used": {},
        }
    )
    return state.model_copy(
        update={
            "role_state": updated_role_state,
            "allowed_roles": allowed_roles,
            "rich_roles": allowed_roles,
        }
    )


def _contains_role_as_phrase(text: str, role: str) -> bool:
    if not text or not role:
        return False
    pattern = rf"\b{re.escape(role)}\b"
    return re.search(pattern, text, flags=re.IGNORECASE) is not None


def _contains_actor_phrase(text: str, role: str) -> bool:
    if not text or not role:
        return False
    for verb in _ACTOR_VERBS:
        pattern = rf"\b{re.escape(role)}\b\s+{re.escape(verb)}\b"
        if re.search(pattern, text, flags=re.IGNORECASE):
            return True
    return False


def build_story_role_consistency_report(
    stories: list[dict[str, Any]] | None,
    allowed_roles: list[str] | None,
) -> dict[str, Any]:
    story_list = list(stories or [])
    allowed = _dedupe_trimmed_roles(allowed_roles or [])
    if not allowed:
        allowed = sorted(_FALLBACK_CANONICAL_ROLES)
    allowed_set = set(allowed)
    allowed_casefold = {r.casefold() for r in allowed}

    generic_terms = sorted(_GENERIC_NON_CANONICAL_ROLE_TERMS)
    all_terms = list(allowed) + generic_terms
    issues: list[dict[str, Any]] = []

    for story in story_list:
        persona = str(story.get("persona") or "").strip()
        title = str(story.get("title") or "")
        objective = str(story.get("objective") or "")
        story_text = str(story.get("story") or "")
        tags = " ".join(str(t) for t in list(story.get("tags") or []))
        flow = " ".join(str(f) for f in list(story.get("flow") or []))
        ac = " ".join(str(a) for a in list(story.get("ac") or []))
        combined = " ".join([title, objective, story_text, tags, flow, ac])
        flow_ac = " ".join([flow, ac])

        persona_invalid = bool(persona) and persona.casefold() not in allowed_casefold

        mentioned_roles = sorted(
            role for role in all_terms if _contains_role_as_phrase(combined, role)
        )

        # If an allowed canonical phrase exists (e.g. "Hospital Admin"),
        # don't also treat its suffix generic role ("Admin") as non-canonical.
        non_canonical: list[str] = []
        for role in mentioned_roles:
            if role in allowed_set:
                continue
            suppressed = False
            for allowed_role in allowed:
                if role.casefold() in allowed_role.casefold().split():
                    if _contains_role_as_phrase(combined, allowed_role):
                        suppressed = True
                        break
            if not suppressed:
                non_canonical.append(role)

        flow_actor_mismatches: list[str] = []
        for role in allowed:
            if role.casefold() == persona.casefold():
                continue
            if _contains_actor_phrase(flow_ac, role):
                flow_actor_mismatches.append(role)

        if persona_invalid or non_canonical or flow_actor_mismatches:
            issues.append({
                "story_id": story.get("id"),
                "title": title,
                "persona": persona,
                "persona_not_in_allowed_roles": persona_invalid,
                "non_canonical_role_mentions": non_canonical,
                "flow_actor_mismatches": sorted(set(flow_actor_mismatches)),
                "severity": "warn",
            })

    return {
        "summary": {
            "status": "pass" if not issues else "warn",
            "story_count": len(story_list),
            "issue_count": len(issues),
            "allowed_roles": allowed,
        },
        "issues": issues[:20],
    }


def _extract_story_role_text(story: dict[str, Any]) -> str:
    parts: list[str] = []
    for key in ["title", "story", "objective", "business_value"]:
        text = str(story.get(key) or "").strip()
        if text:
            parts.append(text)
    for key in ["flow", "ac", "tags", "preconditions", "postconditions"]:
        for item in list(story.get(key) or []):
            text = str(item or "").strip()
            if text:
                parts.append(text)
    return "\n".join(parts)


_STORY_AS_A_RE = re.compile(r"^As an?\s+([^,]+),", re.IGNORECASE)


def _normalize_domain_alias(domain_id: str) -> str:
    domain = str(domain_id or "").strip().lower()
    if domain in {"e-commerce", "e_commerce", "commerce"}:
        return "ecommerce"
    return domain


def _replace_story_as_a_persona(story_text: str, new_persona: str) -> str:
    text = str(story_text or "").strip()
    if not text:
        return text
    article = "an" if new_persona[:1].lower() in {"a", "e", "i", "o", "u"} else "a"
    if _STORY_AS_A_RE.match(text):
        return _STORY_AS_A_RE.sub(f"As {article} {new_persona},", text, count=1)
    return f"As {article} {new_persona}, {text}"


def _repair_ecommerce_role_flow_ownership(
    stories: list[dict[str, Any]] | None,
    domain_id: str,
    allowed_roles: list[str],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    domain = _normalize_domain_alias(domain_id)
    if domain != "ecommerce":
        return list(stories or []), {"domain": domain, "repaired_count": 0, "repairs": []}

    allowed_keys = {_role_key(role): role for role in _dedupe_trimmed_roles(allowed_roles)}
    repaired: list[dict[str, Any]] = []
    repairs: list[dict[str, Any]] = []

    for story in list(stories or []):
        item = dict(story or {})
        old_persona = str(item.get("persona") or "").strip()
        text = _extract_story_role_text(item).lower()

        matched_flow = ""
        new_persona = ""
        for phrase, owner in sorted(ECOMMERCE_FLOW_OWNER_MAP.items(), key=lambda kv: len(kv[0]), reverse=True):
            if phrase in text:
                matched_flow = phrase
                new_persona = owner
                break

        owner_key = _role_key(new_persona)
        if new_persona and owner_key in allowed_keys and new_persona != old_persona:
            canonical_owner = allowed_keys.get(owner_key, new_persona)
            item["persona"] = canonical_owner
            item["story"] = _replace_story_as_a_persona(str(item.get("story") or ""), canonical_owner)

            old_title = str(item.get("title") or "")
            if old_persona and old_title.startswith(old_persona):
                item["title"] = old_title.replace(old_persona, canonical_owner, 1)

            tags = list(item.get("tags") or [])
            clean_tags = [tag for tag in tags if _role_key(str(tag)) != _role_key(old_persona)]
            if canonical_owner not in clean_tags:
                clean_tags.append(canonical_owner)
            item["tags"] = clean_tags

            repairs.append(
                {
                    "story_id": item.get("id"),
                    "title_before": old_title,
                    "title_after": str(item.get("title") or ""),
                    "old_persona": old_persona,
                    "new_persona": canonical_owner,
                    "matched_flow": matched_flow,
                    "reason": "ecommerce_flow_owner_map",
                }
            )

        repaired.append(item)

    return repaired, {"domain": "ecommerce", "repaired_count": len(repairs), "repairs": repairs[:40]}


def _build_ba_persona_coverage_report(
    stories: list[dict[str, Any]] | None,
    allowed_roles: list[str],
) -> dict[str, Any]:
    allowed = _dedupe_trimmed_roles(allowed_roles)
    used = sorted(
        {
            str(story.get("persona") or "").strip()
            for story in list(stories or [])
            if str(story.get("persona") or "").strip()
        }
    )

    allowed_keys = {_role_key(role): role for role in allowed}
    used_keys = {_role_key(role): role for role in used}
    missing = [display for key, display in allowed_keys.items() if key not in used_keys]
    unexpected = [display for key, display in used_keys.items() if key not in allowed_keys]

    return {
        "summary": {
            "allowed_role_count": len(allowed),
            "used_persona_count": len(used),
            "missing_persona_count": len(missing),
            "unexpected_persona_count": len(unexpected),
            "status": "pass" if not missing and not unexpected else "warn",
        },
        "allowed_roles": allowed,
        "used_personas": used,
        "missing_personas": missing,
        "unexpected_personas": unexpected,
    }


def _ba_persona_coverage_report(
    stories: list[dict[str, Any]] | None,
    allowed_roles: list[str],
) -> dict[str, Any]:
    """Backward-compatible alias used by existing tests/tooling."""
    return _build_ba_persona_coverage_report(stories, allowed_roles)


def _build_ba_actor_mismatch_report(
    stories: list[dict[str, Any]] | None,
    allowed_roles: list[str],
) -> dict[str, Any]:
    allowed = _dedupe_trimmed_roles(allowed_roles)
    issues: list[dict[str, Any]] = []

    for story in list(stories or []):
        persona = str(story.get("persona") or "").strip()
        flow_text = "\n".join(str(x or "") for x in list(story.get("flow") or []))
        ac_text = "\n".join(str(x or "") for x in list(story.get("ac") or []))
        combined = f"{flow_text}\n{ac_text}"

        mismatches: list[str] = []
        for role in allowed:
            if _role_key(role) == _role_key(persona):
                continue
            for verb in ACTION_VERBS:
                pattern = r"\b" + re.escape(role) + r"\s+" + re.escape(verb) + r"\b"
                if re.search(pattern, combined, flags=re.IGNORECASE):
                    mismatches.append(f"{role} {verb}")

        if mismatches:
            issues.append(
                {
                    "story_id": story.get("id"),
                    "title": str(story.get("title") or ""),
                    "persona": persona,
                    "code": "actor_mismatch",
                    "matched_actor_phrases": sorted(set(mismatches)),
                    "severity": "high",
                    "blocking": True,
                }
            )

    return {
        "summary": {
            "status": "pass" if not issues else "fail",
            "story_count": len(list(stories or [])),
            "issue_count": len(issues),
            "blocking_issue_count": len(issues),
        },
        "issues": issues[:40],
    }


def _ba_actor_mismatch_report(
    stories: list[dict[str, Any]] | None,
    allowed_roles: list[str],
) -> dict[str, Any]:
    """Backward-compatible alias used by existing tests/tooling."""
    return _build_ba_actor_mismatch_report(stories, allowed_roles)


def _strip_allowed_role_phrases(text: str, allowed_roles: list[str]) -> str:
    """Remove allowed compound role names from text before generic term scanning.

    Sorts by descending length so 'Data Protection Officer (DPO)' is removed
    before 'Officer', preventing false-positive generic-role flags on valid roles.
    """
    cleaned = str(text or "")
    for role in sorted(allowed_roles, key=len, reverse=True):
        if not role:
            continue
        pattern = re.compile(r"\b" + re.escape(role) + r"\b", re.IGNORECASE)
        cleaned = pattern.sub("", cleaned)
    return cleaned


def _ba_strict_role_audit(
    stories: list[dict[str, Any]] | None,
    allowed_roles: list[str],
) -> dict[str, Any]:
    allowed = _dedupe_trimmed_roles(allowed_roles)
    allowed_keys = {_role_key(role): role for role in allowed}
    watch_terms = set(GENERIC_ROLE_TERMS) | set(allowed)

    issues: list[dict[str, Any]] = []
    for story in list(stories or []):
        story_id = story.get("id")
        title = str(story.get("title") or "")
        persona = str(story.get("persona") or "").strip()
        persona_key = _role_key(persona)
        story_issues: list[dict[str, Any]] = []

        if not persona or persona_key not in allowed_keys:
            story_issues.append(
                {
                    "code": "persona_not_in_allowed_roles",
                    "blocking": True,
                    "severity": "high",
                    "value": persona,
                }
            )

        text = _extract_story_role_text(story)
        # Strip allowed compound role names before scanning for generic terms so
        # phrases like "Hospital Admin" don't trigger a false "Admin" flag.
        text_stripped = _strip_allowed_role_phrases(text, allowed)
        text_l = text_stripped.lower()
        non_allowed_mentions: list[str] = []
        for term in sorted(watch_terms, key=len, reverse=True):
            term_s = str(term or "").strip()
            if not term_s:
                continue
            term_key = _role_key(term_s)
            if term_key in allowed_keys:
                continue
            pattern = r"\b" + re.escape(term_s.lower()) + r"\b"
            if re.search(pattern, text_l):
                non_allowed_mentions.append(term_s)

        if non_allowed_mentions:
            story_issues.append(
                {
                    "code": "non_allowed_role_mention",
                    "blocking": True,
                    "severity": "high",
                    "values": sorted(set(non_allowed_mentions)),
                }
            )

        if story_issues:
            issues.append(
                {
                    "story_id": story_id,
                    "title": title,
                    "persona": persona,
                    "issues": story_issues,
                }
            )

    blocking_count = sum(
        1
        for issue in issues
        for sub in list(issue.get("issues") or [])
        if bool(sub.get("blocking"))
    )

    return {
        "summary": {
            "status": "pass" if blocking_count == 0 else "fail",
            "story_count": len(list(stories or [])),
            "issue_count": len(issues),
            "blocking_issue_count": blocking_count,
            "allowed_roles": allowed,
        },
        "issues": issues[:30],
    }


def _ba_domain_role_flow_policy_report(
    stories: list[dict[str, Any]] | None,
    domain_id: str,
) -> dict[str, Any]:
    domain = _normalize_domain_alias(domain_id)
    story_list = list(stories or [])
    domain_policy = DOMAIN_ROLE_FLOW_FORBIDDEN.get(domain, {})
    if not domain_policy:
        return {
            "summary": {
                "status": "pass",
                "domain": domain,
                "story_count": len(story_list),
                "issue_count": 0,
                "blocking_issue_count": 0,
            },
            "issues": [],
        }

    issues: list[dict[str, Any]] = []
    for story in story_list:
        persona = str(story.get("persona") or "").strip()
        forbidden = domain_policy.get(persona, set())
        if not forbidden:
            continue
        text = _extract_story_role_text(story).lower()
        matched = sorted([phrase for phrase in forbidden if phrase in text])
        if matched:
            issue_code = "ecommerce_role_flow_policy_violation" if domain == "ecommerce" else "role_flow_policy_violation"
            issues.append(
                {
                    "story_id": story.get("id"),
                    "title": str(story.get("title") or ""),
                    "persona": persona,
                    "code": issue_code,
                    "matched_phrases": matched,
                    "severity": "high",
                    "blocking": True,
                }
            )

    return {
        "summary": {
            "status": "pass" if not issues else "fail",
            "domain": domain,
            "story_count": len(story_list),
            "issue_count": len(issues),
            "blocking_issue_count": len(issues),
        },
        "issues": issues[:30],
    }


def _remap_domain_journeys(stories: list[dict[str, Any]], domain_id: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    domain = _normalize_domain_alias(domain_id)
    mapping_rules = DOMAIN_JOURNEY_REMAP.get(domain, {})
    if not mapping_rules:
        return list(stories or []), {"domain": domain, "remapped": 0, "mappings": {}}

    out: list[dict[str, Any]] = []
    remapped = 0
    mappings: dict[str, str] = {}
    for story in list(stories or []):
        item = dict(story or {})
        journey = str(item.get("journey") or "").strip()
        if journey in mapping_rules:
            new_journey = mapping_rules[journey]
            item["journey"] = new_journey
            mappings[journey] = new_journey
            remapped += 1
            item["tags"] = [
                "customer" if str(tag).strip().lower() == "patient" else tag
                for tag in list(item.get("tags") or [])
            ]
        out.append(item)

    return out, {"domain": domain, "remapped": remapped, "mappings": mappings}


def _remap_finance_journeys(stories: list[dict[str, Any]], domain_id: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    domain = _normalize_domain_alias(domain_id)
    if domain != "finance":
        return list(stories or []), {"domain": domain, "remapped": 0, "mappings": {}}
    return _remap_domain_journeys(list(stories or []), domain)


def _remap_ecommerce_journeys(stories: list[dict[str, Any]], domain_id: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    domain = _normalize_domain_alias(domain_id)
    if domain != "ecommerce":
        return list(stories or []), {"domain": domain, "remapped": 0, "mappings": {}}
    return _remap_domain_journeys(list(stories or []), domain)


def build_endpoint_reconciliation_report(dev_plan: dict[str, Any]) -> dict[str, Any]:
    endpoints = list(dev_plan.get("api_endpoints") or [])
    contracts = list(dev_plan.get("ui_contracts") or [])

    endpoint_keys = {
        (
            str(ep.get("method") or "").upper(),
            str(ep.get("path") or "").strip(),
        )
        for ep in endpoints
    }

    ui_call_keys: list[dict[str, Any]] = []
    for contract in contracts:
        for call in list(contract.get("api_calls") or []):
            ui_call_keys.append({
                "screen_name": str(contract.get("screen_name") or ""),
                "contract_id": str(contract.get("contract_id") or ""),
                "method": str(call.get("method") or "").upper(),
                "path": str(call.get("path") or "").strip(),
                "purpose": str(call.get("purpose") or ""),
            })

    missing_ui_contract_endpoints = [
        call for call in ui_call_keys
        if (call["method"], call["path"]) not in endpoint_keys
    ]

    ui_call_key_set = {(call["method"], call["path"]) for call in ui_call_keys}

    unused_api_endpoints = [
        {
            "method": str(ep.get("method") or "").upper(),
            "path": str(ep.get("path") or ""),
            "resource": str(ep.get("resource") or ""),
            "purpose": str(ep.get("purpose") or ""),
            "generated_by": str(ep.get("generated_by") or ""),
            "repair_reason": str(ep.get("repair_reason") or ""),
        }
        for ep in endpoints
        if (str(ep.get("method") or "").upper(), str(ep.get("path") or "").strip()) not in ui_call_key_set
    ]

    path_prefix_violations = [
        {
            "method": str(ep.get("method") or "").upper(),
            "path": str(ep.get("path") or ""),
            "resource": str(ep.get("resource") or ""),
        }
        for ep in endpoints
        if not str(ep.get("path") or "").startswith("/api/v1/")
    ]

    status = "pass"
    if missing_ui_contract_endpoints or path_prefix_violations:
        status = "warn"

    return {
        "summary": {
            "status": status,
            "api_endpoint_count": len(endpoints),
            "ui_contract_count": len(contracts),
            "ui_api_call_count": len(ui_call_keys),
            "missing_ui_contract_endpoint_count": len(missing_ui_contract_endpoints),
            "unused_api_endpoint_count": len(unused_api_endpoints),
            "path_prefix_violation_count": len(path_prefix_violations),
        },
        "missing_ui_contract_endpoints": missing_ui_contract_endpoints,
        "unused_api_endpoints": unused_api_endpoints,
        "path_prefix_violations": path_prefix_violations,
    }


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

    """Phase 7A: count high-severity governance violations."""

    gs = dict(state.governance_summary or {})
    if gs:
        try:
            return int(gs.get("high_count") or 0)
        except Exception:
            pass

    count = 0

    for w in (state.run_warnings or []):

        if any(tag in str(w) for tag in (

            "7a_persona_not_in_allowed_roles",

            "7a_context_pack_domain_mismatch",

            "7a_endpoint_authz_role_not_allowed",

        )):

            count += 1

    return count


def _build_governance_summary(violations: list[dict[str, Any]]) -> dict[str, Any]:
    items = list(violations or [])
    high = [v for v in items if str(v.get("severity") or "").lower() == "high"]
    codes: dict[str, int] = {}
    for v in items:
        rule = str(v.get("rule") or "").strip()
        if not rule:
            continue
        codes[rule] = int(codes.get(rule, 0)) + 1

    internal_allowed = sum(
        1
        for v in items
        if str(v.get("rule") or "") == "internal_authz_role_allowed"
    )
    system_internal_rejected = sum(
        1
        for v in items
        if str(v.get("rule") or "") == "endpoint_authz_role_not_allowed"
        and str(v.get("role") or "").strip().lower() == "system_internal"
    )

    return {
        "policy": {"system_internal_internal_only": True},
        "total_count": len(items),
        "high_count": len(high),
        "blocking": bool(len(high) > 0),
        "governance_violation_codes": sorted(codes.keys()),
        "code_counts": dict(sorted(codes.items(), key=lambda item: item[0].lower())),
        "system_internal_internal_allowed_count": int(internal_allowed),
        "system_internal_public_rejected_count": int(system_internal_rejected),
    }


def _sync_governance_warning_tags(
    *,
    existing_warnings: list[str] | None,
    violations: list[dict[str, Any]],
) -> list[str]:
    base = [
        str(w)
        for w in list(existing_warnings or [])
        if not str(w).startswith("7a_")
    ]
    tags = {
        f"7a_{str(v.get('rule') or '').strip()}"
        for v in list(violations or [])
        if str(v.get("severity") or "").lower() == "high" and str(v.get("rule") or "").strip()
    }
    return base + sorted(tags)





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
    story_fail_count = _story_fail_count_from_quality(state.quality_report)
    pass_quality = _quality_thresholds_met(state.quality_report)



    # ── Coverage gate: high-severity gaps block compose regardless of score ───

    coverage_ok = high_gaps == 0 and story_fail_count == 0

    # Phase 7A: governance gate — high persona/domain violations block clean pass

    _gov_high = _count_governance_high_violations(state)

    if _gov_high > 0:

        import logging as _lg

        _lg.getLogger(__name__).warning(

            "7a_governance_violations_blocking_compose: count=%d", _gov_high,

        )

        coverage_ok = False



    _should_gap = _should_route_to_gap_apply(
        gaps_count=gaps_count,
        high_gap_count=high_gaps,
        story_fail_count=story_fail_count,
        governance_high_count=_gov_high,
    )

    if not _should_gap:
        if pass_quality:
            return "compose", "pass", "quality_pass_and_no_gaps", delta
        return "compose", "warn_only", "warnings_non_blocking_no_gap_loop", delta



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

    if _should_gap or not coverage_ok:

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
            "coverage_adjusted_score": (
                state.coverage_adjusted_score
                if state.coverage_adjusted_score is not None
                else state.quality_score
            ),
            "score_semantics": dict(state.score_semantics or _score_semantics_payload()),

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
        _pipeline_started_mono = time.monotonic()
        _trace_emit_ms_total = 0
        _thread_write_ms_total = 0
        _checkpoint_save_ms_total = 0
        _step_timings_ms: dict[str, int] = {}



        def _thread_log(

            *,

            agent_name: str,

            role: str,

            content: str | None = None,

            content_json: dict[str, Any] | None = None,

            tool_name: str | None = None,

            tool_call_id: str | None = None,

        ) -> None:
            nonlocal _thread_write_ms_total

            # Best-effort so unit tests using FakeSession (no execute) keep working.

            if not hasattr(db, "execute"):

                return

            try:
                _t0 = time.monotonic()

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
                _thread_write_ms_total += max(0, int((time.monotonic() - _t0) * 1000))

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
                    # Defensive enrichment: router already enriches on V2 path;
                    # this guard handles any caller that bypasses the router.
                    from maf.utils.capability_entities import enrich_capability_entities as _enrich_caps_runner
                    _rb_domain = str(
                        (brief or {}).get("domain_hint")
                        or rich_brief.get("domain_hint")
                        or rich_brief.get("domain")
                        or "generic"
                    )
                    _rb_patch["rich_capabilities"] = _enrich_caps_runner(
                        list(rich_brief["capabilities"]), _rb_domain
                    )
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
                _brief_roles = (
                    [str(r).strip() for r in list((state.brief or {}).get("roles") or []) if str(r).strip()]
                    if isinstance(state.brief, dict)
                    else []
                )
                state = state.model_copy(
                    update={
                        "role_state": CanonicalRoleState(**role_state),
                        "allowed_roles": _canonical_roles,
                    }
                )
                if _brief_roles:
                    state = state.model_copy(update={"rich_roles": _brief_roles})
                elif _canonical_roles and not list(state.rich_roles or []):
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

            if latest_node_id in {GAP_APPLY, VALIDATE, COMPOSE}:
                _resume_clean_stories, _resume_derived_nfrs, _resume_routed_ids, _resume_routed_items = _apply_nfr_quarantine_stage(
                    stories=list(state.stories or []),
                    derived_nfrs=list(state.derived_nfrs or []),
                    allowed_journeys=set(((state.context_pack or {}).get("core_journeys")) or []),
                )
                if _resume_routed_ids:
                    state = state.model_copy(
                        update={
                            "stories": _resume_clean_stories,
                            "derived_nfrs": _resume_derived_nfrs,
                            "resume_nfr_stories_quarantined": len(_resume_routed_ids),
                            "resume_nfr_quarantined_ids": list(_resume_routed_ids),
                        }
                    )
                    logger.warning(
                        "[RESUME][NFR_QUARANTINE] routed=%s items=%s",
                        len(_resume_routed_ids),
                        list(_resume_routed_items),
                    )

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
        _pending_gap_eval: dict[str, Any] | None = None

        while step is not None:

            _node_started_at = _now_iso()
            _node_started_mono = time.monotonic()
            _gap_no_op_this_step = False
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
                _trace_t0 = time.monotonic()
                await emit_trace(
                    db=db,
                    session_id=session_id,
                    run_id=run_id,
                    agent=str(step),
                    type="maf.node_started",
                    data=_node_started_event,
                    node_id=str(step),
                )
                _trace_emit_ms_total += max(0, int((time.monotonic() - _trace_t0) * 1000))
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

                _trace_t0 = time.monotonic()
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
                _trace_emit_ms_total += max(0, int((time.monotonic() - _trace_t0) * 1000))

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
                    system_mode = _ba_mode_from_af_mode((af_res or {}).get("mode"))
                    system_source = "native_only"
                    system_fallback_reason: str | None = "af_not_called"
                    system_selection_reason: str | None = "native_mode_af_not_called"
                    _system_af_parse_errors = list((af_res or {}).get("parse_errors") or [])
                    system_af_status: dict[str, Any] = {
                        "af_called": bool(af_res),
                        "af_ok": bool((af_res or {}).get("ok")),
                        "mode": (af_res or {}).get("mode"),
                        "parse_errors": _system_af_parse_errors,
                        "parse_error_count": len(_system_af_parse_errors),
                    }
                    if af_res and af_res["mode"] == "shadow" and af_res.get("ok") and isinstance(af_res.get("output"), dict):

                        await _af_shadow_compare(db, session_id, run_id, SYSTEM_ANALYZE, native_context_pack, af_res["output"])
                        system_source = "shadow_native"
                        system_fallback_reason = None
                        system_selection_reason = "shadow_mode_native_kept"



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

                            context_pack["key_personas"] = _clean_p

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
                        _canonical_roles = [str(r).strip() for r in (state.rich_roles or []) if str(r).strip()]
                        if _canonical_roles:
                            _existing_kp = [str(r).strip() for r in (context_pack.get("key_personas") or []) if str(r).strip()]
                            _existing_kp_lower = {r.lower() for r in _existing_kp}
                            _missing = [r for r in _canonical_roles if r.lower() not in _existing_kp_lower]
                            if _missing:
                                logger.warning(
                                    "af_context_pack_missing_canonical_roles: adding %s",
                                    _missing,
                                )
                                context_pack["key_personas"] = _existing_kp + _missing

                        context_pack, _filled_fields = _repair_context_pack_from_native(
                            preferred=context_pack,
                            fallback=native_context_pack,
                            pinned_rag_manifest_hash=state.pins.rag_manifest_hash,
                        )
                        if _filled_fields:
                            logger.warning(
                                "af_context_pack_missing_fields_repaired: %s",
                                _filled_fields,
                            )
                            await emit_trace(
                                db=db,
                                session_id=session_id,
                                run_id=run_id,
                                agent="runner",
                                type="af.context_pack_repaired",
                                data={
                                    "node_id": SYSTEM_ANALYZE,
                                    "filled_fields": _filled_fields,
                                },
                                node_id=SYSTEM_ANALYZE,
                            )
                        system_source = "llm"
                        system_fallback_reason = None
                        system_selection_reason = "active_llm_context_selected"

                    if system_mode == "active" and system_source != "llm":
                        system_source = "native_fallback"
                        if not af_res:
                            system_fallback_reason = "af_disabled"
                            system_selection_reason = "af_disabled_native_selected"
                        elif not bool((af_res or {}).get("ok")):
                            system_fallback_reason = "af_runtime_error"
                            system_selection_reason = "af_runtime_error_native_selected"
                        elif not isinstance((af_res or {}).get("output"), dict):
                            system_fallback_reason = "af_schema_error"
                            system_selection_reason = "af_schema_failed_native_selected"
                        else:
                            system_fallback_reason = "af_contract_invalid"
                            system_selection_reason = "af_contract_invalid_native_selected"
                    elif system_mode == "shadow" and system_source != "shadow_native":
                        system_source = "shadow_native"
                        system_selection_reason = "shadow_mode_native_kept"
                        if af_res and not bool((af_res or {}).get("ok")):
                            system_fallback_reason = "af_runtime_error"

                    system_af_status.update(
                        {
                            "af_selected": bool(system_source == "llm"),
                            "schema_valid": bool(isinstance((af_res or {}).get("output"), dict)),
                        }
                    )
                    _system_native_summary = _context_pack_debug_summary(native_context_pack or {})
                    _system_af_summary = (
                        _context_pack_debug_summary((af_res or {}).get("output") or {})
                        if isinstance((af_res or {}).get("output"), dict)
                        else {}
                    )
                    _system_selected_summary = _context_pack_debug_summary(context_pack or {})
                    _system_mode_up = str(system_mode or "native").upper()
                    _system_source_up = str(system_source or "native_only").upper()
                    logger.info(
                        "[SYSTEM][MODE=%s][SOURCE=%s] journeys=%d personas=%d goals=%d fallback_reason=%s",
                        _system_mode_up,
                        _system_source_up,
                        len(list((_system_selected_summary or {}).get("journeys") or [])),
                        len(list((_system_selected_summary or {}).get("personas") or [])),
                        len(list((_system_selected_summary or {}).get("main_goals") or [])),
                        str(system_fallback_reason or "none").upper(),
                    )
                    logger.info(
                        "[SYSTEM][MODE=%s][SOURCE=%s][REASON=%s] selection_reason=%s af_called=%s af_ok=%s af_selected=%s parse_error_count=%d",
                        _system_mode_up,
                        _system_source_up,
                        str(system_fallback_reason or "none").upper(),
                        str(system_selection_reason or "unknown"),
                        bool(system_af_status.get("af_called")),
                        bool(system_af_status.get("af_ok")),
                        bool(system_af_status.get("af_selected")),
                        int(system_af_status.get("parse_error_count") or 0),
                    )
                    await emit_trace(
                        db=db,
                        session_id=session_id,
                        run_id=run_id,
                        agent="system_agent",
                        type="system.source_selected",
                        data={
                            "mode": system_mode,
                            "source": system_source,
                            "fallback_reason": system_fallback_reason,
                            "selection_reason": system_selection_reason,
                            "af_status": system_af_status,
                            "native_summary": _system_native_summary,
                            "af_summary": _system_af_summary,
                            "selected_summary": _system_selected_summary,
                        },
                        node_id=SYSTEM_ANALYZE,
                    )
                    _thread_log(
                        agent_name="system_agent",
                        role="system",
                        content="system_source_selected",
                        content_json={
                            "mode": system_mode,
                            "source": system_source,
                            "fallback_reason": system_fallback_reason,
                            "selection_reason": system_selection_reason,
                            "af_status": system_af_status,
                            "native_summary": _system_native_summary,
                            "af_summary": _system_af_summary,
                            "selected_summary": _system_selected_summary,
                        },
                    )

                    # ── Persona sanitization: selected roles are canonical ───────────
                    # When the user selected specific roles, context_pack.key_personas
                    # must equal allowed_roles exactly — no ontology roles may leak in.
                    _sanitize_report: dict[str, Any] = {}
                    if state.allowed_roles and context_pack:
                        context_pack, _sanitize_report = sanitize_context_pack_personas(
                            context_pack, state.allowed_roles
                        )
                        if _sanitize_report.get("removed_unselected_personas"):
                            logger.warning(
                                "context_pack_persona_sanitized: removed=%s added=%s",
                                _sanitize_report["removed_unselected_personas"],
                                _sanitize_report["added_missing_selected_roles"],
                            )

                    state = state.model_copy(update={
                        "context_pack": context_pack,
                        "governance_summary": {
                            **(state.governance_summary or {}),
                            "system_persona_sanitize_report": _sanitize_report,
                        },
                    })

                    _thread_log(

                        agent_name="System_Analyze",

                        role="assistant",

                        content="agent_completed",

                        content_json=_context_pack_debug_summary(context_pack),

                    )

                elif step == BUSINESS_ANALYZE:
                    state = _preserve_user_roles_in_role_state(state)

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



                    native_ba = await run_business_analyst_agent(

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

                    if isinstance(native_ba, dict):
                        native_stories = list(native_ba.get("stories") or [])
                        native_derived_nfrs = list(native_ba.get("derived_nfrs") or [])
                    else:
                        native_stories = list(native_ba or [])
                        native_derived_nfrs = []

                    ba_mode = _ba_mode_from_af_mode((af_res or {}).get("mode"))
                    ba_source = "native_only"
                    ba_fallback_reason: str | None = "af_not_called"
                    ba_selection_reason: str | None = "native_mode_af_not_called"
                    ba_af_normalization_errors: list[str] = []
                    ba_af_journey_repairs: list[str] = []
                    ba_af_journey_resolution_debug: list[dict[str, Any]] = []
                    _af_called = bool(af_res) and ba_mode in {"active", "shadow"}
                    _af_returned = bool(_af_called and af_res and af_res.get("ok") and af_res.get("output") is not None)
                    _af_output = (af_res or {}).get("output")
                    _af_stories, _af_derived_nfrs, _af_contract_valid = _ba_adapt_af_output(_af_output if _af_returned else None)
                    _af_schema_valid = _af_contract_valid and _ba_story_schema_valid(_af_stories)
                    _af_normalized = False
                    _af_quality_passed = False
                    _af_replaced_native = False
                    _af_agent_status = (
                        dict(_af_output.get("af_status") or {})
                        if isinstance(_af_output, dict)
                        else {}
                    )
                    _af_quality_passed = bool(_af_agent_status.get("quality_passed", True)) if _af_called else False
                    _af_parse_errors = list((af_res or {}).get("parse_errors") or [])

                    _native_summary = _ba_candidate_summary(native_stories, native_derived_nfrs)
                    _af_summary_raw = _ba_candidate_summary(_af_stories, _af_derived_nfrs)
                    _af_summary = dict(_af_summary_raw)
                    _candidate_compare = _ba_candidate_compare(_native_summary, _af_summary)
                    _ba_quality_threshold = float(getattr(settings, "MAF_MIN_QUALITY_DELTA", 0.05) or 0.05)
                    _ba_quality_compare: dict[str, Any] = {
                        "native_score": 0.0,
                        "af_score": 0.0,
                        "delta": 0.0,
                        "winner": "native",
                        "threshold": _ba_quality_threshold,
                    }
                    _ba_quality_breakdown: dict[str, dict[str, float]] = {"native": {}, "af": {}}
                    _ba_af_quality_errors: list[str] = []
                    _ba_story_quality_samples: list[dict[str, Any]] = []
                    _ba_native_preview = _ba_preview(native_stories)
                    _agent_grounding_summary = _af_agent_status.get("grounding_summary") if isinstance(_af_agent_status, dict) else None
                    _agent_trace_summary = _af_agent_status.get("trace_summary") if isinstance(_af_agent_status, dict) else None
                    if isinstance(_agent_grounding_summary, dict):
                        _ba_af_grounding_summary = dict(_agent_grounding_summary)
                    else:
                        _ba_af_grounding_summary = _ba_grounding_summary(_af_stories) if _af_called else {
                            "stories_with_evidence": 0,
                            "stories_without_evidence": 0,
                            "avg_evidence_per_story": 0.0,
                        }
                    if isinstance(_agent_trace_summary, dict):
                        _ba_af_trace_summary = dict(_agent_trace_summary)
                    else:
                        _ba_af_trace_summary = _ba_trace_summary(_af_stories) if _af_called else {
                            "stories_with_api_hints": 0,
                            "stories_with_entity_hints": 0,
                            "stories_with_screen_hints": 0,
                            "story_count": 0,
                        }
                    _agent_genericity_summary = _af_agent_status.get("genericity_summary") if isinstance(_af_agent_status, dict) else None
                    _ba_af_genericity_summary: dict[str, Any] = dict(_agent_genericity_summary) if isinstance(_agent_genericity_summary, dict) else {}
                    _agent_flow_coverage_summary = _af_agent_status.get("flow_coverage_summary") if isinstance(_af_agent_status, dict) else None
                    _ba_af_flow_coverage_summary: dict[str, Any] = dict(_agent_flow_coverage_summary) if isinstance(_agent_flow_coverage_summary, dict) else {}
                    _agent_story_grammar_summary = _af_agent_status.get("story_grammar_summary") if isinstance(_af_agent_status, dict) else None
                    _ba_af_story_grammar_summary: dict[str, Any] = dict(_agent_story_grammar_summary) if isinstance(_agent_story_grammar_summary, dict) else {}
                    _agent_story_semantic_summary = _af_agent_status.get("story_semantic_repair_summary") if isinstance(_af_agent_status, dict) else None
                    _ba_af_story_semantic_repair_summary: dict[str, Any] = dict(_agent_story_semantic_summary) if isinstance(_agent_story_semantic_summary, dict) else {}
                    _agent_story_polish_summary = _af_agent_status.get("story_polish_summary") if isinstance(_af_agent_status, dict) else None
                    _ba_af_story_polish_summary: dict[str, Any] = dict(_agent_story_polish_summary) if isinstance(_agent_story_polish_summary, dict) else {}
                    _agent_flow_coherence_summary = _af_agent_status.get("flow_coherence_summary") if isinstance(_af_agent_status, dict) else None
                    _ba_af_flow_coherence_summary: dict[str, Any] = dict(_agent_flow_coherence_summary) if isinstance(_agent_flow_coherence_summary, dict) else {
                        "checked": 0,
                        "repaired": 0,
                        "dropped": 0,
                        "split_created": 0,
                    }
                    _ba_missing_journeys_after_cleanup = list(_af_agent_status.get("missing_journeys_after_cleanup") or []) if isinstance(_af_agent_status, dict) else []
                    _ba_missing_journeys_after_cleanup_count = int(
                        (_af_agent_status.get("missing_journeys_after_cleanup_count") or len(_ba_missing_journeys_after_cleanup))
                    ) if isinstance(_af_agent_status, dict) else 0
                    _ba_missing_flows_after_cleanup = list(_af_agent_status.get("missing_flows_after_cleanup") or []) if isinstance(_af_agent_status, dict) else []
                    _ba_missing_flows_after_cleanup_count = int(
                        (_af_agent_status.get("missing_flows_after_cleanup_count") or len(_ba_missing_flows_after_cleanup))
                    ) if isinstance(_af_agent_status, dict) else 0
                    _ba_injected_journeys_count = int((_af_agent_status.get("injected_journeys_count") or 0)) if isinstance(_af_agent_status, dict) else 0
                    _ba_injected_flows_count = int((_af_agent_status.get("injected_flows_count") or 0)) if isinstance(_af_agent_status, dict) else 0
                    _ba_force_keep_counts = dict(_af_agent_status.get("force_keep_counts") or {}) if isinstance(_af_agent_status, dict) else {}
                    _agent_duplicate_summary = _af_agent_status.get("ba_af_duplicate_summary") if isinstance(_af_agent_status, dict) else None
                    _ba_af_duplicate_summary: dict[str, Any] = dict(_agent_duplicate_summary) if isinstance(_agent_duplicate_summary, dict) else {
                        "duplicates_found": 0,
                        "duplicates_collapsed": 0,
                        "duplicate_groups": [],
                    }
                    _agent_flow_stability_summary = _af_agent_status.get("ba_af_flow_stability_summary") if isinstance(_af_agent_status, dict) else None
                    _ba_af_flow_stability_summary: dict[str, Any] = dict(_agent_flow_stability_summary) if isinstance(_agent_flow_stability_summary, dict) else {
                        "critical_required": [],
                        "critical_missing": [],
                        "critical_standalone": [],
                        "normal_merged": [],
                    }
                    _agent_semantic_repair_summary = _af_agent_status.get("ba_af_semantic_repair_summary") if isinstance(_af_agent_status, dict) else None
                    _ba_af_semantic_repair_summary: dict[str, Any] = dict(_agent_semantic_repair_summary) if isinstance(_agent_semantic_repair_summary, dict) else {
                        "story_repairs": 0,
                        "objective_repairs": 0,
                        "ac_repairs": 0,
                        "business_value_repairs": 0,
                        "grammar_repairs": 0,
                    }
                    _agent_raw_preview = _af_agent_status.get("raw_preview") if isinstance(_af_agent_status, dict) else None
                    if isinstance(_agent_raw_preview, dict):
                        _ba_af_raw_preview = {
                            "titles": list(_agent_raw_preview.get("titles") or [])[:5],
                            "first_story": _agent_raw_preview.get("first_story"),
                        }
                    else:
                        _ba_af_raw_preview = _ba_preview(_af_stories) if _af_called else {"titles": [], "first_story": None}
                    _ba_quality_compare_emitted = False
                    _hard_gate_errors: list[str] = []
                    _hard_gate_metrics: dict[str, Any] = {
                        "malformed_story_dropped_count": 0,
                        "malformed_story_rate": 0.0,
                        "nfr_leak_count": 0,
                    }
                    _critical_missing_flows: list[str] = []
                    _domain_for_quality = _normalize_domain_id_for_quality(
                        state,
                        fallback=_domain_id_from_domain_pack(state.domain_pack),
                    )
                    _ba_native_domain_contamination_report: dict[str, Any] = _ba_domain_contamination_report(
                        native_stories,
                        _domain_for_quality,
                    )
                    _ba_af_domain_contamination_report: dict[str, Any] = _ba_domain_contamination_report(
                        _af_stories,
                        _domain_for_quality,
                    )
                    _ba_prefer_af_domain_alignment = False
                    _ba_domain_alignment_decision: dict[str, Any] = {
                        "domain": _domain_for_quality,
                        "enabled_domain": _domain_for_quality in DOMAIN_AF_PREFERENCE_DOMAINS,
                        "override_applied": False,
                        "reason": "not_evaluated",
                    }
                    _selected_allowed_roles = _resolve_user_allowed_roles(state)
                    _ba_native_role_audit: dict[str, Any] = {"summary": {"status": "pass", "blocking_issue_count": 0}, "issues": []}
                    _ba_af_role_audit: dict[str, Any] = {"summary": {"status": "pass", "blocking_issue_count": 0}, "issues": []}
                    _ba_selected_role_audit: dict[str, Any] = {"summary": {"status": "pass", "blocking_issue_count": 0}, "issues": []}
                    _ba_role_governance_decision: dict[str, Any] = {
                        "allowed_roles": list(_selected_allowed_roles or []),
                        "native_role_blockers": 0,
                        "af_role_blockers": 0,
                        "override_applied": False,
                        "reason": "not_evaluated",
                    }
                    _ba_role_flow_policy_report: dict[str, Any] = {
                        "summary": {
                            "status": "pass",
                            "domain": _domain_for_quality,
                            "story_count": 0,
                            "issue_count": 0,
                            "blocking_issue_count": 0,
                        },
                        "issues": [],
                    }
                    _ba_finance_journey_remap_summary: dict[str, Any] = {"remapped": 0, "mappings": {}}
                    _ba_ecommerce_role_repair_summary: dict[str, Any] = {
                        "domain": _domain_for_quality,
                        "repaired_count": 0,
                        "repairs": [],
                    }
                    _ba_ecommerce_journey_remap_summary: dict[str, Any] = {"domain": _domain_for_quality, "remapped": 0, "mappings": {}}
                    _ba_persona_coverage_report: dict[str, Any] = {
                        "summary": {
                            "allowed_role_count": len(list(_selected_allowed_roles or [])),
                            "used_persona_count": 0,
                            "missing_persona_count": 0,
                            "unexpected_persona_count": 0,
                            "status": "pass",
                        },
                        "allowed_roles": list(_selected_allowed_roles or []),
                        "used_personas": [],
                        "missing_personas": [],
                        "unexpected_personas": [],
                    }
                    _ba_actor_mismatch_report: dict[str, Any] = {
                        "summary": {
                            "status": "pass",
                            "story_count": 0,
                            "issue_count": 0,
                            "blocking_issue_count": 0,
                        },
                        "issues": [],
                    }

                    stories = list(native_stories)
                    _candidate_from_af = False
                    _af_candidate_built = bool(_af_schema_valid and (len(_af_stories) > 0 or len(_af_derived_nfrs) > 0))
                    if ba_mode == "shadow":
                        if _af_called and _af_contract_valid:
                            await _af_shadow_compare(
                                db,
                                session_id,
                                run_id,
                                BUSINESS_ANALYZE,
                                {"stories": native_stories, "derived_nfrs": native_derived_nfrs},
                                {"stories": _af_stories, "derived_nfrs": _af_derived_nfrs},
                            )
                        ba_source = "af_shadow_only" if _af_called else "native_only"
                        if not _af_called:
                            ba_fallback_reason = "af_not_called"
                        elif not (af_res or {}).get("ok"):
                            ba_fallback_reason = "af_exception"
                        elif not _af_contract_valid:
                            ba_fallback_reason = "af_contract_invalid"
                        else:
                            ba_fallback_reason = None
                        ba_selection_reason = "shadow_mode_native_kept"

                    if ba_mode == "active":
                        if not _af_called:
                            ba_source = "native_only"
                            ba_fallback_reason = "af_not_called"
                            ba_selection_reason = "native_mode_af_not_called"
                        elif not (af_res or {}).get("ok"):
                            ba_source = "af_fallback_to_native"
                            ba_fallback_reason = "af_exception"
                            ba_selection_reason = "af_runtime_error_native_selected"
                        elif not _af_contract_valid:
                            ba_source = "af_fallback_to_native"
                            ba_fallback_reason = "af_contract_invalid"
                            ba_selection_reason = "af_schema_failed_native_selected"
                        elif not _af_schema_valid:
                            ba_source = "af_fallback_to_native"
                            ba_fallback_reason = "af_schema_invalid"
                            ba_selection_reason = "af_schema_failed_native_selected"
                        elif len(_af_stories) == 0 and len(_af_derived_nfrs) == 0:
                            ba_source = "af_fallback_to_native"
                            ba_fallback_reason = "af_empty_output"
                            ba_selection_reason = "af_empty_output_native_selected"
                        else:
                            stories = list(_af_stories)
                            _candidate_from_af = True
                            ba_selection_reason = "active_llm_candidate_selected_pending_gates"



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
                    _norm_errors = _ba_normalization_errors(_norm_result)
                    _allowed_journeys_set = set(_ba_journeys or [])
                    if _candidate_from_af and _norm_errors:
                        ba_af_normalization_errors.extend(list(_norm_errors))

                    if _candidate_from_af:
                        _resolver_capabilities = list(state.rich_capabilities or [])
                        if not _resolver_capabilities:
                            _resolver_capabilities = list(((state.brief or {}).get("capabilities")) or [])
                        _journey_catalog = build_ba_journey_catalog(_ba_cp, _resolver_capabilities)
                        _clamped_af_stories, _journey_errors, _journey_repairs, _journey_debug = _resolve_af_journeys(
                            stories,
                            _journey_catalog,
                            _allowed_journeys_set,
                        )
                        stories = list(_clamped_af_stories)
                        ba_af_journey_resolution_debug.extend(_journey_debug)
                        if _journey_repairs:
                            ba_af_journey_repairs.extend(_journey_repairs)
                        if _journey_errors:
                            ba_af_normalization_errors.extend(_journey_errors)

                        # Candidate compare is recomputed post-clamp.
                        _af_summary = _ba_candidate_summary(stories, _af_derived_nfrs)
                        _candidate_compare = _ba_candidate_compare(_native_summary, _af_summary)

                        if ba_af_normalization_errors:
                            _af_normalized = False
                            ba_source = "af_fallback_to_native"
                            ba_fallback_reason = "af_normalization_failed"
                            ba_selection_reason = "af_schema_failed_native_selected"
                            stories = list(native_stories)
                            derived_nfrs = list(native_derived_nfrs)
                            _candidate_from_af = False
                        else:
                            _af_normalized = True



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
                                "source": "af_candidate" if _candidate_from_af else "native",

                            },

                            node_id=BUSINESS_ANALYZE,

                        )



                    # ── Sprint 5C: explicit NFR separation + story lint parity ───────────
                    from maf.agents.business_analyst import separate_nfr_candidates
                    _allowed_journeys_set = set(_ba_journeys or [])
                    _sep_constraints = list((_ba_cp.get("constraints")) or [])
                    if not _sep_constraints:
                        _sep_constraints = list(((state.brief or {}).get("constraints")) or [])
                    stories, _derived_from_selected = separate_nfr_candidates(
                        stories,
                        allowed_journeys=_allowed_journeys_set,
                        constraints=_sep_constraints,
                    )
                    _selected_base_derived = _af_derived_nfrs if _candidate_from_af else native_derived_nfrs
                    _merged_nfrs = (
                        list(_selected_base_derived)
                        + list(_derived_from_selected)
                        + list(native_derived_nfrs)
                    )
                    _nfr_dedupe: dict[tuple[str, str], dict[str, Any]] = {}
                    for _n in _merged_nfrs:
                        _k = (str(_n.get("category") or ""), str(_n.get("title") or ""))
                        if _k not in _nfr_dedupe:
                            _nfr_dedupe[_k] = _n
                    derived_nfrs = [_nfr_dedupe[k] for k in sorted(_nfr_dedupe.keys())]

                    # ── Journey distribution for audit ────────────────────────────────────

                    _journey_dist: dict[str, int] = {}

                    for _s in (stories or []):

                        _jk = str((_s.get("journey") or "unknown")).strip()

                        _journey_dist[_jk] = _journey_dist.get(_jk, 0) + 1

                    if _candidate_from_af:
                        _native_cmp_norm = normalize_ba_output(
                            list(native_stories),
                            allowed_personas=_norm_allowed or None,
                        )
                        _native_cmp_stories = list(_native_cmp_norm.stories)
                        auto_link_nfr_ids(_native_cmp_stories)
                        _native_cmp_stories, _native_cmp_derived_from_selected = separate_nfr_candidates(
                            _native_cmp_stories,
                            allowed_journeys=_allowed_journeys_set,
                            constraints=_sep_constraints,
                        )
                        _native_cmp_derived = list(native_derived_nfrs) + list(_native_cmp_derived_from_selected)

                        _ba_quality_breakdown = {
                            "native": _ba_compute_quality_breakdown(
                                stories=_native_cmp_stories,
                                derived_nfrs=_native_cmp_derived,
                                allowed_journeys=_allowed_journeys_set,
                                allowed_personas=set(_norm_allowed or []),
                            ),
                            "af": _ba_compute_quality_breakdown(
                                stories=stories,
                                derived_nfrs=derived_nfrs,
                                allowed_journeys=_allowed_journeys_set,
                                allowed_personas=set(_norm_allowed or []),
                            ),
                        }
                        _native_quality_score = _ba_quality_aggregate_score(_ba_quality_breakdown["native"])
                        _af_quality_score = _ba_quality_aggregate_score(_ba_quality_breakdown["af"])
                        _quality_delta = round(_af_quality_score - _native_quality_score, 4)
                        _ba_af_quality_errors = _ba_quality_errors(
                            native_breakdown=_ba_quality_breakdown["native"],
                            af_breakdown=_ba_quality_breakdown["af"],
                            native_score=_native_quality_score,
                            af_score=_af_quality_score,
                            threshold=_ba_quality_threshold,
                        )
                        _malformed_story_dropped_count = int(
                            (_ba_af_story_polish_summary.get("malformed_story_dropped_count") or 0)
                        )
                        _critical_missing_flows = [
                            str(x).strip()
                            for x in list(_ba_af_flow_stability_summary.get("critical_missing") or [])
                            if str(x).strip()
                        ]
                        _nfr_leak_count = _ba_nfr_leak_count_from_status_or_stories(
                            af_agent_status=_af_agent_status if isinstance(_af_agent_status, dict) else None,
                            stories=stories,
                        )
                        _hard_gate_errors, _hard_gate_metrics = _ba_runner_hard_gate_errors(
                            diagnostic_errors=_ba_af_quality_errors,
                            malformed_dropped_count=_malformed_story_dropped_count,
                            af_story_count=len(list(stories or [])),
                            critical_missing_flows=_critical_missing_flows,
                            nfr_leak_count=_nfr_leak_count,
                        )
                        _ba_selected_winner = _ba_select_winner_with_tolerance(
                            native_score=_native_quality_score,
                            af_score=_af_quality_score,
                            threshold=_ba_quality_threshold,
                            hard_gate_errors=_hard_gate_errors,
                        )
                        _ba_quality_compare = {
                            "native_score": _native_quality_score,
                            "af_score": _af_quality_score,
                            "delta": _quality_delta,
                            "winner": _ba_selected_winner,
                            "threshold": _ba_quality_threshold,
                        }
                        _ba_af_quality_errors = sorted(set(list(_ba_af_quality_errors or []) + list(_hard_gate_errors or [])))
                        _ba_story_quality_samples = _ba_compute_story_quality_samples(
                            native_stories=_native_cmp_stories,
                            af_stories=stories,
                            limit=3,
                        )
                        _ba_native_role_audit = _ba_strict_role_audit(
                            _native_cmp_stories,
                            _selected_allowed_roles,
                        )
                        _ba_af_role_audit = _ba_strict_role_audit(
                            stories,
                            _selected_allowed_roles,
                        )
                        _native_role_blockers = int(
                            (_ba_native_role_audit.get("summary") or {}).get("blocking_issue_count") or 0
                        )
                        _af_role_blockers = int(
                            (_ba_af_role_audit.get("summary") or {}).get("blocking_issue_count") or 0
                        )

                        # ── Persona coverage comparison ──────────────────────────────
                        _required_flows_for_gate = collect_required_flows(
                            list(state.rich_capabilities or [])
                        )
                        _ba_native_persona_coverage_report: dict[str, Any]
                        _ba_af_persona_coverage_report: dict[str, Any]
                        _native_persona_ok, _ba_native_persona_coverage_report = ba_persona_coverage_gate(
                            stories=_native_cmp_stories,
                            allowed_roles=list(_selected_allowed_roles or []),
                            depth=state.depth,
                            max_stories=state.max_stories,
                        )
                        _af_persona_ok, _ba_af_persona_coverage_report = ba_persona_coverage_gate(
                            stories=stories,
                            allowed_roles=list(_selected_allowed_roles or []),
                            depth=state.depth,
                            max_stories=state.max_stories,
                        )
                        _native_missing_personas = int(
                            _ba_native_persona_coverage_report.get("missing_persona_count") or 0
                        )
                        _af_missing_personas = int(
                            _ba_af_persona_coverage_report.get("missing_persona_count") or 0
                        )
                        _native_unexpected_personas = int(
                            _ba_native_persona_coverage_report.get("unexpected_persona_count") or 0
                        )
                        _af_unexpected_personas = int(
                            _ba_af_persona_coverage_report.get("unexpected_persona_count") or 0
                        )

                        # ── Flow coverage comparison ─────────────────────────────────
                        _ba_native_flow_coverage_summary: dict[str, Any]
                        _ba_af_flow_coverage_summary: dict[str, Any]
                        _native_flow_ok, _ba_native_flow_coverage_summary = ba_flow_coverage_gate(
                            stories=_native_cmp_stories,
                            required_flows=_required_flows_for_gate,
                            depth=state.depth,
                        )
                        _af_flow_ok, _ba_af_flow_coverage_summary = ba_flow_coverage_gate(
                            stories=stories,
                            required_flows=_required_flows_for_gate,
                            depth=state.depth,
                        )
                        _native_flow_ratio = float(
                            _ba_native_flow_coverage_summary.get("coverage_ratio") or 0.0
                        )
                        _af_flow_ratio = float(
                            _ba_af_flow_coverage_summary.get("coverage_ratio") or 0.0
                        )

                        _ba_role_governance_decision = {
                            "allowed_roles": list(_selected_allowed_roles or []),
                            "native_role_blockers": _native_role_blockers,
                            "af_role_blockers": _af_role_blockers,
                            "override_applied": False,
                            "reason": "not_evaluated",
                        }
                        _role_gate_force_af = False
                        _role_gate_force_native = False
                        if _af_role_blockers == 0 and _native_role_blockers > 0:
                            _role_gate_force_af = True
                            _ba_role_governance_decision.update(
                                {
                                    "override_applied": True,
                                    "reason": "native_rejected_role_governance_failed",
                                }
                            )
                        elif _native_role_blockers == 0 and _af_role_blockers > 0:
                            _role_gate_force_native = True
                            _ba_role_governance_decision.update(
                                {
                                    "override_applied": False,
                                    "reason": "af_rejected_role_governance_failed",
                                }
                            )
                        else:
                            _ba_role_governance_decision.update(
                                {"reason": "both_candidates_same_role_governance_status"}
                            )
                        _ba_native_domain_contamination_report = _ba_domain_contamination_report(
                            _native_cmp_stories,
                            _domain_for_quality,
                        )
                        _ba_af_domain_contamination_report = _ba_domain_contamination_report(
                            stories,
                            _domain_for_quality,
                        )
                        _native_domain_contamination_count = int(
                            (_ba_native_domain_contamination_report.get("summary") or {}).get("issue_count") or 0
                        )
                        _af_domain_contamination_count = int(
                            (_ba_af_domain_contamination_report.get("summary") or {}).get("issue_count") or 0
                        )
                        if _af_role_blockers == 0:
                            _ba_prefer_af_domain_alignment, _ba_domain_alignment_decision = _ba_should_prefer_af_for_domain_alignment(
                                domain_id=_domain_for_quality,
                                af_schema_valid=bool(_af_schema_valid),
                                af_story_count=len(list(stories or [])),
                                native_story_count=len(list(_native_cmp_stories or [])),
                                af_score=float(_af_quality_score or 0.0),
                                native_score=float(_native_quality_score or 0.0),
                                native_contamination_count=_native_domain_contamination_count,
                                af_contamination_count=_af_domain_contamination_count,
                                hard_errors=list(_ba_af_quality_errors or []),
                            )
                        else:
                            _ba_prefer_af_domain_alignment = False
                            _ba_domain_alignment_decision = {
                                "override_applied": False,
                                "reason": "af_role_governance_blockers_present",
                                "af_role_blockers": _af_role_blockers,
                                "domain": _domain_for_quality,
                            }
                        await emit_trace(
                            db=db,
                            session_id=session_id,
                            run_id=run_id,
                            agent="business_analyst",
                            type="runner.ba_domain_alignment_decision",
                            data={
                                "decision": _ba_domain_alignment_decision,
                                "native_report_summary": _ba_native_domain_contamination_report.get("summary"),
                                "af_report_summary": _ba_af_domain_contamination_report.get("summary"),
                                "native_issue_sample": list(_ba_native_domain_contamination_report.get("issues", []))[:5],
                                "af_issue_sample": list(_ba_af_domain_contamination_report.get("issues", []))[:5],
                            },
                            node_id=BUSINESS_ANALYZE,
                        )
                        await emit_trace(
                            db=db,
                            session_id=session_id,
                            run_id=run_id,
                            agent="business_analyst",
                            type="runner.ba_role_governance_decision",
                            data={
                                "decision": _ba_role_governance_decision,
                                "native_role_audit_summary": (_ba_native_role_audit.get("summary") or {}),
                                "af_role_audit_summary": (_ba_af_role_audit.get("summary") or {}),
                                "native_issue_sample": list(_ba_native_role_audit.get("issues", []))[:5],
                                "af_issue_sample": list(_ba_af_role_audit.get("issues", []))[:5],
                            },
                            node_id=BUSINESS_ANALYZE,
                        )
                        await emit_trace(
                            db=db,
                            session_id=session_id,
                            run_id=run_id,
                            agent="runner",
                            type="runner.ba_quality_compare",
                            data={
                                "node_id": BUSINESS_ANALYZE,
                                "native_score": _native_quality_score,
                                "af_score": _af_quality_score,
                                "delta": _quality_delta,
                                "winner": _ba_selected_winner,
                                "threshold": _ba_quality_threshold,
                                "errors": list(_ba_af_quality_errors),
                                "hard_gate_errors": list(_hard_gate_errors),
                                "hard_gate_metrics": dict(_hard_gate_metrics),
                            },
                            node_id=BUSINESS_ANALYZE,
                        )
                        _ba_quality_compare_emitted = True
                        _af_quality_passed = len(list(_hard_gate_errors or [])) == 0 and _ba_selected_winner == "af"
                        if _role_gate_force_af:
                            ba_source = BA_SOURCE_LLM
                            ba_fallback_reason = BA_FALLBACK_NONE
                            ba_selection_reason = "af_selected_after_role_governance"
                            _af_quality_passed = True
                            _af_replaced_native = True
                        elif _role_gate_force_native:
                            ba_source = BA_SOURCE_NATIVE_FALLBACK
                            ba_fallback_reason = BA_FALLBACK_AF_ROLE_GOVERNANCE_FAILED
                            ba_selection_reason = "af_rejected_role_governance_failed"
                            _af_quality_passed = False
                            stories = list(native_stories)
                            derived_nfrs = list(native_derived_nfrs)
                            _candidate_from_af = False
                            _journey_dist = {}
                            for _s in stories:
                                _jk = str((_s.get("journey") or "unknown")).strip()
                                _journey_dist[_jk] = _journey_dist.get(_jk, 0) + 1
                        elif _ba_prefer_af_domain_alignment:
                            ba_source = BA_SOURCE_LLM
                            ba_fallback_reason = BA_FALLBACK_NONE
                            ba_selection_reason = "af_selected_domain_alignment_override"
                            _af_quality_passed = True
                            _af_replaced_native = True
                            state = _append_warning(
                                state,
                                (
                                    "ba_domain_alignment_override: selected AF because native "
                                    f"had {_native_domain_contamination_count} domain contamination issue(s) "
                                    f"and AF had {_af_domain_contamination_count}."
                                ),
                            )
                        elif not _af_quality_passed:
                            ba_source = "af_fallback_to_native"
                            ba_fallback_reason = "af_quality_failed"
                            stories = list(native_stories)
                            derived_nfrs = list(native_derived_nfrs)
                            _candidate_from_af = False
                            _journey_dist = {}
                            for _s in stories:
                                _jk = str((_s.get("journey") or "unknown")).strip()
                                _journey_dist[_jk] = _journey_dist.get(_jk, 0) + 1

                        # ── Persona/flow coverage tiebreakers (repaired candidates) ──
                        # Applied after quality gate — if AF currently winning but
                        # has worse persona or flow coverage, switch to native.
                        if _candidate_from_af and not _role_gate_force_af:
                            if _af_unexpected_personas > _native_unexpected_personas:
                                ba_source = BA_SOURCE_NATIVE_FALLBACK
                                ba_fallback_reason = BA_FALLBACK_AF_ROLE_GOVERNANCE_FAILED
                                ba_selection_reason = "native_has_fewer_unexpected_personas"
                                _af_quality_passed = False
                                stories = list(native_stories)
                                derived_nfrs = list(native_derived_nfrs)
                                _candidate_from_af = False
                            elif _af_missing_personas > _native_missing_personas:
                                ba_source = BA_SOURCE_NATIVE_FALLBACK
                                ba_fallback_reason = BA_FALLBACK_AF_ROLE_GOVERNANCE_FAILED
                                ba_selection_reason = "native_has_better_persona_coverage"
                                _af_quality_passed = False
                                stories = list(native_stories)
                                derived_nfrs = list(native_derived_nfrs)
                                _candidate_from_af = False
                            elif _af_flow_ratio < _native_flow_ratio:
                                ba_source = BA_SOURCE_NATIVE_FALLBACK
                                ba_fallback_reason = BA_FALLBACK_AF_ROLE_GOVERNANCE_FAILED
                                ba_selection_reason = "native_has_better_flow_coverage"
                                _af_quality_passed = False
                                stories = list(native_stories)
                                derived_nfrs = list(native_derived_nfrs)
                                _candidate_from_af = False
                        if _candidate_from_af:
                            _journey_dist = {}
                            for _s in stories:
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

                    if _ba_collapsed and native_stories and _candidate_from_af:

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
                        derived_nfrs = list(native_derived_nfrs)
                        ba_source = "af_fallback_to_native"
                        ba_fallback_reason = "af_coverage_failed"
                        _candidate_from_af = False

                        # Recompute distribution for the log

                        _journey_dist = {}

                        for _s in stories:

                            _jk = str((_s.get("journey") or "unknown")).strip()

                            _journey_dist[_jk] = _journey_dist.get(_jk, 0) + 1



                    # Capture baseline before the validate/gap loop so _AF_STORY_FLOOR

                    # never drifts downward as dedupe shrinks the list on later iterations.

                    state = state.model_copy(update={

                        "stories": stories,
                        "derived_nfrs": derived_nfrs,

                        "baseline_story_count": len(stories),

                    })

                    # ── Hard coverage guard ───────────────────────────────────────────────

                    # Raises RuntimeError if coverage is still insufficient after

                    # the collapse-fallback.  This prevents silent degradation into

                    # downstream UIUX / LeadDev nodes that would mirror bad stories.

                    _final_unique_j = sorted({str(s.get("journey") or "") for s in (stories or []) if s.get("journey")})

                    _cp_journeys = list((_ba_cp.get("core_journeys")) or [])

                    _min_required = min(6, len(_cp_journeys)) if _cp_journeys else 2

                    if len(_final_unique_j) < _min_required and _candidate_from_af:
                        ba_source = "af_fallback_to_native"
                        ba_fallback_reason = "af_coverage_failed"
                        stories = list(native_stories)
                        derived_nfrs = list(native_derived_nfrs)
                        _candidate_from_af = False
                        _journey_dist = {}
                        for _s in stories:
                            _jk = str((_s.get("journey") or "unknown")).strip()
                            _journey_dist[_jk] = _journey_dist.get(_jk, 0) + 1
                        _final_unique_j = sorted({str(s.get("journey") or "") for s in (stories or []) if s.get("journey")})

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

                    _selected_role_audit_allowed = _selected_allowed_roles or _resolve_story_allowed_roles(state)

                    stories, _ba_ecommerce_role_repair_summary = _repair_ecommerce_role_flow_ownership(
                        list(stories or []),
                        _domain_for_quality,
                        _selected_role_audit_allowed,
                    )

                    stories, _ba_ecommerce_journey_remap_summary = _remap_ecommerce_journeys(
                        list(stories or []),
                        _domain_for_quality,
                    )

                    stories, _ba_finance_journey_remap_summary = _remap_finance_journeys(
                        list(stories or []),
                        _domain_for_quality,
                    )

                    _journey_dist = {}
                    for _s in stories:
                        _jk = str((_s.get("journey") or "unknown")).strip()
                        _journey_dist[_jk] = _journey_dist.get(_jk, 0) + 1

                    _ba_selected_role_audit = _ba_strict_role_audit(stories, _selected_role_audit_allowed)
                    _selected_role_blockers = int(
                        (_ba_selected_role_audit.get("summary") or {}).get("blocking_issue_count") or 0
                    )
                    _ba_role_flow_policy_report = _ba_domain_role_flow_policy_report(
                        stories,
                        _domain_for_quality,
                    )
                    _role_flow_blockers = int(
                        (_ba_role_flow_policy_report.get("summary") or {}).get("blocking_issue_count") or 0
                    )
                    _actor_mismatch_report = _build_ba_actor_mismatch_report(
                        stories,
                        _selected_role_audit_allowed,
                    )
                    _actor_mismatch_blockers = int(
                        (_actor_mismatch_report.get("summary") or {}).get("blocking_issue_count") or 0
                    )
                    _persona_coverage_report = _build_ba_persona_coverage_report(
                        stories,
                        _selected_role_audit_allowed,
                    )
                    _missing_persona_count = int(
                        (_persona_coverage_report.get("summary") or {}).get("missing_persona_count") or 0
                    )
                    if _selected_role_blockers > 0:
                        state = _append_warning(
                            state,
                            f"ba_role_governance_warn: selected stories contain {_selected_role_blockers} blocking role issue(s).",
                        )
                    if _role_flow_blockers > 0:
                        _domain_for_warn = _normalize_domain_alias(_domain_for_quality)
                        _warn_prefix = "ecommerce_role_flow_policy_warn" if _domain_for_warn == "ecommerce" else "ba_role_flow_policy_warn"
                        state = _append_warning(
                            state,
                            f"{_warn_prefix}: selected stories contain {_role_flow_blockers} domain role-flow policy issue(s).",
                        )
                    if _actor_mismatch_blockers > 0:
                        state = _append_warning(
                            state,
                            f"actor_mismatch_warn: {_actor_mismatch_blockers} issue(s).",
                        )
                    if _missing_persona_count > 0:
                        state = _append_warning(
                            state,
                            f"persona_coverage_warn: missing personas {list(_persona_coverage_report.get('missing_personas') or [])}.",
                        )
                    _ba_actor_mismatch_report = _actor_mismatch_report
                    _ba_persona_coverage_report = _persona_coverage_report

                    # ── Per-candidate + selected coverage reports ────────────────────
                    _ba_selected_persona_ok, _ba_selected_persona_coverage_report = ba_persona_coverage_gate(
                        stories=stories,
                        allowed_roles=list(_selected_role_audit_allowed or []),
                        depth=state.depth,
                        max_stories=state.max_stories,
                    )
                    _ba_selected_flow_coverage_report: dict[str, Any]
                    _, _ba_selected_flow_coverage_report = ba_flow_coverage_gate(
                        stories=stories,
                        required_flows=collect_required_flows(list(state.rich_capabilities or [])),
                        depth=state.depth,
                    )
                    if not _ba_selected_persona_ok:
                        state = _append_warning(
                            state,
                            f"ba_persona_coverage_gate_fail: "
                            f"unexpected={_ba_selected_persona_coverage_report.get('unexpected_persona_count')} "
                            f"missing={_ba_selected_persona_coverage_report.get('missing_persona_count')}",
                        )
                    _missing_flows_final = list(
                        (_ba_selected_flow_coverage_report.get("missing_flows") or [])
                    )
                    if _missing_flows_final:
                        state = _append_warning(
                            state,
                            f"ba_flow_coverage_gate_fail: missing_flows={_missing_flows_final}",
                        )

                    # Sprint 11 final BA gate hardening: detect -> repair -> re-gate.
                    _resolver_capabilities = list(state.rich_capabilities or [])
                    if not _resolver_capabilities:
                        _resolver_capabilities = list(((state.brief or {}).get("capabilities")) or [])
                    _required_flows_final = collect_required_flows(_resolver_capabilities)
                    _effective_max_stories = _effective_ba_story_budget(
                        state=state,
                        stories=stories,
                        ba_target=_ba_target,
                    )
                    _repair_story_cap = _effective_max_stories + 2
                    _strict_ba_final_governance = (
                        os.getenv("MAF_STRICT_BA_FINAL_GOVERNANCE", "0").strip() == "1"
                    )

                    _ba_final_governance_pre_repair = {
                        "role_blockers": int(_selected_role_blockers),
                        "persona_gate_passed": bool(_ba_selected_persona_ok),
                        "flow_gate_passed": not bool(_missing_flows_final),
                        "missing_personas": list(_ba_selected_persona_coverage_report.get("missing_personas") or []),
                        "missing_flows": list(_missing_flows_final or []),
                    }

                    stories, _ba_generic_role_repair_summary = _repair_generic_role_mentions(
                        stories=list(stories or []),
                        allowed_roles=list(_selected_role_audit_allowed or []),
                        domain_id=_domain_for_quality,
                    )
                    stories, _ba_unexpected_persona_repair_summary = repair_unexpected_story_personas(
                        stories=list(stories or []),
                        allowed_roles=list(_selected_role_audit_allowed or []),
                        domain=_normalize_domain_alias(_domain_for_quality),
                        journey_persona_map=None,
                    )
                    stories, _ba_selected_flow_ref_repair_summary = _repair_selected_flow_refs_and_metadata(
                        stories=list(stories or []),
                        capabilities=_resolver_capabilities,
                        required_flows=_required_flows_final,
                    )

                    _ba_selected_role_audit = _ba_strict_role_audit(stories, _selected_role_audit_allowed)
                    _selected_role_blockers = int(
                        (_ba_selected_role_audit.get("summary") or {}).get("blocking_issue_count") or 0
                    )
                    _ba_selected_persona_ok, _ba_selected_persona_coverage_report = ba_persona_coverage_gate(
                        stories=stories,
                        allowed_roles=list(_selected_role_audit_allowed or []),
                        depth=state.depth,
                        max_stories=_effective_max_stories,
                    )
                    _ba_selected_flow_ok, _ba_selected_flow_coverage_report = ba_flow_coverage_gate(
                        stories=stories,
                        required_flows=_required_flows_final,
                        depth=state.depth,
                    )
                    _missing_flows_final = list(
                        (_ba_selected_flow_coverage_report.get("missing_flows") or [])
                    )

                    _ba_multipurpose_add_summary: dict[str, Any] = {
                        "status": "skipped",
                        "repair_story_cap": int(_repair_story_cap),
                        "budget_remaining": max(0, int(_repair_story_cap) - len(list(stories or []))),
                        "added_count": 0,
                        "added": [],
                        "pairings": [],
                    }
                    _needs_synthetic_repair = (
                        _selected_role_blockers > 0
                        or (not _ba_selected_persona_ok)
                        or (not _ba_selected_flow_ok)
                    )
                    if _needs_synthetic_repair:
                        stories, _ba_multipurpose_add_summary = _add_multipurpose_governance_stories(
                            stories=list(stories or []),
                            missing_personas=list(_ba_selected_persona_coverage_report.get("missing_personas") or []),
                            missing_flows=list(_ba_selected_flow_coverage_report.get("missing_flows") or []),
                            repair_story_cap=_repair_story_cap,
                            domain_id=_normalize_domain_alias(_domain_for_quality),
                            allowed_roles=list(_selected_role_audit_allowed or []),
                            capabilities=_resolver_capabilities,
                        )
                        _ba_selected_role_audit = _ba_strict_role_audit(stories, _selected_role_audit_allowed)
                        _selected_role_blockers = int(
                            (_ba_selected_role_audit.get("summary") or {}).get("blocking_issue_count") or 0
                        )
                        _ba_selected_persona_ok, _ba_selected_persona_coverage_report = ba_persona_coverage_gate(
                            stories=stories,
                            allowed_roles=list(_selected_role_audit_allowed or []),
                            depth=state.depth,
                            max_stories=_effective_max_stories,
                        )
                        _ba_selected_flow_ok, _ba_selected_flow_coverage_report = ba_flow_coverage_gate(
                            stories=stories,
                            required_flows=_required_flows_final,
                            depth=state.depth,
                        )
                        _missing_flows_final = list(
                            (_ba_selected_flow_coverage_report.get("missing_flows") or [])
                        )

                    _legacy_persona_coverage_report = _build_ba_persona_coverage_report(
                        stories,
                        _selected_role_audit_allowed,
                    )
                    _ba_persona_coverage_report = _ba_selected_persona_coverage_report
                    _missing_persona_count = int(
                        (_ba_selected_persona_coverage_report.get("missing_persona_count") or 0)
                    )

                    _ba_final_governance_post_repair = {
                        "role_blockers": int(_selected_role_blockers),
                        "persona_gate_passed": bool(_ba_selected_persona_ok),
                        "flow_gate_passed": bool(_ba_selected_flow_ok),
                        "missing_personas": list(_ba_selected_persona_coverage_report.get("missing_personas") or []),
                        "missing_flows": list(_missing_flows_final or []),
                    }
                    _ba_final_governance_blocking = bool(
                        _selected_role_blockers > 0
                        or not _ba_selected_persona_ok
                        or not _ba_selected_flow_ok
                    )
                    _ba_final_governance_blockers = {
                        "role_blockers": int(_selected_role_blockers),
                        "missing_persona_count": int(_ba_selected_persona_coverage_report.get("missing_persona_count") or 0),
                        "missing_flow_count": int(_ba_selected_flow_coverage_report.get("missing_flow_count") or 0),
                        "codes": sorted(
                            [
                                code
                                for code, cond in (
                                    ("ba_role_governance_blockers", _selected_role_blockers > 0),
                                    ("ba_persona_coverage_gate_fail", not _ba_selected_persona_ok),
                                    ("ba_flow_coverage_gate_fail", not _ba_selected_flow_ok),
                                )
                                if cond
                            ]
                        ),
                    }
                    _ba_final_repair_budget = {
                        "effective_max_stories": int(_effective_max_stories),
                        "repair_story_cap": int(_repair_story_cap),
                        "repair_added_count": int(_ba_multipurpose_add_summary.get("added_count") or 0),
                    }
                    _ba_final_multipurpose_pairing_summary = {
                        "pairings": list(_ba_multipurpose_add_summary.get("pairings") or []),
                        "added": list(_ba_multipurpose_add_summary.get("added") or []),
                    }
                    if _ba_final_governance_blocking:
                        _blocking_msg = (
                            f"ba_final_selected_governance_failed: role_blockers={_selected_role_blockers}; "
                            f"missing_personas={int(_ba_selected_persona_coverage_report.get('missing_persona_count') or 0)}; "
                            f"missing_flows={int(_ba_selected_flow_coverage_report.get('missing_flow_count') or 0)}"
                        )
                        state = _append_warning(state, _blocking_msg)
                        if _strict_ba_final_governance:
                            raise RuntimeError(
                                {
                                    "message": "BA final selected governance failed.",
                                    "blockers": _ba_final_governance_blockers,
                                    "pre_repair": _ba_final_governance_pre_repair,
                                    "post_repair": _ba_final_governance_post_repair,
                                    "repair_budget": _ba_final_repair_budget,
                                }
                            )

                    if ba_mode == "active" and _candidate_from_af:
                        ba_source = "af_llm"
                        ba_fallback_reason = None
                        if ba_selection_reason != "af_selected_domain_alignment_override":
                            ba_selection_reason = "active_llm_passed_all_gates"
                        _af_called = True
                        _af_returned = True
                        _af_schema_valid = True
                        _af_replaced_native = True
                        _af_normalized = True
                        _af_quality_passed = True

                    _nfr_merge_final: dict[tuple[str, str], dict[str, Any]] = {}
                    for _n in list(derived_nfrs or []) + list(native_derived_nfrs or []):
                        _k = (str(_n.get("category") or ""), str(_n.get("title") or ""))
                        if _k not in _nfr_merge_final:
                            _nfr_merge_final[_k] = _n
                    derived_nfrs = [_nfr_merge_final[k] for k in sorted(_nfr_merge_final.keys())]

                    from maf.agents._schema_guard import sha256_of_obj
                    _af_raw_output_summary = {
                        "story_count": int(_af_summary_raw.get("story_count") or 0),
                        "derived_nfrs_count": int(_af_summary_raw.get("derived_nfrs_count") or 0),
                        "unique_journeys": int(_af_summary_raw.get("unique_journeys") or 0),
                        "unique_personas": int(_af_summary_raw.get("unique_personas") or 0),
                        "titles_sample": list(_af_summary_raw.get("titles_sample") or []),
                        "output_sha256": sha256_of_obj(_af_output) if _af_called else None,
                    }
                    _native_output_summary = {
                        "story_count": int(_native_summary.get("story_count") or 0),
                        "derived_nfrs_count": int(_native_summary.get("derived_nfrs_count") or 0),
                        "unique_journeys": int(_native_summary.get("unique_journeys") or 0),
                        "unique_personas": int(_native_summary.get("unique_personas") or 0),
                        "titles_sample": list(_native_summary.get("titles_sample") or []),
                    }

                    ba_af_status = {
                        "mode": ba_mode,
                        "af_called": bool(_af_called),
                        "af_returned": bool(_af_returned),
                        "af_schema_valid": bool(_af_schema_valid),
                        "af_normalized": bool(_af_normalized),
                        "af_candidate_built": bool(_af_candidate_built),
                        "af_selected": bool(ba_mode == "active" and _candidate_from_af),
                        "af_quality_passed": bool(_af_quality_passed),
                        "af_replaced_native": bool(_af_replaced_native),
                        "grounding_summary": _ba_af_grounding_summary,
                        "trace_summary": _ba_af_trace_summary,
                        "genericity_summary": _ba_af_genericity_summary,
                        "flow_coverage_summary": _ba_af_flow_coverage_summary,
                        "story_grammar_summary": _ba_af_story_grammar_summary,
                        "story_semantic_repair_summary": _ba_af_story_semantic_repair_summary,
                        "story_polish_summary": _ba_af_story_polish_summary,
                        "flow_coherence_summary": _ba_af_flow_coherence_summary,
                        "missing_journeys_after_cleanup": list(_ba_missing_journeys_after_cleanup or []),
                        "missing_journeys_after_cleanup_count": int(_ba_missing_journeys_after_cleanup_count or 0),
                        "missing_flows_after_cleanup": list(_ba_missing_flows_after_cleanup or []),
                        "missing_flows_after_cleanup_count": int(_ba_missing_flows_after_cleanup_count or 0),
                        "injected_journeys_count": int(_ba_injected_journeys_count or 0),
                        "injected_flows_count": int(_ba_injected_flows_count or 0),
                        "force_keep_counts": dict(_ba_force_keep_counts or {}),
                        "ba_af_duplicate_summary": _ba_af_duplicate_summary,
                        "ba_af_flow_stability_summary": _ba_af_flow_stability_summary,
                        "ba_af_semantic_repair_summary": _ba_af_semantic_repair_summary,
                        "fallback_reason": ba_fallback_reason,
                    }

                    if _af_called and not _ba_quality_compare_emitted:
                        await emit_trace(
                            db=db,
                            session_id=session_id,
                            run_id=run_id,
                            agent="runner",
                            type="runner.ba_quality_compare",
                            data={
                                "node_id": BUSINESS_ANALYZE,
                                "native_score": float(_ba_quality_compare.get("native_score") or 0.0),
                                "af_score": float(_ba_quality_compare.get("af_score") or 0.0),
                                "delta": float(_ba_quality_compare.get("delta") or 0.0),
                                "winner": str(_ba_quality_compare.get("winner") or "native"),
                                "threshold": float(_ba_quality_compare.get("threshold") or _ba_quality_threshold),
                                "errors": list(_ba_af_quality_errors or []),
                            },
                            node_id=BUSINESS_ANALYZE,
                        )

                    ba_source, ba_fallback_reason = _normalize_ba_source_decision(
                        ba_source=ba_source,
                        ba_fallback_reason=ba_fallback_reason,
                    )

                    await emit_trace(
                        db=db,
                        session_id=session_id,
                        run_id=run_id,
                        agent="runner",
                        type="ba.source_selected",
                        data={
                            "mode": ba_mode,
                            "source": ba_source,
                            "fallback_reason": ba_fallback_reason,
                            "selected_reason": ba_selection_reason,
                            "native_story_count": len(native_stories or []),
                            "af_story_count": len(_af_stories or []),
                            "accepted_story_count": len(stories or []),
                            "native_score": float(_ba_quality_compare.get("native_score") or 0.0),
                            "af_score": float(_ba_quality_compare.get("af_score") or 0.0),
                            "hard_gate_errors": list(_hard_gate_errors or []),
                            "af_schema_valid": bool(_af_schema_valid),
                            "af_called": bool(_af_called),
                            "af_selected": bool(ba_source == BA_SOURCE_LLM),
                        },
                        node_id=BUSINESS_ANALYZE,
                    )

                    await emit_trace(
                        db=db,
                        session_id=session_id,
                        run_id=run_id,
                        agent="runner",
                        type="runner.ba_source_selected",
                        data={
                            "node_id": BUSINESS_ANALYZE,
                            "ba_mode": ba_mode,
                            "ba_source": ba_source,
                            "ba_fallback_reason": ba_fallback_reason,
                            "selected_story_count": len(stories or []),
                            "selected_derived_nfrs_count": len(derived_nfrs or []),
                            "ba_candidate_compare": _candidate_compare,
                            "ba_quality_compare": _ba_quality_compare,
                            "ba_af_quality_errors": list(_ba_af_quality_errors or []),
                            "ba_af_journey_repairs": list(ba_af_journey_repairs or []),
                            "ba_af_normalization_errors": list(ba_af_normalization_errors or []),
                            "ba_af_journey_resolution_debug": list(ba_af_journey_resolution_debug or []),
                            "ba_af_grounding_summary": _ba_af_grounding_summary,
                            "ba_af_trace_summary": _ba_af_trace_summary,
                            "ba_af_genericity_summary": _ba_af_genericity_summary,
                            "ba_af_flow_coverage_summary": _ba_af_flow_coverage_summary,
                            "ba_af_story_grammar_summary": _ba_af_story_grammar_summary,
                            "ba_af_story_semantic_repair_summary": _ba_af_story_semantic_repair_summary,
                            "ba_af_story_polish_summary": _ba_af_story_polish_summary,
                            "ba_af_flow_coherence_summary": _ba_af_flow_coherence_summary,
                            "ba_missing_journeys_after_cleanup": list(_ba_missing_journeys_after_cleanup or []),
                            "ba_missing_journeys_after_cleanup_count": int(_ba_missing_journeys_after_cleanup_count or 0),
                            "ba_missing_flows_after_cleanup": list(_ba_missing_flows_after_cleanup or []),
                            "ba_missing_flows_after_cleanup_count": int(_ba_missing_flows_after_cleanup_count or 0),
                            "ba_injected_journeys_count": int(_ba_injected_journeys_count or 0),
                            "ba_injected_flows_count": int(_ba_injected_flows_count or 0),
                            "ba_force_keep_counts": dict(_ba_force_keep_counts or {}),
                            "ba_af_duplicate_summary": _ba_af_duplicate_summary,
                            "ba_af_flow_stability_summary": _ba_af_flow_stability_summary,
                            "ba_af_semantic_repair_summary": _ba_af_semantic_repair_summary,
                            "ba_native_role_audit": _ba_native_role_audit,
                            "ba_af_role_audit": _ba_af_role_audit,
                            "ba_selected_role_audit": _ba_selected_role_audit,
                            "ba_role_governance_decision": _ba_role_governance_decision,
                            "ba_role_flow_policy_report": _ba_role_flow_policy_report,
                            "ba_finance_journey_remap_summary": _ba_finance_journey_remap_summary,
                            "ba_ecommerce_role_repair_summary": _ba_ecommerce_role_repair_summary,
                            "ba_ecommerce_journey_remap_summary": _ba_ecommerce_journey_remap_summary,
                            "ba_persona_coverage_report": _ba_persona_coverage_report,
                            "ba_actor_mismatch_report": _ba_actor_mismatch_report,
                            "af_parse_errors": _af_parse_errors,
                        },
                        node_id=BUSINESS_ANALYZE,
                    )

                    _mode_up = ba_mode.upper()
                    _source_up = ba_source.upper()
                    if ba_source == BA_SOURCE_LLM:
                        if ba_af_journey_repairs:
                            logger.info(
                                "[BA][MODE=%s][SOURCE=%s][REPAIRS=%d] stories=%d journeys=%d personas=%d derived_nfrs=%d",
                                _mode_up,
                                _source_up,
                                len(list(ba_af_journey_repairs or [])),
                                len(stories or []),
                                len({str(s.get('journey') or '') for s in (stories or []) if s.get('journey')}),
                                len({str(s.get('persona') or '') for s in (stories or []) if s.get('persona')}),
                                len(derived_nfrs or []),
                            )
                        else:
                            logger.info(
                                "[BA][MODE=%s][SOURCE=%s] stories=%d journeys=%d personas=%d derived_nfrs=%d",
                                _mode_up,
                                _source_up,
                                len(stories or []),
                                len({str(s.get('journey') or '') for s in (stories or []) if s.get('journey')}),
                                len({str(s.get('persona') or '') for s in (stories or []) if s.get('persona')}),
                                len(derived_nfrs or []),
                            )
                    elif ba_source == BA_SOURCE_NATIVE_FALLBACK:
                        if str(ba_fallback_reason or "") == "af_quality_failed":
                            _hard_failed_checks = ",".join(list(_hard_gate_errors or [])) or "none"
                            _diag_failed_checks = ",".join(list(_ba_af_quality_errors or [])) or "none"
                            _critical_missing_dbg = ",".join(list(_critical_missing_flows or [])) or "none"
                            _flow_coh_repaired = int(_ba_af_flow_coherence_summary.get("repaired") or 0)
                            _flow_coh_dropped = int(_ba_af_flow_coherence_summary.get("dropped") or 0)
                            _missing_after_cleanup_dbg = ",".join(list(_ba_missing_flows_after_cleanup or [])) or "none"
                            _missing_journeys_after_cleanup_dbg = ",".join(list(_ba_missing_journeys_after_cleanup or [])) or "none"
                            logger.warning(
                                "[BA][MODE=%s][SOURCE=%s][REASON=%s] af_score=%.4f native_score=%.4f delta=%.4f failed_checks=%s hard_gate_errors=%s critical_missing_flows=%s malformed_story_dropped_count=%d malformed_story_rate=%.4f nfr_leak_count=%d flow_coherence_repaired=%d flow_coherence_dropped=%d missing_journeys_after_cleanup=%s missing_flows_after_cleanup=%s injected_journeys_count=%d injected_flows_count=%d force_keep_counts=%s diagnostic_checks=%s native_stories=%d af_stories=%d",
                                _mode_up,
                                _source_up,
                                str(ba_fallback_reason or "").upper(),
                                float(_ba_quality_compare.get("af_score") or 0.0),
                                float(_ba_quality_compare.get("native_score") or 0.0),
                                float(_ba_quality_compare.get("delta") or 0.0),
                                _hard_failed_checks,
                                _hard_failed_checks,
                                _critical_missing_dbg,
                                int(_hard_gate_metrics.get("malformed_story_dropped_count") or 0),
                                float(_hard_gate_metrics.get("malformed_story_rate") or 0.0),
                                int(_hard_gate_metrics.get("nfr_leak_count") or 0),
                                _flow_coh_repaired,
                                _flow_coh_dropped,
                                _missing_journeys_after_cleanup_dbg,
                                _missing_after_cleanup_dbg,
                                int(_ba_injected_journeys_count or 0),
                                int(_ba_injected_flows_count or 0),
                                json.dumps(_ba_force_keep_counts or {}, ensure_ascii=True, sort_keys=True),
                                _diag_failed_checks,
                                len(native_stories or []),
                                int(_af_summary.get("story_count") or 0),
                            )
                        elif str(ba_fallback_reason or "") == "af_normalization_failed":
                            logger.warning(
                                "[BA][MODE=%s][SOURCE=%s][REASON=%s] errors=%s repairs=%s native_stories=%d af_stories=%d",
                                _mode_up,
                                _source_up,
                                str(ba_fallback_reason or "").upper(),
                                ",".join(list(ba_af_normalization_errors or [])) or "none",
                                ",".join(list(ba_af_journey_repairs or [])) or "none",
                                len(native_stories or []),
                                int(_af_summary.get("story_count") or 0),
                            )
                        else:
                            logger.warning(
                                "[BA][MODE=%s][SOURCE=%s][REASON=%s] native_stories=%d af_stories=%d",
                                _mode_up,
                                _source_up,
                                str(ba_fallback_reason or "").upper(),
                                len(native_stories or []),
                                int(_af_summary.get("story_count") or 0),
                            )
                    elif ba_source == BA_SOURCE_SHADOW_NATIVE:
                        logger.info(
                            "[BA][MODE=%s][SOURCE=%s] native_stories=%d af_stories=%d",
                            _mode_up,
                            _source_up,
                            len(native_stories or []),
                            int(_af_summary.get("story_count") or 0),
                        )
                    else:
                        logger.info(
                            "[BA][MODE=%s][SOURCE=%s][REASON=%s]",
                            _mode_up,
                            _source_up,
                            str(ba_fallback_reason or "af_not_called").upper(),
                        )

                    _story_allowed_roles = _resolve_story_allowed_roles(state)
                    _story_role_consistency_report = build_story_role_consistency_report(
                        stories=list(stories or []),
                        allowed_roles=_story_allowed_roles,
                    )
                    _story_role_summary = dict(_story_role_consistency_report.get("summary") or {})
                    if int(_story_role_summary.get("issue_count") or 0) > 0:
                        state = _append_warning(
                            state,
                            f"story_role_consistency_warn: issues={int(_story_role_summary.get('issue_count') or 0)}",
                        )

                    await emit_trace(
                        db=db,
                        session_id=session_id,
                        run_id=run_id,
                        agent="runner",
                        type="runner.story_role_consistency",
                        data={
                            "node_id": BUSINESS_ANALYZE,
                            "summary": _story_role_summary,
                            "issues_sample": list((_story_role_consistency_report.get("issues") or []))[:5],
                        },
                        node_id=BUSINESS_ANALYZE,
                    )
                    await emit_trace(
                        db=db,
                        session_id=session_id,
                        run_id=run_id,
                        agent="runner",
                        type="runner.ba_post_selection_governance",
                        data={
                            "node_id": BUSINESS_ANALYZE,
                            "ecommerce_role_repair_summary": _ba_ecommerce_role_repair_summary,
                            "ecommerce_journey_remap_summary": _ba_ecommerce_journey_remap_summary,
                            "finance_journey_remap_summary": _ba_finance_journey_remap_summary,
                            "generic_role_repair_summary": _ba_generic_role_repair_summary if "_ba_generic_role_repair_summary" in dir() else {},
                            "unexpected_persona_repair_summary": _ba_unexpected_persona_repair_summary if "_ba_unexpected_persona_repair_summary" in dir() else {},
                            "selected_flow_ref_repair_summary": _ba_selected_flow_ref_repair_summary if "_ba_selected_flow_ref_repair_summary" in dir() else {},
                            "multipurpose_add_summary": _ba_multipurpose_add_summary if "_ba_multipurpose_add_summary" in dir() else {},
                            "role_flow_policy_summary": (_ba_role_flow_policy_report.get("summary") or {}),
                            "actor_mismatch_summary": (_ba_actor_mismatch_report.get("summary") or {}),
                            "persona_coverage_summary": (_ba_persona_coverage_report.get("summary") or {}),
                            "legacy_persona_coverage_summary": (_legacy_persona_coverage_report.get("summary") or {}) if "_legacy_persona_coverage_report" in dir() else {},
                            "selected_flow_coverage_summary": _ba_selected_flow_coverage_report if "_ba_selected_flow_coverage_report" in dir() else {},
                            "final_governance_pre_repair": _ba_final_governance_pre_repair if "_ba_final_governance_pre_repair" in dir() else {},
                            "final_governance_post_repair": _ba_final_governance_post_repair if "_ba_final_governance_post_repair" in dir() else {},
                            "final_governance_blocking": bool(_ba_final_governance_blocking) if "_ba_final_governance_blocking" in dir() else False,
                            "final_governance_blockers": _ba_final_governance_blockers if "_ba_final_governance_blockers" in dir() else {},
                            "final_repair_budget": _ba_final_repair_budget if "_ba_final_repair_budget" in dir() else {},
                        },
                        node_id=BUSINESS_ANALYZE,
                    )
                    _thread_log(
                        agent_name="Business_Analyze",
                        role="system",
                        content="story_role_consistency_report",
                        content_json={
                            "summary": _story_role_summary,
                            "issues_sample": list((_story_role_consistency_report.get("issues") or []))[:5],
                        },
                    )

                    state = state.model_copy(update={
                        "stories": stories,
                        "derived_nfrs": derived_nfrs,
                        "baseline_story_count": len(stories),
                        "ba_domain_alignment_decision": _ba_domain_alignment_decision,
                        "ba_native_domain_contamination_report": _ba_native_domain_contamination_report,
                        "ba_af_domain_contamination_report": _ba_af_domain_contamination_report,
                        "ba_native_role_audit": _ba_native_role_audit,
                        "ba_af_role_audit": _ba_af_role_audit,
                        "ba_selected_role_audit": _ba_selected_role_audit,
                        "ba_role_governance_decision": _ba_role_governance_decision,
                        "ba_role_flow_policy_report": _ba_role_flow_policy_report,
                        "ba_finance_journey_remap_summary": _ba_finance_journey_remap_summary,
                        "ba_ecommerce_role_repair_summary": _ba_ecommerce_role_repair_summary,
                        "ba_ecommerce_journey_remap_summary": _ba_ecommerce_journey_remap_summary,
                        "ba_persona_coverage_report": _ba_persona_coverage_report,
                        "ba_legacy_persona_coverage_report": _legacy_persona_coverage_report if "_legacy_persona_coverage_report" in dir() else {},
                        "ba_selected_persona_coverage_report": _ba_selected_persona_coverage_report if "_ba_selected_persona_coverage_report" in dir() else {},
                        "ba_native_persona_coverage_report": _ba_native_persona_coverage_report if "_ba_native_persona_coverage_report" in dir() else {},
                        "ba_af_persona_coverage_report": _ba_af_persona_coverage_report if "_ba_af_persona_coverage_report" in dir() else {},
                        "ba_selected_flow_coverage_report": _ba_selected_flow_coverage_report if "_ba_selected_flow_coverage_report" in dir() else {},
                        "ba_native_flow_coverage_summary": _ba_native_flow_coverage_summary if "_ba_native_flow_coverage_summary" in dir() else {},
                        "ba_af_flow_coverage_summary": _ba_af_flow_coverage_summary if "_ba_af_flow_coverage_summary" in dir() else {},
                        "ba_generic_role_repair_summary": _ba_generic_role_repair_summary if "_ba_generic_role_repair_summary" in dir() else {},
                        "ba_unexpected_persona_repair_summary": _ba_unexpected_persona_repair_summary if "_ba_unexpected_persona_repair_summary" in dir() else {},
                        "ba_selected_flow_ref_repair_summary": _ba_selected_flow_ref_repair_summary if "_ba_selected_flow_ref_repair_summary" in dir() else {},
                        "ba_final_multipurpose_pairing_summary": _ba_final_multipurpose_pairing_summary if "_ba_final_multipurpose_pairing_summary" in dir() else {},
                        "ba_final_governance_pre_repair": _ba_final_governance_pre_repair if "_ba_final_governance_pre_repair" in dir() else {},
                        "ba_final_governance_post_repair": _ba_final_governance_post_repair if "_ba_final_governance_post_repair" in dir() else {},
                        "ba_final_repair_budget": _ba_final_repair_budget if "_ba_final_repair_budget" in dir() else {},
                        "ba_final_governance_blocking": bool(_ba_final_governance_blocking) if "_ba_final_governance_blocking" in dir() else False,
                        "ba_final_governance_blockers": _ba_final_governance_blockers if "_ba_final_governance_blockers" in dir() else {},
                        "ba_actor_mismatch_report": _ba_actor_mismatch_report,
                        "story_role_consistency_report": _story_role_consistency_report,
                        "allowed_roles": _selected_allowed_roles or list(state.allowed_roles or []),
                        "rich_roles": _selected_allowed_roles or state.rich_roles,
                        "ba_mode": ba_mode,
                        "ba_source": ba_source,
                        "ba_fallback_reason": ba_fallback_reason,
                        "ba_selection_reason": ba_selection_reason,
                        "ba_af_status": ba_af_status,
                        "ba_af_raw_output_summary": _af_raw_output_summary,
                        "ba_native_output_summary": _native_output_summary,
                        "ba_af_raw_preview": _ba_af_raw_preview,
                        "ba_native_preview": _ba_native_preview,
                        "ba_af_journey_repairs": list(ba_af_journey_repairs or []),
                        "ba_af_normalization_errors": list(ba_af_normalization_errors or []),
                        "ba_af_journey_resolution_debug": list(ba_af_journey_resolution_debug or []),
                        "ba_candidate_compare": _candidate_compare,
                        "ba_quality_compare": _ba_quality_compare,
                        "ba_quality_breakdown": _ba_quality_breakdown,
                        "ba_af_quality_errors": list(_ba_af_quality_errors or []),
                        "ba_story_quality_samples": list(_ba_story_quality_samples or []),
                        "ba_af_grounding_summary": _ba_af_grounding_summary,
                        "ba_af_trace_summary": _ba_af_trace_summary,
                        "ba_af_genericity_summary": _ba_af_genericity_summary,
                        "ba_af_flow_coverage_summary": _ba_af_flow_coverage_summary,
                        "ba_af_story_grammar_summary": _ba_af_story_grammar_summary,
                        "ba_af_story_semantic_repair_summary": _ba_af_story_semantic_repair_summary,
                        "ba_af_story_polish_summary": _ba_af_story_polish_summary,
                        "ba_af_flow_coherence_summary": _ba_af_flow_coherence_summary,
                        "ba_af_duplicate_summary": _ba_af_duplicate_summary,
                        "ba_af_flow_stability_summary": _ba_af_flow_stability_summary,
                        "ba_af_semantic_repair_summary": _ba_af_semantic_repair_summary,
                        "ba_domain_alignment_decision": _ba_domain_alignment_decision,
                        "ba_native_domain_contamination_report": _ba_native_domain_contamination_report,
                        "ba_af_domain_contamination_report": _ba_af_domain_contamination_report,
                        "ba_native_role_audit": _ba_native_role_audit,
                        "ba_af_role_audit": _ba_af_role_audit,
                        "ba_selected_role_audit": _ba_selected_role_audit,
                        "ba_role_governance_decision": _ba_role_governance_decision,
                        "ba_role_flow_policy_report": _ba_role_flow_policy_report,
                        "ba_finance_journey_remap_summary": _ba_finance_journey_remap_summary,
                        "ba_ecommerce_role_repair_summary": _ba_ecommerce_role_repair_summary,
                        "ba_ecommerce_journey_remap_summary": _ba_ecommerce_journey_remap_summary,
                        "ba_persona_coverage_report": _ba_persona_coverage_report,
                        "ba_actor_mismatch_report": _ba_actor_mismatch_report,
                        "selected_story_count": len(stories or []),
                        "selected_derived_nfrs_count": len(derived_nfrs or []),
                    })

                    _thread_log(

                        agent_name="Business_Analyze",

                        role="assistant",

                        content="agent_completed",

                        content_json={

                            "stories_count": len(list(stories or [])),

                            "unique_journeys": len(_journey_dist),

                            "journey_distribution": _journey_dist,

                            "unique_personas": len({str(s.get("persona") or "") for s in (stories or [])}),
                            "derived_nfrs_count": len(derived_nfrs or []),

                            "af_mode": (af_res or {}).get("mode"),
                            "ba_mode": ba_mode,
                            "ba_source": ba_source,
                            "ba_fallback_reason": ba_fallback_reason,
                            "ba_selection_reason": ba_selection_reason,
                            "selected_story_count": len(stories or []),
                            "selected_derived_nfrs_count": len(derived_nfrs or []),
                            "ba_af_raw_output_summary": _af_raw_output_summary,
                            "ba_native_output_summary": _native_output_summary,
                            "ba_af_raw_preview": _ba_af_raw_preview,
                            "ba_native_preview": _ba_native_preview,
                            "ba_af_journey_repairs": list(ba_af_journey_repairs or []),
                            "ba_candidate_compare": _candidate_compare,
                            "ba_af_normalization_errors": list(ba_af_normalization_errors or []),
                            "ba_af_journey_resolution_debug": list(ba_af_journey_resolution_debug or []),
                            "ba_quality_compare": _ba_quality_compare,
                            "ba_quality_breakdown": _ba_quality_breakdown,
                            "ba_af_quality_errors": list(_ba_af_quality_errors or []),
                            "ba_story_quality_samples": list(_ba_story_quality_samples or []),
                            "ba_af_grounding_summary": _ba_af_grounding_summary,
                            "ba_af_trace_summary": _ba_af_trace_summary,
                            "ba_af_genericity_summary": _ba_af_genericity_summary,
                            "ba_af_flow_coverage_summary": _ba_af_flow_coverage_summary,
                            "ba_af_story_grammar_summary": _ba_af_story_grammar_summary,
                            "ba_af_story_semantic_repair_summary": _ba_af_story_semantic_repair_summary,
                            "ba_af_story_polish_summary": _ba_af_story_polish_summary,
                            "ba_af_duplicate_summary": _ba_af_duplicate_summary,
                            "ba_af_flow_stability_summary": _ba_af_flow_stability_summary,
                            "ba_af_semantic_repair_summary": _ba_af_semantic_repair_summary,
                            "ba_domain_alignment_decision": _ba_domain_alignment_decision,
                            "ba_native_domain_contamination_report": _ba_native_domain_contamination_report,
                            "ba_af_domain_contamination_report": _ba_af_domain_contamination_report,
                            "ba_native_role_audit": _ba_native_role_audit,
                            "ba_af_role_audit": _ba_af_role_audit,
                            "ba_selected_role_audit": _ba_selected_role_audit,
                            "ba_role_governance_decision": _ba_role_governance_decision,
                            "ba_role_flow_policy_report": _ba_role_flow_policy_report,
                            "ba_finance_journey_remap_summary": _ba_finance_journey_remap_summary,
                            "ba_ecommerce_role_repair_summary": _ba_ecommerce_role_repair_summary,
                            "ba_ecommerce_journey_remap_summary": _ba_ecommerce_journey_remap_summary,
                            "ba_persona_coverage_report": _ba_persona_coverage_report,
                            "ba_legacy_persona_coverage_report": _legacy_persona_coverage_report if "_legacy_persona_coverage_report" in dir() else {},
                            "ba_selected_flow_coverage_report": _ba_selected_flow_coverage_report if "_ba_selected_flow_coverage_report" in dir() else {},
                            "ba_generic_role_repair_summary": _ba_generic_role_repair_summary if "_ba_generic_role_repair_summary" in dir() else {},
                            "ba_unexpected_persona_repair_summary": _ba_unexpected_persona_repair_summary if "_ba_unexpected_persona_repair_summary" in dir() else {},
                            "ba_selected_flow_ref_repair_summary": _ba_selected_flow_ref_repair_summary if "_ba_selected_flow_ref_repair_summary" in dir() else {},
                            "ba_final_governance_pre_repair": _ba_final_governance_pre_repair if "_ba_final_governance_pre_repair" in dir() else {},
                            "ba_final_governance_post_repair": _ba_final_governance_post_repair if "_ba_final_governance_post_repair" in dir() else {},
                            "ba_final_repair_budget": _ba_final_repair_budget if "_ba_final_repair_budget" in dir() else {},
                            "ba_final_multipurpose_pairing_summary": _ba_final_multipurpose_pairing_summary if "_ba_final_multipurpose_pairing_summary" in dir() else {},
                            "ba_final_governance_blocking": bool(_ba_final_governance_blocking) if "_ba_final_governance_blocking" in dir() else False,
                            "ba_final_governance_blockers": _ba_final_governance_blockers if "_ba_final_governance_blockers" in dir() else {},
                            "ba_actor_mismatch_report": _ba_actor_mismatch_report,
                            "story_role_consistency_report": _story_role_consistency_report,

                            "coverage_collapse_fallback": _ba_collapsed,

                        },

                    )

                    # ── Push an immediate UI counter update so Run Intelligence shows

                    # the real story count right after BA finishes (not waiting for UIUX start). ──

                    _thread_log(
                        agent_name="business_analyst",
                        role="system",
                        content="ba_source_selected",
                        content_json={
                            "mode": ba_mode,
                            "source": ba_source,
                            "fallback_reason": ba_fallback_reason,
                            "selected_reason": ba_selection_reason,
                            "native_score": float(_ba_quality_compare.get("native_score") or 0.0),
                            "af_score": float(_ba_quality_compare.get("af_score") or 0.0),
                            "hard_gate_errors": list(_hard_gate_errors or []),
                        },
                    )

                    try:

                        _dbg_ba_idx = _STEP_SEQUENCE.index(BUSINESS_ANALYZE) if BUSINESS_ANALYZE in _STEP_SEQUENCE else 0

                        await emit_debug_state_event(run_id, BUSINESS_ANALYZE, {

                            "run_id": run_id,

                            "node_id": BUSINESS_ANALYZE,

                            "status": "completed",
                            "ba_mode": ba_mode,
                            "ba_source": ba_source,
                            "ba_fallback_reason": ba_fallback_reason,
                            "ba_selection_reason": ba_selection_reason,
                            "selected_story_count": len(stories or []),
                            "selected_derived_nfrs_count": len(derived_nfrs or []),
                            "ba_candidate_compare": _candidate_compare,
                            "ba_af_status": ba_af_status,
                            "ba_af_journey_repairs": list(ba_af_journey_repairs or []),
                            "ba_af_normalization_errors": list(ba_af_normalization_errors or []),
                            "ba_af_journey_resolution_debug": list(ba_af_journey_resolution_debug or []),
                            "ba_quality_compare": _ba_quality_compare,
                            "ba_quality_breakdown": _ba_quality_breakdown,
                            "ba_af_quality_errors": list(_ba_af_quality_errors or []),
                            "ba_story_quality_samples": list(_ba_story_quality_samples or []),
                            "ba_domain_alignment_decision": _ba_domain_alignment_decision,
                            "ba_native_domain_contamination_report": _ba_native_domain_contamination_report,
                            "ba_af_domain_contamination_report": _ba_af_domain_contamination_report,
                            "ba_native_role_audit": _ba_native_role_audit,
                            "ba_af_role_audit": _ba_af_role_audit,
                            "ba_selected_role_audit": _ba_selected_role_audit,
                            "ba_role_governance_decision": _ba_role_governance_decision,
                            "ba_role_flow_policy_report": _ba_role_flow_policy_report,
                            "ba_finance_journey_remap_summary": _ba_finance_journey_remap_summary,
                            "ba_ecommerce_role_repair_summary": _ba_ecommerce_role_repair_summary,
                            "ba_ecommerce_journey_remap_summary": _ba_ecommerce_journey_remap_summary,
                            "ba_persona_coverage_report": _ba_persona_coverage_report,
                            "ba_legacy_persona_coverage_report": _legacy_persona_coverage_report if "_legacy_persona_coverage_report" in dir() else {},
                            "ba_selected_flow_coverage_report": _ba_selected_flow_coverage_report if "_ba_selected_flow_coverage_report" in dir() else {},
                            "ba_generic_role_repair_summary": _ba_generic_role_repair_summary if "_ba_generic_role_repair_summary" in dir() else {},
                            "ba_unexpected_persona_repair_summary": _ba_unexpected_persona_repair_summary if "_ba_unexpected_persona_repair_summary" in dir() else {},
                            "ba_selected_flow_ref_repair_summary": _ba_selected_flow_ref_repair_summary if "_ba_selected_flow_ref_repair_summary" in dir() else {},
                            "ba_final_governance_pre_repair": _ba_final_governance_pre_repair if "_ba_final_governance_pre_repair" in dir() else {},
                            "ba_final_governance_post_repair": _ba_final_governance_post_repair if "_ba_final_governance_post_repair" in dir() else {},
                            "ba_final_repair_budget": _ba_final_repair_budget if "_ba_final_repair_budget" in dir() else {},
                            "ba_final_multipurpose_pairing_summary": _ba_final_multipurpose_pairing_summary if "_ba_final_multipurpose_pairing_summary" in dir() else {},
                            "ba_final_governance_blocking": bool(_ba_final_governance_blocking) if "_ba_final_governance_blocking" in dir() else False,
                            "ba_final_governance_blockers": _ba_final_governance_blockers if "_ba_final_governance_blockers" in dir() else {},
                            "ba_actor_mismatch_report": _ba_actor_mismatch_report,
                            "story_role_consistency_report": _story_role_consistency_report,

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

                                "nfrs": len(state.derived_nfrs or []),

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
                    _depth = str(getattr(state, "depth", "") or "").strip().lower()
                    _output_pack = str(getattr(state, "output_pack", "") or "").strip().lower()
                    _use_all_stories = (_depth == "detailed") or (_output_pack == "full")
                    coverage_scope = "all_stories" if _use_all_stories else "selected_stories"
                    required_mapping_coverage = 1.0
                    _uiux_stories = (
                        _all_stories_for_uiux
                        if _use_all_stories
                        else select_stories(_all_stories_for_uiux, max_stories=UIUX_MAX_STORIES)
                    )

                    _sel_journeys = sorted({str(s.get("journey") or "") for s in _uiux_stories} - {""})
                    _allowed_roles = list(state.rich_roles or [])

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
                            "coverage_scope": coverage_scope,
                            "required_mapping_coverage": required_mapping_coverage,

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
                    native_uiux_pack = repair_uiux_pack_from_stories(
                        pack=dict(native_uiux_pack or {}),
                        stories=_uiux_stories,
                        allowed_roles=_allowed_roles,
                    )
                    native_uiux_pack = backfill_unmapped_stories_into_existing_screens(
                        pack=native_uiux_pack,
                        stories=_uiux_stories,
                    )
                    native_uiux_pack = repair_uiux_pack_from_stories(
                        pack=native_uiux_pack,
                        stories=_uiux_stories,
                        allowed_roles=_allowed_roles,
                    )
                    native_validation = validate_uiux_pack(
                        pack=native_uiux_pack,
                        stories=_uiux_stories,
                        allowed_roles=_allowed_roles,
                        required_mapping_coverage=required_mapping_coverage,
                    )



                    af_output: dict[str, Any] | None = None
                    af_validation: dict[str, Any] | None = None
                    selected_source = "native"
                    fallback_reason: str | None = None
                    uiux_pack = dict(native_uiux_pack or {})
                    af_mode = _af_agents_mode()

                    # Run AF UIUX only in shadow/active modes.
                    af_res = None
                    if af_mode in {"shadow", "active"}:
                        _state_for_uiux = state.model_copy(update={"stories": _uiux_stories})
                        af_res = await _af_run_node(
                            UIUX_DESIGN,
                            db=db,
                            state=_state_for_uiux,
                            brief=dict(state.brief or brief),
                            run_id=run_id,
                            session_id=session_id,
                        )
                        if af_res and af_res.get("ok") and isinstance(af_res.get("output"), dict):
                            af_output = dict(af_res["output"])
                            af_output = repair_uiux_pack_from_stories(
                                pack=af_output,
                                stories=_uiux_stories,
                                allowed_roles=_allowed_roles,
                            )
                            af_output = backfill_unmapped_stories_into_existing_screens(
                                pack=af_output,
                                stories=_uiux_stories,
                            )
                            af_output = repair_uiux_pack_from_stories(
                                pack=af_output,
                                stories=_uiux_stories,
                                allowed_roles=_allowed_roles,
                            )
                            await _af_shadow_compare(
                                db,
                                session_id,
                                run_id,
                                UIUX_DESIGN,
                                native_uiux_pack,
                                af_output,
                            )
                            af_validation = validate_uiux_pack(
                                pack=af_output,
                                stories=_uiux_stories,
                                allowed_roles=_allowed_roles,
                                required_mapping_coverage=required_mapping_coverage,
                            )

                        elif af_mode == "active":
                            fallback_reason = "af_uiux_not_available"

                    if af_output and bool((af_validation or {}).get("ok")):
                        uiux_pack = dict(af_output)
                        selected_source = "af"
                        fallback_reason = None
                    elif bool((native_validation or {}).get("ok")):
                        uiux_pack = dict(native_uiux_pack or {})
                        selected_source = "fallback_native"
                        if af_mode == "active":
                            fallback_reason = fallback_reason or "af_uiux_validation_failed"
                    else:
                        if af_output:
                            uiux_pack = dict(af_output)
                            selected_source = "best_effort_af_invalid"
                        else:
                            uiux_pack = dict(native_uiux_pack or {})
                            selected_source = "best_effort_native_invalid"
                        fallback_reason = fallback_reason or "no_valid_uiux_output"
                    _continued_best_effort = str(selected_source).startswith("best_effort_")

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

                    selected_validation = validate_uiux_pack(
                        pack=uiux_pack,
                        stories=_uiux_stories,
                        allowed_roles=_allowed_roles,
                        required_mapping_coverage=required_mapping_coverage,
                    )
                    if not bool((selected_validation or {}).get("ok")):
                        if bool((native_validation or {}).get("ok")):
                            uiux_pack = dict(native_uiux_pack or {})
                            selected_source = "fallback_native"
                            fallback_reason = "selected_uiux_validation_failed_using_native"
                            selected_validation = dict(native_validation or {})
                        else:
                            fallback_reason = fallback_reason or "selected_uiux_validation_failed_best_effort"
                            logger.error(
                                "uiux_selected_pack_failed_validation_best_effort: source=%s problems=%s semantic_errors=%s",
                                selected_source,
                                int((selected_validation or {}).get("problem_count") or 0),
                                int((selected_validation or {}).get("semantic_error_count") or 0),
                            )
                    _risks = [
                        r for r in list(uiux_pack.get("risks") or [])
                        if "UIUX mapping gap" not in str(r) and "UIUX semantic warnings remain" not in str(r)
                    ]
                    if int(selected_validation.get("unmapped_story_count") or 0) > 0:
                        _risks.append(
                            "UIUX mapping gap: some stories are not mapped to screens: "
                            + ", ".join(list(selected_validation.get("unmapped_story_ids") or []))
                        )
                    if int(selected_validation.get("semantic_warning_count") or 0) > 0:
                        _risks.append(
                            f"UIUX semantic warnings remain: {int(selected_validation.get('semantic_warning_count') or 0)} warning(s)."
                        )
                    uiux_pack["risks"] = _risks
                    _uiux_semantic_warnings = list(selected_validation.get("semantic_warnings") or [])
                    if _uiux_semantic_warnings:
                        state = state.model_copy(update={
                            "run_warnings": [
                                *(state.run_warnings or []),
                                *[f"UIUX semantic warning: {str(w)}" for w in _uiux_semantic_warnings],
                            ],
                        })
                    _native_summary = summarize_uiux_pack(native_uiux_pack)
                    _af_summary = summarize_uiux_pack(af_output) if af_output else None
                    _native_validation_compact = {
                        "ok": bool(native_validation.get("ok")),
                        "problem_count": int(native_validation.get("problem_count") or 0),
                        "story_mapping_coverage": native_validation.get("story_mapping_coverage"),
                        "problems": list(native_validation.get("problems") or [])[:8],
                        "semantic_warning_count": int(native_validation.get("semantic_warning_count") or 0),
                        "semantic_warnings": list(native_validation.get("semantic_warnings") or [])[:8],
                    }
                    _af_validation_compact = None
                    if isinstance(af_validation, dict):
                        _af_validation_compact = {
                            "ok": bool(af_validation.get("ok")),
                            "problem_count": int(af_validation.get("problem_count") or 0),
                            "story_mapping_coverage": af_validation.get("story_mapping_coverage"),
                            "problems": list(af_validation.get("problems") or [])[:8],
                            "semantic_warning_count": int(af_validation.get("semantic_warning_count") or 0),
                            "semantic_warnings": list(af_validation.get("semantic_warnings") or [])[:8],
                        }
                    _selected_validation_compact = {
                        "ok": bool(selected_validation.get("ok")),
                        "problem_count": int(selected_validation.get("problem_count") or 0),
                        "story_mapping_coverage": selected_validation.get("story_mapping_coverage"),
                        "problems": list(selected_validation.get("problems") or [])[:8],
                        "semantic_warning_count": int(selected_validation.get("semantic_warning_count") or 0),
                        "semantic_warnings": list(selected_validation.get("semantic_warnings") or [])[:8],
                    }
                    await emit_trace(
                        db=db,
                        session_id=session_id,
                        run_id=run_id,
                        agent="uiux_agent",
                        type="runner.uiux_output_selected",
                        data={
                            "node_id": UIUX_DESIGN,
                            "af_mode": af_mode,
                            "selected_source": selected_source,
                            "fallback_reason": fallback_reason,
                            "continued_best_effort": _continued_best_effort,
                            "coverage_scope": coverage_scope,
                            "required_mapping_coverage": required_mapping_coverage,
                            "native_summary": _native_summary,
                            "af_summary": _af_summary,
                            "native_validation": native_validation,
                            "af_validation": af_validation,
                            "selected_validation": selected_validation,
                        },
                        node_id=UIUX_DESIGN,
                    )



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



                    uiux_pack["generation"] = {
                        "selected_source": selected_source,
                        "fallback_reason": fallback_reason,
                        "continued_best_effort": _continued_best_effort,
                        "coverage_scope": coverage_scope,
                        "total_stories": len(_all_stories_for_uiux),
                        "selected_stories": len(_uiux_stories),
                        "mapped_story_count": selected_validation.get("mapped_story_count"),
                        "unmapped_story_count": selected_validation.get("unmapped_story_count"),
                        "story_mapping_coverage": selected_validation.get("story_mapping_coverage"),
                        "validation_ok": bool(selected_validation.get("ok")),
                        "semantic_error_count": int(selected_validation.get("semantic_error_count") or 0),
                        "semantic_warning_count": int(selected_validation.get("semantic_warning_count") or 0),
                    }
                    state = state.model_copy(update={"uiux_pack": UIUXPack.model_validate(uiux_pack)})
                    _uiux_mode_up = str(af_mode or "native").upper()
                    _uiux_source_up = str(selected_source or "native").upper()
                    _uiux_validation_ok = bool((selected_validation or {}).get("ok"))
                    logger.info(
                        "[UIUX][MODE=%s][SOURCE=%s] screens=%d journeys=%d ui_contracts=%d selected_stories=%d coverage_scope=%s mapping_coverage=%s validation_ok=%s fallback_reason=%s",
                        _uiux_mode_up,
                        _uiux_source_up,
                        len(_screens_list),
                        len(_sel_journeys),
                        len(list(uiux_pack.get("ui_contracts") or [])) if isinstance(uiux_pack, dict) else 0,
                        len(_uiux_stories),
                        coverage_scope,
                        str((selected_validation or {}).get("story_mapping_coverage")),
                        str(_uiux_validation_ok).lower(),
                        str(fallback_reason or "none").upper(),
                    )

                    _thread_log(

                        agent_name="UIUX_Design",

                        role="assistant",

                        content="agent_completed",

                        content_json={

                            "screen_count": len(_screens_list),

                            "ui_ac_count": _ui_ac_total,

                            "screens_without_journey": len(_screens_without_journey),

                            "total_stories": len(_all_stories_for_uiux),
                            "selected_stories": len(_uiux_stories),

                            "selected_journeys": len(_sel_journeys),
                            "coverage_scope": coverage_scope,
                            "required_mapping_coverage": required_mapping_coverage,

                            "selected_source": selected_source,

                            "fallback_reason": fallback_reason,
                            "continued_best_effort": _continued_best_effort,

                            "uiux_validation_ok": bool((selected_validation or {}).get("ok")),
                            "semantic_error_count": int(selected_validation.get("semantic_error_count") or 0),
                            "semantic_warning_count": int(selected_validation.get("semantic_warning_count") or 0),
                            "story_mapping_coverage": selected_validation.get("story_mapping_coverage"),
                            "mapped_story_count": selected_validation.get("mapped_story_count"),
                            "unmapped_story_count": selected_validation.get("unmapped_story_count"),
                            "unmapped_story_ids": list(selected_validation.get("unmapped_story_ids") or [])[:20],

                            "native_validation": _native_validation_compact,
                            "af_validation": _af_validation_compact,

                            "native_summary": _native_summary,

                            "af_summary": _af_summary,

                            "selected_validation": _selected_validation_compact,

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



                    _leaddev_story_snapshot = [dict(s) for s in list(state.stories or [])]

                    native_dev_plan = await run_leaddev_agent(

                        db=db,

                        session_id=session_id,

                        run_id=run_id,

                        node_id=LEADDEV_PLAN,

                        stories=list(state.stories or []),
                        derived_nfrs=list(state.derived_nfrs or []),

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
                    leaddev_mode = _ba_mode_from_af_mode((af_res or {}).get("mode"))
                    leaddev_source = LEADDEV_SOURCE_NATIVE
                    leaddev_fallback_reason: str | None = LEADDEV_FALLBACK_NONE
                    leaddev_selection_reason: str | None = "native_mode_af_not_called"
                    _leaddev_af_parse_errors = list((af_res or {}).get("parse_errors") or [])
                    leaddev_af_status: dict[str, Any] = {
                        "af_called": bool(af_res),
                        "af_ok": bool((af_res or {}).get("ok")),
                        "mode": (af_res or {}).get("mode"),
                        "parse_errors": _leaddev_af_parse_errors,
                        "parse_error_count": len(_leaddev_af_parse_errors),
                    }
                    leaddev_native_output_summary: dict[str, Any] = {
                        "endpoints_count": len(list((native_dev_plan or {}).get("api_endpoints") or [])),
                        "tasks_count": len(list((native_dev_plan or {}).get("tasks") or [])),
                        "ui_contracts_count": len(list((native_dev_plan or {}).get("ui_contracts") or [])),
                    }
                    leaddev_af_output_summary: dict[str, Any] = {}
                    leaddev_candidate_compare: dict[str, Any] = {}

                    if af_res and af_res["mode"] == "shadow" and af_res.get("ok") and isinstance(af_res.get("output"), dict):

                        await _af_shadow_compare(db, session_id, run_id, LEADDEV_PLAN, native_dev_plan, af_res["output"])
                        leaddev_source = LEADDEV_SOURCE_SHADOW_NATIVE
                        leaddev_selection_reason = "shadow_mode_native_kept"



                    dev_plan = native_dev_plan

                    if af_res and af_res["mode"] == "active" and af_res.get("ok") and isinstance(af_res.get("output"), dict):

                        dev_plan = dict(af_res["output"])
                        leaddev_source = LEADDEV_SOURCE_LLM
                        leaddev_fallback_reason = LEADDEV_FALLBACK_NONE
                        leaddev_selection_reason = "active_llm_devplan_selected_after_schema_and_readiness_pass"
                        leaddev_af_output_summary = {
                            "endpoints_count": len(list((dev_plan or {}).get("api_endpoints") or [])),
                            "tasks_count": len(list((dev_plan or {}).get("tasks") or [])),
                            "ui_contracts_count": len(list((dev_plan or {}).get("ui_contracts") or [])),
                        }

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
                    else:
                        if leaddev_mode == "active":
                            leaddev_source = LEADDEV_SOURCE_NATIVE_FALLBACK
                            if not af_res:
                                leaddev_fallback_reason = LEADDEV_FALLBACK_AF_DISABLED
                                leaddev_selection_reason = "af_disabled_native_selected"
                            elif not bool((af_res or {}).get("ok")):
                                leaddev_fallback_reason = LEADDEV_FALLBACK_AF_RUNTIME_ERROR
                                leaddev_selection_reason = "af_runtime_error_native_selected"
                            elif not isinstance((af_res or {}).get("output"), dict):
                                leaddev_fallback_reason = LEADDEV_FALLBACK_AF_SCHEMA_ERROR
                                leaddev_selection_reason = "af_schema_failed_native_selected"
                            else:
                                leaddev_fallback_reason = LEADDEV_FALLBACK_AF_COMPLETENESS_FAILED
                                leaddev_selection_reason = "af_completeness_failed_native_selected"
                        elif leaddev_mode == "shadow":
                            leaddev_source = LEADDEV_SOURCE_SHADOW_NATIVE
                            leaddev_selection_reason = "shadow_mode_native_kept"
                            if af_res and not bool((af_res or {}).get("ok")):
                                leaddev_fallback_reason = LEADDEV_FALLBACK_AF_RUNTIME_ERROR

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



                    _valid_story_ids = {
                        str(story.get("id") or story.get("story_id") or "").strip()
                        for story in list(_leaddev_story_snapshot or [])
                        if str(story.get("id") or story.get("story_id") or "").strip()
                    }

                    dev_plan, _canonicalize_summary = canonicalize_dev_plan_endpoints(dict(dev_plan or {}))
                    dev_plan, _ui_paths_summary = normalize_ui_contract_api_paths(dev_plan)
                    dev_plan, _ui_alias_summary = repair_ui_contract_call_aliases(dev_plan)
                    dev_plan, _ui_missing_ep_summary = add_missing_endpoints_from_ui_contracts(dev_plan)
                    dev_plan, _endpoint_repair_summary = add_patch_delete_endpoints(dev_plan)
                    dev_plan, _task_recategory_summary = recategorize_system_settings_tasks(dev_plan)
                    dev_plan, _task_repair_summary = repair_task_dependencies(dev_plan)
                    dev_plan, _model_completion_summary = ensure_required_models(dev_plan)
                    dev_plan, _model_relation_summary = ensure_model_relations(dev_plan)
                    dev_plan, _pii_summary = enrich_sensitive_field_constraints(dev_plan)
                    dev_plan, _nfr_category_summary = repair_nfr_controls_categories(dev_plan)
                    dev_plan, _response_schema_summary = repair_missing_response_schemas(dev_plan)
                    dev_plan, _ui_permission_summary = repair_ui_contract_permissions(
                        dev_plan=dev_plan,
                        stories=_leaddev_story_snapshot,
                        allowed_roles=list(state.rich_roles or state.allowed_roles or []),
                    )
                    dev_plan, _soft_delete_summary = repair_soft_delete_fields(dev_plan)
                    dev_plan, _audit_hardening_summary = harden_audit_endpoints_system_internal(dev_plan)
                    dev_plan, _internal_scope_summary = enforce_system_internal_role_scope(dev_plan)
                    dev_plan, _source_ref_repair = repair_devplan_story_refs(
                        dev_plan=dev_plan,
                        valid_story_ids=_valid_story_ids,
                    )
                    _reconciliation_report = build_endpoint_reconciliation_report(dev_plan)
                    await emit_trace(
                        db=db,
                        session_id=session_id,
                        run_id=run_id,
                        agent="leaddev",
                        type="leaddev.cross_artifact_reconciliation",
                        data=_reconciliation_report,
                        node_id=LEADDEV_PLAN,
                    )
                    _leaddev_trace_summary = build_traceability_summary(
                        stories=_leaddev_story_snapshot,
                        dev_plan=dev_plan,
                        uiux_pack=(state.uiux_pack.model_dump() if state.uiux_pack is not None else None),
                    )
                    _source_check = check_leaddev_source_alignment(
                        dev_plan=dev_plan,
                        valid_story_ids=_valid_story_ids,
                    )
                    _leaddev_readiness_summary = summarize_leaddev_readiness(
                        dev_plan,
                        traceability_summary=_leaddev_trace_summary,
                    )
                    _leaddev_readiness_summary = {
                        **dict(_canonicalize_summary or {}),
                        **dict(_ui_paths_summary or {}),
                        **dict(_ui_alias_summary or {}),
                        **dict(_ui_missing_ep_summary or {}),
                        **dict(_endpoint_repair_summary or {}),
                        **dict(_task_recategory_summary or {}),
                        **dict(_task_repair_summary or {}),
                        **dict(_model_completion_summary or {}),
                        **dict(_model_relation_summary or {}),
                        **dict(_pii_summary or {}),
                        **dict(_nfr_category_summary or {}),
                        **dict(_response_schema_summary or {}),
                        **dict(_ui_permission_summary or {}),
                        **dict(_soft_delete_summary or {}),
                        **dict(_audit_hardening_summary or {}),
                        **dict(_internal_scope_summary or {}),
                        "traceability_source_check": dict(_source_check or {}),
                        "model_mapping_coverage": _leaddev_trace_summary.get("model_mapping_coverage"),
                        "trace_blank_persona_count": _leaddev_trace_summary.get("blank_persona_count"),
                        "trace_blank_journey_count": _leaddev_trace_summary.get("blank_journey_count"),
                        "trace_unresolved_ui_calls": list(_leaddev_trace_summary.get("unresolved_ui_calls") or []),
                        "trace_unresolved_ui_call_count": _leaddev_trace_summary.get("unresolved_ui_call_count"),
                        "traceability_summary": dict(_leaddev_trace_summary or {}),
                        "source_ref_repair": dict(_source_ref_repair or {}),
                        **dict(_leaddev_readiness_summary or {}),
                    }

                    _strict_leaddev_gates = str(os.getenv("MAF_STRICT_LEADDEV_GATES", "1")).strip() != "0"
                    _allow_invalid_best_effort = bool(state.best_effort) or str(
                        os.getenv("MAF_ALLOW_BEST_EFFORT_INVALID", "0")
                    ).strip() == "1"
                    _source_aligned = bool(_source_check.get("story_id_source_aligned"))
                    _source_input_count = int(_source_check.get("input_story_count") or 0)
                    _source_devplan_count = int(_source_check.get("devplan_story_ref_count") or 0)
                    _source_missing = list(_source_check.get("missing_from_input") or [])
                    _source_alignment_ratio = float(_source_check.get("source_alignment_ratio") or 0.0)
                    _source_alignment_min = float(os.getenv("MAF_LEADDEV_SOURCE_ALIGNMENT_MIN", "0.90"))
                    _source_alignment_ok = bool(_source_alignment_ratio >= _source_alignment_min)
                    _model_mapping_coverage = float(_leaddev_trace_summary.get("model_mapping_coverage") or 0.0)
                    _model_mapping_min = float(os.getenv("MAF_LEADDEV_MODEL_MAPPING_MIN", "0.80"))
                    _strict_ui_call_closure = str(
                        os.getenv("MAF_STRICT_LEADDEV_UI_CALL_CLOSURE", "0")
                    ).strip() == "1"
                    _raw_unresolved_ui_calls = _leaddev_trace_summary.get("unresolved_ui_calls")
                    _unresolved_ui_call_count = int(
                        _leaddev_trace_summary.get("unresolved_ui_call_count")
                        or (len(_raw_unresolved_ui_calls) if isinstance(_raw_unresolved_ui_calls, list) else 0)
                    )
                    if _strict_leaddev_gates and (not _allow_invalid_best_effort):
                        if not _source_aligned:
                            raise RuntimeError(
                                {
                                    "message": "LeadDev traceability source alignment failed after repair.",
                                    "source_check": _source_check,
                                    "source_ref_repair": _source_ref_repair,
                                    "source_alignment_ratio": _source_alignment_ratio,
                                    "required_source_alignment_ratio": _source_alignment_min,
                                }
                            )
                        if _model_mapping_coverage < _model_mapping_min:
                            raise RuntimeError(
                                {
                                    "message": "LeadDev model mapping coverage below threshold.",
                                    "required_model_mapping_coverage": _model_mapping_min,
                                    "actual_model_mapping_coverage": _model_mapping_coverage,
                                }
                            )
                        if _strict_ui_call_closure and _unresolved_ui_call_count > 0:
                            raise RuntimeError(
                                {
                                    "message": "LeadDev unresolved UI contract API calls exceed strict closure policy.",
                                    "unresolved_ui_call_count": _unresolved_ui_call_count,
                                }
                            )
                    elif not _strict_leaddev_gates:
                        if not _source_alignment_ok:
                            raise RuntimeError(
                                {
                                    "message": "LeadDev traceability source alignment below threshold.",
                                    "source_check": _source_check,
                                    "source_ref_repair": _source_ref_repair,
                                    "source_alignment_ratio": _source_alignment_ratio,
                                    "required_source_alignment_ratio": _source_alignment_min,
                                }
                            )
                    _leaddev_readiness_warnings = list((_leaddev_readiness_summary.get("warnings") or []))
                    if _source_ref_repair.get("repaired"):
                        _leaddev_readiness_warnings.append(
                            "leaddev_invalid_story_refs_removed"
                        )
                    if (not _strict_leaddev_gates) and (not _source_alignment_ok):
                        _leaddev_readiness_warnings.append(
                            f"LeadDev traceability source alignment ratio below threshold: "
                            f"{_source_alignment_ratio:.4f} < {_source_alignment_min:.4f} "
                            f"(input={_source_input_count}, devplan={_source_devplan_count}, missing={len(_source_missing)})."
                        )
                    elif (not _strict_leaddev_gates) and (not _source_aligned):
                        _leaddev_readiness_warnings.append(
                            f"LeadDev traceability source IDs not exact-match but within threshold: "
                            f"ratio={_source_alignment_ratio:.4f} (missing={len(_source_missing)})."
                        )
                    if _model_mapping_coverage < _model_mapping_min:
                        _leaddev_readiness_warnings.append(
                            f"LeadDev model mapping coverage below threshold: "
                            f"{_model_mapping_coverage:.4f} < {_model_mapping_min:.4f}."
                        )
                    _leaddev_readiness_summary["warnings"] = _leaddev_readiness_warnings
                    _leaddev_readiness_summary["warning_count"] = len(_leaddev_readiness_warnings)
                    _leaddev_readiness_summary["story_id_source_aligned"] = _source_aligned
                    _leaddev_readiness_summary["missing_story_ref_count"] = int(
                        _source_check.get("missing_from_input_count") or len(_source_missing)
                    )
                    _leaddev_readiness_summary["source_alignment_ratio"] = _source_alignment_ratio
                    _leaddev_readiness_summary["strict_leaddev_gates"] = _strict_leaddev_gates
                    _leaddev_readiness_summary["required_source_alignment_ratio"] = _source_alignment_min
                    _leaddev_readiness_summary["required_model_mapping_coverage"] = _model_mapping_min
                    _native_warning_count = len(list(summarize_leaddev_readiness(dict(native_dev_plan or {})).get("warnings") or []))
                    _selected_warning_count = len(list((_leaddev_readiness_summary or {}).get("warnings") or []))
                    leaddev_candidate_compare = {
                        "native_endpoints_count": int(leaddev_native_output_summary.get("endpoints_count") or 0),
                        "af_endpoints_count": int(leaddev_af_output_summary.get("endpoints_count") or 0),
                        "native_tasks_count": int(leaddev_native_output_summary.get("tasks_count") or 0),
                        "af_tasks_count": int(leaddev_af_output_summary.get("tasks_count") or 0),
                        "native_warning_count": int(_native_warning_count),
                        "af_warning_count": int(_selected_warning_count if leaddev_source == LEADDEV_SOURCE_LLM else 0),
                    }
                    leaddev_af_status.update(
                        {
                            "af_selected": bool(leaddev_source == LEADDEV_SOURCE_LLM),
                            "schema_valid": bool(isinstance((af_res or {}).get("output"), dict)),
                        }
                    )

                    if _reconciliation_report["summary"]["status"] != "pass":
                        _recon_summary = _reconciliation_report["summary"]
                        state = state.model_copy(update={
                            "run_warnings": [
                                *(state.run_warnings or []),
                                f"Cross-artifact reconciliation: "
                                f"{_recon_summary['missing_ui_contract_endpoint_count']} missing UI contract endpoint(s), "
                                f"{_recon_summary['path_prefix_violation_count']} path prefix violation(s).",
                            ],
                        })

                    state = state.model_copy(
                        update={
                            "dev_plan": DevPlan.model_validate(dev_plan),
                            "leaddev_readiness_summary": _leaddev_readiness_summary,
                            "leaddev_mode": leaddev_mode,
                            "leaddev_source": leaddev_source,
                            "leaddev_fallback_reason": leaddev_fallback_reason,
                            "leaddev_selection_reason": leaddev_selection_reason,
                            "leaddev_af_status": leaddev_af_status,
                            "leaddev_native_output_summary": leaddev_native_output_summary,
                            "leaddev_af_output_summary": leaddev_af_output_summary,
                            "leaddev_candidate_compare": leaddev_candidate_compare,
                            "leaddev_story_snapshot": _leaddev_story_snapshot,
                            "leaddev_story_ids": sorted(
                                {
                                    str(story.get("id") or "").strip()
                                    for story in list(_leaddev_story_snapshot or [])
                                    if str(story.get("id") or "").strip()
                                }
                            ),
                        }
                    )

                    _dp = state.dev_plan
                    _leaddev_mode_up = str(leaddev_mode or "off").upper()
                    _leaddev_source_up = str(leaddev_source or LEADDEV_SOURCE_NATIVE).upper()
                    logger.info(
                        "[LEADDEV][MODE=%s][SOURCE=%s] endpoints=%d models=%d tasks=%d ui_contracts=%d warnings=%d fallback_reason=%s",
                        _leaddev_mode_up,
                        _leaddev_source_up,
                        len(_dp.api_endpoints) if _dp else 0,
                        len(_dp.data_models) if _dp else 0,
                        len(_dp.tasks) if _dp else 0,
                        len(_dp.ui_contracts) if _dp else 0,
                        int((_leaddev_readiness_summary or {}).get("warning_count") or 0),
                        str(leaddev_fallback_reason or "none").upper(),
                    )
                    logger.info(
                        "[LEADDEV][MODE=%s][SOURCE=%s][REASON=%s] selection_reason=%s af_called=%s af_ok=%s af_selected=%s parse_error_count=%d native_endpoints=%d af_endpoints=%d native_tasks=%d af_tasks=%d",
                        _leaddev_mode_up,
                        _leaddev_source_up,
                        str(leaddev_fallback_reason or "none").upper(),
                        str(leaddev_selection_reason or "unknown"),
                        bool(leaddev_af_status.get("af_called")),
                        bool(leaddev_af_status.get("af_ok")),
                        bool(leaddev_af_status.get("af_selected")),
                        int(leaddev_af_status.get("parse_error_count") or 0),
                        int((leaddev_candidate_compare or {}).get("native_endpoints_count") or 0),
                        int((leaddev_candidate_compare or {}).get("af_endpoints_count") or 0),
                        int((leaddev_candidate_compare or {}).get("native_tasks_count") or 0),
                        int((leaddev_candidate_compare or {}).get("af_tasks_count") or 0),
                    )

                    await emit_trace(
                        db=db,
                        session_id=session_id,
                        run_id=run_id,
                        agent="leaddev_agent",
                        type="leaddev.source_selected",
                        data={
                            "mode": leaddev_mode,
                            "source": leaddev_source,
                            "fallback_reason": leaddev_fallback_reason,
                            "selection_reason": leaddev_selection_reason,
                            "af_status": leaddev_af_status,
                            "native_summary": leaddev_native_output_summary,
                            "af_summary": leaddev_af_output_summary,
                            "candidate_compare": leaddev_candidate_compare,
                            "story_id_source_aligned": (_leaddev_readiness_summary or {}).get("story_id_source_aligned"),
                            "source_alignment_ratio": (_leaddev_readiness_summary or {}).get("source_alignment_ratio"),
                            "source_ref_repair": (_leaddev_readiness_summary or {}).get("source_ref_repair"),
                        },
                        node_id=LEADDEV_PLAN,
                    )



                    # ── A) Persist the assistant output with full stats ───────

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
                            "leaddev_mode": leaddev_mode,
                            "leaddev_source": leaddev_source,
                            "leaddev_fallback_reason": leaddev_fallback_reason,
                            "leaddev_selection_reason": leaddev_selection_reason,
                            "leaddev_af_status": leaddev_af_status,
                            "leaddev_native_output_summary": leaddev_native_output_summary,
                            "leaddev_af_output_summary": leaddev_af_output_summary,
                            "leaddev_candidate_compare": leaddev_candidate_compare,

                        },

                    )

                    await emit_trace(
                        db=db,
                        session_id=session_id,
                        run_id=run_id,
                        agent="leaddev_agent",
                        type="leaddev.readiness_checked",
                        data=state.leaddev_readiness_summary,
                        node_id=LEADDEV_PLAN,
                    )

                    _thread_log(
                        agent_name="leaddev_agent",
                        role="system",
                        content="leaddev_source_selected",
                        content_json={
                            "mode": leaddev_mode,
                            "source": leaddev_source,
                            "fallback_reason": leaddev_fallback_reason,
                            "selection_reason": leaddev_selection_reason,
                            "af_status": leaddev_af_status,
                            "native_summary": leaddev_native_output_summary,
                            "af_summary": leaddev_af_output_summary,
                            "candidate_compare": leaddev_candidate_compare,
                            "traceability_source_check": (_leaddev_readiness_summary or {}).get("traceability_source_check"),
                            "model_mapping_coverage": (_leaddev_readiness_summary or {}).get("model_mapping_coverage"),
                            "story_id_source_aligned": (_leaddev_readiness_summary or {}).get("story_id_source_aligned"),
                            "source_alignment_ratio": (_leaddev_readiness_summary or {}).get("source_alignment_ratio"),
                            "source_ref_repair": (_leaddev_readiness_summary or {}).get("source_ref_repair"),
                        },
                    )

                    _thread_log(
                        agent_name="LeadDev_Plan",
                        role="system",
                        content="leaddev_readiness_checked",
                        content_json=state.leaddev_readiness_summary,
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
                    validate_mode = _ba_mode_from_af_mode((af_res or {}).get("mode"))
                    validate_source = "native_only"
                    validate_fallback_reason: str | None = "af_not_called"
                    validate_selection_reason: str | None = "native_mode_af_not_called"
                    _validate_af_parse_errors = list((af_res or {}).get("parse_errors") or [])
                    validate_af_status: dict[str, Any] = {
                        "af_called": bool(af_res),
                        "af_ok": bool((af_res or {}).get("ok")),
                        "mode": (af_res or {}).get("mode"),
                        "parse_errors": _validate_af_parse_errors,
                        "parse_error_count": len(_validate_af_parse_errors),
                    }

                    if af_res and af_res["mode"] == "shadow" and af_res.get("ok") and isinstance(af_res.get("output"), dict):

                        await _af_shadow_compare(

                            db, session_id, run_id, VALIDATE,

                            {"quality_report": native_quality_report, "gap_report": native_gap_report},

                            af_res["output"],

                        )
                        validate_source = "shadow_native"
                        validate_fallback_reason = None
                        validate_selection_reason = "shadow_mode_native_kept"



                    # Deep-copy native outputs so downstream mutations (story_scores filter,

                    # global_summary recount) never corrupt the original objects used

                    # in shadow_compare or future loop iterations.

                    quality_report = copy.deepcopy(native_quality_report)

                    gap_report = native_gap_report
                    _af_qr_valid = False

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
                        _af_qr_valid = bool(_qr_valid)

                        # gap_report is always native in active mode — the LLM cannot run

                        # compute_coverage() deterministically. AF gap_report is intentionally ignored.

                        gap_report = native_gap_report

                        if _qr_valid:

                            quality_report = copy.deepcopy(qr)
                            validate_source = "llm"
                            validate_fallback_reason = None
                            validate_selection_reason = "active_llm_quality_selected_gap_native"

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
                            validate_source = "native_fallback"
                            validate_fallback_reason = "af_quality_report_invalid"
                            validate_selection_reason = "af_quality_report_invalid_native_selected"



                    if validate_mode == "active" and validate_source != "llm":
                        validate_source = "native_fallback"
                        if not af_res:
                            validate_fallback_reason = "af_disabled"
                            validate_selection_reason = "af_disabled_native_selected"
                        elif not bool((af_res or {}).get("ok")):
                            validate_fallback_reason = "af_runtime_error"
                            validate_selection_reason = "af_runtime_error_native_selected"
                        elif not isinstance((af_res or {}).get("output"), dict):
                            validate_fallback_reason = "af_schema_error"
                            validate_selection_reason = "af_schema_failed_native_selected"
                        elif not _af_qr_valid:
                            validate_fallback_reason = "af_quality_report_invalid"
                            validate_selection_reason = "af_quality_report_invalid_native_selected"
                        else:
                            validate_fallback_reason = "af_contract_invalid"
                            validate_selection_reason = "af_contract_invalid_native_selected"
                    elif validate_mode == "shadow" and validate_source != "shadow_native":
                        validate_source = "shadow_native"
                        validate_selection_reason = "shadow_mode_native_kept"
                        if af_res and not bool((af_res or {}).get("ok")):
                            validate_fallback_reason = "af_runtime_error"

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
                            "coverage_adjusted_score": score,
                            "score_semantics": _score_semantics_payload(),
                            "routing": (state.routing or None),
                        }
                    )

                    _allowed_set = set(state.allowed_roles or [])
                    _gov: list[dict[str, Any]] = []
                    if _allowed_set:
                        from validate.cross_checks import run_governance_checks

                        _gov = run_governance_checks(
                            state_dict=state.model_dump(),
                            stories=list(state.stories or []),
                            uiux_pack=(state.uiux_pack.model_dump() if state.uiux_pack else None),
                            dev_plan=(state.dev_plan.model_dump() if state.dev_plan else None),
                            allowed_roles=_allowed_set,
                        )
                    _gov_summary = _build_governance_summary(_gov)
                    if bool(_gov_summary.get("blocking")):
                        logger.warning(
                            "governance_hard_gate: %d high violations",
                            int(_gov_summary.get("high_count") or 0),
                        )
                    _new_warnings = _sync_governance_warning_tags(
                        existing_warnings=state.run_warnings,
                        violations=_gov,
                    )
                    state = state.model_copy(
                        update={
                            "governance_summary": _gov_summary,
                            "run_warnings": _new_warnings,
                        }
                    )



                    _patch_eval_payload: dict[str, Any] | None = None
                    _gap_eval_ctx: dict[str, Any] | None = _pending_gap_eval if isinstance(_pending_gap_eval, dict) else None
                    if _gap_eval_ctx is None:
                        _gps = dict(state.gap_patch_summary or {})
                        if bool(_gps.get("pending_evaluation")):
                            _gap_eval_ctx = {
                                "pre_gap_stories": list(_gps.get("pre_gap_stories") or []),
                                "pre_gap_quality_report": dict(_gps.get("pre_gap_quality_report") or {}),
                                "pre_gap_gap_report": dict(_gps.get("pre_gap_gap_report") or {}),
                                "pre_gap_score": _gps.get("pre_gap_score"),
                            }
                    if isinstance(_gap_eval_ctx, dict):
                        _eval = _evaluate_gap_patch(
                            pre_quality=_gap_eval_ctx.get("pre_gap_quality_report"),
                            post_quality=quality_report,
                            pre_gap_report=_gap_eval_ctx.get("pre_gap_gap_report"),
                            post_gap_report=gap_report,
                            pre_stories=list(_gap_eval_ctx.get("pre_gap_stories") or []),
                            post_stories=list(deduped_stories or []),
                        )
                        _patch_eval_payload = _eval
                        state = state.model_copy(update={"gap_patch_evaluation": GapPatchEvaluation.model_validate(_eval)})
                        _summary_state = dict(state.gap_patch_summary or {})
                        _summary_state["pending_evaluation"] = False
                        _summary_state["patch_evaluation"] = _eval
                        _summary_state.pop("pre_gap_stories", None)
                        _summary_state.pop("pre_gap_quality_report", None)
                        _summary_state.pop("pre_gap_gap_report", None)
                        state = state.model_copy(update={"gap_patch_summary": _summary_state})
                        if not bool(_eval.get("patch_accepted")):
                            _pre_stories = list(_gap_eval_ctx.get("pre_gap_stories") or [])
                            _pre_quality = dict(_gap_eval_ctx.get("pre_gap_quality_report") or {})
                            _pre_gap = dict(_gap_eval_ctx.get("pre_gap_gap_report") or {})
                            state = state.model_copy(
                                update={
                                    "stories": _pre_stories,
                                    "quality_report": _pre_quality,
                                    "gap_report": _pre_gap,
                                    "quality_score": _extract_official_quality_score(_pre_quality),
                                    "coverage_adjusted_score": _extract_official_quality_score(_pre_quality),
                                    "score_semantics": _score_semantics_payload(),
                                    "best_effort": True,
                                }
                            )
                            state = _append_warning(state, "best_effort_stop:gap_patch_rejected")
                    _pending_gap_eval = None

                    state = state.model_copy(
                        update={
                            "quality_score": _quality_score_from_report(state.quality_report, gap_report=state.gap_report),
                            "coverage_adjusted_score": _quality_score_from_report(state.quality_report, gap_report=state.gap_report),
                            "score_semantics": _score_semantics_payload(),
                        }
                    )
                    decision, guard, reason, delta = _decide_after_validate(state=state, settings=settings)
                    if _patch_eval_payload is not None and not bool(_patch_eval_payload.get("patch_accepted")):
                        decision = "compose"
                        guard = "gap_patch_rejected"
                        reason = "; ".join(list(_patch_eval_payload.get("rejected_reasons") or [])) or "gap patch rejected"
                        delta = float(_patch_eval_payload.get("quality_delta") or 0.0)
                    _final_gaps_count = _gaps_count_from_report(state.gap_report)
                    _final_story_fail_count = _story_fail_count_from_quality(state.quality_report)
                    _final_governance_high_count = _count_governance_high_violations(state)
                    if decision == "compose" and (
                        _final_gaps_count > 0
                        or _final_story_fail_count > 0
                        or _final_governance_high_count > 0
                    ):
                        _prev_guard = str(guard or "none")
                        _prev_reason = str(reason or "none")
                        decision = "compose"
                        guard = "compose_best_effort_unresolved_gaps"
                        reason = (
                            f"unresolved_gaps:{_final_gaps_count}; "
                            f"story_failures:{_final_story_fail_count}; "
                            f"governance_high:{_final_governance_high_count}; "
                            f"previous_guard:{_prev_guard}; "
                            f"previous_reason:{_prev_reason}"
                        )
                        state = state.model_copy(update={"best_effort": True})
                        state = _append_warning(state, "best_effort_stop:compose_best_effort_unresolved_gaps")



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
                                "coverage_adjusted_score": (
                                    state.coverage_adjusted_score
                                    if state.coverage_adjusted_score is not None
                                    else state.quality_score
                                ),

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
                    _validate_reason_summary = _build_validate_reason_summary(
                        quality_report=state.quality_report,
                        gap_report=state.gap_report,
                        quality_delta=delta,
                    )
                    state = state.model_copy(update={"validate_reason_summary": _validate_reason_summary})
                    _native_validate_summary = {
                        "quality_score": _quality_score_from_report(native_quality_report, gap_report=native_gap_report),
                        "coverage_adjusted_score": _quality_score_from_report(native_quality_report, gap_report=native_gap_report),
                        "gaps_count": _gaps_count_from_report(native_gap_report),
                        "story_scores_count": len(list((native_quality_report or {}).get("story_scores") or [])),
                    }
                    _af_validate_summary: dict[str, Any] = {}
                    if isinstance((af_res or {}).get("output"), dict):
                        _af_qr = ((af_res or {}).get("output") or {}).get("quality_report")
                        _af_validate_summary = {
                            "has_quality_report": isinstance(_af_qr, dict),
                            "quality_score": (
                                _quality_score_from_report(_af_qr, gap_report=native_gap_report)
                                if isinstance(_af_qr, dict)
                                else None
                            ),
                            "coverage_adjusted_score": (
                                _quality_score_from_report(_af_qr, gap_report=native_gap_report)
                                if isinstance(_af_qr, dict)
                                else None
                            ),
                            "story_scores_count": (
                                len(list((_af_qr or {}).get("story_scores") or []))
                                if isinstance(_af_qr, dict)
                                else 0
                            ),
                            "gaps_count": _gaps_count_from_report(native_gap_report),
                        }
                    validate_af_status.update(
                        {
                            "af_selected": bool(validate_source == "llm"),
                            "schema_valid": bool(isinstance((af_res or {}).get("output"), dict)),
                            "quality_report_valid": bool(_af_qr_valid),
                        }
                    )
                    _selected_validate_summary = {
                        "quality_score": state.quality_score,
                        "coverage_adjusted_score": (
                            state.coverage_adjusted_score
                            if state.coverage_adjusted_score is not None
                            else state.quality_score
                        ),
                        "score_semantics": dict(state.score_semantics or _score_semantics_payload()),
                        "gaps_count": _gaps_count_from_report(state.gap_report),
                        "decision": (state.routing.last_decision if state.routing is not None else None),
                        "guard": (state.routing.last_guard if state.routing is not None else None),
                        "governance_high_count": int((state.governance_summary or {}).get("high_count") or 0),
                        "governance_blocking": bool((state.governance_summary or {}).get("blocking")),
                    }
                    _validate_mode_up = str(validate_mode or "native").upper()
                    _validate_source_up = str(validate_source or "native_only").upper()
                    logger.info(
                        "[VALIDATE][MODE=%s][SOURCE=%s] quality_score=%.4f gaps=%d decision=%s guard=%s fallback_reason=%s",
                        _validate_mode_up,
                        _validate_source_up,
                        float(state.quality_score or 0.0),
                        int(_selected_validate_summary.get("gaps_count") or 0),
                        str(_selected_validate_summary.get("decision") or "unknown"),
                        str(_selected_validate_summary.get("guard") or "none"),
                        str(validate_fallback_reason or "none").upper(),
                    )
                    logger.info(
                        "[VALIDATE][MODE=%s][SOURCE=%s][REASON=%s] selection_reason=%s af_called=%s af_ok=%s af_selected=%s parse_error_count=%d",
                        _validate_mode_up,
                        _validate_source_up,
                        str(validate_fallback_reason or "none").upper(),
                        str(validate_selection_reason or "unknown"),
                        bool(validate_af_status.get("af_called")),
                        bool(validate_af_status.get("af_ok")),
                        bool(validate_af_status.get("af_selected")),
                        int(validate_af_status.get("parse_error_count") or 0),
                    )
                    await emit_trace(
                        db=db,
                        session_id=session_id,
                        run_id=run_id,
                        agent="validator_agent",
                        type="validate.source_selected",
                        data={
                            "mode": validate_mode,
                            "source": validate_source,
                            "fallback_reason": validate_fallback_reason,
                            "selection_reason": validate_selection_reason,
                            "af_status": validate_af_status,
                            "native_summary": _native_validate_summary,
                            "af_summary": _af_validate_summary,
                            "selected_summary": _selected_validate_summary,
                        },
                        node_id=VALIDATE,
                    )
                    _thread_log(
                        agent_name="validator_agent",
                        role="system",
                        content="validate_source_selected",
                        content_json={
                            "mode": validate_mode,
                            "source": validate_source,
                            "fallback_reason": validate_fallback_reason,
                            "selection_reason": validate_selection_reason,
                            "af_status": validate_af_status,
                            "native_summary": _native_validate_summary,
                            "af_summary": _af_validate_summary,
                            "selected_summary": _selected_validate_summary,
                        },
                    )

                    _thread_log(

                        agent_name="Validate",

                        role="assistant",

                        content="agent_completed",

                        content_json={

                            "quality_score": state.quality_score,
                            "coverage_adjusted_score": (
                                state.coverage_adjusted_score
                                if state.coverage_adjusted_score is not None
                                else state.quality_score
                            ),
                            "score_semantics": dict(state.score_semantics or _score_semantics_payload()),
                            "official_quality_score": _extract_official_quality_score(state.quality_report),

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
                            "governance_policy": {
                                "system_internal_internal_only": bool(
                                    ((state.governance_summary or {}).get("policy") or {}).get("system_internal_internal_only", True)
                                ),
                            },
                            "governance_high_count": int((state.governance_summary or {}).get("high_count") or 0),
                            "governance_blocking": bool((state.governance_summary or {}).get("blocking")),
                            "governance_violation_codes": list((state.governance_summary or {}).get("governance_violation_codes") or []),
                            "system_internal_internal_allowed_count": int((state.governance_summary or {}).get("system_internal_internal_allowed_count") or 0),
                            "system_internal_public_rejected_count": int((state.governance_summary or {}).get("system_internal_public_rejected_count") or 0),
                            "patch_accepted": bool((_patch_eval_payload or {}).get("patch_accepted")) if _patch_eval_payload is not None else None,
                            "patch_rejected_reasons": list((_patch_eval_payload or {}).get("rejected_reasons") or []) if _patch_eval_payload is not None else [],
                            "quality_dip_tolerance_applied": bool((_patch_eval_payload or {}).get("quality_dip_tolerance_applied")) if _patch_eval_payload is not None else False,
                            "final_blockers": {
                                "gaps_count": int(_final_gaps_count),
                                "story_fail_count": int(_final_story_fail_count),
                                "governance_high_count": int(_final_governance_high_count),
                            },
                            "perf_summary": dict(state.perf_summary or {}),
                            "validate_iterations": int(state.validate_iterations or 0),
                            "gap_apply_iterations": int(state.gap_apply_iterations or 0),
                            "no_op_gap_apply_count": int(state.no_op_gap_apply_count or 0),
                            **_validate_reason_summary,

                        },

                    )
                    if _patch_eval_payload is not None:
                        _thread_log(
                            agent_name="Gap_Apply",
                            role="assistant",
                            content="patch_evaluation",
                            content_json=_patch_eval_payload,
                        )



                elif step == GAP_APPLY:

                    _thread_log(agent_name="Gap_Apply", role="system", content="agent_started")
                    _used_af_gap_output = False
                    _pre_gap_stories = copy.deepcopy(list(state.stories or []))
                    _pre_gap_quality_report = copy.deepcopy(dict(state.quality_report or {}))
                    _pre_gap_gap_report = copy.deepcopy(dict(state.gap_report or {}))
                    _pre_gap_score = _extract_official_quality_score(_pre_gap_quality_report)
                    _targeted_gaps = list(((_pre_gap_gap_report.get("coverage") or {}).get("gaps") or []))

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



                    _gap_has_work = _has_gap_work(
                        gap_report=(state.gap_report or None),
                        quality_report=(state.quality_report or None),
                    )

                    native_new_stories = list(state.stories or [])
                    _native_patch: dict[str, Any] = {
                        "summary": "No-op: no blocking gaps or failed stories to repair.",
                        "actions_requested": 0,
                        "actions_applied": 0,
                        "actions_rejected": 0,
                        "requested_action_count": 0,
                        "applied_action_count": 0,
                        "rejected_action_count": 0,
                        "outcome": "no_op",
                        "op_counts_requested": {},
                        "op_counts_applied": {},
                        "op_counts_rejected": {},
                        "rejected_reasons": [],
                        "rejected_action_reasons": [],
                    }
                    af_res = None

                    if _gap_has_work:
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
                            allowed_roles=list(state.allowed_roles or []),
                            capabilities=list(state.rich_capabilities or []),
                        )

                        af_res = await _af_run_node(
                            GAP_APPLY,
                            db=db,
                            state=state,
                            brief=dict(state.brief or brief),
                            run_id=run_id,
                            session_id=session_id,
                        )
                    gap_mode = _ba_mode_from_af_mode((af_res or {}).get("mode"))
                    gap_source = "native_only"
                    gap_fallback_reason: str | None = "af_not_called"
                    gap_selection_reason: str | None = "native_mode_af_not_called"
                    _gap_af_parse_errors = list((af_res or {}).get("parse_errors") or [])
                    gap_af_status: dict[str, Any] = {
                        "af_called": bool(af_res),
                        "af_ok": bool((af_res or {}).get("ok")),
                        "mode": (af_res or {}).get("mode"),
                        "parse_errors": _gap_af_parse_errors,
                        "parse_error_count": len(_gap_af_parse_errors),
                        "story_floor": int(_AF_STORY_FLOOR),
                        "no_op_due_to_no_gap_work": bool(not _gap_has_work),
                    }
                    if not _gap_has_work:
                        _gap_no_op_this_step = True
                        gap_fallback_reason = "no_gap_work"
                        gap_selection_reason = "no_gap_work_noop"

                    if af_res and af_res["mode"] == "shadow" and af_res.get("ok") and isinstance(af_res.get("output"), dict):

                        af_s = af_res["output"].get("stories")

                        await _af_shadow_compare(

                            db, session_id, run_id, GAP_APPLY,

                            native_new_stories,

                            af_s if isinstance(af_s, list) else af_res["output"],

                        )
                        gap_source = "shadow_native"
                        gap_fallback_reason = None
                        gap_selection_reason = "shadow_mode_native_kept"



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
                            gap_source = "llm"
                            gap_fallback_reason = None
                            gap_selection_reason = "active_llm_gap_selected_after_floor_check"

                        elif isinstance(s, list):

                            logger.warning(

                                "Gap_Apply AF returned %d stories vs floor %d — ignoring AF (likely partial)",

                                len(s), _AF_STORY_FLOOR,

                            )
                            gap_source = "native_fallback"
                            gap_fallback_reason = "af_story_floor_failed"
                            gap_selection_reason = "af_story_floor_failed_native_selected"

                    if gap_mode == "active" and gap_source != "llm":
                        gap_source = "native_fallback"
                        if not af_res:
                            gap_fallback_reason = "af_disabled"
                            gap_selection_reason = "af_disabled_native_selected"
                        elif not bool((af_res or {}).get("ok")):
                            gap_fallback_reason = "af_runtime_error"
                            gap_selection_reason = "af_runtime_error_native_selected"
                        elif not isinstance((af_res or {}).get("output"), dict):
                            gap_fallback_reason = "af_schema_error"
                            gap_selection_reason = "af_schema_failed_native_selected"
                        elif not isinstance((((af_res or {}).get("output") or {}).get("stories")), list):
                            gap_fallback_reason = "af_schema_error"
                            gap_selection_reason = "af_stories_not_list_native_selected"
                        elif gap_fallback_reason is None:
                            gap_fallback_reason = "af_contract_invalid"
                            gap_selection_reason = "af_contract_invalid_native_selected"
                    elif gap_mode == "shadow" and gap_source != "shadow_native":
                        gap_source = "shadow_native"
                        gap_selection_reason = "shadow_mode_native_kept"
                        if af_res and not bool((af_res or {}).get("ok")):
                            gap_fallback_reason = "af_runtime_error"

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

                    new_stories, _gap_derived_nfrs, _gap_routed_ids, _gap_routed_items = _apply_nfr_quarantine_stage(
                        stories=new_stories,
                        derived_nfrs=list(state.derived_nfrs or []),
                        allowed_journeys=set(((state.context_pack or {}).get("core_journeys")) or []),
                    )
                    if _gap_routed_ids:
                        logger.warning(
                            "[GAP][NFR_QUARANTINE] routed=%d items=%s",
                            len(_gap_routed_ids),
                            list(_gap_routed_items),
                        )

                    state = state.model_copy(
                        update={
                            "stories": new_stories,
                            "derived_nfrs": _gap_derived_nfrs,
                            "iter_no": int(state.iter_no or 0) + 1,
                            "gap_nfr_stories_quarantined": len(_gap_routed_ids),
                            "gap_nfr_quarantined_ids": list(_gap_routed_ids),
                            "gap_nfrs_added_from_quarantine": len(_gap_routed_ids),
                            # Backward-compatible alias kept for existing state readers.
                            "derived_nfrs_added_from_gap": len(_gap_routed_ids),
                        }
                    )

                    _selected_patch_meta = dict(_native_patch or {})
                    if _used_af_gap_output and af_res and isinstance(af_res.get("output"), dict):
                        _selected_patch_meta = dict((af_res["output"].get("patch") or {}))
                    _actions_applied = int(
                        _selected_patch_meta.get("actions_applied")
                        or _selected_patch_meta.get("applied_action_count")
                        or 0
                    )
                    _actions_rejected = int(
                        _selected_patch_meta.get("actions_rejected")
                        or _selected_patch_meta.get("rejected_action_count")
                        or 0
                    )
                    _rejected_reasons = list(
                        _selected_patch_meta.get("rejected_reasons")
                        or _selected_patch_meta.get("rejected_action_reasons")
                        or []
                    )
                    _gap_patch_summary = {
                        "pending_evaluation": True,
                        "iter_no": int(state.iter_no or 0),
                        "stories_before": len(_pre_gap_stories),
                        "stories_after": len(list(new_stories or [])),
                        "targeted_gaps": [
                            {
                                "type": str(g.get("type") or ""),
                                "id": str(g.get("id") or ""),
                                "severity": str(g.get("severity") or "").lower(),
                            }
                            for g in _targeted_gaps[:50]
                        ],
                        "patch_meta": _selected_patch_meta,
                        "actions_applied": _actions_applied,
                        "actions_rejected": _actions_rejected,
                        "rejected_reasons": _rejected_reasons[:50],
                        "used_af_gap_output": bool(_used_af_gap_output),
                        "pre_gap_score": _pre_gap_score,
                        "pre_gap_stories": _pre_gap_stories,
                        "pre_gap_quality_report": _pre_gap_quality_report,
                        "pre_gap_gap_report": _pre_gap_gap_report,
                    }
                    state = state.model_copy(update={"gap_patch_summary": _gap_patch_summary})
                    _pending_gap_eval = {
                        "pre_gap_stories": _pre_gap_stories,
                        "pre_gap_quality_report": _pre_gap_quality_report,
                        "pre_gap_gap_report": _pre_gap_gap_report,
                        "pre_gap_score": _pre_gap_score,
                    }
                    _gap_native_summary = {
                        "stories_count": len(list(native_new_stories or [])),
                        "patch_actions_applied": int(
                            (_native_patch or {}).get("actions_applied")
                            or (_native_patch or {}).get("applied_action_count")
                            or 0
                        ),
                        "patch_actions_rejected": int(
                            (_native_patch or {}).get("actions_rejected")
                            or (_native_patch or {}).get("rejected_action_count")
                            or 0
                        ),
                    }
                    _gap_af_summary: dict[str, Any] = {}
                    if isinstance((af_res or {}).get("output"), dict):
                        _af_gap_stories = ((af_res or {}).get("output") or {}).get("stories")
                        _af_gap_patch = ((af_res or {}).get("output") or {}).get("patch") or {}
                        _gap_af_summary = {
                            "stories_count": len(list(_af_gap_stories or [])) if isinstance(_af_gap_stories, list) else 0,
                            "patch_actions_applied": int(
                                (_af_gap_patch or {}).get("actions_applied")
                                or (_af_gap_patch or {}).get("applied_action_count")
                                or 0
                            ),
                            "patch_actions_rejected": int(
                                (_af_gap_patch or {}).get("actions_rejected")
                                or (_af_gap_patch or {}).get("rejected_action_count")
                                or 0
                            ),
                        }
                    _gap_selected_summary = {
                        "iter_no": int(state.iter_no or 0),
                        "stories_before": len(_pre_gap_stories),
                        "stories_after": len(list(new_stories or [])),
                        "actions_applied": _actions_applied,
                        "actions_rejected": _actions_rejected,
                        "used_af_gap_output": bool(_used_af_gap_output),
                    }
                    gap_af_status.update(
                        {
                            "af_selected": bool(gap_source == "llm"),
                            "schema_valid": bool(isinstance((af_res or {}).get("output"), dict)),
                        }
                    )
                    _gap_mode_up = str(gap_mode or "native").upper()
                    _gap_source_up = str(gap_source or "native_only").upper()
                    logger.info(
                        "[GAP][MODE=%s][SOURCE=%s] iter=%d stories_before=%d stories_after=%d actions_applied=%d actions_rejected=%d fallback_reason=%s",
                        _gap_mode_up,
                        _gap_source_up,
                        int(state.iter_no or 0),
                        len(_pre_gap_stories),
                        len(list(new_stories or [])),
                        int(_actions_applied or 0),
                        int(_actions_rejected or 0),
                        str(gap_fallback_reason or "none").upper(),
                    )
                    logger.info(
                        "[GAP][MODE=%s][SOURCE=%s][REASON=%s] selection_reason=%s af_called=%s af_ok=%s af_selected=%s parse_error_count=%d",
                        _gap_mode_up,
                        _gap_source_up,
                        str(gap_fallback_reason or "none").upper(),
                        str(gap_selection_reason or "unknown"),
                        bool(gap_af_status.get("af_called")),
                        bool(gap_af_status.get("af_ok")),
                        bool(gap_af_status.get("af_selected")),
                        int(gap_af_status.get("parse_error_count") or 0),
                    )
                    await emit_trace(
                        db=db,
                        session_id=session_id,
                        run_id=run_id,
                        agent="gap_agent",
                        type="gap.source_selected",
                        data={
                            "mode": gap_mode,
                            "source": gap_source,
                            "fallback_reason": gap_fallback_reason,
                            "selection_reason": gap_selection_reason,
                            "af_status": gap_af_status,
                            "native_summary": _gap_native_summary,
                            "af_summary": _gap_af_summary,
                            "selected_summary": _gap_selected_summary,
                        },
                        node_id=GAP_APPLY,
                    )
                    _thread_log(
                        agent_name="gap_agent",
                        role="system",
                        content="gap_source_selected",
                        content_json={
                            "mode": gap_mode,
                            "source": gap_source,
                            "fallback_reason": gap_fallback_reason,
                            "selection_reason": gap_selection_reason,
                            "af_status": gap_af_status,
                            "native_summary": _gap_native_summary,
                            "af_summary": _gap_af_summary,
                            "selected_summary": _gap_selected_summary,
                        },
                    )

                    _thread_log(

                        agent_name="Gap_Apply",

                        role="assistant",

                        content="agent_completed",

                        content_json={
                            "iter_no": int(state.iter_no or 0),
                            "stories_before": len(_pre_gap_stories),
                            "stories_after": len(list(new_stories or [])),
                            "targeted_gaps": _gap_patch_summary.get("targeted_gaps") or [],
                            "patch_meta": _selected_patch_meta,
                            "actions_applied": _actions_applied,
                            "actions_rejected": _actions_rejected,
                            "rejected_reasons": _rejected_reasons[:50],
                            "used_af_gap_output": bool(_used_af_gap_output),
                            "perf_summary": dict(state.perf_summary or {}),
                            "validate_iterations": int(state.validate_iterations or 0),
                            "gap_apply_iterations": int(state.gap_apply_iterations or 0),
                            "no_op_gap_apply_count": int(state.no_op_gap_apply_count or 0),
                        },

                    )

                elif step == COMPOSE:

                    _thread_log(agent_name="Compose", role="tool", content="tool_started", tool_name="compose_bundle")

                    _compose_clean_stories, _compose_derived_nfrs, _compose_routed_ids, _compose_routed_items = _apply_nfr_quarantine_stage(
                        stories=list(state.stories or []),
                        derived_nfrs=list(state.derived_nfrs or []),
                        allowed_journeys=set(((state.context_pack or {}).get("core_journeys")) or []),
                    )
                    if _compose_routed_ids:
                        state = state.model_copy(
                            update={
                                "stories": _compose_clean_stories,
                                "derived_nfrs": _compose_derived_nfrs,
                                "compose_nfr_stories_quarantined": len(_compose_routed_ids),
                                "compose_nfr_quarantined_ids": list(_compose_routed_ids),
                            }
                        )
                        logger.warning(
                            "[COMPOSE][NFR_QUARANTINE] routed=%s items=%s",
                            len(_compose_routed_ids),
                            list(_compose_routed_items),
                        )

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



            _latency_ms = max(0, int((time.monotonic() - _node_started_mono) * 1000))
            _step_timings_ms[str(step)] = _latency_ms
            _perf_summary = {
                "pipeline_elapsed_ms": max(0, int((time.monotonic() - _pipeline_started_mono) * 1000)),
                "step_timings_ms": dict(_step_timings_ms),
                "trace_emit_ms": int(_trace_emit_ms_total),
                "thread_write_ms": int(_thread_write_ms_total),
                "checkpoint_save_ms": int(_checkpoint_save_ms_total),
                "top_slowest_nodes": sorted(
                    [{"node_id": k, "latency_ms": int(v)} for k, v in _step_timings_ms.items()],
                    key=lambda x: int(x["latency_ms"]),
                    reverse=True,
                )[:3],
            }
            state = state.model_copy(
                update={
                    "perf_summary": _perf_summary,
                    "validate_iterations": int(state.validate_iterations or 0) + (1 if step == VALIDATE else 0),
                    "gap_apply_iterations": int(state.gap_apply_iterations or 0) + (1 if step == GAP_APPLY else 0),
                    "no_op_gap_apply_count": int(state.no_op_gap_apply_count or 0) + (1 if _gap_no_op_this_step else 0),
                }
            )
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



            # Clear any invalid transaction state before checkpoint persistence.
            if hasattr(db, "rollback"):
                try:
                    db.rollback()
                except Exception:
                    pass

            _ckpt_t0 = time.monotonic()
            ckpt = save_checkpoint(

                db,

                run_id=run_id,

                session_id=session_id,

                node_id=step,

                state=state_json,

            )
            _checkpoint_save_ms_total += max(0, int((time.monotonic() - _ckpt_t0) * 1000))

            latest_node_id = ckpt.node_id

            try:
                _diff_completed = compute_state_diff_summary(
                    before_state=_state_before_step,
                    after_state=state_json,
                )
                _latency_ms = max(0, int((time.monotonic() - _node_started_mono) * 1000))
                _guardrail_warning = len(state.run_warnings or []) > _warnings_before
                _output_summary = {
                    "state_sha256": state_sha,
                    "warnings": len(state.run_warnings or []),
                    "latency_ms": _latency_ms,
                    "node_started_at": _node_started_at,
                    "node_finished_at": _now_iso(),
                    "node_latency_ms": _latency_ms,
                    "checkpoint_save_ms": int(_checkpoint_save_ms_total),
                    "thread_write_ms": int(_thread_write_ms_total),
                    "trace_emit_ms": int(_trace_emit_ms_total),
                    "prompt_tokens_estimate": None,
                    "output_tokens_estimate": None,
                }
                if step == SYSTEM_ANALYZE:
                    _output_summary.update(_context_pack_debug_summary(state.context_pack or {}))
                _node_completed_event = make_node_debug_envelope(
                    run_id=run_id,
                    node_id=str(step),
                    event_type="node_completed",
                    checkpoint_idx=int(ckpt.idx),
                    started_at=_node_started_at,
                    ended_at=_now_iso(),
                    input_summary=_step_input_summary,
                    rag_refs=_step_rag_refs,
                    output_summary=_output_summary,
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
                _trace_t0 = time.monotonic()
                await emit_trace(
                    db=db,
                    session_id=session_id,
                    run_id=run_id,
                    agent=str(step),
                    type="maf.node_completed",
                    data=_node_completed_event,
                    node_id=str(step),
                )
                _trace_emit_ms_total += max(0, int((time.monotonic() - _trace_t0) * 1000))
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

