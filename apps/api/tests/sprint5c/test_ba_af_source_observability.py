from __future__ import annotations

import asyncio
import os
import uuid
from typing import Any
from unittest.mock import patch

from tests.phase10._harness import HOSPITAL_BRIEF


def _context_pack() -> dict[str, Any]:
    return {
        "domain": "hospital",
        "main_goals": ["Keep business workflows deterministic."],
        "key_personas": ["Doctor", "Nurse"],
        "core_journeys": ["appointment_management", "clinical_recording"],
        "risks": ["Workflow drift"],
        "assumptions": ["Structured records available"],
        "rag_hit_ids": ["hit-1", "hit-2"],
        "rag_hit_titles": ["Evidence A", "Evidence B"],
        "rag_manifest_hash": "a" * 64,
        "version": 1,
    }


def _stories(prefix: str) -> list[dict[str, Any]]:
    return [
        {
            "id": f"{prefix}_1",
            "title": "Doctor Records Clinical Notes",
            "story": "As a Doctor, I want to record consultation notes, so that treatment history remains accurate.",
            "objective": "Capture visit outcomes and prescribed actions.",
            "journey": "clinical_recording",
            "persona": "Doctor",
            "ac": [
                "Mandatory fields are validated before note submission and inline errors are shown.",
                "Saved notes include actor ID and UTC timestamp for audit traceability.",
                "Unauthorized roles attempting note edits receive a 403 response with error message.",
            ],
            "flow": ["Open encounter", "Write notes", "Save encounter"],
            "tags": ["clinical"],
        },
        {
            "id": f"{prefix}_2",
            "title": "Nurse Confirms Appointment Queue",
            "story": "As a Nurse, I want to confirm patient appointment queues, so that waiting time remains predictable.",
            "objective": "Maintain an accurate appointment queue for active shifts.",
            "journey": "appointment_management",
            "persona": "Nurse",
            "ac": [
                "Queue updates are validated against duplicate entries before confirmation.",
                "Queue confirmation writes actor ID and UTC timestamp to audit log.",
                "Queue state changes are persisted with explicit status transition values.",
            ],
            "flow": ["Open queue", "Confirm ordering", "Save queue"],
            "tags": ["appointment"],
        },
    ]


async def _run_ba_scenario(
    *,
    af_mode: str,
    af_output: Any = None,
    af_ok: bool = True,
) -> dict[str, Any]:
    from maf.runner import run_with_maf

    class _S:
        USE_MAF = True
        MAF_STRICT_JSON = True
        MAF_MAX_ITERS = 1
        MAF_MIN_QUALITY_DELTA = 0.05
        MAF_RAG_K = 8

    async def _noop_emit_run_event(*args, **kwargs):
        return None

    async def _noop_trace(*args, **kwargs):
        return None

    async def _fake_dda(*, db, session_id: str, run_id: str, node_id: str, brief: dict, role_state=None):
        _ = db, session_id, run_id, node_id, brief, role_state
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

    async def _fake_rag(*, db, session_id, run_id, node_id, domain, query, k, pinned_manifest_hash=None):
        _ = db, session_id, run_id, node_id, domain, query, k, pinned_manifest_hash
        return {
            "hits": [
                {"id": "hit-1", "score": 0.9, "source": "test", "title": "Evidence A", "journey": "appointment_management"},
                {"id": "hit-2", "score": 0.8, "source": "test", "title": "Evidence B", "journey": "clinical_recording"},
            ],
            "pins": {"rag_manifest_hash": "a" * 64},
            "counts": {"hits": 2},
        }

    async def _fake_system_analyst(*, db, session_id, run_id, node_id, brief, domain_pack, agent_kit, rag_hits, rag_manifest_hash):
        _ = db, session_id, run_id, node_id, brief, domain_pack, agent_kit, rag_hits, rag_manifest_hash
        return _context_pack()

    async def _fake_business_agent(*, db, session_id, run_id, node_id, context_pack, agent_kit, rag_hits=None, rag_manifest_hash=None):
        _ = db, session_id, run_id, node_id, context_pack, agent_kit, rag_hits, rag_manifest_hash
        return {"stories": _stories("native"), "derived_nfrs": []}

    async def _fake_af_run_node(node_id: str, *, db, state, brief, run_id, session_id):
        _ = db, state, brief, run_id, session_id
        if node_id != "Business_Analyze":
            return None
        return {
            "mode": af_mode,
            "ok": af_ok,
            "output": af_output,
            "parse_errors": ([] if af_ok else ["mock af error"]),
        }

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
                "total_stories": 2,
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

    run_id = f"r-ba-source-{uuid.uuid4()}"
    session_id = f"s-ba-source-{uuid.uuid4()}"

    old_mode = os.environ.get("AF_AGENTS_MODE")
    old_mock = os.environ.get("AF_MOCK_MODE")
    os.environ["AF_AGENTS_MODE"] = af_mode
    os.environ["AF_MOCK_MODE"] = "1"

    try:
        with (
            patch("maf.runner.emit_run_event", _noop_emit_run_event),
            patch("orchestrator.trace.persist_trace_event", _noop_trace),
            patch("orchestrator.trace.push_trace_event", _noop_trace),
            patch("validate.dedupe._get_embed_model", lambda: None),
            patch("maf.runner._ensure_session_and_run_exist", lambda *args, **kwargs: None),
            patch("maf.runner.get_latest_checkpoint", lambda *args, **kwargs: None),
            patch("maf.runner.save_checkpoint", _fake_save_checkpoint),
            patch("maf.runner.tool_dda_prepare", _fake_dda),
            patch("maf.runner.tool_rag_search", _fake_rag),
            patch("maf.runner.run_system_analyst_agent", _fake_system_analyst),
            patch("maf.runner.run_business_analyst_agent", _fake_business_agent),
            patch("maf.runner._af_run_node", _fake_af_run_node),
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
            return dict(result.final_state or {})
    finally:
        if old_mode is None:
            os.environ.pop("AF_AGENTS_MODE", None)
        else:
            os.environ["AF_AGENTS_MODE"] = old_mode
        if old_mock is None:
            os.environ.pop("AF_MOCK_MODE", None)
        else:
            os.environ["AF_MOCK_MODE"] = old_mock


def test_sprint5c_ba_source_off_mode_is_native_only():
    state = asyncio.run(_run_ba_scenario(af_mode="native", af_output=None, af_ok=True))
    assert state.get("ba_mode") == "off"
    assert state.get("ba_source") == "native_only"
    assert state.get("ba_fallback_reason") == "af_not_called"
    af_status = dict(state.get("ba_af_status") or {})
    assert af_status.get("af_called") is False


def test_sprint5c_ba_source_shadow_mode_marks_af_shadow_only():
    af_contract = {"stories": _stories("af-shadow"), "derived_nfrs": []}
    state = asyncio.run(_run_ba_scenario(af_mode="shadow", af_output=af_contract, af_ok=True))
    assert state.get("ba_mode") == "shadow"
    assert state.get("ba_source") == "af_shadow_only"


def test_sprint5c_ba_source_active_mode_accepts_af_contract():
    af_contract = {"stories": _stories("af-active"), "derived_nfrs": []}
    state = asyncio.run(_run_ba_scenario(af_mode="active", af_output=af_contract, af_ok=True))
    assert state.get("ba_mode") == "active"
    assert state.get("ba_source") == "af_llm"
    assert state.get("ba_fallback_reason") is None

    af_status = dict(state.get("ba_af_status") or {})
    assert af_status.get("af_called") is True
    assert af_status.get("af_returned") is True
    assert af_status.get("af_schema_valid") is True
    assert af_status.get("af_normalized") is True
    assert af_status.get("af_replaced_native") is True
    assert int(state.get("selected_story_count") or 0) == len(list(state.get("stories") or []))
    assert int(state.get("selected_derived_nfrs_count") or 0) == len(list(state.get("derived_nfrs") or []))
    assert isinstance(state.get("ba_af_raw_output_summary"), dict)
    assert isinstance(state.get("ba_native_output_summary"), dict)
    assert isinstance(state.get("ba_candidate_compare"), dict)


def test_sprint5c_ba_source_active_contract_invalid_falls_back():
    state = asyncio.run(_run_ba_scenario(af_mode="active", af_output={"wrong": []}, af_ok=True))
    assert state.get("ba_mode") == "active"
    assert state.get("ba_source") == "af_fallback_to_native"
    assert state.get("ba_fallback_reason") == "af_contract_invalid"


def test_sprint5c_ba_source_active_legacy_list_contract_is_supported():
    state = asyncio.run(_run_ba_scenario(af_mode="active", af_output=_stories("af-legacy"), af_ok=True))
    assert state.get("ba_mode") == "active"
    assert state.get("ba_source") == "af_llm"


def test_sprint5c_ba_source_active_summary_only_does_not_imply_af_selected():
    state = asyncio.run(_run_ba_scenario(af_mode="active", af_output={"summary": "only"}, af_ok=True))
    assert state.get("ba_mode") == "active"
    assert state.get("ba_source") != "af_llm"
