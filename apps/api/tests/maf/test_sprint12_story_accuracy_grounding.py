from __future__ import annotations

from af.agents.business_analyst import _story_target_from_flows
from maf.runner import (
    BA_SOURCE_LLM,
    _ba_story_specificity_score,
    _ba_select_winner_with_tolerance,
    _build_prompt_flow_matrix,
    _rich_flow_journeys_from_capabilities,
    _slug_journey,
    _story_for_flow,
    _build_story_accuracy_report,
    _force_actor_consistency,
    _postprocess_ba_candidate,
    _preferred_personas_for_flow,
    _select_ba_candidate_semantic_first,
    _split_merged_flow_refs_into_standalone_stories,
)
from maf.state.contracts import RunState


def test_prompt_flow_matrix_includes_selected_and_custom_flows():
    matrix = _build_prompt_flow_matrix(
        [
            {
                "name": "Bio-Medical Asset and IoT Monitoring",
                "selected_flows": ["ventilator telemetry tracking"],
                "custom_flows": ["critical device failure alerts"],
                "integrations": ["Smart_Hospital_IoT_Gateway"],
                "edge_cases": "Battery less than 20 percent must alert Bio-Engineer.",
            }
        ]
    )
    assert "ventilator telemetry tracking" in matrix
    assert "critical device failure alerts" in matrix
    assert matrix["critical device failure alerts"]["capability_name"] == "Bio-Medical Asset and IoT Monitoring"
    assert matrix["critical device failure alerts"]["journey"] == "bio_medical_asset_and_iot_monitoring"


def test_slug_and_rich_flow_journeys_from_capabilities():
    assert _slug_journey("Advanced Triage and Trauma Flow") == "advanced_triage_and_trauma_flow"
    journeys = _rich_flow_journeys_from_capabilities(
        [
            {"name": "Advanced Triage and Trauma Flow", "selected_flows": ["mass casualty intake"]},
            {"name": "Advanced Triage and Trauma Flow", "custom_flows": ["triage re-assessment"]},
            {"name": "Donation and Endowment Management", "selected_flows": ["private donor tracking"]},
        ]
    )
    assert journeys == ["advanced_triage_and_trauma_flow", "donation_and_endowment_management"]


def test_story_for_flow_uses_flow_matrix_journey():
    matrix = _build_prompt_flow_matrix(
        [
            {
                "name": "Legal and Risk Governance",
                "selected_flows": ["incident report filing"],
            }
        ]
    )
    story = _story_for_flow(
        flow="incident report filing",
        flow_meta=matrix["incident report filing"],
        allowed_roles=["Hospital Legal Counsel", "QA Specialist"],
        domain="hospital",
    )
    assert story["journey"] == "legal_and_risk_governance"


def test_preferred_personas_for_specialized_flows():
    allowed = ["Triage Specialist", "Medical Bio-Engineer", "Dietician", "Insurance Liaison"]
    assert _preferred_personas_for_flow("mass casualty intake", allowed) == ["Triage Specialist"]
    assert _preferred_personas_for_flow("ventilator telemetry tracking", allowed) == ["Medical Bio-Engineer"]
    assert _preferred_personas_for_flow("patient meal plan creation", allowed) == ["Dietician"]
    assert _preferred_personas_for_flow("insurance claim verification", allowed) == ["Insurance Liaison"]


def test_force_actor_consistency_repairs_mismatched_role_mentions():
    story = {
        "persona": "Mental Health Counselor",
        "title": "Mental Health Counselor Nurse Schedule Appointment",
        "objective": "Enable nurses to schedule appointments accurately.",
        "story": "As a Mental Health Counselor, I want to schedule appointments, so that care quality improves.",
        "ac": [
            "Only users with the Nurse role can finalize appointment bookings.",
            "Only authorised Nurse roles can confirm appointment execution.",
        ],
    }
    fixed, repairs = _force_actor_consistency(story, ["Mental Health Counselor", "Nurse"])
    assert repairs > 0
    assert "Nurse role" not in " ".join(list(fixed.get("ac") or []))
    assert "Mental Health Counselor role" in " ".join(list(fixed.get("ac") or []))
    assert "Mental Health Counselor Nurse " not in str(fixed.get("title") or "")


def test_story_accuracy_report_flags_mismatch_and_generic_patterns():
    flow_matrix = _build_prompt_flow_matrix(
        [
            {
                "name": "Donation and Endowment Management",
                "selected_flows": ["private donor tracking"],
            }
        ]
    )
    stories = [
        {
            "id": "s1",
            "persona": "Anesthesiologist",
            "title": "Anesthesiologist Appointment Appointment",
            "story": "As a Anesthesiologist, I want to execute workflow steps, so that manage actions in transaction processing are completed.",
            "objective": "Enable nurses to schedule appointments.",
            "ac": ["Only users with the Nurse role can perform this action."],
            "selected_flow_refs": ["private donor tracking"],
            "capability_name": "Wrong Capability",
        }
    ]
    report = _build_story_accuracy_report(
        stories=stories,
        allowed_roles=["Anesthesiologist", "Donor Relations Manager", "Nurse"],
        flow_matrix=flow_matrix,
        depth="detailed",
        output_pack="full",
    )
    assert report["status"] == "fail"
    assert report["actor_conflict_count"] >= 1
    assert report["persona_flow_mismatch_count"] >= 1
    assert report["wrong_capability_ref_count"] >= 1
    assert report["generic_story_count"] >= 1
    assert int(report.get("invalid_flow_ref_count") or 0) == 0


def test_winner_selection_prefers_better_semantic_report():
    winner = _ba_select_winner_with_tolerance(
        native_score=0.95,
        af_score=0.96,
        threshold=0.05,
        hard_gate_errors=[],
        native_report={
            "actor_conflict_count": 0,
            "persona_flow_mismatch_count": 0,
            "missing_flow_ref_count": 0,
            "standalone_flow_coverage_ratio": 0.8,
        },
        af_report={
            "actor_conflict_count": 2,
            "persona_flow_mismatch_count": 3,
            "missing_flow_ref_count": 5,
            "standalone_flow_coverage_ratio": 0.2,
        },
    )
    assert winner == "native"


def test_postprocess_repairs_actor_and_injects_missing_flow_story():
    state = RunState(
        run_id="r1",
        session_id="s1",
        brief={"capabilities": []},
        allowed_roles=["Mental Health Counselor", "Donor Relations Manager", "Nurse"],
        rich_roles=["Mental Health Counselor", "Donor Relations Manager", "Nurse"],
        rich_capabilities=[
            {
                "name": "Donation and Endowment Management",
                "selected_flows": ["private donor tracking"],
                "integrations": ["Salesforce_Philanthropy_Cloud"],
            }
        ],
        depth="detailed",
        output_pack="full",
    )
    stories = [
        {
            "id": "story_1",
            "persona": "Mental Health Counselor",
            "title": "Mental Health Counselor Nurse Schedule Appointment",
            "story": "As a Mental Health Counselor, I want to schedule appointments.",
            "objective": "Enable Nurse to complete this workflow.",
            "journey": "appointment_management",
            "flow": ["Open", "Submit", "Close"],
            "ac": ["Only users with the Nurse role can perform this action."],
            "selected_flow_refs": [],
            "capability_name": "",
        }
    ]
    fixed, report = _postprocess_ba_candidate(stories=stories, state=state, source="af")
    assert report["actor_consistency_repairs"] >= 1
    assert report["injected_flow_story_count"] >= 1
    assert any(
        "private donor tracking" in [str(x).strip().lower() for x in list(s.get("selected_flow_refs") or [])]
        for s in fixed
    )


def test_flow_count_drives_af_target():
    target = _story_target_from_flows(
        required_flow_count=22,
        persona_count=13,
        max_stories=50,
        stories_per_flow=1,
    )
    assert target["target_min"] == 22
    assert target["target_recommended"] == 22
    assert target["target_final_generation_limit"] >= 22


def test_flow_multiplier_drives_af_target():
    target = _story_target_from_flows(
        required_flow_count=22,
        persona_count=13,
        max_stories=50,
        stories_per_flow=2,
    )
    assert target["target_recommended"] == 44
    assert target["target_final_generation_limit"] >= 44


def test_generic_story_is_not_high_specificity():
    story = {
        "title": "Medical Bio-Engineer Manage Identity And Access Management",
        "story": (
            "As a Medical Bio-Engineer, I want to manage identity and access management operations "
            "with validated inputs, so that teams can execute identity and access management tasks consistently."
        ),
        "flow": ["Open workspace", "Capture inputs", "Submit action"],
        "ac": [
            "All mandatory fields are validated.",
            "Only authorized users can execute action.",
            "Successful updates are logged.",
        ],
        "selected_flow_refs": [],
        "capability_name": "",
    }
    assert _ba_story_specificity_score(story) < 0.7


def test_af_wins_when_score_higher_and_no_hard_errors():
    src, stories, report, reason = _select_ba_candidate_semantic_first(
        af_stories=[{"id": "story_af"}],
        native_stories=[{"id": "story_native"}],
        af_report={
            "status": "fail",
            "actor_conflict_count": 0,
            "wrong_capability_ref_count": 0,
            "invalid_flow_ref_count": 0,
            "unexpected_persona_count": 0,
            "persona_flow_mismatch_count": 3,
            "missing_flow_ref_count": 0,
            "generic_story_count": 0,
        },
        native_report={
            "status": "fail",
            "actor_conflict_count": 0,
            "wrong_capability_ref_count": 0,
            "invalid_flow_ref_count": 0,
            "unexpected_persona_count": 0,
            "persona_flow_mismatch_count": 4,
            "missing_flow_ref_count": 20,
            "generic_story_count": 0,
        },
        af_score=0.8992,
        native_score=0.8492,
        quality_threshold=0.05,
    )
    assert src == BA_SOURCE_LLM
    assert stories[0]["id"] == "story_af"
    assert reason


def test_missing_flow_refs_force_accuracy_report_fail():
    flow_matrix = _build_prompt_flow_matrix(
        [
            {
                "name": "Nutrition",
                "selected_flows": ["patient meal plan creation"],
            }
        ]
    )
    report = _build_story_accuracy_report(
        stories=[
            {
                "id": "story_001",
                "persona": "Dietician",
                "title": "Dietician Meal Plan",
                "story": "As a Dietician, I want to create meal plans, so that patient nutrition is safe.",
                "journey": "patient_monitoring",
                "objective": "Create meal plan",
                "flow": ["Open plan", "Enter meals", "Submit"],
                "ac": ["Audit log is created."],
                "selected_flow_refs": [],
                "capability_name": "",
            }
        ],
        allowed_roles=["Dietician"],
        flow_matrix=flow_matrix,
        depth="detailed",
        output_pack="full",
    )
    assert report["status"] == "fail"
    assert report["missing_flow_ref_count"] > 0


def test_split_merged_flow_refs_creates_standalone_stories():
    flow_matrix = _build_prompt_flow_matrix(
        [
            {
                "name": "Bio-Medical Asset and IoT Monitoring",
                "selected_flows": ["ventilator telemetry tracking"],
                "custom_flows": ["critical device failure alerts"],
            }
        ]
    )
    stories = [
        {
            "id": "story_abc",
            "persona": "Medical Bio-Engineer",
            "selected_flow_refs": [
                "ventilator telemetry tracking",
                "critical device failure alerts",
            ],
            "capability_name": "Bio-Medical Asset and IoT Monitoring",
        }
    ]
    fixed, count = _split_merged_flow_refs_into_standalone_stories(
        stories,
        flow_matrix,
        ["Medical Bio-Engineer"],
        "hospital",
    )
    assert count == 1
    assert all(len(s.get("selected_flow_refs") or []) == 1 for s in fixed)
