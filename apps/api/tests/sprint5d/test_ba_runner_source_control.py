from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, patch

from af.agents.base import AgentRunResult
from af.agents.business_analyst import StorySchema, StoriesBundle, run_business_analyst_agent_af
from tests.sprint5c.test_ba_af_source_observability import _run_ba_scenario, _stories


def _journeys() -> list[str]:
    return [
        "appointment_management",
        "clinical_recording",
    ]


def _personas() -> list[str]:
    return [
        "Patient",
        "Doctor",
        "Nurse",
        "Receptionist",
        "Lab Technician",
        "Pharmacist",
        "Billing Officer",
        "Hospital Admin",
    ]


def _weak_af_bundle() -> StoriesBundle:
    journeys = _journeys()
    personas = _personas()
    stories: list[StorySchema] = []
    for i in range(12):
        journey = journeys[i % len(journeys)]
        persona = personas[i % len(personas)]
        stories.append(
            StorySchema(
                id=f"story_weak_{i}",
                title=f"Manage {journey}",
                story=f"As a {persona}, I want to do updates, so that operations continue.",
                journey=journey,
                persona=persona,
                objective="Improve efficiency",
                flow=["Open screen", "Submit form", "See result"],
                ac=["Data is displayed"],
                tags=["generic"],
            )
        )
    return StoriesBundle(stories=stories)


def test_sprint5d_af_no_internal_fallback():
    async def _fake_run_with_schema(**kwargs):
        return AgentRunResult(
            value=_weak_af_bundle(),
            usage={},
            raw_text=None,
            parse_errors=[],
        )

    async def _run():
        with patch("af.agents.business_analyst.run_with_schema", _fake_run_with_schema), patch(
            "af.agents.business_analyst.emit_trace", new=AsyncMock()
        ):
            return await run_business_analyst_agent_af(
                db=object(),
                session_id="s-test",
                run_id="r-test",
                node_id="Business_Analyze",
                brief={
                    "title": "Hospital Benchmark",
                    "scope": "Hospital workflow coverage and governance",
                    "constraints": ["RBAC must be enforced."],
                },
                context_pack={
                    "domain": "hospital",
                    "core_journeys": _journeys(),
                    "key_personas": _personas(),
                    "rag_hit_ids": ["US-1", "US-2", "US-3"],
                },
                domain_pack={"domain": "Hospital Management", "journey": "labs"},
                agent_kit={"agents": [{"role": p} for p in _personas()]},
                rag_hits=[{"id": "US-1"}, {"id": "US-2"}, {"id": "US-3"}],
                rag_manifest_hash="3" * 64,
            )

    result = asyncio.run(_run())
    payload = dict(result.output or {})
    stories = list(payload.get("stories") or [])
    af_status = dict(payload.get("af_status") or {})

    assert stories
    assert all(not str(s.get("title") or "").startswith("Manage ") for s in stories)
    assert all(str(s.get("title") or "").startswith(f"{str(s.get('persona') or '').strip()} ") for s in stories)
    assert af_status.get("fallback_applied") is False


def test_sprint5d_runner_compares_af_and_native():
    af_contract = {"stories": _weak_af_bundle().model_dump().get("stories") or [], "derived_nfrs": []}
    state = asyncio.run(_run_ba_scenario(af_mode="active", af_output=af_contract, af_ok=True))

    compare = dict(state.get("ba_quality_compare") or {})
    breakdown = dict(state.get("ba_quality_breakdown") or {})
    assert compare
    assert float(compare.get("native_score") or 0.0) > 0.0
    assert float(compare.get("af_score") or 0.0) > 0.0
    assert isinstance(breakdown.get("native"), dict)
    assert isinstance(breakdown.get("af"), dict)
    assert len(dict(breakdown.get("native") or {})) > 0
    assert len(dict(breakdown.get("af") or {})) > 0


def test_sprint5d_runner_quality_errors_present_on_af_loss():
    af_contract = {"stories": _weak_af_bundle().model_dump().get("stories") or [], "derived_nfrs": []}
    state = asyncio.run(_run_ba_scenario(af_mode="active", af_output=af_contract, af_ok=True))

    assert state.get("ba_source") == "af_fallback_to_native"
    assert state.get("ba_fallback_reason") == "af_quality_failed"
    assert len(list(state.get("ba_af_quality_errors") or [])) > 0


def test_sprint5d_runner_previews_capture_true_candidates():
    af_stories = _stories("af-preview")
    for idx, story in enumerate(af_stories):
        story["title"] = f"AF UNIQUE TITLE {idx}"
    af_contract = {"stories": af_stories, "derived_nfrs": []}

    state = asyncio.run(_run_ba_scenario(af_mode="active", af_output=af_contract, af_ok=True))
    af_preview = dict(state.get("ba_af_raw_preview") or {})
    native_preview = dict(state.get("ba_native_preview") or {})
    af_titles = list(af_preview.get("titles") or [])
    native_titles = list(native_preview.get("titles") or [])

    assert any("AF UNIQUE TITLE" in t for t in af_titles)
    assert all("AF UNIQUE TITLE" not in t for t in native_titles)


def test_sprint5d_runner_source_selected_only_by_runner():
    af_contract = {
        "stories": _stories("af-runner-control"),
        "derived_nfrs": [],
        "af_status": {
            "fallback_applied": True,
            "fallback_reason": "af_quality_failed",
            "quality_passed": False,
        },
    }
    state = asyncio.run(_run_ba_scenario(af_mode="active", af_output=af_contract, af_ok=True))

    assert state.get("ba_source") == "af_llm"
    assert state.get("ba_fallback_reason") is None


def test_sprint5d_runner_keeps_af_within_quality_tolerance():
    af_contract = {"stories": _stories("af-tolerance"), "derived_nfrs": []}
    with patch("maf.runner._ba_quality_aggregate_score", side_effect=[0.972, 0.94]):
        state = asyncio.run(_run_ba_scenario(af_mode="active", af_output=af_contract, af_ok=True))

    compare = dict(state.get("ba_quality_compare") or {})
    assert state.get("ba_source") == "af_llm"
    assert state.get("ba_fallback_reason") is None
    assert compare.get("winner") == "af"
