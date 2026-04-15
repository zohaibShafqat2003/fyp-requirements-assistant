from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from validate.cross_checks import run_governance_checks


def test_governance_checks_canonicalize_persona_before_failure():
    state = {
        "domain_id": "hospital",
        "context_pack": {"domain": "hospital"},
    }
    stories = [
        {
            "id": "US-1",
            "journey": "patient_onboarding",
            "persona": "Admin",
            "story": "As an Admin, I want to onboard patients.",
        }
    ]
    allowed_roles = {"Hospital Admin", "Receptionist", "Patient"}

    violations = run_governance_checks(
        state_dict=state,
        stories=stories,
        uiux_pack=None,
        dev_plan=None,
        allowed_roles=allowed_roles,
    )

    persona_violations = [v for v in violations if v.get("rule") == "persona_not_in_allowed_roles"]
    assert not persona_violations
