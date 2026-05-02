# -*- coding: utf-8 -*-
from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from af.agents.base import AgentRunResult
from af.agents.validator_agent import ValidatorAdviceOut, run_validator_agent_af
from maf.agents.validator import validate_outputs


def _stories() -> list[dict]:
    return [
        {
            "id": "story_1",
            "title": "Patient schedules appointment",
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


def test_af_validator_returns_advice_only_not_scores() -> None:
    stories = _stories()
    det_quality, det_gap = validate_outputs(stories=stories, domain="hospital", ontology_ref="hospital-v1")

    async def _run() -> dict:
        fake = AgentRunResult(
            value=ValidatorAdviceOut(
                repair_advice={
                    "global_summary": {"official_quality_score": 0.0},
                    "decision": "compose",
                    "status": "pass",
                    "coverage": {"gaps": []},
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
    assert "status" not in advice
    assert "coverage" not in advice
    assert "story_fix_plan" in advice


def test_af_validator_mock_path_keeps_deterministic_reports_and_includes_advice_key() -> None:
    stories = _stories()
    det_quality, det_gap = validate_outputs(stories=stories, domain="hospital", ontology_ref="hospital-v1")

    async def _run() -> dict:
        with patch.dict(os.environ, {"AF_MOCK_MODE": "1"}, clear=False), patch(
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
    assert out.get("gap_report") == det_gap
    assert dict(qr.get("global_summary") or {}) == dict(det_quality.get("global_summary") or {})
    assert "repair_advice" in qr
    assert isinstance(qr.get("repair_advice"), dict)


def test_af_validator_parse_error_list_advice_is_coerced_from_raw_json() -> None:
    stories = _stories()
    det_quality, _det_gap = validate_outputs(stories=stories, domain="hospital", ontology_ref="hospital-v1")
    det_advice = dict((det_quality or {}).get("repair_advice") or {})
    det_story_len = len(list(det_advice.get("story_fix_plan") or []))
    det_gap_len = len(list(det_advice.get("gap_fix_plan") or []))

    async def _run() -> dict:
        fake = AgentRunResult(
            value=None,
            usage={},
            raw_text='{"repair_advice":[{"story_id":"story_1","recommended_action":"update_story"},{"action":"add_story","target_story_ids":["story_1"]}]}',
            parse_errors=["attempt=0: ValidationError: repair_advice should be dict"],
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
    assert len(list(advice.get("story_fix_plan") or [])) >= det_story_len
    assert len(list(advice.get("gap_fix_plan") or [])) >= det_gap_len
