from __future__ import annotations

from af.agents.ba_domain_config import BA_JOURNEY_PERSONA_MAP
from maf.runner import (
    _persona_coverage_report,
    _rewrite_unexpected_personas,
    _story_for_missing_persona,
)
from maf.agents.persona_confidence import decide_persona_for_flow


def test_all_prompt_roles_are_used_after_ba_repair():
    roles = [
        "Patient",
        "Doctor",
        "Nurse",
        "Receptionist",
        "Lab Technician",
        "Pharmacist",
        "Hospital Admin",
        "Auditor",
        "Data Protection Officer",
        "Surgical Lead",
        "Surgical Coordinator",
        "Radiologist",
        "Welfare Officer",
    ]
    stories = [
        {"persona": "Patient"},
        {"persona": "Doctor"},
        {"persona": "Nurse"},
    ]

    report = _persona_coverage_report(stories, roles)
    assert report["missing_persona_count"] == 10

    for persona in report["missing_personas"]:
        stories.append(
            _story_for_missing_persona(
                persona=persona,
                capabilities=[],
                allowed_roles=roles,
                domain="hospital",
            )
        )

    final = _persona_coverage_report(stories, roles)
    assert final["status"] == "pass"
    assert final["missing_persona_count"] == 0
    assert final["used_persona_count"] == 13


def test_force_actor_consistency_rewrites_nurse_subject_steps_for_non_nurse_persona():
    from maf.runner import _force_actor_consistency

    story = {
        "persona": "Dietician",
        "story": "As a Dietician, I want nutrition data, so that care matches diet orders.",
        "objective": "Enable Dietician nutrition review.",
        "title": "Dietician Meal Review",
        "flow": [
            "Nurse accesses patient record.",
            "System saves updated diet flags.",
        ],
        "ac": ["Nurse verifies meal restrictions before save."],
    }
    out, repairs = _force_actor_consistency(story, ["Dietician", "Nurse"])
    assert repairs >= 1
    assert out["flow"][0].startswith("Dietician ")
    assert out["ac"][0].startswith("Dietician ")


def test_billing_officer_rewritten_to_welfare_officer_when_not_selected():
    roles = ["Patient", "Hospital Admin", "Welfare Officer"]
    stories = [
        {
            "id": "story_1",
            "persona": "Billing Officer",
            "title": "Billing Officer Clear Discharge Bill",
            "story": "As a Billing Officer, I want to clear discharge bills, so that patients can leave safely.",
            "selected_flow_refs": ["bill clearance"],
        }
    ]

    fixed, report = _rewrite_unexpected_personas(stories, roles)
    assert fixed[0]["persona"] == "Welfare Officer"
    assert report["rewritten_count"] == 1


def test_hospital_journey_map_includes_prompt_specialists():
    hospital_map = BA_JOURNEY_PERSONA_MAP["hospital"]

    assert "Radiologist" in hospital_map["lab_management"]
    assert "Welfare Officer" in hospital_map["transaction_processing"]
    assert "Surgical Lead" in hospital_map["surgery_and_inpatient_care"]
    assert "Surgical Coordinator" in hospital_map["surgery_and_inpatient_care"]
    assert "Auditor" in hospital_map["audit_and_compliance"]
    assert "Data Protection Officer" in hospital_map["audit_and_compliance"]


def test_persona_confidence_decision_returns_unresolved_below_threshold():
    decision = decide_persona_for_flow(
        flow="completely unrelated verb",
        allowed_roles=["Radiologist", "Welfare Officer"],
        domain="hospital",
        min_confidence=0.9,
    )
    assert decision.persona is None
    assert decision.reason == "no_confident_role_match"


def test_rewrite_unexpected_personas_marks_unresolved_when_no_confident_match():
    roles = ["Radiologist", "Surgical Lead"]
    stories = [
        {
            "id": "story_weak_role",
            "persona": "Billing Officer",
            "title": "Generic workflow",
            "story": "As a Billing Officer, I want to process items.",
            "selected_flow_refs": ["generic item flow"],
        }
    ]
    fixed, report = _rewrite_unexpected_personas(stories, roles)
    assert fixed[0]["persona"] == "Billing Officer"
    links = dict(fixed[0].get("links") or {})
    assert bool((links.get("persona_repair") or {}).get("needed")) is True
    assert int(report.get("unresolved_count") or 0) == 1
