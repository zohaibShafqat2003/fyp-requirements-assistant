# -*- coding: utf-8 -*-
from __future__ import annotations

import asyncio
import os
import uuid
from unittest.mock import AsyncMock, patch


def test_phase7_gap_patch_summary_and_patch_evaluation_are_emitted() -> None:
    from maf.runner import run_with_maf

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

    captured_messages: list[dict] = []
    validate_calls = {"count": 0}

    def _capture_append_message(
        db,
        *,
        run_id: str,
        agent_name: str,
        role: str,
        content: str | None = None,
        content_json: dict | None = None,
        **kwargs,
    ):
        captured_messages.append(
            {
                "run_id": run_id,
                "agent_name": agent_name,
                "role": role,
                "content": content,
                "content_json": dict(content_json or {}),
            }
        )

    async def _fake_dda(*, db, session_id: str, run_id: str, node_id: str, brief: dict, role_state=None):
        return {
            "domain_pack": {"domain": "Hospital Management", "ontology_ref": "hospital-v1", "journey": "appointment_management"},
            "agent_kit": {"domain_pack": {"domain": "Hospital Management"}, "agents": [{"role": "Doctor"}], "policies": [], "routing_hints": {}, "version": 1},
            "counts": {"agents": 1},
        }

    async def _fake_rag(**kwargs):
        return {
            "hits": [{"id": "hit-1", "score": 0.9, "source": "test", "title": "Example"}],
            "pins": {"rag_manifest_hash": "a" * 64},
            "counts": {"hits": 1},
        }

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
                    "Unauthorized action returns 403."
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
            quality = {
                "story_scores": [
                    {"story_id": "story_base_1", "status": "fail", "notes": [], "reasons": [{"code": "weak_acceptance_criteria"}]}
                ],
                "global_summary": {
                    "avg_invest": 4.5,
                    "avg_iso": 3.5,
                    "status": "fail",
                    "thresholds_met": False,
                    "official_quality_score": 0.73,
                },
                "ambiguity_findings": [],
                "recommendations": [],
                "repair_advice": {"story_fix_plan": [{"story_id": "story_base_1"}]},
            }
            gap = {"coverage": {"gaps": [{"type": "journey", "id": "appointment_management", "severity": "medium", "message": "Missing coverage"}]}}
            return quality, gap

        quality = {
            "story_scores": [
                {"story_id": "story_base_1", "status": "fail", "notes": [], "reasons": [{"code": "nfr_story_empty_flow"}]}
            ],
            "global_summary": {
                "avg_invest": 3.0,
                "avg_iso": 2.5,
                "status": "fail",
                "thresholds_met": False,
                "official_quality_score": 0.50,
            },
            "ambiguity_findings": [],
            "recommendations": [],
            "repair_advice": {"story_fix_plan": [{"story_id": "story_base_1"}]},
        }
        gap = {
            "coverage": {
                "gaps": [
                    {"type": "journey", "id": "appointment_management", "severity": "high", "message": "Still missing"},
                    {"type": "role", "id": "patient", "severity": "medium", "message": "Still missing"},
                ]
            }
        }
        return quality, gap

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
        patch = {
            "actions_applied": 1,
            "actions_rejected": 0,
            "rejected_reasons": [],
            "patches": [{"action": "add_story"}],
        }
        return patched, patch

    async def _fake_compose(*, db, session_id: str, run_id: str, node_id: str, state: dict):
        return {
            "artifacts": [],
            "counts": {"artifacts": 0, "stories": len(list(state.get("stories") or []))},
            "pins": state.get("pins") or {},
            "storage_errors": [],
        }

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
            patch("maf.runner.append_message", _capture_append_message),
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
    assert ((final_state.get("routing") or {}).get("last_guard")) == "compose_best_effort_unresolved_gaps"

    gap_completed = [
        m for m in captured_messages
        if m["agent_name"] == "Gap_Apply" and m.get("content") == "agent_completed"
    ]
    assert gap_completed, "Gap_Apply agent_completed thread event missing"
    gap_payload = dict(gap_completed[-1].get("content_json") or {})
    for required in ("stories_before", "stories_after", "targeted_gaps", "patch_meta", "actions_applied", "actions_rejected"):
        assert required in gap_payload

    gap_eval = [
        m for m in captured_messages
        if m["agent_name"] == "Gap_Apply" and m.get("content") == "patch_evaluation"
    ]
    assert gap_eval, "Gap_Apply patch_evaluation thread event missing"
    eval_payload = dict(gap_eval[-1].get("content_json") or {})
    assert eval_payload.get("patch_accepted") is False
    assert "rejected_reasons" in eval_payload

    validate_completed = [
        m for m in captured_messages
        if m["agent_name"] == "Validate" and m.get("content") == "agent_completed"
    ]
    assert validate_completed, "Validate agent_completed thread event missing"
    validate_payload = dict(validate_completed[-1].get("content_json") or {})
    for required in (
        "story_fail_count",
        "story_warn_count",
        "top_reason_codes",
        "repair_advice_count",
        "official_quality_score",
        "coverage_adjusted_score",
        "score_semantics",
        "quality_delta",
        "high_gap_count",
    ):
        assert required in validate_payload
    assert validate_payload.get("coverage_adjusted_score") == validate_payload.get("quality_score")
