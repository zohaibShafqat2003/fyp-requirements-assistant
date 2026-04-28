from maf.agents.business_analyst import _enforce_required_story_slots, _is_benchmark_mode


def test_benchmark_mode_detection_uses_explicit_flag_or_text_hint():
    assert _is_benchmark_mode({"benchmark_mode": True}) is True
    assert _is_benchmark_mode({"title": "Hospital Benchmark Edition"}) is True
    assert _is_benchmark_mode({"scope": "Run benchmark validation for workflows"}) is True
    assert _is_benchmark_mode({"title": "Hospital Operations"}) is False


def test_required_story_slots_are_skipped_when_benchmark_mode_is_disabled():
    stories = [
        {
            "journey": "patient_onboarding",
            "persona": "Receptionist",
            "title": "Receptionist Register Admission",
            "objective": "Capture admission data and verify identity.",
            "flow": ["Open onboarding module", "Capture data", "Submit admission"],
            "ac": ["Submission is validated."],
        }
    ]
    out = _enforce_required_story_slots(stories, enabled=False)
    assert out == stories


def test_required_story_slots_apply_when_benchmark_mode_is_enabled():
    stories = [
        {
            "journey": "patient_onboarding",
            "persona": "Receptionist",
            "title": "Receptionist Register Admission",
            "objective": "Capture admission data and verify identity.",
            "flow": ["Open onboarding module", "Capture data", "Submit admission"],
            "ac": ["Submission is validated."],
        }
    ]
    out = _enforce_required_story_slots(stories, enabled=True)
    assert out != stories
    assert "Bed Allocation" in str(out[0].get("title") or "")
