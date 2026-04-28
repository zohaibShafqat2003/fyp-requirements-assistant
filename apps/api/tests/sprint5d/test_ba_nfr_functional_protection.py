from __future__ import annotations

from maf.agents.business_analyst import separate_nfr_candidates


def test_sprint5d_ba_separation_keeps_functional_story_with_security_audit_ac():
    stories = [
        {
            "id": "story_reception_emergency",
            "title": "Receptionist Emergency Intake",
            "journey": "patient_onboarding",
            "persona": "Receptionist",
            "story": "As a Receptionist, I want to record emergency intake, so that urgent arrivals are registered safely and quickly.",
            "flow": ["Capture emergency intake", "Validate required fields", "Submit intake"],
            "selected_flow_refs": ["emergency intake"],
            "tags": ["receptionist", "security", "usability"],
            "ac": [
                "Only authorized roles can perform this action and unauthorized attempts return 403.",
                "Action writes actor ID, UTC timestamp, and correlation ID to audit log.",
            ],
        }
    ]
    clean, derived_nfrs = separate_nfr_candidates(
        stories,
        allowed_journeys={"patient_onboarding"},
        constraints=[],
    )

    assert len(clean) == 1
    assert clean[0]["id"] == "story_reception_emergency"
    assert derived_nfrs == []
