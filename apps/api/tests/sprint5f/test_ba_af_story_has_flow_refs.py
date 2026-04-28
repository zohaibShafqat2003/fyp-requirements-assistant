"""Sprint 5F — Assert that _anchor_story_to_capability attaches flow refs and capability_name."""
from __future__ import annotations

from af.agents.business_analyst import _anchor_story_to_capability, _build_capability_journey_map
from tests.sprint4._system_analyst_fixtures import hospital_inputs


def _make_story(journey: str) -> dict:
    return {
        "id": f"story_{journey[:8]}",
        "journey": journey,
        "persona": "Doctor",
        "title": f"Manage {journey}",
        "story": f"As a Doctor, I want to manage {journey}, so that it works.",
        "business_value": "operations stay reliable",
        "flow": ["Open module.", "Complete action.", "Confirm result."],
        "entities": ["Patient", "AuditLog"],
        "trace_hints": {"api_hints": ["/api"], "entity_hints": ["Patient"], "screen_hints": ["Screen"]},
        "evidence_ids": [],
        "selected_flow_refs": [],
        "capability_name": "",
        "specificity_score": 0.0,
        "genericity_flags": [],
    }


def test_anchor_story_attaches_flow_refs_for_matching_journey():
    payload = hospital_inputs()
    caps = payload["brief"]["capabilities"]
    journey_catalog = [
        {
            "id": "appointment_management",
            "labels": ["Appointments and OPD", "Appointment Management"],
            "flows": ["appointment booking", "reschedule appointment", "cancel appointment"],
        }
    ]
    cap_map = _build_capability_journey_map(caps, journey_catalog=journey_catalog, domain="hospital")
    assert cap_map, "cap_map must be non-empty for hospital capabilities"

    story = _make_story("appointment_management")
    anchored = _anchor_story_to_capability(story, cap_map)

    assert anchored["selected_flow_refs"], "selected_flow_refs must be non-empty after anchoring"
    assert anchored["capability_name"], "capability_name must be set after anchoring"


def test_anchor_story_preserves_llm_set_refs():
    """If the LLM already filled selected_flow_refs, the anchor step must not overwrite them."""
    cap_map = _build_capability_journey_map([
        {"name": "Billing", "selected_flows": ["invoice generation"]}
    ], domain="hospital")
    story = _make_story("billing")
    story["selected_flow_refs"] = ["payment processing"]
    story["capability_name"] = "Custom Cap"

    anchored = _anchor_story_to_capability(story, cap_map)
    assert anchored["selected_flow_refs"] == ["payment processing"]
    assert anchored["capability_name"] == "Custom Cap"


def test_build_capability_journey_map_handles_v1_and_v2_format():
    caps_v1 = [{"name": "Lab", "selected_flows": ["lab test ordering", "sample tracking"]}]
    caps_v2 = [{"label": "Billing", "module_id": "billing", "selected_flows": ["invoice generation"]}]

    map_v1 = _build_capability_journey_map(caps_v1, domain="hospital")
    map_v2 = _build_capability_journey_map(caps_v2, domain="hospital")

    assert any("lab" in k for k in map_v1), "V1 cap map must contain lab keyword"
    assert any("billing" in k for k in map_v2), "V2 cap map must contain billing keyword"


def test_no_cap_map_leaves_story_unchanged():
    story = _make_story("appointment_management")
    anchored = _anchor_story_to_capability(story, {})
    assert anchored["selected_flow_refs"] == []
    assert anchored["capability_name"] == ""
