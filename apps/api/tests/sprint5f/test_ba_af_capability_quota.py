"""Sprint 5F — Assert _check_capability_quota correctly identifies uncovered capabilities."""
from __future__ import annotations

from af.agents.business_analyst import _build_capability_journey_map, _check_capability_quota
from tests.sprint4._system_analyst_fixtures import hospital_inputs


def _story_for_cap(cap_name: str, journey: str) -> dict:
    return {
        "journey": journey,
        "capability_name": cap_name,
        "selected_flow_refs": ["some flow"],
        "title": f"Specific action for {journey}",
        "business_value": "concrete operational outcome",
    }


def test_all_caps_covered_returns_empty_list():
    payload = hospital_inputs()
    caps = payload["brief"]["capabilities"]
    cap_map = _build_capability_journey_map(caps)

    cap_names = list({info["cap_name"] for info in cap_map.values()})
    stories = [_story_for_cap(name, "appointment_management") for name in cap_names]

    missing = _check_capability_quota(stories, cap_map)
    assert missing == [], f"No capabilities should be missing when all are covered, got: {missing}"


def test_uncovered_cap_is_reported():
    caps = [
        {"name": "Lab", "selected_flows": ["lab test ordering"]},
        {"name": "Billing", "selected_flows": ["invoice generation"]},
    ]
    cap_map = _build_capability_journey_map(caps)

    # Only cover Lab.
    stories = [_story_for_cap("Lab", "lab_management")]
    missing = _check_capability_quota(stories, cap_map)
    assert "Billing" in missing, f"Billing should be in missing caps, got: {missing}"


def test_empty_stories_reports_all_caps_missing():
    caps = [{"name": "Appointments", "selected_flows": ["booking"]}]
    cap_map = _build_capability_journey_map(caps)
    missing = _check_capability_quota([], cap_map)
    assert "Appointments" in missing


def test_empty_cap_map_returns_empty_list():
    stories = [_story_for_cap("", "anything")]
    assert _check_capability_quota(stories, {}) == []
