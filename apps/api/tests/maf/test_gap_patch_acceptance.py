# -*- coding: utf-8 -*-
from __future__ import annotations

import asyncio
import os
import sys
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from maf.runner import (
    _decide_after_validate,
    _evaluate_gap_patch,
    _extract_official_quality_score,
    _quality_score_from_report,
    run_with_maf,
)
from maf.state.contracts import RunState


def test_extract_official_quality_score_prefers_official_then_falls_back() -> None:
    qr_official = {"global_summary": {"official_quality_score": 0.81, "avg_invest": 1.0, "avg_iso": 1.0}}
    qr_fallback = {"global_summary": {"avg_invest": 5.5, "avg_iso": 4.4}}
    assert _extract_official_quality_score(qr_official) == 0.81
    assert 0.0 <= _extract_official_quality_score(qr_fallback) <= 1.0


def test_evaluate_gap_patch_rejects_regression_increased_gaps_or_high_remaining() -> None:
    pre_quality = {"global_summary": {"official_quality_score": 0.73}}
    post_quality = {"global_summary": {"official_quality_score": 0.50}}
    pre_gap = {"coverage": {"gaps": [{"severity": "medium"}]}}
    post_gap = {"coverage": {"gaps": [{"severity": "high"}, {"severity": "medium"}]}}
    eval_result = _evaluate_gap_patch(
        pre_quality=pre_quality,
        post_quality=post_quality,
        pre_gap_report=pre_gap,
        post_gap_report=post_gap,
    )
    assert eval_result["patch_accepted"] is False
    assert any("quality_regression" in r for r in list(eval_result.get("rejected_reasons") or []))
    assert "gap_count_increased" in list(eval_result.get("rejected_reasons") or [])
    assert "remaining_high_severity_gaps" in list(eval_result.get("rejected_reasons") or [])


def test_gap_patch_accepted_when_all_gaps_closed_with_small_quality_dip() -> None:
    pre_quality = {"global_summary": {"official_quality_score": 0.818165}}
    post_quality = {"global_summary": {"official_quality_score": 0.797955}}
    pre_gap = {"coverage": {"gaps": [{"severity": "medium"}, {"severity": "medium"}]}}
    post_gap = {"coverage": {"gaps": []}}
    eval_result = _evaluate_gap_patch(
        pre_quality=pre_quality,
        post_quality=post_quality,
        pre_gap_report=pre_gap,
        post_gap_report=post_gap,
        pre_stories=[{"id": "s1", "capability_name": "Appointments", "selected_flow_refs": ["x"], "evidence_ids": ["e"], "trace_hints": {"api_hints": ["a"], "screen_hints": ["b"], "entity_hints": ["c"]}}],
        post_stories=[{"id": "s1", "capability_name": "Appointments", "selected_flow_refs": ["x"], "evidence_ids": ["e"], "trace_hints": {"api_hints": ["a"], "screen_hints": ["b"], "entity_hints": ["c"]}}],
    )
    assert eval_result["patch_accepted"] is True
    assert all(not str(r).startswith("quality_regression:") for r in list(eval_result.get("rejected_reasons") or []))
    assert bool(eval_result.get("closed_all_gaps")) is True
    assert bool(eval_result.get("quality_dip_tolerance_applied")) is True


def test_gap_patch_quality_tolerance_not_applied_when_dip_too_large() -> None:
    pre_quality = {"global_summary": {"official_quality_score": 0.83}}
    post_quality = {"global_summary": {"official_quality_score": 0.79}}
    pre_gap = {"coverage": {"gaps": [{"severity": "medium"}]}}
    post_gap = {"coverage": {"gaps": []}}
    eval_result = _evaluate_gap_patch(
        pre_quality=pre_quality,
        post_quality=post_quality,
        pre_gap_report=pre_gap,
        post_gap_report=post_gap,
        pre_stories=[{"id": "s1", "capability_name": "Appointments", "selected_flow_refs": ["x"], "evidence_ids": ["e"], "trace_hints": {"api_hints": ["a"], "screen_hints": ["b"], "entity_hints": ["c"]}}],
        post_stories=[{"id": "s1", "capability_name": "Appointments", "selected_flow_refs": ["x"], "evidence_ids": ["e"], "trace_hints": {"api_hints": ["a"], "screen_hints": ["b"], "entity_hints": ["c"]}}],
    )
    assert eval_result["patch_accepted"] is False
    assert any(str(r).startswith("quality_regression:") for r in list(eval_result.get("rejected_reasons") or []))


def test_decision_domain_compatibility_is_compose_or_gap_apply() -> None:
    quality_report = {
        "global_summary": {
            "avg_invest": 5.5,
            "avg_iso": 4.2,
            "status": "warn",
            "thresholds_met": False,
            "official_quality_score": 0.81,
        }
    }
    gap_report = {"coverage": {"gaps": [{"severity": "medium"}]}}
    score = _quality_score_from_report(quality_report, gap_report=gap_report)
    state = RunState(
        run_id="run_1",
        session_id="sess_1",
        quality_report=quality_report,
        gap_report=gap_report,
        quality_score=score,
        quality_score_prev=score - 0.01,
    )

    class _Settings:
        MAF_MAX_ITERS = 2
        MAF_MIN_QUALITY_DELTA = 0.05
        MAF_STOP_ON_REGRESSION = False

    decision, *_ = _decide_after_validate(state=state, settings=_Settings())
    assert decision in {"compose", "gap_apply"}


def test_runner_rolls_back_on_harmful_gap_patch_and_marks_best_effort() -> None:
    class _DB:
        def execute(self, *args, **kwargs):
            return None

    class _Settings:
        USE_MAF = True
        MAF_STRICT_JSON = True
        MAF_MAX_ITERS = 2
        MAF_MIN_QUALITY_DELTA = 0.05
        MAF_STOP_ON_REGRESSION = False
        MAF_RAG_K = 4

    validate_calls = {"count": 0}

    async def _fake_dda(*, db, session_id: str, run_id: str, node_id: str, brief: dict, role_state=None):
        return {
            "domain_pack": {"domain": "Hospital Management", "ontology_ref": "hospital-v1", "journey": "appointment_management"},
            "agent_kit": {"domain_pack": {"domain": "Hospital Management"}, "agents": [{"role": "Doctor"}], "policies": [], "routing_hints": {}, "version": 1},
            "counts": {"agents": 1},
        }

    async def _fake_rag(**kwargs):
        return {"hits": [{"id": "hit-1", "score": 0.9, "source": "test", "title": "Example"}], "pins": {"rag_manifest_hash": "a" * 64}, "counts": {"hits": 1}}

    async def _fake_system(*args, **kwargs):
        return {
            "domain": "Hospital Management",
            "main_goals": ["Book appointments"],
            "key_personas": ["Doctor", "Patient"],
            "core_journeys": ["appointment_management"],
            "risks": [],
            "assumptions": [],
        }

    async def _fake_business(*args, **kwargs):
        return [
            {
                "id": "story_base_1",
                "journey": "appointment_management",
                "persona": "Doctor",
                "title": "Doctor books appointment",
                "story": "As a Doctor, I want to book appointments so that I can manage schedule.",
                "objective": "Manage schedule",
                "flow": ["Open schedule", "Pick patient", "Confirm booking"],
                "ac": [
                    "System validates slot availability before booking.",
                    "Audit event includes actor and timestamp.",
                    "Unauthorized action returns 403.",
                ],
                "tags": ["appointment"],
                "trace_hints": {"api_hints": ["/appointments"], "screen_hints": ["Doctor Schedule"]},
                "entities": ["Appointment"],
                "evidence_ids": ["hit-1"],
                "links": {"rag_hit_ids": ["hit-1"]},
                "linked_nfr_ids": [],
            }
        ]

    async def _fake_uiux(*args, **kwargs):
        return {
            "information_architecture": {"sections": [{"name": "Home", "purpose": "Entry"}], "navigation": ["Home"]},
            "screens": [{"name": "Home", "purpose": "Entry", "components": []}],
            "design_tokens": {"colors": [], "typography": [], "spacing": []},
            "ui_acceptance_criteria": {"story_base_1": ["UI matches flow"]},
            "ui_contracts": [],
            "risks": [],
        }

    async def _fake_leaddev(*args, **kwargs):
        return {
            "architecture_notes": [],
            "api_endpoints": [{"resource": "health", "method": "GET", "path": "/v1/health", "authz": ["system_internal"]}],
            "data_models": [{"name": "Appointment", "fields": [], "relations": []}],
            "tasks": [{"id": "task_1", "title": "Setup", "category": "Infrastructure", "depends_on": [], "story_ids": []}],
            "non_functional_plan": [],
            "nfr_controls": [],
            "ui_contracts": [],
            "error_envelope": {},
            "deployment_notes": [],
        }

    async def _fake_validate(*, db, session_id: str, run_id: str, node_id: str, **kwargs):
        validate_calls["count"] += 1
        if validate_calls["count"] == 1:
            return (
                {
                    "story_scores": [{"story_id": "story_base_1", "status": "fail", "notes": [], "reasons": [{"code": "weak_acceptance_criteria"}]}],
                    "global_summary": {"avg_invest": 4.5, "avg_iso": 3.5, "status": "fail", "thresholds_met": False, "official_quality_score": 0.73},
                    "ambiguity_findings": [],
                    "recommendations": [],
                    "repair_advice": {"story_fix_plan": [{"story_id": "story_base_1"}]},
                },
                {"coverage": {"gaps": [{"type": "journey", "id": "appointment_management", "severity": "medium", "message": "Missing coverage"}]}},
            )

        return (
            {
                "story_scores": [{"story_id": "story_base_1", "status": "fail", "notes": [], "reasons": [{"code": "nfr_story_empty_flow"}]}],
                "global_summary": {"avg_invest": 3.0, "avg_iso": 2.5, "status": "fail", "thresholds_met": False, "official_quality_score": 0.50},
                "ambiguity_findings": [],
                "recommendations": [],
                "repair_advice": {"story_fix_plan": [{"story_id": "story_base_1"}]},
            },
            {
                "coverage": {
                    "gaps": [
                        {"type": "journey", "id": "appointment_management", "severity": "high", "message": "Still missing"},
                        {"type": "role", "id": "patient", "severity": "medium", "message": "Still missing"},
                    ]
                }
            },
        )

    async def _fake_gap(*, stories, **kwargs):
        patched = list(stories or []) + [
            {
                "id": "story_gap_1",
                "journey": "appointment_management",
                "persona": "Patient",
                "title": "Patient confirms appointment",
                "story": "As a Patient, I want to confirm appointment so that schedule is accurate.",
                "objective": "Confirm booking",
                "flow": ["Open booking", "Review details", "Confirm"],
                "ac": ["Status updates are persisted."],
                "tags": ["appointment"],
                "links": {},
                "linked_nfr_ids": [],
            }
        ]
        patch_meta = {"actions_applied": 1, "actions_rejected": 0, "rejected_reasons": [], "patches": [{"action": "add_story"}]}
        return patched, patch_meta

    async def _fake_compose(*, db, session_id: str, run_id: str, node_id: str, state: dict):
        return {"artifacts": [], "counts": {"artifacts": 0, "stories": len(list(state.get("stories") or []))}, "pins": state.get("pins") or {}, "storage_errors": []}

    class _Ckpt:
        def __init__(self, node_id: str):
            self.node_id = node_id

    def _fake_save_checkpoint(db, *, run_id: str, session_id: str, node_id: str, state: dict):
        return _Ckpt(node_id)

    async def _run() -> dict:
        rid = f"run-{uuid.uuid4()}"
        sid = f"sid-{uuid.uuid4()}"
        with (
            patch.dict(os.environ, {"MAF_STRICT_LEADDEV_GATES": "0"}, clear=False),
            patch("maf.runner._ensure_session_and_run_exist", lambda *args, **kwargs: None),
            patch("maf.runner.get_latest_checkpoint", lambda *args, **kwargs: None),
            patch("maf.runner.save_checkpoint", _fake_save_checkpoint),
            patch("maf.runner.append_message", lambda *args, **kwargs: None),
            patch("maf.runner.emit_run_event", new=AsyncMock()),
            patch("orchestrator.trace.persist_trace_event", new=AsyncMock()),
            patch("orchestrator.trace.push_trace_event", new=AsyncMock()),
            patch("maf.runner.emit_debug_state_event", new=AsyncMock()),
            patch("maf.runner.emit_trace", new=AsyncMock()),
            patch("maf.runner.tool_dda_prepare", _fake_dda),
            patch("maf.runner.tool_rag_search", _fake_rag),
            patch("maf.runner.run_system_analyst_agent", _fake_system),
            patch("maf.runner.run_business_analyst_agent", _fake_business),
            patch("maf.runner.run_uiux_agent", _fake_uiux),
            patch("maf.runner.run_leaddev_agent", _fake_leaddev),
            patch("maf.runner.run_validator_agent", _fake_validate),
            patch("maf.runner.run_gap_agent", _fake_gap),
            patch("maf.runner.tool_compose_bundle", _fake_compose),
            patch("maf.runner._af_run_node", new=AsyncMock(return_value=None)),
        ):
            result = await run_with_maf(
                run_id=rid,
                session_id=sid,
                brief={"title": "Hospital project", "scope": "Appointments"},
                settings=_Settings(),
                db=_DB(),
            )
            assert result.ok
            return result.final_state or {}

    final_state = asyncio.run(_run())
    assert final_state.get("best_effort") is True
    routing = dict(final_state.get("routing") or {})
    assert routing.get("last_guard") == "compose_best_effort_unresolved_gaps"
    warnings = list(final_state.get("run_warnings") or [])
    assert "best_effort_stop:compose_best_effort_unresolved_gaps" in warnings
