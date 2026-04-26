from __future__ import annotations

from af.agents.business_analyst import (
    _align_story_role_language,
    _build_required_flow_catalog,
    _collapse_duplicate_stories,
    _complete_missing_flows_with_repair_stories,
    _flow_coverage_summary,
    _repair_actor_object_placeholders,
    _repair_story_semantics_all_fields,
    _realize_flow_phrase,
    _story_from_capability,
)


def test_realize_flow_phrase_hospital_examples():
    lab = _realize_flow_phrase("lab test ordering", "Doctor", "lab_management", domain="hospital")
    assert lab["action_phrase"] == "order lab tests"

    sched = _realize_flow_phrase("doctor schedule setup", "Doctor", "appointment_management", domain="hospital")
    assert sched["action_phrase"] == "set up doctor schedules"

    invoice = _realize_flow_phrase("invoice generation", "Billing Officer", "transaction_processing", domain="hospital")
    assert invoice["action_phrase"] == "generate an invoice"

    prescription = _realize_flow_phrase("prescription generation", "Doctor", "prescription_management", domain="hospital")
    assert prescription["action_phrase"] == "generate a prescription"

    queue = _realize_flow_phrase("token and queue management", "Receptionist", "appointment_management", domain="hospital")
    assert queue["action_phrase"] == "manage appointment tokens and queue order"


def test_realize_flow_phrase_for_view_verb_is_not_perform_prefixed():
    view = _realize_flow_phrase("view appointments", "Patient", "appointment_management", domain="hospital")
    assert view["action_phrase"] == "view appointments"


def test_repair_actor_object_placeholders_preserves_patient_objects():
    story = {
        "persona": "Receptionist",
        "ac": [
            "A unique Receptionist ID is generated at onboarding.",
            "Registration is validated against Nurse data before completion.",
            "Critical checks prevent Doctor harm during intake.",
            "Receptionist can cancel appointments with a reason code.",
        ],
    }
    fixed, repairs = _repair_actor_object_placeholders(story, domain="hospital")
    assert repairs > 0
    joined = " ".join(list(fixed.get("ac") or [])).lower()
    assert "patient id" in joined
    assert "patient data" in joined
    assert "patient harm" in joined
    assert "receptionist can cancel appointments" in joined


def test_repair_story_semantics_all_fields_rewrites_actor_language_and_preserves_objects():
    story = {
        "persona": "Nurse",
        "story": "As a Doctor, I want to update vitals, so that patient data remains accurate.",
        "objective": "Allow Doctor to update patient records quickly.",
        "ac": [
            "Audit log captures Doctor's access to clinical records.",
            "Only Doctor can submit this update.",
        ],
        "business_value": "Doctor actions are auditable while patient data remains protected.",
        "preconditions": ["Doctor is authenticated."],
        "postconditions": ["Doctor action is logged."],
    }
    fixed, summary = _repair_story_semantics_all_fields(
        story,
        allowed_personas=["Nurse", "Doctor", "Hospital Admin"],
        domain="hospital",
    )
    assert summary["story_repairs"] >= 1
    assert summary["objective_repairs"] >= 1
    assert summary["ac_repairs"] >= 1
    assert "As a Nurse" in str(fixed["story"])
    assert "Allow Nurse to" in str(fixed["objective"])
    assert all("Doctor's access" not in str(x) for x in list(fixed["ac"]))
    assert "patient data" in str(fixed["business_value"]).lower()


def test_story_from_capability_uses_realized_flow_phrase():
    story = _story_from_capability(
        {
            "cap_name": "Diagnostics and Lab",
            "journey_id": "lab_management",
            "flows": ["lab test ordering"],
        },
        ["Doctor", "Lab Technician", "Patient"],
    )
    assert "i want to order lab tests" in str(story["story"]).lower()
    assert "i want to lab test ordering" not in str(story["story"]).lower()


def test_align_story_role_language_rewrites_conflicting_mentions():
    story = {
        "persona": "Receptionist",
        "objective": "Enable Nurse to cancel appointments quickly.",
        "ac": [
            "Nurse validates cancellation reason before submission.",
            "Only Receptionist role can cancel the appointment.",
        ],
        "preconditions": ["Nurse is authenticated."],
        "postconditions": ["Nurse cancellation action is logged."],
        "tags": ["appointment", "Nurse"],
    }
    fixed, repairs = _align_story_role_language(story, ["Receptionist", "Nurse", "Doctor"])
    assert repairs > 0
    assert "Nurse" not in str(fixed["objective"])
    assert all("Nurse" not in str(x) for x in list(fixed["ac"]))
    assert all("Nurse" not in str(x) for x in list(fixed["preconditions"]))
    assert all("Nurse" not in str(x) for x in list(fixed["postconditions"]))
    assert "nurse" not in [str(t).lower() for t in list(fixed["tags"])]
    assert "receptionist" in [str(t).lower() for t in list(fixed["tags"])]


def test_flow_coverage_completion_adds_missing_flow_repair_story():
    required_flows = [
        {
            "flow": "lab test ordering",
            "flow_norm": "lab test ordering",
            "capability_name": "Diagnostics and Lab",
            "journey": "lab_management",
            "priority": "normal",
        },
        {
            "flow": "sample collection tracking",
            "flow_norm": "sample collection tracking",
            "capability_name": "Diagnostics and Lab",
            "journey": "lab_management",
            "priority": "critical",
        },
    ]
    stories = [
        {
            "id": "story_1",
            "journey": "lab_management",
            "persona": "Doctor",
            "title": "Doctor Order Lab Tests",
            "story": "As a Doctor, I want to order lab tests, so that diagnostics are queued.",
            "selected_flow_refs": ["lab test ordering"],
            "ac": ["Action is validated before completion with audit log timestamp."],
            "flow": ["Open diagnostics module", "Order test panel", "Confirm order"],
        }
    ]
    pre = _flow_coverage_summary(stories, required_flows)
    fixed, post, critical_repairs = _complete_missing_flows_with_repair_stories(
        stories=stories,
        required_flows=required_flows,
        allowed_personas=["Doctor", "Lab Technician", "Patient"],
        target_story_count=3,
        core_journeys=["lab_management"],
        context_pack={"domain": "hospital"},
    )
    assert pre["coverage_ratio"] < post["coverage_ratio"]
    assert post["coverage_ratio"] == 1.0
    assert post["standalone_coverage_ratio"] == 1.0
    assert post["repair_story_count"] >= 1
    assert critical_repairs >= 1
    repaired_story_texts = [str(s.get("story") or "").lower() for s in fixed[1:]]
    assert any("track sample collection status" in text for text in repaired_story_texts)


def test_flow_coverage_completion_merges_when_no_slot_available():
    required_flows = [
        {
            "flow": "invoice generation",
            "flow_norm": "invoice generation",
            "capability_name": "Billing and Insurance",
            "journey": "transaction_processing",
            "priority": "normal",
        },
        {
            "flow": "insurance claim tagging",
            "flow_norm": "insurance claim tagging",
            "capability_name": "Billing and Insurance",
            "journey": "transaction_processing",
            "priority": "normal",
        },
    ]
    stories = [
        {
            "id": "story_1",
            "journey": "transaction_processing",
            "persona": "Billing Officer",
            "title": "Billing Officer Generate Invoices",
            "story": "As a Billing Officer, I want to generate invoices, so that charges are reconciled.",
            "selected_flow_refs": ["invoice generation"],
            "ac": ["Invoice request is validated before posting with audit timestamp."],
            "flow": ["Open billing console", "Generate invoice", "Publish invoice"],
        }
    ]
    fixed, post, critical_repairs = _complete_missing_flows_with_repair_stories(
        stories=stories,
        required_flows=required_flows,
        allowed_personas=["Billing Officer", "Patient"],
        target_story_count=1,
        core_journeys=["transaction_processing"],
        context_pack={"domain": "hospital"},
    )
    assert post["repair_story_count"] == 0
    assert critical_repairs == 0
    assert "insurance claim tagging" in list(fixed[0].get("selected_flow_refs") or [])


def test_critical_flow_not_merged_when_no_slot_available():
    required_flows = [
        {
            "flow": "sample collection tracking",
            "flow_norm": "sample collection tracking",
            "capability_name": "Diagnostics and Lab",
            "journey": "lab_management",
            "priority": "critical",
        }
    ]
    stories = [
        {
            "id": "story_1",
            "journey": "lab_management",
            "persona": "Lab Technician",
            "title": "Lab Technician Process Lab Sample",
            "story": "As a Lab Technician, I want to process lab samples, so that diagnostics are completed.",
            "selected_flow_refs": ["result entry"],
            "ac": ["Result entry is validated with audit timestamp before release."],
            "flow": ["Open workbench", "Enter result", "Release report"],
        }
    ]
    fixed, post, critical_repairs = _complete_missing_flows_with_repair_stories(
        stories=stories,
        required_flows=required_flows,
        allowed_personas=["Lab Technician", "Doctor"],
        target_story_count=1,
        core_journeys=["lab_management"],
        context_pack={"domain": "hospital"},
    )
    assert post["repair_story_count"] >= 1
    assert critical_repairs >= 1
    assert any(
        "sample collection tracking" in list(s.get("selected_flow_refs") or [])
        for s in fixed
    )
    coverage = list(post.get("coverage_by_flow") or [])
    assert coverage and coverage[0].get("coverage_type") == "standalone_story"


def test_duplicate_invoice_stories_collapse_to_richer_single_story():
    stories = [
        {
            "id": "story_shell_1",
            "journey": "transaction_processing",
            "persona": "Billing Officer",
            "title": "Billing Officer Generate Invoice",
            "story": "As a Billing Officer, I want to generate an invoice, so that charges are billed accurately.",
            "selected_flow_refs": ["invoice generation"],
            "ac": ["Action is validated."],
            "trace_hints": {"api_hints": ["/billing/invoices/generate"]},
            "genericity_flags": ["repair_shell"],
            "specificity_score": 0.8,
        },
        {
            "id": "story_rich_1",
            "journey": "transaction_processing",
            "persona": "Billing Officer",
            "title": "Billing Officer Generate Invoice",
            "story": "As a Billing Officer, I want to generate an invoice, so that charges are billed accurately.",
            "selected_flow_refs": ["generate an invoice"],
            "ac": ["Validated charge aggregation.", "Audit trail captured.", "Insurance routing verified."],
            "trace_hints": {"api_hints": ["/invoices", "/billing/invoices/generate"]},
            "specificity_score": 1.0,
        },
    ]
    collapsed, summary = _collapse_duplicate_stories(stories)
    assert len(collapsed) == 1
    assert int(summary.get("duplicates_collapsed") or 0) == 1
    assert "invoice generation" in [
        str(x).lower() for x in list(collapsed[0].get("selected_flow_refs") or [])
    ] or "generate an invoice" in [
        str(x).lower() for x in list(collapsed[0].get("selected_flow_refs") or [])
    ]


def test_required_flow_catalog_maps_patient_portal_flows_to_canonical_journeys():
    required = _build_required_flow_catalog(
        [
            {
                "name": "Patient Portal and Notifications",
                "selected_flows": [
                    "view appointments",
                    "view prescriptions",
                    "view lab reports",
                    "download invoices",
                    "receive reminders and notifications",
                ],
            }
        ],
        [
            {"id": "appointment_management", "labels": ["appointments"], "flows": ["appointment booking"]},
            {"id": "prescription_management", "labels": ["prescriptions"], "flows": ["prescription generation"]},
            {"id": "lab_management", "labels": ["lab"], "flows": ["lab report viewing"]},
            {"id": "transaction_processing", "labels": ["billing"], "flows": ["invoice generation"]},
            {"id": "patient_monitoring", "labels": ["monitoring"], "flows": ["monitoring"]},
        ],
    )
    by_flow = {str(r.get("flow") or ""): str(r.get("journey") or "") for r in required}
    assert by_flow.get("view appointments") == "appointment_management"
    assert by_flow.get("view prescriptions") == "prescription_management"
    assert by_flow.get("view lab reports") == "lab_management"
    assert by_flow.get("download invoices") == "transaction_processing"
    assert by_flow.get("receive reminders and notifications") == "appointment_management"
