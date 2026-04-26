from __future__ import annotations

import asyncio
import os
import uuid
from typing import Any
from unittest.mock import patch

from tests.phase10._harness import HOSPITAL_BRIEF


def _native_context_pack() -> dict[str, Any]:
    return {
        "domain": "hospital",
        "main_goals": [
            "Support hospital workflows with role-aware, testable requirements.",
            "Preserve compliance and audit controls for critical actions.",
        ],
        "key_personas": ["Doctor", "Nurse"],
        "core_journeys": ["appointment_management", "clinical_recording"],
        "risks": [
            "Unauthorized access can expose sensitive patient and clinical records.",
            "Emergency workflow disruptions can delay critical treatment.",
        ],
        "assumptions": [
            "Authorized staff use role-based permissions for sensitive actions.",
            "Clinical and billing records are available in structured digital form.",
        ],
        "rag_hit_ids": ["hit-1", "hit-2"],
        "rag_hit_titles": ["Evidence A", "Evidence B"],
        "rag_manifest_hash": "a" * 64,
        "version": 1,
    }


async def _run_step13_scenario(
    *,
    af_system_output: dict[str, Any] | None,
) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any]]:
    from maf.runner import run_with_maf

    class _S:
        USE_MAF = True
        MAF_STRICT_JSON = True
        MAF_MAX_ITERS = 1
        MAF_MIN_QUALITY_DELTA = 0.05
        MAF_RAG_K = 8

    captured_events: list[dict[str, Any]] = []
    captured_ba_context: dict[str, Any] = {}

    async def _noop_emit_run_event(*args, **kwargs):
        return None

    async def _capture_persist_trace_event(*, db, run_id, idx, agent, type, data, session_id=None, **kwargs):
        event = {
            "run_id": run_id,
            "idx": idx,
            "agent": agent,
            "type": type,
            "data": data,
            "session_id": session_id,
        }
        captured_events.append(event)
        return event

    async def _noop_push_trace_event(*args, **kwargs):
        return None

    async def _fake_dda(*, db, session_id: str, run_id: str, node_id: str, brief: dict, role_state=None):
        _ = role_state
        return {
            "domain_pack": {
                "domain": "Hospital Management",
                "domain_id": "hospital",
                "ontology_ref": "hospital-v1",
                "journey": "appointments",
            },
            "agent_kit": {
                "domain_pack": {"domain": "Hospital Management"},
                "agents": [{"role": "Doctor"}, {"role": "Nurse"}],
                "policies": [],
                "routing_hints": {},
                "version": 1,
            },
            "rich_roles": ["Doctor", "Nurse"],
            "counts": {"agents": 2},
        }

    async def _fake_rag(
        *,
        db,
        session_id: str,
        run_id: str,
        node_id: str,
        domain: str,
        query: str,
        k: int,
        pinned_manifest_hash=None,
    ):
        return {
            "hits": [
                {
                    "id": "hit-1",
                    "score": 0.9,
                    "source": "test",
                    "title": "Evidence A",
                    "journey": "appointment_management",
                },
                {
                    "id": "hit-2",
                    "score": 0.8,
                    "source": "test",
                    "title": "Evidence B",
                    "journey": "clinical_recording",
                },
            ],
            "pins": {"rag_manifest_hash": "a" * 64},
            "counts": {"hits": 2},
        }

    async def _fake_system_analyst(*, db, session_id, run_id, node_id, brief, domain_pack, agent_kit, rag_hits, rag_manifest_hash):
        _ = db, session_id, run_id, node_id, brief, domain_pack, agent_kit, rag_hits, rag_manifest_hash
        return _native_context_pack()

    async def _fake_af_run_node(node_id: str, *, db, state, brief, run_id, session_id):
        _ = db, state, brief, run_id, session_id
        if node_id == "System_Analyze" and af_system_output is not None:
            return {
                "mode": "active",
                "ok": True,
                "output": dict(af_system_output),
            }
        return None

    async def _fake_business_agent(*, db, session_id, run_id, node_id, context_pack, agent_kit, rag_hits=None, rag_manifest_hash=None):
        _ = db, session_id, run_id, node_id, agent_kit, rag_hits, rag_manifest_hash
        captured_ba_context["value"] = dict(context_pack or {})
        return [
            {
                "id": "story_1",
                "title": "Record Clinical Notes",
                "story": "As a Doctor, I want to record clinical notes so that care history is complete.",
                "objective": "Capture consultation outcomes for continuity of care.",
                "journey": "clinical_recording",
                "persona": "Doctor",
                "ac": ["Notes are saved with actor and timestamp."],
                "flow": ["Open encounter", "Record notes", "Save"],
                "tags": ["clinical", "audit"],
            }
        ]

    async def _fake_uiux(*_args, **_kwargs):
        return {
            "information_architecture": {"sections": [{"name": "Home"}], "navigation": ["Home"]},
            "screens": [{"name": "Home", "purpose": "Entry", "components": []}],
            "design_tokens": {"colors": [], "typography": [], "spacing": []},
            "ui_acceptance_criteria": {},
            "risks": [],
        }

    async def _fake_leaddev(*_args, **_kwargs):
        return {
            "architecture_notes": [],
            "api_endpoints": [{"resource": "health", "method": "GET", "path": "/health"}],
            "data_models": [{"name": "User", "key_fields": []}],
            "tasks": [{"id": "T-1", "title": "Setup", "category": "setup"}],
            "non_functional_plan": [],
        }

    async def _fake_validator(*_args, **_kwargs):
        quality_report = {
            "story_scores": [],
            "global_summary": {
                "avg_invest": 6.0,
                "avg_iso": 5.0,
                "status": "pass",
                "thresholds_met": True,
                "total_stories": 1,
            },
            "ambiguity_findings": [],
            "recommendations": [],
        }
        gap_report = {"dedupe": {"merges": [], "clusters": []}, "coverage": {"summary": {}, "gaps": []}}
        return quality_report, gap_report

    async def _fake_compose_bundle(*, db, session_id: str, run_id: str, node_id: str, state: dict):
        _ = db, session_id, run_id, node_id
        return {
            "artifacts": [],
            "counts": {"artifacts": 0, "stories": len(list(state.get("stories") or []))},
            "pins": state.get("pins") or {},
            "storage_errors": [],
        }

    class _Ckpt:
        def __init__(self, node_id: str, idx: int):
            self.node_id = node_id
            self.idx = idx
            self.state_hash = f"state-hash-{idx}"

    _ckpt_idx = {"value": 0}

    def _fake_save_checkpoint(db, *, run_id: str, session_id: str, node_id: str, state: dict):
        _ = db, run_id, session_id, state
        _ckpt_idx["value"] += 1
        return _Ckpt(node_id, _ckpt_idx["value"])

    run_id = f"r-step13-{uuid.uuid4()}"
    session_id = f"s-step13-{uuid.uuid4()}"

    old_mode = os.environ.get("AF_AGENTS_MODE")
    old_mock = os.environ.get("AF_MOCK_MODE")
    os.environ["AF_AGENTS_MODE"] = "active" if af_system_output is not None else "native"
    os.environ["AF_MOCK_MODE"] = "1"

    try:
        with (
            patch("maf.runner.emit_run_event", _noop_emit_run_event),
            patch("orchestrator.trace.persist_trace_event", _capture_persist_trace_event),
            patch("orchestrator.trace.push_trace_event", _noop_push_trace_event),
            patch("validate.dedupe._get_embed_model", lambda: None),
            patch("maf.runner._ensure_session_and_run_exist", lambda *args, **kwargs: None),
            patch("maf.runner.get_latest_checkpoint", lambda *args, **kwargs: None),
            patch("maf.runner.save_checkpoint", _fake_save_checkpoint),
            patch("maf.runner.tool_dda_prepare", _fake_dda),
            patch("maf.runner.tool_rag_search", _fake_rag),
            patch("maf.runner.run_system_analyst_agent", _fake_system_analyst),
            patch("maf.runner._af_run_node", _fake_af_run_node),
            patch("maf.runner.run_business_analyst_agent", _fake_business_agent),
            patch("maf.runner.run_uiux_agent", _fake_uiux),
            patch("maf.runner.run_leaddev_agent", _fake_leaddev),
            patch("maf.runner.run_validator_agent", _fake_validator),
            patch("maf.runner.tool_compose_bundle", _fake_compose_bundle),
        ):
            result = await run_with_maf(
                run_id=run_id,
                session_id=session_id,
                brief=HOSPITAL_BRIEF,
                settings=_S(),
                db=object(),
            )
            assert result.ok
            return result.final_state or {}, captured_events, captured_ba_context
    finally:
        if old_mode is None:
            os.environ.pop("AF_AGENTS_MODE", None)
        else:
            os.environ["AF_AGENTS_MODE"] = old_mode

        if old_mock is None:
            os.environ.pop("AF_MOCK_MODE", None)
        else:
            os.environ["AF_MOCK_MODE"] = old_mock


def test_sprint4_step13_runner_repairs_sparse_af_context_pack_before_ba():
    sparse_af_context = {
        "domain": "hospital",
        "key_personas": ["Doctor"],
        "core_journeys": ["appointment_management"],
        "version": 1,
    }

    final_state, captured_events, captured_ba_context = asyncio.run(
        _run_step13_scenario(af_system_output=sparse_af_context)
    )

    expected = _native_context_pack()
    context_pack = dict(final_state.get("context_pack") or {})
    ba_context = dict(captured_ba_context.get("value") or {})

    assert context_pack.get("main_goals") == expected["main_goals"]
    assert context_pack.get("risks") == expected["risks"]
    assert context_pack.get("assumptions") == expected["assumptions"]
    assert context_pack.get("rag_hit_ids") == expected["rag_hit_ids"]
    assert context_pack.get("rag_hit_titles") == expected["rag_hit_titles"]
    assert context_pack.get("rag_manifest_hash") == expected["rag_manifest_hash"]

    # BA must receive the repaired context_pack, not the sparse AF payload.
    assert ba_context.get("main_goals") == expected["main_goals"]
    assert ba_context.get("risks") == expected["risks"]
    assert ba_context.get("assumptions") == expected["assumptions"]

    # Active merge should preserve/restore canonical roles.
    assert set(context_pack.get("key_personas") or []) >= {"Doctor", "Nurse"}

    repaired_events = [
        event
        for event in captured_events
        if event.get("type") == "af.context_pack_repaired"
        and (event.get("data") or {}).get("node_id") == "System_Analyze"
    ]
    assert repaired_events
    repaired_fields = set(repaired_events[-1].get("data", {}).get("filled_fields") or [])
    assert "main_goals" in repaired_fields
    assert "risks" in repaired_fields
    assert "assumptions" in repaired_fields


def test_sprint4_step13_system_analyze_node_completed_debug_summary_has_context_signal():
    sparse_af_context = {
        "domain": "hospital",
        "key_personas": ["Doctor"],
        "core_journeys": ["appointment_management"],
        "version": 1,
    }

    _final_state, captured_events, _captured_ba_context = asyncio.run(
        _run_step13_scenario(af_system_output=sparse_af_context)
    )

    node_completed_events = [
        event
        for event in captured_events
        if event.get("type") == "maf.node_completed"
        and (event.get("data") or {}).get("node_id") == "System_Analyze"
    ]
    assert node_completed_events

    payload = dict(node_completed_events[-1].get("data") or {})
    output_summary = dict(payload.get("output_summary") or {})

    assert output_summary.get("context_pack_domain") == "hospital"
    assert output_summary.get("main_goals_count", 0) >= 1
    assert output_summary.get("key_personas_count", 0) >= 2
    assert output_summary.get("core_journeys_count", 0) >= 1
    assert output_summary.get("risks_count", 0) >= 1
    assert output_summary.get("assumptions_count", 0) >= 1

    changed = set(payload.get("state_fields_changed") or [])
    assert "context_pack" in changed
