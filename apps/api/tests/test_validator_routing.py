# -*- coding: utf-8 -*-
"""Tests for Validator-related routing helpers in maf.runner.

Covers:
 - _quality_score_from_report  (gap severity penalty)
 - _high_severity_gap_count
 - _apply_dedupe_merges         (dedupe enforcement)
 - _decide_after_validate      (coverage gate, poison-pill override, basic paths)
"""

from __future__ import annotations

import pytest

from maf.runner import (
    _apply_dedupe_merges,
    _decide_after_validate,
    _high_severity_gap_count,
    _quality_score_from_report,
)
from maf.state.contracts import RoutingState, RunState


# ─── helpers ────────────────────────────────────────────────────────────────


def _make_gap_report(gaps: list[dict] | None = None) -> dict:
    return {"coverage": {"gaps": gaps or []}}


def _make_quality_report(
    avg_invest: float = 5.0,
    avg_iso: float = 4.5,
    status: str = "pass",
    thresholds_met: bool = True,
) -> dict:
    return {
        "global_summary": {
            "avg_invest": avg_invest,
            "avg_iso": avg_iso,
            "status": status,
            "thresholds_met": thresholds_met,
        }
    }


class _FakeSettings:
    """Minimal config stand-in for routing helpers."""

    MAF_MAX_ITERS: int = 2
    MAF_MIN_QUALITY_DELTA: float = 0.05
    MAF_STOP_ON_REGRESSION: bool = False


def _state(
    quality_report: dict | None = None,
    gap_report: dict | None = None,
    quality_score: float | None = None,
    quality_score_prev: float | None = None,
    iter_no: int = 0,
    **kwargs,
) -> RunState:
    return RunState(
        run_id="test-run-id",
        session_id="test-session-id",
        quality_report=quality_report,
        gap_report=gap_report,
        quality_score=quality_score,
        quality_score_prev=quality_score_prev,
        iter_no=iter_no,
        **kwargs,
    )


# ─── _high_severity_gap_count ──────────────────────────────────────────────


class TestHighSeverityGapCount:
    def test_none_report(self):
        assert _high_severity_gap_count(None) == 0

    def test_empty_gaps(self):
        assert _high_severity_gap_count(_make_gap_report([])) == 0

    def test_mixed_severities(self):
        gaps = [
            {"severity": "high"},
            {"severity": "medium"},
            {"severity": "low"},
            {"severity": "high"},
        ]
        assert _high_severity_gap_count(_make_gap_report(gaps)) == 2

    def test_no_high(self):
        gaps = [{"severity": "medium"}, {"severity": "low"}]
        assert _high_severity_gap_count(_make_gap_report(gaps)) == 0

    def test_case_insensitive(self):
        gaps = [{"severity": "HIGH"}, {"severity": "High"}]
        assert _high_severity_gap_count(_make_gap_report(gaps)) == 2


# ─── _quality_score_from_report ─────────────────────────────────────────────


class TestQualityScoreFromReport:
    def test_base_score_no_gaps(self):
        qr = _make_quality_report(avg_invest=5.5, avg_iso=4.5)
        score = _quality_score_from_report(qr, gap_report=None)
        # raw = 10.0 / 11.0 ≈ 0.9091
        assert 0.90 < score < 0.92

    def test_perfect_score_no_gaps(self):
        qr = _make_quality_report(avg_invest=6.0, avg_iso=5.0)
        score = _quality_score_from_report(qr, gap_report=None)
        assert score == 1.0

    def test_penalty_for_high_gaps(self):
        qr = _make_quality_report(avg_invest=6.0, avg_iso=5.0)
        gr = _make_gap_report([{"severity": "high"}, {"severity": "high"}])
        score = _quality_score_from_report(qr, gap_report=gr)
        # 1.0 - 0.10*2 = 0.80
        assert score == pytest.approx(0.80, abs=0.001)

    def test_penalty_for_medium_gaps(self):
        qr = _make_quality_report(avg_invest=6.0, avg_iso=5.0)
        gr = _make_gap_report([{"severity": "medium"}])
        score = _quality_score_from_report(qr, gap_report=gr)
        # 1.0 - 0.05 = 0.95
        assert score == pytest.approx(0.95, abs=0.001)

    def test_penalty_for_low_gaps(self):
        qr = _make_quality_report(avg_invest=6.0, avg_iso=5.0)
        gr = _make_gap_report([{"severity": "low"}])
        score = _quality_score_from_report(qr, gap_report=gr)
        # 1.0 - 0.02 = 0.98
        assert score == pytest.approx(0.98, abs=0.001)

    def test_penalty_clamped_at_zero(self):
        """Many gaps should not produce a negative score."""
        qr = _make_quality_report(avg_invest=0.5, avg_iso=0.5)
        gaps = [{"severity": "high"}] * 100
        gr = _make_gap_report(gaps)
        score = _quality_score_from_report(qr, gap_report=gr)
        assert score == 0.0

    def test_none_report(self):
        assert _quality_score_from_report(None) == 0.0


# ─── _apply_dedupe_merges ──────────────────────────────────────────────────


class TestApplyDedupeMerges:
    def test_no_merges(self):
        stories = [{"id": "s1"}, {"id": "s2"}]
        result = _apply_dedupe_merges(stories, None)
        assert len(result) == 2

    def test_empty_merges(self):
        stories = [{"id": "s1"}, {"id": "s2"}]
        gr = {"dedupe": {"merges": []}, "coverage": {"gaps": []}}
        result = _apply_dedupe_merges(stories, gr)
        assert len(result) == 2

    def test_drops_duplicate(self):
        stories = [{"id": "s1", "title": "A"}, {"id": "s2", "title": "B"}, {"id": "s3", "title": "C"}]
        gr = {
            "dedupe": {"merges": [{"keep_id": "s1", "drop_id": "s2", "score": 0.92, "strength": "candidate"}]},
            "coverage": {"gaps": []},
        }
        result = _apply_dedupe_merges(stories, gr)
        assert len(result) == 2
        result_ids = {s["id"] for s in result}
        assert "s1" in result_ids
        assert "s2" not in result_ids
        assert "s3" in result_ids

    def test_drops_multiple_duplicates(self):
        stories = [{"id": "s1"}, {"id": "s2"}, {"id": "s3"}, {"id": "s4"}]
        gr = {
            "dedupe": {"merges": [
                {"keep_id": "s1", "drop_id": "s2", "score": 0.95, "strength": "strong"},
                {"keep_id": "s3", "drop_id": "s4", "score": 0.91, "strength": "candidate"},
            ]},
            "coverage": {"gaps": []},
        }
        result = _apply_dedupe_merges(stories, gr)
        result_ids = {s["id"] for s in result}
        assert result_ids == {"s1", "s3"}

    def test_preserves_order(self):
        stories = [{"id": "s1"}, {"id": "s2"}, {"id": "s3"}]
        gr = {
            "dedupe": {"merges": [{"keep_id": "s1", "drop_id": "s2", "score": 0.93, "strength": "strong"}]},
            "coverage": {"gaps": []},
        }
        result = _apply_dedupe_merges(stories, gr)
        assert [s["id"] for s in result] == ["s1", "s3"]

    def test_missing_id_field(self):
        """Stories without id field are kept (no crash)."""
        stories = [{"id": "s1"}, {"title": "no id"}, {"id": "s2"}]
        gr = {
            "dedupe": {"merges": [{"keep_id": "s1", "drop_id": "s2", "score": 0.95, "strength": "strong"}]},
            "coverage": {"gaps": []},
        }
        result = _apply_dedupe_merges(stories, gr)
        assert len(result) == 2  # s1 + the one without id


# ─── _decide_after_validate ────────────────────────────────────────────────


class TestDecideAfterValidate:
    settings = _FakeSettings()

    # --- Happy-path: pass quality, no gaps → compose ---

    def test_pass_quality_no_gaps(self):
        s = _state(
            quality_report=_make_quality_report(),
            gap_report=_make_gap_report([]),
            quality_score=0.95,
            quality_score_prev=0.90,
        )
        decision, guard, reason, delta = _decide_after_validate(state=s, settings=self.settings)
        assert decision == "compose"
        assert guard == "pass"
        assert delta == pytest.approx(0.05)

    # --- High-severity gaps block compose even with passing quality ---

    def test_high_gaps_block_compose(self):
        s = _state(
            quality_report=_make_quality_report(),
            gap_report=_make_gap_report([{"severity": "high"}]),
            quality_score=0.95,
            quality_score_prev=0.90,
        )
        decision, guard, reason, delta = _decide_after_validate(state=s, settings=self.settings)
        assert decision == "gap_apply"

    # --- Poison-pill fires when coverage_ok and delta < min_delta ---

    def test_poison_pill_fires_when_no_high_gaps(self):
        s = _state(
            quality_report=_make_quality_report(status="warn", thresholds_met=False),
            gap_report=_make_gap_report([{"severity": "low"}]),
            quality_score=0.80,
            quality_score_prev=0.79,
            iter_no=0,
        )
        decision, guard, reason, delta = _decide_after_validate(state=s, settings=self.settings)
        assert decision == "compose"
        assert guard == "poison_pill"

    # --- Poison-pill suppressed when high-severity gaps remain ---

    def test_poison_pill_suppressed_by_high_gaps(self):
        s = _state(
            quality_report=_make_quality_report(status="warn", thresholds_met=False),
            gap_report=_make_gap_report([{"severity": "high"}]),
            quality_score=0.80,
            quality_score_prev=0.79,
            iter_no=0,
        )
        decision, guard, reason, delta = _decide_after_validate(state=s, settings=self.settings)
        assert decision == "gap_apply"
        assert "attempt_gap_patch" in (reason or "")

    # --- Max-iters fires regardless of gaps ---

    def test_max_iters_triggers(self):
        s = _state(
            quality_report=_make_quality_report(status="warn", thresholds_met=False),
            gap_report=_make_gap_report([{"severity": "high"}]),
            quality_score=0.80,
            quality_score_prev=0.75,
            iter_no=2,
        )
        decision, guard, reason, delta = _decide_after_validate(state=s, settings=self.settings)
        assert decision == "compose"
        assert guard == "max_iters"

    # --- No previous score (first iteration) → gap_apply when gaps exist ---

    def test_first_iter_with_gaps(self):
        s = _state(
            quality_report=_make_quality_report(status="warn", thresholds_met=False),
            gap_report=_make_gap_report([{"severity": "medium"}]),
            quality_score=0.70,
            quality_score_prev=None,
            iter_no=0,
        )
        decision, guard, reason, delta = _decide_after_validate(state=s, settings=self.settings)
        assert decision == "gap_apply"
        assert delta is None

    # --- Regression guard when enabled ---

    def test_regression_guard(self):
        settings = _FakeSettings()
        settings.MAF_STOP_ON_REGRESSION = True
        s = _state(
            quality_report=_make_quality_report(status="warn", thresholds_met=False),
            gap_report=_make_gap_report([]),
            quality_score=0.70,
            quality_score_prev=0.80,
            iter_no=0,
        )
        decision, guard, reason, delta = _decide_after_validate(state=s, settings=settings)
        assert decision == "compose"
        assert guard == "regression"
        assert delta < 0

    # --- Quality fail, no gaps → gap_apply (coverage-ok but thresholds failed) ---

    def test_quality_fail_no_gaps(self):
        s = _state(
            quality_report=_make_quality_report(status="fail", thresholds_met=False),
            gap_report=_make_gap_report([]),
            quality_score=0.50,
            quality_score_prev=0.40,
            iter_no=0,
        )
        decision, guard, reason, delta = _decide_after_validate(state=s, settings=self.settings)
        assert decision == "gap_apply"

    # --- Fallback compose when quality passes and no gaps (delta >= min_delta) ---

    def test_fallback_compose(self):
        s = _state(
            quality_report=_make_quality_report(),
            gap_report=_make_gap_report([]),
            quality_score=0.95,
            quality_score_prev=0.85,
        )
        decision, guard, reason, delta = _decide_after_validate(state=s, settings=self.settings)
        assert decision == "compose"
        assert guard == "pass"
