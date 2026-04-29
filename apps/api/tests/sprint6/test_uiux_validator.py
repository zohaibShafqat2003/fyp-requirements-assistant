from __future__ import annotations

from maf.agents.uiux_validator import validate_uiux_pack


def _base_screen() -> dict:
    return {
        "name": "Patient Appointment Screen",
        "screen_id": "scr_test_001",
        "components": ["Appointment Calendar", "Availability Panel"],
        "derived_from_story_ids": ["story_1"],
        "permissions_required": ["Patient"],
        "states": {
            "loading": "Loading state.",
            "empty": "Empty state.",
            "error": "Error state.",
            "success": "Success state.",
            "validation_error": "Validation state.",
            "permission_denied": "Permission state.",
        },
    }


def _base_pack() -> dict:
    return {
        "screens": [_base_screen()],
        "ui_contracts": [{"screen_name": "Patient Appointment Screen"}],
    }


def _base_stories() -> list[dict]:
    return [
        {
            "id": "story_1",
            "journey": "appointment_management",
            "persona": "Patient",
            "story": "As a Patient, I want to book an appointment, so that I can see a doctor.",
        }
    ]


def test_uiux_validator_rejects_unknown_story_ids():
    pack = _base_pack()
    pack["screens"][0]["derived_from_story_ids"] = ["story_unknown"]
    result = validate_uiux_pack(
        pack=pack,
        stories=_base_stories(),
        allowed_roles=["Patient", "Doctor"],
    )
    assert result["ok"] is False
    assert any(p.get("type") == "unknown_story_id" for p in result["problems"])


def test_uiux_validator_rejects_invalid_roles():
    pack = _base_pack()
    pack["screens"][0]["permissions_required"] = ["Guest"]
    result = validate_uiux_pack(
        pack=pack,
        stories=_base_stories(),
        allowed_roles=["Patient", "Doctor"],
    )
    assert result["ok"] is False
    assert any(p.get("type") == "invalid_permission_role" for p in result["problems"])


def test_uiux_validator_catches_missing_required_states():
    pack = _base_pack()
    pack["screens"][0]["states"] = {
        "loading": "Loading state.",
        "empty": "Empty state.",
        "error": "Error state.",
        "success": "Success state.",
    }
    result = validate_uiux_pack(
        pack=pack,
        stories=_base_stories(),
        allowed_roles=["Patient", "Doctor"],
    )
    assert result["ok"] is False
    missing_state_problems = [p for p in result["problems"] if p.get("type") == "missing_ui_states"]
    assert missing_state_problems
    missing = set(missing_state_problems[0].get("missing") or [])
    assert {"validation_error", "permission_denied"} <= missing
