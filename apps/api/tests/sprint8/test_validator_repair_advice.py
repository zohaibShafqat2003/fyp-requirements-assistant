# -*- coding: utf-8 -*-
from __future__ import annotations

from af.agents.validator_agent import _merge_repair_advice
from maf.agents.validator import validate_outputs


def _base_story() -> dict:
    return {
        "id": "story_appointment_1",
        "title": "Patient Reschedules Appointment",
        "story": "As a Patient, I want to reschedule an appointment so that I can manage visits.",
        "persona": "Patient",
        "journey": "appointment_management",
        "flow": ["Open appointments", "Select appointment", "Confirm new slot"],
        "ac": [
            "System validates slot availability.",
            "System updates appointment status.",
            "System writes audit log.",
        ],
        "tags": ["appointment", "security", "usability"],
        "links": {"rag_hit_ids": ["US-1"]},
        "evidence_ids": ["US-1"],
        "trace_hints": {"api_hints": ["/appointments"], "screen_hints": ["Patient Schedule Appointment"]},
        "entities": ["Appointment"],
    }


def test_validator_generates_repair_advice_for_missing_nfr_gaps() -> None:
    quality, _gaps = validate_outputs(
        stories=[_base_story()],
        domain="hospital",
        ontology_ref="hospital-v1",
        core_journeys=["appointment_management"],
        key_personas=["Patient"],
    )

    repair_advice = dict(quality.get("repair_advice") or {})
    assert repair_advice
    assert len(list(repair_advice.get("gap_fix_plan") or [])) > 0


def test_validator_nfr_gap_prefers_patch_existing_story_not_add_story() -> None:
    quality, _gaps = validate_outputs(
        stories=[_base_story()],
        domain="hospital",
        ontology_ref="hospital-v1",
        core_journeys=["appointment_management"],
        key_personas=["Patient"],
    )

    advice = dict(quality.get("repair_advice") or {})
    nfr_items = [item for item in list(advice.get("gap_fix_plan") or []) if str(item.get("gap_type") or "") == "nfr_category"]
    assert nfr_items
    assert all(str(item.get("recommended_action") or "") == "patch_existing_story" for item in nfr_items)
    assert all("add_acceptance_criterion" in list(item.get("preferred_ops") or []) for item in nfr_items)


def test_repair_advice_count_nonzero_when_gaps_exist() -> None:
    quality, _gaps = validate_outputs(
        stories=[_base_story()],
        domain="hospital",
        ontology_ref="hospital-v1",
        core_journeys=["appointment_management"],
        key_personas=["Patient"],
    )
    advice = dict(quality.get("repair_advice") or {})
    count = len(list(advice.get("story_fix_plan") or [])) + len(list(advice.get("gap_fix_plan") or []))
    assert count > 0


def test_af_validator_cannot_remove_deterministic_repair_advice() -> None:
    deterministic = {
        "summary": "deterministic",
        "priority_fixes": ["Fix NFR gaps"],
        "story_fix_plan": [],
        "gap_fix_plan": [
            {
                "gap_type": "nfr_category",
                "gap_id": "performance",
                "recommended_action": "patch_existing_story",
            }
        ],
    }
    llm = {
        "summary": "LLM says everything is fine",
        "priority_fixes": [],
        "gap_fix_plan": [],
    }

    merged = _merge_repair_advice(
        deterministic_advice=deterministic,
        llm_advice=llm,
    )

    assert len(list(merged.get("gap_fix_plan") or [])) == 1

