from __future__ import annotations

from af.agents.business_analyst import _ensure_story_trace_hints
from tests.sprint5e._af_harness import run_af_output


def test_sprint5e_trace_precision_action_specific_endpoints():
    payload = run_af_output()
    stories = list(payload.get("stories") or [])
    appointment = [
        s for s in stories if str(s.get("journey") or "").strip() == "appointment_management"
    ]

    assert appointment
    found_specific = False
    for story in appointment:
        hints = dict(story.get("trace_hints") or {})
        api_hints = [str(x) for x in list(hints.get("api_hints") or [])]
        if any("/appointments/{id}/reschedule" in x for x in api_hints) or any(
            "/appointments/{id}/cancel" in x for x in api_hints
        ):
            found_specific = True
            break
    assert found_specific


def test_sprint5e_trace_precision_audit_hooks_for_compliance_and_transaction():
    payload = run_af_output()
    stories = list(payload.get("stories") or [])
    targets = [
        s
        for s in stories
        if str(s.get("journey") or "").strip() in {"audit_and_compliance", "transaction_processing"}
    ]

    assert targets
    for story in targets:
        hints = dict(story.get("trace_hints") or {})
        api_hints = [str(x) for x in list(hints.get("api_hints") or [])]
        entity_hints = [str(x) for x in list(hints.get("entity_hints") or [])]
        assert "/audit/logs" in api_hints
        assert "AuditLog" in entity_hints


def test_sprint5e_trace_precision_merge_preserves_af_creativity_and_adds_defaults():
    story = {
        "journey": "appointment_management",
        "persona": "Patient",
        "title": "Patient Reschedule Appointment",
        "story": "As a Patient, I want to reschedule appointments, so that conflicts are avoided.",
        "trace_hints": {
            "api_hints": ["/custom/appointments/retry"],
            "screen_hints": ["Custom Booking Screen"],
            "entity_hints": ["CustomScheduleEntity"],
            "nfr_hint_ids": [],
        },
    }
    repaired = _ensure_story_trace_hints(story, domain="hospital")
    hints = dict(repaired.get("trace_hints") or {})

    assert "/custom/appointments/retry" in list(hints.get("api_hints") or [])
    assert "/appointments/{id}/reschedule" in list(hints.get("api_hints") or [])
    assert "Custom Booking Screen" in list(hints.get("screen_hints") or [])
    assert "Appointment Booking Screen" in list(hints.get("screen_hints") or [])
    assert "CustomScheduleEntity" in list(hints.get("entity_hints") or [])
    assert "Appointment" in list(hints.get("entity_hints") or [])


def test_sprint5e_trace_depth_minimums_enforced():
    payload = run_af_output()
    stories = list(payload.get("stories") or [])

    assert stories
    for story in stories:
        hints = dict(story.get("trace_hints") or {})
        assert len(list(hints.get("api_hints") or [])) >= 2
        assert len(list(hints.get("entity_hints") or [])) >= 2
        assert len(list(hints.get("screen_hints") or [])) >= 1


def test_sprint5e_trace_boost_richness_targets():
    payload = run_af_output()
    stories = list(payload.get("stories") or [])
    assert stories

    with_three_api = 0
    with_three_entity = 0
    with_two_screen = 0
    for story in stories:
        hints = dict(story.get("trace_hints") or {})
        if len(list(hints.get("api_hints") or [])) >= 3:
            with_three_api += 1
        if len(list(hints.get("entity_hints") or [])) >= 3:
            with_three_entity += 1
        if len(list(hints.get("screen_hints") or [])) >= 2:
            with_two_screen += 1

    # Step 20 boost expectation: richness should hold for the majority of stories.
    threshold = max(1, len(stories) // 2)
    assert with_three_api >= threshold
    assert with_three_entity >= threshold
    assert with_two_screen >= threshold
