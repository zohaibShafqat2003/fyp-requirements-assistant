from __future__ import annotations

import asyncio
import os
import uuid
from unittest.mock import patch

from tests.phase10._harness import HOSPITAL_BRIEF


def test_phase10_phaseC_gap_agent_shadow_parity_traces_and_canonical_output_unchanged():
    from maf.runner import run_with_maf

    class _S:
        USE_MAF = True
        MAF_STRICT_JSON = True
        # Ensure we hit one GAP_APPLY, then stop.
        MAF_MAX_ITERS = 1
        MAF_MIN_QUALITY_DELTA = 0.05
        MAF_RAG_K = 8

    async def _noop_emit_run_event(*args, **kwargs):
        return None

    captured_events: list[dict] = []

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

    async def _fake_dda(*, db, session_id: str, run_id: str, node_id: str, brief: dict):
        return {
            "domain_pack": {"domain": "Hospital Management", "ontology_ref": "hospital-v1", "journey": "appointments"},
            "agent_kit": {
                "domain_pack": {"domain": "Hospital Management"},
                "agents": [{"role": "Doctor"}],
                "policies": [],
                "routing_hints": {},
                "version": 1,
            },
            "counts": {"agents": 1},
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
                {"id": "hit-1", "score": 0.9, "source": "test", "title": "Example"},
                {"id": "hit-2", "score": 0.8, "source": "test", "title": "Example2"},
            ],
            "pins": {"rag_manifest_hash": "a" * 64},
            "counts": {"hits": 2},
        }

    async def _fake_system(*_args, **_kwargs):
        return {
            "domain": "Hospital Management",
            "main_goals": ["Book appointments"],
            "key_personas": ["Doctor"],
            "core_journeys": ["appointments"],
            "risks": [],
            "assumptions": [],
        }

    async def _fake_business(*_args, **_kwargs):
        return [
            {
                "id": "S-1",
                "journey": "appointments",
                "persona": "Doctor",
                "title": "Appointments: Doctor workflow",
                "story": "As a Doctor, I want to manage appointments so that I can see patients.",
                "objective": "Manage appointments",
                "flow": ["Open appointments", "Review", "Act", "Confirm"],
                "ac": ["System validates inputs"],
                "tags": ["usability"],
                "links": {"rag_hit_ids": ["hit-1"]},
                "linked_nfr_ids": [],
            }
        ]

    async def _fake_uiux(*_args, **_kwargs):
        return {
            "information_architecture": {"sections": [{"name": "Home", "purpose": "Entry"}], "navigation": ["Home"]},
            "screens": [{"name": "Home", "purpose": "Entry", "components": []}],
            "design_tokens": {"colors": [], "typography": [], "spacing": []},
            "ui_acceptance_criteria": {"S-1": ["UI matches flow"]},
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

    def _fake_validate_outputs(*, stories, domain, ontology_ref):
        # Ensure validation triggers gap_apply by returning a coverage gap.
        quality_report = {
            "story_scores": [],
            "global_summary": {
                "avg_invest": 1.0,
                "avg_iso": 1.0,
                "status": "fail",
                "thresholds_met": False,
                "total_stories": len(list(stories or [])),
            },
            "ambiguity_findings": [],
            "recommendations": [],
        }
        gap_report = {
            "dedupe": {"merges": [], "clusters": []},
            "coverage": {
                "summary": {},
                "gaps": [
                    {
                        "id": "appointments",
                        "type": "journey",
                        "severity": "high",
                        "message": "Missing journey coverage",
                    }
                ],
            },
        }
        return quality_report, gap_report

    async def _fake_compose_bundle(*, db, session_id: str, run_id: str, node_id: str, state: dict):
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

    async def _run_once(*, mode: str) -> dict:
        rid = f"r-maf-{uuid.uuid4()}"
        sid = f"s-maf-{uuid.uuid4()}"
        os.environ["AF_AGENTS_MODE"] = mode
        os.environ["AF_MOCK_MODE"] = "1"  # Phase E: use forced-response path in tests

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
            patch("maf.runner.run_system_analyst_agent", _fake_system),
            patch("maf.runner.run_business_analyst_agent", _fake_business),
            patch("maf.runner.run_uiux_agent", _fake_uiux),
            patch("maf.runner.run_leaddev_agent", _fake_leaddev),
            patch("maf.agents.validator.validate_outputs", _fake_validate_outputs),
            patch("maf.runner.tool_compose_bundle", _fake_compose_bundle),
        ):
            res = await run_with_maf(
                run_id=rid,
                session_id=sid,
                brief=HOSPITAL_BRIEF,
                settings=_S(),
                db=object(),
            )
            assert res.ok
            return res.final_state or {}

    native_state = asyncio.run(_run_once(mode="native"))
    shadow_state = asyncio.run(_run_once(mode="shadow"))

    native_stories = list(native_state.get("stories") or [])
    shadow_stories = list(shadow_state.get("stories") or [])

    # Canonical output must remain native in shadow mode.
    assert shadow_stories == native_stories

    # Ensure the gap patch actually applied (at least one new story added).
    assert len(native_stories) >= 2

    # Traces must include both native and AF agent events for Gap_Apply.
    af_started = [e for e in captured_events if e.get("type") == "af.agent_started" and (e.get("data") or {}).get("node_id") == "Gap_Apply"]
    af_completed = [e for e in captured_events if e.get("type") == "af.agent_completed" and (e.get("data") or {}).get("node_id") == "Gap_Apply"]

    native_started = [
        e
        for e in captured_events
        if e.get("type") == "agent_started" and e.get("agent") == "gap_agent" and (e.get("data") or {}).get("node_id") == "Gap_Apply"
    ]
    native_completed = [
        e
        for e in captured_events
        if e.get("type") == "agent_completed" and e.get("agent") == "gap_agent" and (e.get("data") or {}).get("node_id") == "Gap_Apply"
    ]

    assert af_started and af_completed
    assert native_started and native_completed
