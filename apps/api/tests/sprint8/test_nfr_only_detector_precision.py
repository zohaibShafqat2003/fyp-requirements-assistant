# -*- coding: utf-8 -*-
from __future__ import annotations

from maf.agents.validator import _looks_like_nfr_only_story


def test_functional_story_with_security_tag_is_not_nfr_only() -> None:
    story = {
        "id": "story_1",
        "title": "Receptionist registers walk-in patient",
        "story": "As a Receptionist, I want to register walk-in patients so that unscheduled arrivals are handled.",
        "persona": "Receptionist",
        "journey": "patient_onboarding",
        "flow": [
            "Open form",
            "Enter patient details",
            "Submit registration",
        ],
        "ac": [
            "Mandatory fields are validated before submission.",
            "Duplicate patient records are blocked.",
            "Audit log records actor ID and UTC timestamp.",
        ],
        "tags": ["security", "usability"],
        "selected_flow_refs": ["walk-in patient handling"],
    }
    assert _looks_like_nfr_only_story(story) is False

