from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from maf.agents.normalize_guard import normalize_ba_output


def test_hospital_personas_are_preserved_or_repaired_to_canonical():
    stories = [
        {"id": "s1", "persona": "Hospital Admin", "story": "As a Hospital Admin, I want to manage users.", "journey": "identity_and_access_management"},
        {"id": "s2", "persona": "Receptionist", "story": "As a Receptionist, I want to register patients.", "journey": "patient_onboarding"},
        {"id": "s3", "persona": "Admin", "story": "As an Admin, I want to approve records.", "journey": "record_management"},
        {"id": "s4", "persona": "Clerk", "story": "As a Clerk, I want to check in patients.", "journey": "patient_onboarding"},
    ]

    allowed = ["Hospital Admin", "Receptionist", "Patient"]
    result = normalize_ba_output(stories, allowed_personas=allowed)

    personas = {s.get("persona") for s in result.stories}
    assert "Hospital Admin" in personas
    assert "Receptionist" in personas
    assert "Admin" not in personas
    assert "Clerk" not in personas
