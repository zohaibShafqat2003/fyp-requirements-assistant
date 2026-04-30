# -*- coding: utf-8 -*-
from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, patch

from af.agents.base import AgentRunResult
from af.agents.validator_agent import ValidatorAdviceOut, run_validator_agent_af
from maf.agents.gap_agent import apply_gap_patches
from maf.agents.validator import validate_outputs


def test_validator_af_advice_is_sanitized_and_does_not_override_deterministic_scores(monkeypatch) -> None:
    monkeypatch.setenv("AF_MOCK_MODE", "0")
    stories = [
        {
            "id": "story_1",
            "title": "Patient Schedules Appointment",
            "story": "As a Patient, I want to schedule an appointment so that I can consult a doctor.",
            "persona": "Patient",
            "journey": "appointment_management",
            "flow": ["Open scheduler", "Select slot", "Confirm booking"],
            "ac": [
                "Only available slots are shown before booking confirmation.",
                "Booking creates an audit entry with actor and timestamp.",
                "Unauthorized actions return 403 with correlation id.",
            ],
            "tags": ["appointment"],
            "evidence_ids": ["ev1"],
            "entities": ["Appointment", "Patient"],
            "trace_hints": {"api_hints": ["/appointments"], "screen_hints": ["Patient Schedule Appointment"]},
        }
    ]

    det_quality, det_gap = validate_outputs(stories=stories, domain="hospital", ontology_ref="hospital-v1")

    async def _run() -> dict:
        fake = AgentRunResult(
            value=ValidatorAdviceOut(
                repair_advice={
                    "global_summary": {"official_quality_score": 0.0},
                    "decision": "compose",
                    "story_fix_plan": [{"story_id": "story_1", "recommended_action": "update_story"}],
                }
            ),
            usage={},
            raw_text=None,
            parse_errors=[],
        )
        with patch("af.agents.validator_agent.run_with_schema", new=AsyncMock(return_value=fake)), patch(
            "af.agents.validator_agent.emit_trace", new=AsyncMock()
        ):
            result = await run_validator_agent_af(
                db=object(),
                session_id="s1",
                run_id="r1",
                node_id="Validate",
                brief={"title": "t"},
                stories=stories,
                domain="hospital",
                ontology_ref="hospital-v1",
                rag_hits=[],
                rag_manifest_hash=None,
            )
            return dict(result.output or {})

    out = asyncio.run(_run())
    qr = dict(out.get("quality_report") or {})
    advice = dict(qr.get("repair_advice") or {})
    assert out.get("gap_report") == det_gap
    assert dict(qr.get("global_summary") or {}) == dict(det_quality.get("global_summary") or {})
    assert "global_summary" not in advice
    assert "decision" not in advice
    assert "story_fix_plan" in advice


def test_gap_apply_nfr_category_patches_existing_story_not_auto_add_story() -> None:
    stories = [
        {
            "id": "story_base_1",
            "title": "Receptionist Registers Walk-In Patient",
            "journey": "patient_onboarding",
            "persona": "Receptionist",
            "story": "As a Receptionist, I want to register walk-in patients so that intake starts quickly.",
            "objective": "Register patient",
            "flow": ["Open intake", "Fill fields", "Save"],
            "ac": ["Required fields are validated before save."],
            "tags": ["patient_onboarding"],
            "links": {},
            "linked_nfr_ids": [],
        }
    ]
    gap_report = {
        "coverage": {
            "gaps": [
                {"type": "nfr_category", "id": "availability", "severity": "high", "message": "Add availability coverage."}
            ]
        }
    }

    new_stories, patch = apply_gap_patches(
        gap_report=gap_report,
        quality_report=None,
        stories=stories,
        domain_pack={"domain": "hospital"},
        max_patches=5,
        max_stories=50,
    )
    actions = [str(p.get("action") or "") for p in list(patch.get("patches") or [])]
    assert len(new_stories) == 1
    assert "edit_story" in actions
    assert "add_story" not in actions


def test_gap_apply_nfr_category_without_target_adds_nfr_control_not_story() -> None:
    gap_report = {
        "coverage": {
            "gaps": [
                {"type": "nfr_category", "id": "secrets_management", "severity": "medium", "message": "Missing secrets control."}
            ]
        }
    }
    new_stories, patch = apply_gap_patches(
        gap_report=gap_report,
        quality_report=None,
        stories=[],
        domain_pack={"domain": "hospital"},
        max_patches=5,
        max_stories=50,
    )
    actions = [str(p.get("action") or "") for p in list(patch.get("patches") or [])]
    assert new_stories == []
    assert "add_nfr_tag" in actions
    assert "add_story" not in actions
