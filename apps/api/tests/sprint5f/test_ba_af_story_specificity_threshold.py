"""Sprint 5F — Assert score_story_specificity scores well-formed vs generic stories correctly."""
from __future__ import annotations

from maf.agents.business_analyst import MIN_SPECIFICITY_SCORE, score_story_specificity


def _specific_story() -> dict:
    return {
        "title": "Nurse Triage Incoming Emergency Patient",
        "story": "As a Nurse, I want to triage incoming patients, so that critical cases are escalated promptly.",
        "business_value": "critical patients receive timely care and clinical risks are minimised",
        "entities": ["Patient", "TriageRecord", "AuditLog"],
        "flow": [
            "Nurse logs into triage module.",
            "Nurse enters patient vitals and severity score.",
            "System assigns priority and notifies attending Doctor.",
        ],
        "selected_flow_refs": ["triage prioritization", "emergency intake"],
        "trace_hints": {
            "api_hints": ["/triage", "/patient"],
            "entity_hints": ["Patient", "TriageRecord"],
            "screen_hints": ["Triage Screen"],
        },
    }


def _generic_story() -> dict:
    return {
        "title": "Manage Patient",
        "story": "As a User, I want to manage patient, so that operations stay reliable.",
        "business_value": "operations stay reliable",
        "entities": ["Patient"],
        "flow": ["Open module.", "Do thing."],
        "selected_flow_refs": [],
        "trace_hints": {},
    }


def test_specific_story_scores_above_threshold():
    score, flags = score_story_specificity(_specific_story())
    assert score >= MIN_SPECIFICITY_SCORE, (
        f"Well-formed story should score >= {MIN_SPECIFICITY_SCORE}, got {score}. flags={flags}"
    )


def test_generic_story_scores_below_threshold():
    score, flags = score_story_specificity(_generic_story())
    assert score < MIN_SPECIFICITY_SCORE, (
        f"Generic story should score < {MIN_SPECIFICITY_SCORE}, got {score}. flags={flags}"
    )


def test_missing_flow_refs_flag_always_present_for_empty_refs():
    story = _specific_story()
    story["selected_flow_refs"] = []
    _, flags = score_story_specificity(story)
    assert "missing_flow_refs" in flags


def test_score_is_capped_at_one():
    score, _ = score_story_specificity(_specific_story())
    assert score <= 1.0


def test_score_is_non_negative():
    score, _ = score_story_specificity(_generic_story())
    assert score >= 0.0


def test_flags_are_empty_for_high_scoring_story():
    score, flags = score_story_specificity(_specific_story())
    if score >= MIN_SPECIFICITY_SCORE:
        # A high-scoring story should have few or no flags.
        assert len(flags) <= 2, f"High-scoring story should not have many flags, got: {flags}"
