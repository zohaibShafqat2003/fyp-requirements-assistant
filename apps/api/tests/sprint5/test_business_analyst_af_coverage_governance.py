from __future__ import annotations

import asyncio
import os
from unittest.mock import AsyncMock, patch

from af.agents.base import AgentRunResult
from af.agents.business_analyst import StorySchema, StoriesBundle, run_business_analyst_agent_af


def test_sprint5_step6_step7_af_falls_back_on_coverage_or_persona_violation():
    os.environ["AF_MOCK_MODE"] = "0"

    collapsed = StoriesBundle(
        stories=[
            StorySchema(
                id=f"story_bad_{i}",
                title=f"Bad Story {i}",
                story="As a User, I want to update records, so that work is done.",
                journey="labs",
                persona="User",
                objective="Generic objective",
                flow=["Open page", "Submit update", "See result"],
                ac=["All mandatory fields are validated before submission with inline error messages."],
                tags=["generic"],
            )
            for i in range(1, 7)
        ]
    )

    async def _fake_run_with_schema(**kwargs):
        return AgentRunResult(value=collapsed, usage={}, raw_text=None, parse_errors=[])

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
                    "core_journeys": [
                        "appointment_management",
                        "audit_and_compliance",
                        "clinical_recording",
                        "lab_management",
                        "patient_monitoring",
                        "transaction_processing",
                    ],
                    "key_personas": [
                        "Patient",
                        "Doctor",
                        "Nurse",
                        "Receptionist",
                        "Lab Technician",
                        "Pharmacist",
                        "Billing Officer",
                        "Hospital Admin",
                    ],
                    "rag_hit_ids": ["US-1", "US-2", "US-3"],
                },
                domain_pack={"domain": "Hospital Management", "journey": "labs"},
                agent_kit={
                    "agents": [
                        {"role": "Patient"},
                        {"role": "Doctor"},
                        {"role": "Nurse"},
                        {"role": "Receptionist"},
                        {"role": "Lab Technician"},
                        {"role": "Pharmacist"},
                        {"role": "Billing Officer"},
                        {"role": "Hospital Admin"},
                    ]
                },
                rag_hits=[{"id": "US-1"}, {"id": "US-2"}, {"id": "US-3"}],
                rag_manifest_hash="3" * 64,
            )

    result = asyncio.run(_run())
    payload = result.output or {}
    stories = list((payload.get("stories") if isinstance(payload, dict) else payload) or [])
    af_status = dict(payload.get("af_status") or {})

    assert stories

    journeys = {str(s.get("journey") or "") for s in stories}
    personas = {str(s.get("persona") or "") for s in stories}

    expected_journeys = {
        "appointment_management",
        "audit_and_compliance",
        "clinical_recording",
        "lab_management",
        "patient_monitoring",
        "transaction_processing",
    }
    expected_personas = {
        "Patient",
        "Doctor",
        "Nurse",
        "Receptionist",
        "Lab Technician",
        "Pharmacist",
        "Billing Officer",
        "Hospital Admin",
    }

    assert expected_journeys.issubset(journeys)
    assert personas.issubset(expected_personas)
    assert "User" not in personas
    assert af_status.get("fallback_applied") is False
