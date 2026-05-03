# -*- coding: utf-8 -*-
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from maf.agents.validator import validate_outputs


def test_validator_flags_nfr_story_with_empty_flow() -> None:
    stories = [
        {
            "id": "story_nfr_001",
            "title": "Improve system availability",
            "story": "As a Patient, I want the system to be available so that I can access services.",
            "persona": "Patient",
            "journey": "patient_onboarding",
            "flow": [],
            "ac": ["System should be available."],
            "tags": ["nfr", "availability"],
        }
    ]

    quality, _ = validate_outputs(
        stories=stories,
        domain="hospital",
        ontology_ref="hospital-v1",
        key_personas=["Patient"],
        core_journeys=["patient_onboarding"],
    )

    score = quality["story_scores"][0]
    reasons = list(score.get("reasons") or [])
    reason_codes = {str(r.get("code") or "") for r in reasons}
    assert score["status"] == "fail"
    assert "nfr_story_empty_flow" in reason_codes


def test_validator_detects_role_drift_inside_story_content() -> None:
    stories = [
        {
            "id": "story_role_drift",
            "title": "Receptionist follow-up booking",
            "story": "As a Receptionist, I want to book follow-up appointments so that patients continue care.",
            "persona": "Receptionist",
            "journey": "appointment_management",
            "flow": ["Open form", "Select patient", "Confirm booking"],
            "ac": [
                "Nurse role must have RBAC permissions to schedule patient appointments.",
                "Status change is recorded with timestamp and actor ID.",
                "Unauthorized access returns 403.",
            ],
            "tags": ["appointment"],
        }
    ]

    quality, _ = validate_outputs(
        stories=stories,
        domain="hospital",
        ontology_ref="hospital-v1",
        key_personas=["Patient", "Doctor", "Nurse", "Receptionist"],
        core_journeys=["appointment_management"],
    )

    reasons = list((quality["story_scores"][0]).get("reasons") or [])
    reason_codes = {str(r.get("code") or "") for r in reasons}
    assert "role_drift_in_story_content" in reason_codes


def test_validator_adds_traceability_reasons_for_missing_evidence_and_hints() -> None:
    stories = [
        {
            "id": "story_trace_001",
            "title": "Doctor updates clinical note",
            "story": "As a Doctor, I want to update a clinical note so that records stay current.",
            "persona": "Doctor",
            "journey": "clinical_management",
            "flow": ["Open encounter", "Edit note", "Save changes"],
            "ac": [
                "System validates required fields before save.",
                "Audit entry is created with actor and timestamp.",
                "Unauthorized save returns 403.",
            ],
            "tags": ["clinical"],
            "trace_hints": {"api_hints": [], "screen_hints": []},
            "entities": [],
            "evidence_ids": [],
        }
    ]

    quality, _ = validate_outputs(
        stories=stories,
        domain="hospital",
        ontology_ref="hospital-v1",
        key_personas=["Doctor"],
        core_journeys=["clinical_management"],
    )

    reasons = list((quality["story_scores"][0]).get("reasons") or [])
    reason_codes = {str(r.get("code") or "") for r in reasons}
    assert "missing_evidence" in reason_codes
    assert "missing_trace_hints" in reason_codes


def test_validator_exposes_official_quality_score_and_breakdown() -> None:
    stories = [
        {
            "id": "story_quality_001",
            "title": "Patient schedules appointment",
            "story": "As a Patient, I want to schedule an appointment so that I can see a doctor.",
            "persona": "Patient",
            "journey": "appointment_management",
            "flow": ["Open scheduler", "Pick slot", "Confirm booking"],
            "ac": [
                "Only available slots are shown.",
                "Double booking is blocked with a validation error.",
                "Booking action creates an audit record with correlation id.",
            ],
            "tags": ["appointment"],
            "evidence_ids": ["evid_1"],
            "trace_hints": {
                "api_hints": ["/appointments"],
                "screen_hints": ["Patient Schedule Appointment"],
            },
            "entities": ["Appointment", "Patient"],
        }
    ]

    quality, _ = validate_outputs(
        stories=stories,
        domain="hospital",
        ontology_ref="hospital-v1",
        key_personas=["Patient"],
        core_journeys=["appointment_management"],
    )

    gs = dict(quality.get("global_summary") or {})
    assert isinstance(gs.get("official_quality_score"), float)
    breakdown = gs.get("score_breakdown")
    assert isinstance(breakdown, dict)
    for key in (
        "story_quality_score",
        "coverage_score",
        "role_governance_score",
        "traceability_score",
        "grounding_score",
    ):
        assert key in breakdown


def test_validator_flags_unresolved_persona_role_match_in_strict_mode(monkeypatch) -> None:
    monkeypatch.setenv("BA_PERSONA_UNRESOLVED_STRICT", "1")
    stories = [
        {
            "id": "story_persona_pending",
            "title": "Role pending assignment",
            "story": "As a User, I want to complete triage workflow, so that care starts quickly.",
            "persona": "",
            "journey": "patient_onboarding",
            "flow": ["Open queue", "Collect details", "Submit"],
            "ac": ["Submission validates required fields and records actor ID with UTC timestamp."],
            "links": {"persona_repair": {"needed": True, "reason": "no_confident_role_match"}},
        }
    ]
    quality, _ = validate_outputs(
        stories=stories,
        domain="hospital",
        ontology_ref="hospital-v1",
        key_personas=["Patient", "Nurse"],
        core_journeys=["patient_onboarding"],
    )
    reasons = list((quality["story_scores"][0]).get("reasons") or [])
    reason = next((r for r in reasons if str(r.get("code") or "") == "unresolved_persona_role_match"), None)
    assert reason is not None
    assert str(reason.get("severity") or "") == "fail"


def test_validator_warns_unresolved_persona_role_match_in_non_strict_mode(monkeypatch) -> None:
    monkeypatch.setenv("BA_PERSONA_UNRESOLVED_STRICT", "0")
    stories = [
        {
            "id": "story_persona_pending_warn",
            "title": "Role pending assignment",
            "story": "As a User, I want to complete triage workflow, so that care starts quickly.",
            "persona": "",
            "journey": "patient_onboarding",
            "flow": ["Open queue", "Collect details", "Submit"],
            "ac": ["Submission validates required fields and records actor ID with UTC timestamp."],
            "links": {"persona_repair": {"needed": True, "reason": "no_confident_role_match"}},
        }
    ]
    quality, _ = validate_outputs(
        stories=stories,
        domain="hospital",
        ontology_ref="hospital-v1",
        key_personas=["Patient", "Nurse"],
        core_journeys=["patient_onboarding"],
    )
    reasons = list((quality["story_scores"][0]).get("reasons") or [])
    reason = next((r for r in reasons if str(r.get("code") or "") == "unresolved_persona_role_match"), None)
    assert reason is not None
    assert str(reason.get("severity") or "") == "warn"
