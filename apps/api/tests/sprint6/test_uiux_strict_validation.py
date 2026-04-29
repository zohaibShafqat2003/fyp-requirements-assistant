from __future__ import annotations

from maf.agents.uiux_repair import repair_uiux_pack_from_stories
from maf.agents.uiux_validator import validate_uiux_pack


def test_uiux_validator_rejects_blank_ids_and_missing_evidence():
    stories = [{
        "id": "story_1",
        "journey": "lab_management",
        "persona": "Doctor",
        "evidence_ids": ["US-1"],
    }]

    pack = {
        "screens": [{
            "name": "Lab Screen",
            "screen_id": "",
            "journey": "lab_management",
            "components": ["Lab Test Catalog"],
            "states": {
                "loading": "x",
                "empty": "x",
                "error": "x",
                "success": "x",
                "validation_error": "x",
                "permission_denied": "x",
            },
            "permissions_required": ["Doctor"],
            "derived_from_story_ids": ["story_1"],
            "evidence_ids": [],
            "grounding_status": "unverified",
        }],
        "ui_contracts": [{
            "contract_id": "",
            "screen_id": "",
            "screen_name": "Lab Screen",
            "derived_from_story_ids": ["story_1"],
            "permissions_required": ["Doctor"],
            "evidence_ids": [],
            "grounding_status": "unverified",
        }],
    }

    result = validate_uiux_pack(
        pack=pack,
        stories=stories,
        allowed_roles=["Doctor"],
        required_mapping_coverage=1.0,
    )

    assert result["ok"] is False
    problem_types = {p["type"] for p in result["problems"]}
    assert "blank_screen_id" in problem_types
    assert "missing_screen_evidence" in problem_types
    assert "blank_contract_id" in problem_types
    assert "missing_contract_evidence" in problem_types


def test_uiux_repair_stamps_ids_and_evidence():
    stories = [{
        "id": "story_1",
        "journey": "lab_management",
        "persona": "Doctor",
        "entities": ["LabOrder", "Patient"],
        "evidence_ids": ["US-1"],
    }]

    pack = {
        "screens": [{
            "name": "Lab Screen",
            "screen_id": "",
            "journey": "lab_management",
            "components": ["Lab Test Catalog"],
            "states": {},
            "permissions_required": ["Doctor"],
            "derived_from_story_ids": ["story_1"],
            "evidence_ids": [],
            "grounding_status": "unverified",
        }],
        "ui_contracts": [{
            "contract_id": "",
            "screen_id": "",
            "screen_name": "Lab Screen",
            "derived_from_story_ids": [],
            "permissions_required": [],
            "evidence_ids": [],
            "grounding_status": "unverified",
        }],
    }

    repaired = repair_uiux_pack_from_stories(
        pack=pack,
        stories=stories,
        allowed_roles=["Doctor"],
    )

    screen = repaired["screens"][0]
    contract = repaired["ui_contracts"][0]

    assert screen["screen_id"].startswith("scr_")
    assert screen["evidence_ids"] == ["US-1"]
    assert screen["grounding_status"] == "supported"
    assert screen["derived_from_journeys"] == ["lab_management"]
    assert screen["derived_from_personas"] == ["Doctor"]

    assert contract["contract_id"].startswith("uic_")
    assert contract["screen_id"] == screen["screen_id"]
    assert contract["evidence_ids"] == ["US-1"]
    assert contract["grounding_status"] == "supported"


def test_uiux_validator_requires_complete_story_coverage():
    stories = [
        {"id": "story_1", "journey": "lab_management", "persona": "Doctor", "evidence_ids": ["US-1"]},
        {"id": "story_2", "journey": "lab_management", "persona": "Doctor", "evidence_ids": ["US-2"]},
    ]

    pack = {
        "screens": [{
            "name": "Lab Screen",
            "screen_id": "scr_1",
            "journey": "lab_management",
            "components": ["Lab Test Catalog"],
            "states": {
                "loading": "x",
                "empty": "x",
                "error": "x",
                "success": "x",
                "validation_error": "x",
                "permission_denied": "x",
            },
            "permissions_required": ["Doctor"],
            "derived_from_story_ids": ["story_1"],
            "derived_from_journeys": ["lab_management"],
            "derived_from_personas": ["Doctor"],
            "evidence_ids": ["US-1"],
            "grounding_status": "supported",
        }],
        "ui_contracts": [{
            "contract_id": "uic_1",
            "screen_id": "scr_1",
            "screen_name": "Lab Screen",
            "derived_from_story_ids": ["story_1"],
            "permissions_required": ["Doctor"],
            "evidence_ids": ["US-1"],
            "grounding_status": "supported",
        }],
    }

    result = validate_uiux_pack(
        pack=pack,
        stories=stories,
        allowed_roles=["Doctor"],
        required_mapping_coverage=1.0,
    )

    assert result["ok"] is False
    assert result["story_mapping_coverage"] == 0.5
    assert "story_2" in result["unmapped_story_ids"]
