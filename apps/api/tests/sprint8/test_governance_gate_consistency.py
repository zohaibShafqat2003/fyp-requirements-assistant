# -*- coding: utf-8 -*-
from __future__ import annotations

from maf.runner import _count_governance_high_violations, _decide_after_validate
from maf.state.contracts import RunState
from validate.cross_checks import check_endpoint_roles


def test_internal_system_internal_authz_is_informational_only() -> None:
    dev_plan = {
        "api_endpoints": [
            {
                "endpoint_id": "ep_internal_audit",
                "resource": "audit-logs",
                "method": "POST",
                "path": "/v1/audit-events/internal",
                "authz": ["system_internal"],
                "internal_only": True,
            }
        ]
    }
    violations = check_endpoint_roles(dev_plan, {"Hospital Admin", "Doctor", "Patient"})
    rules = [str(v.get("rule") or "") for v in violations]
    assert "internal_authz_role_allowed" in rules
    assert "endpoint_authz_role_not_allowed" not in rules


def test_public_system_internal_authz_is_high_violation() -> None:
    dev_plan = {
        "api_endpoints": [
            {
                "endpoint_id": "ep_public_patients",
                "resource": "patients",
                "method": "GET",
                "path": "/v1/patients",
                "authz": ["Doctor", "system_internal"],
            }
        ]
    }
    violations = check_endpoint_roles(dev_plan, {"Hospital Admin", "Doctor", "Patient"})
    offenders = [v for v in violations if str(v.get("rule") or "") == "endpoint_authz_role_not_allowed"]
    assert offenders
    assert any(str(v.get("role") or "").lower() == "system_internal" for v in offenders)


def test_decide_after_validate_blocks_compose_when_governance_high_present() -> None:
    quality_report = {
        "global_summary": {
            "status": "pass",
            "thresholds_met": True,
            "official_quality_score": 0.9,
        },
        "story_scores": [{"story_id": "s1", "status": "pass", "blocker": False}],
    }
    state = RunState(
        run_id="run_gov_1",
        session_id="sid_gov_1",
        quality_report=quality_report,
        gap_report={"coverage": {"gaps": []}},
        governance_summary={
            "high_count": 1,
            "blocking": True,
            "governance_violation_codes": ["endpoint_authz_role_not_allowed"],
        },
        quality_score=0.9,
        quality_score_prev=0.9,
    )

    class _Settings:
        MAF_MAX_ITERS = 2
        MAF_MIN_QUALITY_DELTA = 0.05
        MAF_STOP_ON_REGRESSION = False

    assert _count_governance_high_violations(state) == 1
    decision, guard, reason, _delta = _decide_after_validate(state=state, settings=_Settings())
    assert decision == "gap_apply"
    assert guard is None
    assert reason == "attempt_gap_patch"

