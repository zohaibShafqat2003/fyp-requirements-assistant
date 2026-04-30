# -*- coding: utf-8 -*-
from __future__ import annotations

from maf.runner import (
    _build_validate_reason_summary,
    _decide_after_validate,
    _evaluate_gap_patch,
    _extract_official_quality_score,
    _quality_score_from_report,
)
from maf.state.contracts import GapPatchEvaluation, RunState
from validate.models import GapFixAdvice, RepairAdvice, StoryFixAdvice, ValidationReason


def test_validation_reason_and_repair_advice_models_validate() -> None:
    reason = ValidationReason(
        code="weak_acceptance_criteria",
        severity="warn",
        message="Weak AC found.",
        evidence=["Story AC line"],
        suggested_fix="Add measurable AC",
    )
    assert reason.code == "weak_acceptance_criteria"

    advice = RepairAdvice(
        summary="Fix quality gaps",
        priority_fixes=["story_1:weak_acceptance_criteria"],
        story_fix_plan=[
            StoryFixAdvice(
                story_id="story_1",
                priority="high",
                issue_codes=["weak_acceptance_criteria"],
                root_cause="Generic AC",
                recommended_action="add_acceptance_criteria",
                recommended_changes=["Add 3 measurable AC lines"],
            )
        ],
        gap_fix_plan=[
            GapFixAdvice(
                gap_type="nfr_category",
                gap_id="availability",
                priority="high",
                recommended_action="add_derived_nfr",
                rationale="Coverage missing",
            )
        ],
    )
    assert advice.story_fix_plan[0].story_id == "story_1"
    assert advice.gap_fix_plan[0].gap_id == "availability"


def test_gap_patch_evaluation_contract_model() -> None:
    evaluation = GapPatchEvaluation(
        patch_accepted=False,
        previous_quality_score=0.73,
        new_quality_score=0.522727,
        quality_delta=-0.207273,
        previous_gaps_count=4,
        new_gaps_count=1,
        remaining_high_gaps=1,
        rejected_reasons=["quality_regression:-0.2073"],
    )
    assert evaluation.patch_accepted is False
    assert evaluation.remaining_high_gaps == 1


def test_routing_helpers_remain_backward_compatible_with_new_summary_keys() -> None:
    quality_report = {
        "global_summary": {
            "avg_invest": 5.5,
            "avg_iso": 4.2,
            "status": "warn",
            "thresholds_met": False,
            "score_breakdown": {
                "story_quality_score": 0.88,
                "coverage_score": 0.70,
                "role_governance_score": 0.92,
                "traceability_score": 0.75,
                "grounding_score": 0.80,
            },
            "official_quality_score": 0.8123,
        }
    }
    gap_report = {"coverage": {"gaps": [{"severity": "medium"}]}}
    score = _quality_score_from_report(quality_report, gap_report=gap_report)
    assert isinstance(score, float)
    assert 0.0 <= score <= 1.0

    state = RunState(
        run_id="run_1",
        session_id="sess_1",
        quality_report=quality_report,
        gap_report=gap_report,
        quality_score=score,
        quality_score_prev=score - 0.01,
    )

    class _Settings:
        MAF_MAX_ITERS = 2
        MAF_MIN_QUALITY_DELTA = 0.05
        MAF_STOP_ON_REGRESSION = False

    decision, guard, _, _ = _decide_after_validate(state=state, settings=_Settings())
    assert decision in {"compose", "gap_apply"}
    assert guard in {None, "pass", "max_iters", "regression", "poison_pill", "fallback"}


def test_extract_official_quality_score_prefers_official_then_falls_back() -> None:
    qr_official = {"global_summary": {"official_quality_score": 0.81, "avg_invest": 1.0, "avg_iso": 1.0}}
    qr_fallback = {"global_summary": {"avg_invest": 5.5, "avg_iso": 4.4}}
    assert _extract_official_quality_score(qr_official) == 0.81
    assert 0.0 <= _extract_official_quality_score(qr_fallback) <= 1.0


def test_evaluate_gap_patch_rejects_harmful_patch() -> None:
    pre_quality = {"global_summary": {"official_quality_score": 0.73}}
    post_quality = {"global_summary": {"official_quality_score": 0.50}}
    pre_gap = {"coverage": {"gaps": [{"severity": "medium"}]}}
    post_gap = {"coverage": {"gaps": [{"severity": "high"}, {"severity": "medium"}]}}
    eval_result = _evaluate_gap_patch(
        pre_quality=pre_quality,
        post_quality=post_quality,
        pre_gap_report=pre_gap,
        post_gap_report=post_gap,
    )
    assert eval_result["patch_accepted"] is False
    assert any("quality_regression" in r for r in list(eval_result.get("rejected_reasons") or []))
    assert "gap_count_increased" in list(eval_result.get("rejected_reasons") or [])
    assert "remaining_high_severity_gaps" in list(eval_result.get("rejected_reasons") or [])


def test_validate_reason_summary_and_new_state_fields() -> None:
    quality_report = {
        "global_summary": {"official_quality_score": 0.71},
        "repair_advice": {"story_fix_plan": [{"story_id": "s1"}]},
        "story_scores": [
            {"story_id": "s1", "status": "fail", "reasons": [{"code": "nfr_story_empty_flow"}]},
            {"story_id": "s2", "status": "warn", "reasons": [{"code": "role_drift_in_story_content"}]},
            {"story_id": "s3", "status": "warn", "reasons": [{"code": "role_drift_in_story_content"}]},
        ],
    }
    gap_report = {"coverage": {"gaps": [{"severity": "high"}]}}
    summary = _build_validate_reason_summary(
        quality_report=quality_report,
        gap_report=gap_report,
        quality_delta=-0.05,
    )
    assert summary["story_fail_count"] == 1
    assert summary["story_warn_count"] == 2
    assert summary["repair_advice_count"] == 1
    assert summary["high_gap_count"] == 1
    assert summary["top_reason_codes"][0]["code"] == "role_drift_in_story_content"

    state = RunState(
        run_id="run_2",
        session_id="sess_2",
        gap_patch_summary={"actions_applied": 2},
        validate_reason_summary=summary,
    )
    assert isinstance(state.gap_patch_summary, dict)
    assert isinstance(state.validate_reason_summary, dict)
