from __future__ import annotations

from maf.agents.uiux_repair import (
    hydrate_empty_grouped_screens,
    prune_orphan_screens_and_contracts,
)


def test_hydrate_empty_billing_screen():
    stories = [
        {
            "id": "story_invoice",
            "title": "Billing Officer Generates Invoice",
            "journey": "transaction_processing",
            "persona": "Billing Officer",
            "evidence_ids": ["US-1"],
        }
    ]

    pack = {
        "screens": [
            {
                "name": "Billing and Payment Processing Screen",
                "screen_id": "scr_billing",
                "derived_from_story_ids": [],
            }
        ],
        "ui_contracts": [],
    }

    result = hydrate_empty_grouped_screens(pack=pack, stories=stories)
    assert result["screens"][0]["derived_from_story_ids"] == ["story_invoice"]


def test_prune_orphan_screens_and_contracts():
    pack = {
        "screens": [
            {
                "name": "Empty Screen",
                "screen_id": "scr_empty",
                "derived_from_story_ids": [],
            },
            {
                "name": "Valid Screen",
                "screen_id": "scr_valid",
                "derived_from_story_ids": ["story_1"],
            },
        ],
        "ui_contracts": [
            {
                "contract_id": "uic_empty",
                "screen_id": "scr_empty",
                "screen_name": "Empty Screen",
            },
            {
                "contract_id": "uic_valid",
                "screen_id": "scr_valid",
                "screen_name": "Valid Screen",
            },
        ],
    }

    result = prune_orphan_screens_and_contracts(pack)
    assert len(result["screens"]) == 1
    assert result["screens"][0]["screen_id"] == "scr_valid"
    assert len(result["ui_contracts"]) == 1
    assert result["ui_contracts"][0]["screen_id"] == "scr_valid"


def select_uiux_candidate(af_output, af_validation, native_output, native_validation):
    if af_output and af_validation.get("ok"):
        return af_output, "af", None
    if native_validation.get("ok"):
        return native_output, "fallback_native", "af_uiux_validation_failed"
    if af_output:
        return af_output, "best_effort_af_invalid", "no_valid_uiux_output"
    return native_output, "best_effort_native_invalid", "no_valid_uiux_output"


def test_af_is_preferred_over_native_when_valid():
    af_output = {"screens": [{"name": "AF Grouped Screen"}]}
    native_output = {"screens": [{"name": "Native One Story Screen"}]}

    selected, source, reason = select_uiux_candidate(
        af_output,
        {"ok": True},
        native_output,
        {"ok": True},
    )

    assert selected == af_output
    assert source == "af"
    assert reason is None
