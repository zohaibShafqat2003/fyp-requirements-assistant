from __future__ import annotations

from maf.agents.business_analyst import separate_nfr_candidates


def test_sprint5c_nfr_like_candidates_are_separated_from_stories():
    allowed_journeys = {"appointment_management", "transaction_processing"}
    candidates = [
        {
            "id": "story_nfr_1",
            "journey": "performance",
            "persona": "Hospital Admin",
            "title": "System Availability Monitoring",
            "story": "As a Hospital Admin, I want to monitor availability, so that uptime remains stable.",
            "objective": "Keep platform uptime stable.",
            "flow": ["Open monitoring dashboard", "Review outages", "Escalate incidents"],
            "ac": ["Critical outage alert is generated within 5 minutes and includes timestamp."],
            "tags": ["availability", "monitoring"],
            "links": {"rag_hit_ids": ["US-C2-3194"]},
            "linked_nfr_ids": [],
            "primary_action": "monitor",
            "business_value": "uptime remains stable",
        },
        {
            "id": "story_ok_1",
            "journey": "appointment_management",
            "persona": "Receptionist",
            "title": "Receptionist Confirm Appointment Slot",
            "story": "As a Receptionist, I want to confirm patient slot bookings, so that check-in queue remains accurate.",
            "objective": "Keep appointment queue accurate for outpatient operations.",
            "flow": ["Open appointment queue", "Validate selected slot", "Confirm booking and notify patient"],
            "ac": [
                "Slot availability is validated before confirmation and overlapping bookings are blocked.",
                "Only users with Receptionist role can confirm slots and unauthorized attempts return 403 error message.",
                "Booking confirmation records actor ID and UTC timestamp in audit log.",
            ],
            "tags": ["appointment", "queue"],
            "links": {"rag_hit_ids": ["US-C2-3376"]},
            "linked_nfr_ids": [],
            "primary_action": "confirm",
            "business_value": "queue remains accurate",
        },
    ]

    clean, derived_nfrs = separate_nfr_candidates(
        candidates,
        allowed_journeys=allowed_journeys,
        constraints=[],
    )

    assert len(clean) == 1
    assert clean[0]["id"] == "story_ok_1"
    assert len(derived_nfrs) == 1
    assert derived_nfrs[0]["source"] == "business_analyst"
    assert derived_nfrs[0]["category"] in {"availability", "performance", "reliability", "scalability"}

