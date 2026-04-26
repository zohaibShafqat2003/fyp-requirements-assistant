"""Sprint 5F — Assert _detect_generic_story flags generic stories and passes specific ones."""
from __future__ import annotations

from af.agents.business_analyst import _detect_generic_story


def _generic_story(title: str = "Manage Patient Records", bv: str = "operations stay reliable") -> dict:
    return {
        "title": title,
        "business_value": bv,
        "selected_flow_refs": [],
    }


def _specific_story() -> dict:
    return {
        "title": "Nurse Triage Emergency Patient",
        "business_value": "critical cases are escalated before clinical deterioration",
        "selected_flow_refs": ["triage prioritization"],
    }


def test_generic_title_and_value_with_no_flow_refs_is_detected():
    assert _detect_generic_story(_generic_story()) is True


def test_specific_title_is_not_detected():
    assert _detect_generic_story(_specific_story()) is False


def test_generic_title_but_specific_value_is_not_detected():
    story = _generic_story(bv="billing reconciliation reduces insurance claim rejection rate")
    assert _detect_generic_story(story) is False


def test_generic_title_but_flow_refs_present_is_not_detected():
    story = _generic_story()
    story["selected_flow_refs"] = ["invoice generation"]
    assert _detect_generic_story(story) is False


def test_all_generic_openers_are_detected():
    openers = ["manage ", "view ", "access ", "handle ", "work with ", "use ", "interact with ", "deal with "]
    for opener in openers:
        story = _generic_story(title=f"{opener}something")
        assert _detect_generic_story(story) is True, f"Expected generic detection for title starting with '{opener}'"
