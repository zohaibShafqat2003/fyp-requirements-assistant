# -*- coding: utf-8 -*-
from __future__ import annotations

from maf.agents.validator import validate_outputs


def test_validator_flags_nfr_story_with_empty_flow_as_fail() -> None:
    stories = [
        {
            "id": "story_nfr_001",
            "title": "Improve Appointment Availability",
            "story": "As a Patient, I want high availability so that I can always book appointments.",
            "persona": "Patient",
            "journey": "appointment_management",
            "flow": [],
            "ac": ["System should be available."],
            "tags": ["nfr", "availability"],
        }
    ]

    quality, _ = validate_outputs(
        stories=stories,
        domain="hospital",
        ontology_ref="hospital-v1",
        key_personas=["Patient", "Doctor", "Nurse", "Receptionist"],
        core_journeys=["appointment_management"],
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
            "title": "Receptionist Follow-up Booking",
            "story": "As a Receptionist, I want to book follow-up appointments so that patients continue care.",
            "persona": "Receptionist",
            "journey": "appointment_management",
            "flow": ["Open booking form", "Search patient", "Confirm slot"],
            "ac": [
                "Nurse role must have RBAC permissions to schedule patient appointments.",
                "Booking status changes are recorded with actor and timestamp.",
                "Unauthorized updates return 403.",
            ],
            "tags": ["appointment_management"],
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
            "title": "Doctor Updates Clinical Note",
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
            "title": "Patient Schedules Appointment",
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
