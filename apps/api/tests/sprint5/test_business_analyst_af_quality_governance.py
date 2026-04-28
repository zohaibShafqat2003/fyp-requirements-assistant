from __future__ import annotations

import asyncio
import os
from unittest.mock import AsyncMock, patch

from af.agents.base import AgentRunResult
from af.agents.business_analyst import StorySchema, StoriesBundle, run_business_analyst_agent_af


def test_sprint5_step8_step11_af_reports_quality_signals_without_internal_fallback():
    os.environ["AF_MOCK_MODE"] = "0"

    journeys = [
        "appointment_management",
        "audit_and_compliance",
        "clinical_recording",
        "lab_management",
        "patient_monitoring",
        "transaction_processing",
    ]
    personas = [
        "Patient",
        "Doctor",
        "Nurse",
        "Receptionist",
        "Lab Technician",
        "Pharmacist",
        "Billing Officer",
        "Hospital Admin",
    ]

    weak_stories = []
    for i in range(12):
        journey = journeys[i % len(journeys)]
        persona = personas[i % len(personas)]
        weak_stories.append(
            StorySchema(
                id=f"story_weak_{i}",
                title=f"Manage {journey}",
                story=f"As a {persona}, I want to work faster, so that it helps users.",
                journey=journey,
                persona=persona,
                objective="Improve efficiency",
                flow=["Open screen", "Submit form", "See result"],
                ac=["Data is displayed"],
                tags=["generic"],
            )
        )

    async def _fake_run_with_schema(**kwargs):
        return AgentRunResult(
            value=StoriesBundle(stories=weak_stories),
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
                    "core_journeys": journeys,
                    "key_personas": personas,
                    "rag_hit_ids": ["US-1", "US-2", "US-3"],
                },
                domain_pack={"domain": "Hospital Management", "journey": "labs"},
                agent_kit={"agents": [{"role": p} for p in personas]},
                rag_hits=[{"id": "US-1"}, {"id": "US-2"}, {"id": "US-3"}],
                rag_manifest_hash="3" * 64,
            )

    result = asyncio.run(_run())
    payload = result.output or {}
    stories = list((payload.get("stories") if isinstance(payload, dict) else payload) or [])
    af_status = dict(payload.get("af_status") or {})

    assert stories
    assert all(not str(s.get("title") or "").startswith("Manage ") for s in stories)
    assert af_status.get("fallback_applied") is False
    assert isinstance(af_status.get("quality_signals"), dict)
    assert int(dict(af_status.get("quality_signals") or {}).get("weak_ac") or 0) > 0
    assert af_status.get("story_target_mode") == "coverage_driven"
    assert int(af_status.get("story_target_min") or 0) >= 0
    assert int(af_status.get("story_target_recommended") or 0) >= int(af_status.get("story_target_min") or 0)
    assert int(af_status.get("story_final_count") or 0) == len(stories)
    assert int(af_status.get("story_absolute_safety_cap") or 0) == 80


def test_sprint5_flow_level_persona_rule_applies_before_journey_round_robin():
    os.environ["AF_MOCK_MODE"] = "0"

    journeys = ["patient_monitoring"]
    personas = ["Receptionist", "Nurse", "Doctor", "Hospital Admin"]

    af_stories = [
        StorySchema(
            id="story_flow_persona_1",
            title="Clerk Handles Emergency Intake",
            story="As a Clerk, I want to process emergency intake quickly, so that triage can begin without delay.",
            journey="patient_monitoring",
            persona="Clerk",
            objective="Capture emergency intake details accurately.",
            flow=["Open intake queue", "Capture patient details", "Submit triage packet"],
            ac=[
                "Emergency intake validates mandatory identity and contact fields before submit.",
                "Emergency intake writes actor ID and UTC timestamp to audit log.",
                "Unauthorized emergency intake mutation attempts return 403.",
            ],
            tags=["intake"],
            selected_flow_refs=["emergency intake"],
        )
    ]

    async def _fake_run_with_schema(**kwargs):
        return AgentRunResult(
            value=StoriesBundle(stories=af_stories),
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
                    "title": "Hospital Intake Governance",
                    "scope": "Handle emergency intake and triage routing.",
                    "constraints": ["RBAC must be enforced."],
                    "capabilities": [
                        {
                            "name": "Emergency and Admission",
                            "selected_flows": ["emergency intake", "triage prioritization"],
                        }
                    ],
                },
                context_pack={
                    "domain": "hospital",
                    "core_journeys": journeys,
                    "key_personas": personas,
                    "rag_hit_ids": ["US-1", "US-2", "US-3"],
                },
                domain_pack={"domain": "Hospital Management", "journey": "patient_monitoring"},
                agent_kit={"agents": [{"role": p} for p in personas]},
                rag_hits=[{"id": "US-1"}, {"id": "US-2"}, {"id": "US-3"}],
                rag_manifest_hash="3" * 64,
            )

    result = asyncio.run(_run())
    payload = dict(result.output or {})
    stories = list(payload.get("stories") or [])
    target = None
    for story in stories:
        refs = [str(x).strip().lower() for x in list(story.get("selected_flow_refs") or []) if str(x).strip()]
        if "emergency intake" in refs:
            target = story
            break
    assert target is not None
    assert str(target.get("persona") or "") == "Receptionist"
