from __future__ import annotations

from maf.utils.nfr_quarantine import (
    quarantine_nfr_like_stories,
    merge_dedupe_derived_nfrs,
)


def test_quarantine_routes_explicit_nfr_tag():
    story = {
        "id": "story_test_1",
        "title": "Ensure System Availability for Critical Operations",
        "tags": ["availability", "hospital admin", "nfr"],
        "story": "As a Hospital Admin, I want uptime to be 99.9%.",
        "ac": ["System uptime is monitored continuously and reports 99.9% availability."],
    }
    clean, routed, ids = quarantine_nfr_like_stories([story])
    assert clean == []
    assert len(routed) == 1
    assert routed[0]["category"] == "availability"
    assert ids == ["story_test_1"]


def test_quarantine_routes_free_text_performance_story():
    story = {
        "id": "story_test_2",
        "title": "Patient Portal Responsiveness Under Load",
        "tags": ["patient portal", "performance", "scalability"],
        "story": "As a Patient, I want the portal to respond under load.",
        "ac": ["The portal must serve 5,000 concurrent patients within 3 seconds."],
    }
    clean, routed, _ids = quarantine_nfr_like_stories([story])
    assert clean == []
    assert len(routed) == 1
    assert routed[0]["category"] in {"performance", "scalability"}


def test_quarantine_keeps_functional_story():
    story = {
        "id": "story_test_3",
        "title": "Receptionist Registers Walk-In Patient",
        "journey": "patient_onboarding",
        "tags": ["Receptionist", "registration"],
        "story": "As a Receptionist, I want to register walk-in patients, so that unscheduled arrivals are processed efficiently.",
        "flow": ["Open front desk workspace.", "Enter patient details.", "Confirm registration."],
        "ac": ["Patient details are validated before registration."],
    }
    clean, routed, _ids = quarantine_nfr_like_stories([story])
    assert len(clean) == 1
    assert routed == []


def test_quarantine_keeps_functional_security_audit_story():
    story = {
        "id": "story_cancel",
        "title": "Patient Cancel Appointments",
        "journey": "appointment_management",
        "persona": "Patient",
        "tags": ["Patient", "appointment", "security", "usability"],
        "story": "As a Patient, I want to cancel appointments, so that canceled slots are released immediately.",
        "flow": ["Open appointments.", "Cancel appointment.", "Confirm audit record."],
        "selected_flow_refs": ["cancel appointment"],
        "ac": [
            "Only authorized roles can perform this action and unauthorized attempts return 403.",
            "Action writes actor ID, UTC timestamp, and correlation ID to audit log.",
        ],
    }
    clean, routed, ids = quarantine_nfr_like_stories([story], allowed_journeys={"appointment_management"})
    assert len(clean) == 1
    assert clean[0]["id"] == "story_cancel"
    assert routed == []
    assert ids == []


def test_quarantine_keeps_functional_availability_workflow_story():
    story = {
        "id": "story_bed",
        "title": "Nurse Checks Bed Availability",
        "journey": "patient_onboarding",
        "persona": "Nurse",
        "story": "As a Nurse, I want to check available beds in a specific ward, so that I can admit patients efficiently.",
        "flow": ["Open bed board.", "Filter ward.", "Select available bed."],
        "selected_flow_refs": ["bed allocation"],
        "tags": ["availability"],
        "ac": ["System displays available beds by ward and type."],
    }
    clean, routed, _ids = quarantine_nfr_like_stories([story], allowed_journeys={"patient_onboarding"})
    assert len(clean) == 1
    assert routed == []


def test_quarantine_protects_selected_functional_flow_in_rich_mode():
    story = {
        "id": "story_triage_perf",
        "title": "Triage Specialist Mass Casualty Intake",
        "journey": "patient_onboarding",
        "persona": "Triage Specialist",
        "story": "As a Triage Specialist, I want to handle mass casualty intake, so that critical arrivals are prioritized.",
        "selected_flow_refs": ["mass casualty intake"],
        "capability_name": "Advanced Triage and Trauma Flow",
        "tags": ["performance", "availability"],
        "flow": ["Open triage board", "Assign acuity", "Route patient"],
        "ac": ["Critical alerts are processed under 100ms at P95 with audit logs."],
    }
    clean, routed, _ids = quarantine_nfr_like_stories([story], allowed_journeys={"patient_onboarding"})
    assert len(clean) == 1
    assert clean[0]["id"] == "story_triage_perf"
    assert routed == []


def test_merge_dedupe_derived_nfrs_by_identity():
    existing = [{"id": "NFR-GAP-PERFORMANCE-aa11", "category": "performance", "title": "A", "statement": "x"}]
    added = [
        {"id": "NFR-GAP-PERFORMANCE-aa11", "category": "performance", "title": "A", "statement": "x"},
        {"category": "availability", "title": "B", "statement": "y"},
    ]
    merged = merge_dedupe_derived_nfrs(existing, added)
    assert len(merged) == 2
