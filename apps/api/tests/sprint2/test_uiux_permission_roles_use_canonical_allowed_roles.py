from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from maf.agents.uiux_agent import build_uiux_pack


def test_uiux_permissions_are_canonicalized_to_allowed_roles():
    stories = [
        {
            "id": "US-1",
            "title": "Patient Onboarding: Admin - manage",
            "story": "As an Admin, I want to onboard patients.",
            "objective": "Allow onboarding",
            "journey": "patient_onboarding",
            "persona": "Admin",
            "ac": ["Only authorized roles can access this workflow."],
        }
    ]
    context_pack = {
        "domain": "hospital",
        "key_personas": ["Hospital Admin", "Receptionist", "Patient"],
    }

    pack = build_uiux_pack(stories=stories, context_pack=context_pack, domain_pack=None)
    screens = pack.get("screens") or []
    assert screens

    perms = (screens[0].get("permissions_required") or [])
    assert perms == ["Hospital Admin"]
    assert "Admin" not in perms
