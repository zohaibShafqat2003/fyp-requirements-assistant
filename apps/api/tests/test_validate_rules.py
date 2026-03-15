# -*- coding: utf-8 -*-
# apps/api/tests/test_validate_rules.py
"""
Unit tests for L4 validation rules engine.

Tests INVEST scoring, ISO scoring, and aggregation functions.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Add apps/api to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest

from validate.models import StoryForValidation
from validate.rules import (
    score_invest,
    score_iso,
    aggregate_scores,
    _contains_any,
    _length_penalty,
)


# -----------------------------
# Helper function tests
# -----------------------------


def test_contains_any_positive():
    """Test _contains_any detects terms in text."""
    text = "This is a fast response system"
    assert _contains_any(text, ["fast", "slow"]) is True
    assert _contains_any(text, ["quick", "rapid"]) is False


def test_contains_any_case_insensitive():
    """Test _contains_any is case-insensitive."""
    text = "MUST ALWAYS work"
    assert _contains_any(text, ["must always"]) is True


def test_length_penalty_in_range():
    """Test _length_penalty returns 1.0 for text in range."""
    text = "A" * 100
    penalty = _length_penalty(text, min_len=50, max_len=150)
    assert penalty == 1.0


def test_length_penalty_out_of_range():
    """Test _length_penalty returns lower score for text outside range."""
    text = "A" * 500
    penalty = _length_penalty(text, min_len=40, max_len=280)
    assert 0.0 < penalty < 1.0


def test_length_penalty_empty_text():
    """Test _length_penalty returns 0 for empty text."""
    penalty = _length_penalty("", min_len=10, max_len=100)
    assert penalty == 0.0


# -----------------------------
# INVEST scoring tests
# -----------------------------


def test_score_invest_high_quality_story():
    """Test INVEST scoring for a high-quality story."""
    story = StoryForValidation(
        id="story-001",
        title="Patient books appointment",
        story="As a Patient, I want to book an appointment online so that I can schedule my visit conveniently.",
        persona="Patient",
        journey="appointment",
        objective="Simplify booking process",
        ac=[
            "Patient can view available slots within 2 seconds.",
            "Patient receives confirmation email within 5 seconds.",
            "System must handle at least 100 concurrent users."
        ],
        tags=["performance", "ux"]
    )

    scores = score_invest(story)

    assert scores.independent >= 0.9
    assert scores.negotiable >= 0.9
    assert scores.valuable >= 0.9
    assert scores.estimable >= 0.7
    assert scores.small >= 0.9
    assert scores.testable >= 0.9
    assert scores.total_invest >= 4.3


def test_score_invest_independent_penalty():
    """Test INVEST penalizes stories with cross-story dependencies."""
    story = StoryForValidation(
        id="story-002",
        title="Follow-up story",
        story="As mentioned in the previous story, the user can now view details.",
        ac=["Must work with above story"],
        tags=[]
    )

    scores = score_invest(story)
    assert scores.independent < 0.5


def test_score_invest_non_negotiable_penalty():
    """Test INVEST penalizes rigid language."""
    story = StoryForValidation(
        id="story-003",
        title="Rigid requirement",
        story="The system must always show this exact screen and cannot ever change the layout.",
        ac=["Never change the button position"],
        tags=[]
    )

    scores = score_invest(story)
    assert scores.negotiable < 0.8


def test_score_invest_no_value_penalty():
    """Test INVEST penalizes stories without clear value."""
    story = StoryForValidation(
        id="story-004",
        title="Add button",
        story="As a user, I want a button.",
        ac=["Button exists"],
        tags=[]
    )

    scores = score_invest(story)
    assert scores.valuable < 0.7


def test_score_invest_not_estimable():
    """Test INVEST penalizes stories that are hard to estimate."""
    story = StoryForValidation(
        id="story-005",
        title="Huge story",
        story="As a user, I want to " + "do many things " * 100,
        ac=[],
        tags=[]
    )

    scores = score_invest(story)
    assert scores.estimable < 0.9


def test_score_invest_not_small():
    """Test INVEST penalizes large stories."""
    story = StoryForValidation(
        id="story-006",
        title="Large story",
        story="As a user, I want to do something.",
        ac=[f"AC number {i}" for i in range(10)],
        tags=[]
    )

    scores = score_invest(story)
    assert scores.small <= 0.5


def test_score_invest_not_testable():
    """Test INVEST penalizes stories without measurable ACs."""
    story = StoryForValidation(
        id="story-007",
        title="Vague story",
        story="As a user, I want the system to work well.",
        ac=["System works"],
        tags=[]
    )

    scores = score_invest(story)
    assert scores.testable < 0.9


def test_score_invest_testable_with_metrics():
    """Test INVEST rewards stories with measurable ACs (≥6 words, testable keywords)."""
    story = StoryForValidation(
        id="story-008",
        title="Measurable story",
        story="As a user, I want fast response.",
        ac=[
            "API response time must be within 200 ms at P95 under normal load",
            "System maintains at least 99.5% uptime measured over a rolling 30-day window"
        ],
        tags=[]
    )

    scores = score_invest(story)
    assert scores.testable >= 0.9


# -----------------------------
# ISO scoring tests
# -----------------------------


def test_score_iso_high_quality_story():
    """Test ISO scoring for a high-quality story."""
    story = StoryForValidation(
        id="story-101",
        title="Concrete requirement",
        story="As a Patient, I want to book an appointment so that I can schedule my visit.",
        persona="Patient",
        journey="appointment",
        ac=[
            "System must respond within 2 seconds.",
            "User shall receive confirmation email within 5 seconds."
        ],
        tags=["performance"]
    )

    scores = score_iso(story)

    assert scores.necessary >= 0.9
    assert scores.unambiguous >= 0.4  # Will be lower if "book" considered ambiguous
    assert scores.verifiable >= 0.9
    assert scores.achievable >= 0.9
    assert scores.traceable >= 0.9
    assert scores.total_iso >= 3.5


def test_score_iso_nice_to_have_penalty():
    """Test ISO penalizes 'nice-to-have' language."""
    story = StoryForValidation(
        id="story-102",
        title="Optional feature",
        story="If possible, maybe add a nice to have feature.",
        ac=["Nice to have this work"],
        tags=[]
    )

    scores = score_iso(story)
    assert scores.necessary < 0.7


def test_score_iso_ambiguous_terms_penalty():
    """Test ISO penalizes ambiguous terms."""
    story = StoryForValidation(
        id="story-103",
        title="Fast and secure system",
        story="As a user, I want a fast, secure, and user-friendly system that is robust and reliable.",
        ac=["System should be quick"],
        tags=[]
    )

    scores = score_iso(story)
    assert scores.unambiguous < 0.6


def test_score_iso_not_verifiable():
    """Test ISO penalizes stories without verifiable criteria."""
    story = StoryForValidation(
        id="story-104",
        title="Vague requirement",
        story="As a user, I want the system to work.",
        ac=[],
        tags=[]
    )

    scores = score_iso(story)
    assert scores.verifiable < 0.5


def test_score_iso_verifiable_with_keywords():
    """Test ISO rewards stories with verifiable language."""
    story = StoryForValidation(
        id="story-105",
        title="Verifiable requirement",
        story="As a user, I want the system to respond.",
        ac=[
            "System shall respond within 200 ms",
            "System must handle no more than 1000 requests per second"
        ],
        tags=[]
    )

    scores = score_iso(story)
    assert scores.verifiable >= 0.9


def test_score_iso_impossible_achievable_penalty():
    """Test ISO penalizes impossible requirements."""
    story = StoryForValidation(
        id="story-106",
        title="Impossible requirement",
        story="The system must never fail and provide 100% uptime with zero downtime forever.",
        ac=["Never fail under any circumstance"],
        tags=[]
    )

    scores = score_iso(story)
    assert scores.achievable <= 0.5


def test_score_iso_traceable_with_metadata():
    """Test ISO rewards stories with traceability metadata."""
    story = StoryForValidation(
        id="story-107",
        title="Traceable story",
        story="As a Patient, I want to view my records.",
        persona="Patient",
        journey="records",
        tags=["privacy", "security"]
    )

    scores = score_iso(story)
    assert scores.traceable >= 0.9


def test_score_iso_not_traceable():
    """Test ISO penalizes stories without traceability metadata."""
    story = StoryForValidation(
        id="story-108",
        title="Untraceable story",
        story="As a user, I want something.",
        ac=["Do something"],
        tags=[]
    )

    scores = score_iso(story)
    assert scores.traceable < 0.9


# -----------------------------
# Aggregation tests
# -----------------------------


def test_aggregate_scores_pass_status():
    """Test aggregation returns 'pass' when threshold met."""
    from validate.models import InvestScores, IsoScores

    invest_scores = [
        InvestScores(independent=1.0, negotiable=1.0, valuable=1.0, estimable=0.9, small=0.9, testable=1.0, total_invest=5.8),
        InvestScores(independent=0.9, negotiable=1.0, valuable=0.9, estimable=0.8, small=1.0, testable=0.9, total_invest=5.5)
    ]

    iso_scores = [
        IsoScores(necessary=1.0, unambiguous=0.8, verifiable=1.0, achievable=1.0, traceable=1.0, total_iso=4.8),
        IsoScores(necessary=1.0, unambiguous=0.7, verifiable=0.9, achievable=1.0, traceable=1.0, total_iso=4.6)
    ]

    avg_invest, avg_iso, status, thresholds_met = aggregate_scores(invest_scores, iso_scores)

    assert avg_invest >= 4.3
    assert status == "pass"
    assert thresholds_met is True


def test_aggregate_scores_warn_status():
    """Test aggregation returns 'warn' when close to threshold."""
    from validate.models import InvestScores, IsoScores

    invest_scores = [
        InvestScores(independent=0.7, negotiable=0.7, valuable=0.7, estimable=0.6, small=0.7, testable=0.7, total_invest=4.1),
        InvestScores(independent=0.6, negotiable=0.7, valuable=0.6, estimable=0.6, small=0.7, testable=0.6, total_invest=3.8)
    ]

    iso_scores = [
        IsoScores(necessary=0.8, unambiguous=0.6, verifiable=0.7, achievable=0.9, traceable=0.8, total_iso=3.8),
        IsoScores(necessary=0.7, unambiguous=0.5, verifiable=0.7, achievable=0.8, traceable=0.8, total_iso=3.5)
    ]

    avg_invest, avg_iso, status, thresholds_met = aggregate_scores(invest_scores, iso_scores, invest_threshold=4.3)

    assert 3.8 <= avg_invest < 4.3
    assert status == "warn"
    assert thresholds_met is False


def test_aggregate_scores_fail_status():
    """Test aggregation returns 'fail' when far below threshold."""
    from validate.models import InvestScores, IsoScores

    invest_scores = [
        InvestScores(independent=0.5, negotiable=0.5, valuable=0.5, estimable=0.5, small=0.5, testable=0.4, total_invest=2.9),
        InvestScores(independent=0.4, negotiable=0.5, valuable=0.5, estimable=0.4, small=0.5, testable=0.3, total_invest=2.6)
    ]

    iso_scores = [
        IsoScores(necessary=0.6, unambiguous=0.4, verifiable=0.4, achievable=0.6, traceable=0.6, total_iso=2.6),
        IsoScores(necessary=0.6, unambiguous=0.3, verifiable=0.3, achievable=0.5, traceable=0.6, total_iso=2.3)
    ]

    avg_invest, avg_iso, status, thresholds_met = aggregate_scores(invest_scores, iso_scores)

    assert avg_invest < 3.8
    assert status == "fail"
    assert thresholds_met is False


def test_aggregate_scores_custom_threshold():
    """Test aggregation with custom threshold."""
    from validate.models import InvestScores, IsoScores

    invest_scores = [
        InvestScores(independent=0.8, negotiable=0.8, valuable=0.8, estimable=0.7, small=0.8, testable=0.8, total_invest=4.7)
    ]

    iso_scores = [
        IsoScores(necessary=0.9, unambiguous=0.8, verifiable=0.9, achievable=0.9, traceable=0.9, total_iso=4.4)
    ]

    avg_invest, avg_iso, status, thresholds_met = aggregate_scores(invest_scores, iso_scores, invest_threshold=5.0)

    assert avg_invest == 4.7
    assert status == "warn"  # Below custom threshold of 5.0
    assert thresholds_met is False


def test_aggregate_scores_single_story():
    """Test aggregation works with single story."""
    from validate.models import InvestScores, IsoScores

    invest_scores = [
        InvestScores(independent=1.0, negotiable=1.0, valuable=1.0, estimable=0.9, small=1.0, testable=1.0, total_invest=5.9)
    ]

    iso_scores = [
        IsoScores(necessary=1.0, unambiguous=0.9, verifiable=1.0, achievable=1.0, traceable=1.0, total_iso=4.9)
    ]

    avg_invest, avg_iso, status, thresholds_met = aggregate_scores(invest_scores, iso_scores)

    assert avg_invest == 5.9
    assert avg_iso == 4.9
    assert status == "pass"
    assert thresholds_met is True


def test_aggregate_scores_empty_list_handling():
    """Test aggregation handles empty lists gracefully."""
    from validate.models import InvestScores, IsoScores

    invest_scores = []
    iso_scores = []

    avg_invest, avg_iso, status, thresholds_met = aggregate_scores(invest_scores, iso_scores)

    assert avg_invest == 0.0
    assert avg_iso == 0.0
    assert status == "fail"
    assert thresholds_met is False


# -----------------------------
# Determinism tests
# -----------------------------


def test_invest_scoring_determinism():
    """Test INVEST scoring is deterministic (same input → same output)."""
    story = StoryForValidation(
        id="story-det-1",
        title="Deterministic test",
        story="As a user, I want to test determinism so that results are consistent.",
        persona="User",
        journey="testing",
        objective="Ensure consistency",
        ac=["Result must be within 100 ms", "At least 99% accuracy"],
        tags=["test"]
    )

    scores1 = score_invest(story)
    scores2 = score_invest(story)

    assert scores1.independent == scores2.independent
    assert scores1.negotiable == scores2.negotiable
    assert scores1.valuable == scores2.valuable
    assert scores1.estimable == scores2.estimable
    assert scores1.small == scores2.small
    assert scores1.testable == scores2.testable
    assert scores1.total_invest == scores2.total_invest


def test_iso_scoring_determinism():
    """Test ISO scoring is deterministic (same input → same output)."""
    story = StoryForValidation(
        id="story-det-2",
        title="Deterministic ISO test",
        story="As a user, I want deterministic ISO scoring.",
        persona="User",
        journey="testing",
        ac=["System shall respond within 200 ms"],
        tags=["test"]
    )

    scores1 = score_iso(story)
    scores2 = score_iso(story)

    assert scores1.necessary == scores2.necessary
    assert scores1.unambiguous == scores2.unambiguous
    assert scores1.verifiable == scores2.verifiable
    assert scores1.achievable == scores2.achievable
    assert scores1.traceable == scores2.traceable
    assert scores1.total_iso == scores2.total_iso
