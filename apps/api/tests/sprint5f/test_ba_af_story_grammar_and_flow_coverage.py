from __future__ import annotations

from af.agents.business_analyst import (
    _align_story_role_language,
    _coverage_target,
    _build_required_flow_catalog,
    _collapse_duplicate_stories,
    _complete_missing_flows_with_repair_stories,
    _drop_or_route_unstable_stories,
    _evaluate_af_final_hard_pass,
    _finalize_nfr_cleanup,
    _flow_coverage_summary,
    _normalize_primary_flow,
    _repair_actor_object_placeholders,
    _repair_surgery_story_if_generic,
    _rebind_story_journeys_from_flow_overrides,
    _repair_story_semantics_all_fields,
    _realize_flow_phrase,
    _route_nfr_stories,
    _story_from_capability,
    _terminal_af_cleanup,
)
from af.agents.ba_domain_config import get_must_be_standalone_flows
from maf.agents.business_analyst import separate_nfr_candidates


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

    preop = _realize_flow_phrase("pre-op checklist completion", "Nurse", "patient_monitoring", domain="hospital")
    assert preop["action_phrase"] == "complete pre-op checklists"

    handoff = _realize_flow_phrase("post-op monitoring handoff", "Nurse", "patient_monitoring", domain="hospital")
    assert handoff["action_phrase"] == "handoff post-op monitoring"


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
        domain="hospital",
    )
    assert "i want to order lab tests" in str(story["story"]).lower()
    assert "i want to lab test ordering" not in str(story["story"]).lower()


def test_must_be_standalone_flows_are_injected_even_if_not_in_required_flow_catalog():
    stories, coverage, _critical_created = _complete_missing_flows_with_repair_stories(
        stories=[],
        required_flows=[],
        allowed_personas=["Patient", "Doctor", "Nurse", "Receptionist", "Hospital Admin"],
        target_story_count=None,
        core_journeys=[
            "patient_onboarding",
            "appointment_management",
            "surgery_and_inpatient_care",
            "patient_monitoring",
        ],
        context_pack={"domain": "hospital"},
    )
    refs = {
        _normalize_primary_flow(str(ref or ""))
        for story in list(stories or [])
        for ref in list((story or {}).get("selected_flow_refs") or [])
        if str(ref or "").strip()
    }
    must_flows = {
        _normalize_primary_flow(str(flow or ""))
        for flow in list(get_must_be_standalone_flows("hospital"))
        if str(flow or "").strip()
    }
    assert must_flows.issubset(refs)
    assert float(coverage.get("standalone_coverage_ratio") or 0.0) >= 1.0


def test_rich_capabilities_skip_extraneous_must_standalone_injection():
    caps = [{"name": "Advanced Triage", "selected_flows": ["mass casualty intake"]}]
    stories, _, _ = _complete_missing_flows_with_repair_stories(
        stories=[],
        required_flows=[],
        allowed_personas=["Triage Specialist"],
        target_story_count=None,
        core_journeys=["advanced_triage"],
        context_pack={"domain": "hospital"},
        rich_capabilities=caps,
    )
    assert len(stories) == 0


def test_story_for_missing_persona_resolves_via_domain_flow_preferences():
    from maf.runner import _story_for_missing_persona

    caps = [
        {"name": "Advanced Triage", "selected_flows": ["mass casualty intake"]},
        {
            "name": "Donation and Endowment Management",
            "selected_flows": ["private donor tracking"],
        },
    ]
    st = _story_for_missing_persona(
        persona="Donor Relations Manager",
        capabilities=caps,
        allowed_roles=["Donor Relations Manager", "Triage Specialist"],
        domain="hospital",
    )
    assert st is not None
    assert st.get("selected_flow_refs") == ["private donor tracking"]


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


def test_flow_coverage_completion_creates_normal_repair_even_with_low_target_count():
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
    assert post["repair_story_count"] >= 1
    assert critical_repairs == 0
    coverage = {row["flow"]: row["coverage_type"] for row in list(post.get("coverage_by_flow") or [])}
    assert coverage["insurance claim tagging"] in {"standalone_story", "merged_reference"}
    assert any(
        list(s.get("selected_flow_refs") or []) == ["insurance claim tagging"]
        for s in fixed
    )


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


def test_secondary_dedup_collapses_same_persona_and_primary_flow_across_journeys():
    stories = [
        {
            "id": "story_j1",
            "journey": "appointment_management",
            "persona": "Receptionist",
            "title": "Receptionist Reschedule Appointment",
            "story": "As a Receptionist, I want to reschedule an appointment, so that timing stays accurate.",
            "selected_flow_refs": ["reschedule appointment"],
            "ac": ["Action is validated and audited."],
            "trace_hints": {"api_hints": ["/appointments/{id}/reschedule"]},
            "specificity_score": 1.0,
        },
        {
            "id": "story_j2",
            "journey": "patient_onboarding",
            "persona": "Receptionist",
            "title": "Receptionist Reschedule Appointment",
            "story": "As a Receptionist, I want to reschedule an appointment, so that queue order stays accurate.",
            "selected_flow_refs": ["reschedule an appointment"],
            "ac": ["Action is validated and audited.", "Queue updates are propagated."],
            "trace_hints": {"api_hints": ["/appointments/{id}/reschedule", "/appointments/queue"]},
            "specificity_score": 0.9,
        },
    ]
    collapsed, summary = _collapse_duplicate_stories(stories)
    assert len(collapsed) == 1
    assert int(summary.get("secondary_duplicates_collapsed") or 0) >= 1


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
            },
            {
                "name": "Patient Registration and Front Desk",
                "selected_flows": [
                    "guardian and emergency contact capture",
                    "returning patient lookup",
                    "walk-in patient handling",
                    "demographic update",
                ],
            },
        ],
        [
            {"id": "appointment_management", "labels": ["appointments"], "flows": ["appointment booking"]},
            {"id": "prescription_management", "labels": ["prescriptions"], "flows": ["prescription generation"]},
            {"id": "lab_management", "labels": ["lab"], "flows": ["lab report viewing"]},
            {"id": "transaction_processing", "labels": ["billing"], "flows": ["invoice generation"]},
            {"id": "patient_monitoring", "labels": ["monitoring"], "flows": ["monitoring"]},
            {"id": "patient_onboarding", "labels": ["front desk"], "flows": ["new patient registration"]},
        ],
        domain="hospital",
    )
    by_flow = {str(r.get("flow") or ""): str(r.get("journey") or "") for r in required}
    assert by_flow.get("view appointments") == "appointment_management"
    assert by_flow.get("view prescriptions") == "prescription_management"
    assert by_flow.get("view lab reports") == "lab_management"
    assert by_flow.get("download invoices") == "transaction_processing"
    assert by_flow.get("receive reminders and notifications") == "appointment_management"
    assert by_flow.get("guardian and emergency contact capture") == "patient_onboarding"
    assert by_flow.get("returning patient lookup") == "patient_onboarding"
    assert by_flow.get("walk-in patient handling") == "patient_onboarding"
    assert by_flow.get("demographic update") == "patient_onboarding"


def test_critical_merged_reference_is_promoted_to_standalone_story():
    required_flows = [
        {
            "flow": "walk-in patient handling",
            "flow_norm": "walk-in patient handling",
            "capability_name": "Patient Registration and Front Desk",
            "journey": "patient_onboarding",
            "priority": "critical",
        }
    ]
    stories = [
        {
            "id": "story_1",
            "journey": "patient_onboarding",
            "persona": "Receptionist",
            "title": "Receptionist Register Patients",
            "story": "As a Receptionist, I want to register patients, so that intake remains orderly.",
            "selected_flow_refs": ["walk-in patient handling", "returning patient lookup"],
            "ac": ["Receptionist action is validated before completion with audit timestamp."],
            "flow": ["Open intake", "Register patient", "Confirm registration"],
        }
    ]
    pre = _flow_coverage_summary(stories, required_flows, domain="hospital")
    assert pre["coverage_by_flow"][0]["coverage_type"] == "merged_reference"

    fixed, post, critical_repairs = _complete_missing_flows_with_repair_stories(
        stories=stories,
        required_flows=required_flows,
        allowed_personas=["Receptionist", "Nurse"],
        target_story_count=1,
        core_journeys=["patient_onboarding"],
        context_pack={"domain": "hospital"},
    )
    assert post["coverage_by_flow"][0]["coverage_type"] == "standalone_story"
    assert post["repair_story_count"] >= 1
    assert critical_repairs >= 1
    assert any(
        list(s.get("selected_flow_refs") or []) == ["walk-in patient handling"]
        for s in fixed
    )


def test_must_be_standalone_flow_is_promoted_even_when_not_critical():
    required_flows = [
        {
            "flow": "reschedule appointment",
            "flow_norm": "reschedule appointment",
            "capability_name": "Appointments and OPD",
            "journey": "appointment_management",
            "priority": "normal",
        }
    ]
    stories = [
        {
            "id": "story_1",
            "journey": "appointment_management",
            "persona": "Receptionist",
            "title": "Receptionist Manage Appointment Changes",
            "story": "As a Receptionist, I want to manage appointment changes, so that scheduling remains accurate.",
            "selected_flow_refs": ["appointment booking", "reschedule appointment"],
            "ac": ["Action is validated and logged."],
            "flow": ["Open queue", "Select patient", "Update booking"],
        }
    ]
    pre = _flow_coverage_summary(stories, required_flows, domain="hospital")
    assert pre["coverage_by_flow"][0]["coverage_type"] == "merged_reference"

    fixed, post, critical_repairs = _complete_missing_flows_with_repair_stories(
        stories=stories,
        required_flows=required_flows,
        allowed_personas=["Receptionist", "Doctor"],
        target_story_count=1,
        core_journeys=["appointment_management"],
        context_pack={"domain": "hospital"},
    )
    assert critical_repairs == 0
    assert post["repair_story_count"] >= 1
    assert post["coverage_by_flow"][0]["coverage_type"] == "standalone_story"
    assert any(list(s.get("selected_flow_refs") or []) == ["reschedule appointment"] for s in fixed)


def test_story_journey_is_rebound_from_flow_override():
    stories = [
        {
            "id": "story_1",
            "journey": "patient_monitoring",
            "persona": "Patient",
            "title": "Patient View Appointments",
            "story": "As a Patient, I want to view appointments, so that visits stay organized.",
            "selected_flow_refs": ["view appointments"],
            "ac": ["Appointment access is validated and logged with UTC timestamp."],
            "flow": ["Open portal", "View appointments", "Confirm details"],
        }
    ]
    fixed, rewrites = _rebind_story_journeys_from_flow_overrides(
        stories,
        allowed_personas=["Patient", "Receptionist", "Nurse"],
        domain="hospital",
    )
    assert rewrites == 1
    assert fixed[0]["journey"] == "appointment_management"


def test_nfr_variant_stories_are_separated_from_af_story_output():
    stories = [
        {
            "id": "story_response_time",
            "journey": "appointment_management",
            "persona": "Patient",
            "title": "Appointment Booking Response Time",
            "story": "As a Patient, I want to appointment booking response time.",
            "tags": ["performance"],
        },
        {
            "id": "story_redundancy",
            "journey": "lab_management",
            "persona": "Doctor",
            "title": "Critical Lab Result Notification Redundancy",
            "story": "As a Doctor, I want to critical lab result notification redundancy.",
            "tags": ["reliability"],
        },
        {
            "id": "story_scalability",
            "journey": "record_management",
            "persona": "Hospital Admin",
            "title": "Patient Record Search Scalability",
            "story": "As a Hospital Admin, I want to patient record search scalability.",
            "tags": ["scalability"],
        },
        {
            "id": "story_uptime",
            "journey": "reporting_analytics",
            "persona": "Hospital Admin",
            "title": "System Uptime Monitoring",
            "story": "As a Hospital Admin, I want to system uptime monitoring.",
            "tags": ["availability"],
        },
    ]

    clean, derived = separate_nfr_candidates(
        stories,
        allowed_journeys={
            "appointment_management",
            "lab_management",
            "record_management",
            "reporting_analytics",
        },
        constraints=[],
    )

    assert clean == []
    assert len(derived) == 4
    assert all("response time" not in str(s.get("story") or "").lower() for s in clean)


def test_hard_nfr_router_moves_nfr_dominant_story_to_derived_nfrs():
    stories = [
        {
            "id": "story_nfr_1",
            "journey": "appointment_management",
            "persona": "Patient",
            "title": "Appointment Booking Response Time",
            "story": "As a Patient, I want to appointment booking response time.",
            "objective": "Ensure booking response time stays below SLA.",
            "ac": ["P95 response time remains under 2s."],
        },
        {
            "id": "story_ops_1",
            "journey": "appointment_management",
            "persona": "Patient",
            "title": "Patient Schedule Appointment",
            "story": "As a Patient, I want to schedule an appointment, so that consultation is timely.",
            "objective": "Enable patients to schedule appointments.",
            "ac": ["Action is validated before completion with audit log."],
        },
    ]
    kept, routed, routed_count = _route_nfr_stories(stories)
    assert routed_count == 1
    assert len(routed) == 1
    assert len(kept) == 1
    assert kept[0]["id"] == "story_ops_1"


def test_unstable_story_gate_routes_nfr_like_malformed_story_and_drops_unrepaired_generic():
    stories = [
        {
            "id": "story_bad_nfr",
            "journey": "reporting_analytics",
            "persona": "Hospital Admin",
            "title": "System Uptime Monitoring",
            "story": "As a Hospital Admin, I want to system uptime monitoring.",
            "objective": "Track uptime and availability.",
            "ac": ["availability and redundancy targets are met"],
        },
        {
            "id": "story_bad_generic",
            "journey": "workflow",
            "persona": "Doctor",
            "title": "Doctor Operations",
            "story": "As a Doctor, I want to manage operations.",
            "objective": "Manage operations reliably.",
            "ac": ["operations stay reliable"],
        },
    ]
    kept, routed, dropped = _drop_or_route_unstable_stories(
        stories,
        allowed_personas=["Doctor", "Hospital Admin"],
        domain="hospital",
    )
    assert kept == []
    assert len(routed) == 1
    assert dropped == 1


def test_unstable_story_gate_repairs_recoverable_text_before_drop():
    stories = [
        {
            "id": "story_repairable_1",
            "journey": "transaction_processing",
            "persona": "Billing Officer",
            "title": "Billing Officer Generate Invoice",
            "story": "As a Billing Officer, I want to perform invoice generation, so that billing is accurate.",
            "objective": "Enable invoice processing.",
            "ac": ["Billing Officer action is validated before completion."],
            "selected_flow_refs": ["invoice generation"],
        }
    ]
    kept, routed, dropped = _drop_or_route_unstable_stories(
        stories,
        allowed_personas=["Billing Officer", "Patient"],
        domain="hospital",
    )
    assert len(kept) == 1
    assert routed == []
    assert dropped == 0


def test_unstable_story_drop_logs_id_and_title_when_unrecoverable(caplog):
    stories = [
        {
            "id": "story_drop_1",
            "journey": "clinical_recording",
            "persona": "Doctor",
            "title": "Doctor Capture Encounter",
            "story": "Review encounter data quickly.",
            "objective": "work is completed accurately with full audit traceability by staff.",
            "ac": [],
            "selected_flow_refs": ["doctor consultation record"],
        }
    ]
    drops: list[dict[str, str]] = []
    with caplog.at_level("WARNING", logger="af.agents.business_analyst"):
        kept, routed, dropped = _drop_or_route_unstable_stories(
            stories,
            allowed_personas=["Doctor", "Nurse"],
            domain="hospital",
            dropped_records=drops,
        )
    assert kept == []
    assert routed == []
    assert dropped == 1
    assert len(drops) == 1
    assert drops[0]["id"] == "story_drop_1"
    assert "title=Doctor Capture Encounter" in "\n".join(r.getMessage() for r in caplog.records)


def test_final_hard_pass_reports_explicit_af_reasons():
    hard = _evaluate_af_final_hard_pass(
        flow_stability_summary={"critical_missing": ["walk-in patient handling"]},
        story_polish_summary={"malformed_story_dropped_count": 1, "final_nfr_leak_count": 1},
        final_story_count=40,
        dropped_malformed_stories=[{"id": "story_1", "title": "Bad Story", "story": "..."},],
    )
    assert hard["passed"] is False
    assert "af_hard_gate_critical_missing" in list(hard.get("errors") or [])
    assert "af_hard_gate_nfr_leak" in list(hard.get("errors") or [])


def test_final_hard_pass_flags_malformed_only_when_rate_high_with_critical_gap():
    hard = _evaluate_af_final_hard_pass(
        flow_stability_summary={"critical_missing": ["walk-in patient handling"]},
        story_polish_summary={"malformed_story_dropped_count": 3, "final_nfr_leak_count": 0},
        final_story_count=20,
    )
    assert hard["passed"] is False
    assert "af_hard_gate_critical_missing" in list(hard.get("errors") or [])
    assert "af_hard_gate_malformed_drop" in list(hard.get("errors") or [])


def test_terminal_cleanup_is_idempotent_for_clean_story():
    required = [
        {
            "flow": "view appointments",
            "flow_norm": "view appointments",
            "journey": "appointment_management",
            "priority": "normal",
            "capability_name": "Patient Portal and Notifications",
        }
    ]
    stories = [
        {
            "id": "story_clean_1",
            "journey": "appointment_management",
            "persona": "Patient",
            "title": "Patient View Appointments",
            "story": "As a Patient, I want to view appointments, so that visits stay organized.",
            "selected_flow_refs": ["view appointments"],
            "ac": ["Appointments are visible to authorized patient role."],
            "flow": ["Open portal", "View appointments", "Confirm schedule"],
        }
    ]
    pass1 = _terminal_af_cleanup(
        stories=stories,
        derived_nfrs=[],
        story_polish_summary={},
        required_flows=required,
        flow_coverage_pre={"coverage_by_flow": []},
        flow_repair_story_count=0,
        allowed_personas=["Patient", "Receptionist"],
        core_journeys=["appointment_management"],
        context_pack={"domain": "hospital"},
        journey_catalog=[],
        af_constraints=[],
        governance_restricted_roles=set(),
        domain="hospital",
    )
    pass2 = _terminal_af_cleanup(
        stories=list(pass1.get("stories") or []),
        derived_nfrs=list(pass1.get("derived_nfrs") or []),
        story_polish_summary=dict(pass1.get("story_polish_summary") or {}),
        required_flows=required,
        flow_coverage_pre=dict(pass1.get("flow_coverage_post") or {}),
        flow_repair_story_count=int(pass1.get("flow_repair_story_count") or 0),
        allowed_personas=["Patient", "Receptionist"],
        core_journeys=["appointment_management"],
        context_pack={"domain": "hospital"},
        journey_catalog=[],
        af_constraints=[],
        governance_restricted_roles=set(),
        domain="hospital",
    )
    assert [s.get("id") for s in list(pass1.get("stories") or [])] == [s.get("id") for s in list(pass2.get("stories") or [])]
    assert int(dict(pass2.get("final_hard_pass") or {}).get("final_nfr_leak_count") or 0) == 0


def test_terminal_cleanup_routes_late_nfr_and_reports_zero_final_nfr_leak():
    required = [
        {
            "flow": "view appointments",
            "flow_norm": "view appointments",
            "journey": "appointment_management",
            "priority": "normal",
            "capability_name": "Patient Portal and Notifications",
        }
    ]
    stories = [
        {
            "id": "story_nfr_late_1",
            "journey": "appointment_management",
            "persona": "Patient",
            "title": "Appointment Booking Response Time",
            "story": "As a Patient, I want appointment booking response time, so that performance stays predictable.",
            "selected_flow_refs": ["view appointments"],
            "ac": ["P95 latency remains below 2 seconds."],
        },
        {
            "id": "story_ops_late_1",
            "journey": "appointment_management",
            "persona": "Patient",
            "title": "Patient View Appointments",
            "story": "As a Patient, I want to view appointments, so that visits stay organized.",
            "selected_flow_refs": ["view appointments"],
            "ac": ["Appointments are visible to authorized patient role."],
        },
    ]
    cleaned = _terminal_af_cleanup(
        stories=stories,
        derived_nfrs=[],
        story_polish_summary={},
        required_flows=required,
        flow_coverage_pre={"coverage_by_flow": []},
        flow_repair_story_count=0,
        allowed_personas=["Patient", "Receptionist"],
        core_journeys=["appointment_management"],
        context_pack={"domain": "hospital"},
        journey_catalog=[],
        af_constraints=[],
        governance_restricted_roles=set(),
        domain="hospital",
    )
    assert len(list(cleaned.get("derived_nfrs") or [])) >= 1
    assert int(dict(cleaned.get("story_polish_summary") or {}).get("final_nfr_leak_count") or 0) == 0


def test_terminal_cleanup_repairs_mixed_flow_story_into_coherent_outputs():
    required = [
        {
            "flow": "view appointments",
            "flow_norm": "view appointments",
            "journey": "appointment_management",
            "priority": "normal",
            "capability_name": "Patient Portal and Notifications",
        },
        {
            "flow": "view medical records",
            "flow_norm": "view medical records",
            "journey": "record_management",
            "priority": "normal",
            "capability_name": "Clinical Records",
        },
    ]
    stories = [
        {
            "id": "story_mixed_1",
            "journey": "appointment_management",
            "persona": "Patient",
            "title": "Patient View Appointments and Medical Records",
            "story": "As a Patient, I want to view appointments and view medical records, so that planning and history access are easier.",
            "selected_flow_refs": ["view appointments", "view medical records"],
            "ac": ["Action is validated before completion with audit log."],
        }
    ]
    cleaned = _terminal_af_cleanup(
        stories=stories,
        derived_nfrs=[],
        story_polish_summary={},
        required_flows=required,
        flow_coverage_pre={"coverage_by_flow": []},
        flow_repair_story_count=0,
        allowed_personas=["Patient", "Doctor", "Hospital Admin"],
        core_journeys=["appointment_management", "record_management"],
        context_pack={"domain": "hospital"},
        journey_catalog=[],
        af_constraints=[],
        governance_restricted_roles=set(),
        domain="hospital",
    )
    coherence = dict(cleaned.get("flow_coherence_summary") or {})
    assert int(coherence.get("repaired") or 0) >= 1
    assert all(len(list(s.get("selected_flow_refs") or [])) <= 1 for s in list(cleaned.get("stories") or []))


def test_final_nfr_cleanup_routes_remaining_nfr_and_leaves_zero_leakage():
    stories = [
        {
            "id": "story_nfr_final",
            "journey": "appointment_management",
            "persona": "Patient",
            "title": "Appointment Booking Response Time",
            "story": "As a Patient, I want to appointment booking response time.",
            "ac": ["P95 latency remains below 2 seconds."],
            "tags": ["performance"],
        },
        {
            "id": "story_ops_final",
            "journey": "appointment_management",
            "persona": "Patient",
            "title": "Patient Schedule Appointment",
            "story": "As a Patient, I want to schedule an appointment, so that consultation is timely.",
            "ac": ["Slot conflicts are blocked before confirmation."],
            "tags": ["appointment"],
        },
    ]
    clean, derived, routed_count, leak_count = _finalize_nfr_cleanup(
        stories=stories,
        derived_nfrs=[],
        allowed_journeys={"appointment_management"},
        constraints=[],
    )
    assert routed_count >= 1
    assert leak_count == 0
    assert len(clean) == 1
    assert clean[0]["id"] == "story_ops_final"
    assert len(derived) >= 1


def test_surgery_generic_story_is_rewritten_to_flow_specific_variant():
    story = {
        "id": "story_surgery_generic",
        "journey": "surgery_and_inpatient_care",
        "persona": "Lab Technician",
        "title": "Lab Technician Manage Surgery And Inpatient Care",
        "story": "As a Lab Technician, I want to manage surgery and inpatient care, so that operations stay reliable.",
        "objective": "Manage surgery and inpatient care operations reliably.",
        "selected_flow_refs": [],
        "flow": ["Open surgery workspace", "Manage operations", "Submit update"],
        "ac": ["Action is auditable."],
    }
    fixed, rewrites = _repair_surgery_story_if_generic(
        story,
        allowed_personas=["Doctor", "Nurse", "Hospital Admin"],
        domain="hospital",
    )
    assert rewrites == 1
    assert fixed["journey"] == "surgery_and_inpatient_care"
    assert list(fixed.get("selected_flow_refs") or [])
    assert "surgery and inpatient care operations" not in str(fixed.get("story") or "").lower()


def test_required_flow_catalog_maps_admin_and_surgery_variant_flows():
    required = _build_required_flow_catalog(
        [
            {
                "name": "Surgery and Inpatient Care",
                "selected_flows": [
                    "consultant round notes",
                    "operation theatre scheduling",
                    "pre-op checklist completion",
                    "post-op monitoring handoff",
                    "inpatient medication tracking",
                ],
            },
            {
                "name": "Administration, Privacy, and Audit",
                "selected_flows": ["manage users", "consent tracking", "audit logging"],
            },
        ],
        [
            {"id": "clinical_recording", "labels": ["clinical"], "flows": ["doctor consultation record"]},
            {"id": "patient_monitoring", "labels": ["monitoring"], "flows": ["patient monitoring"]},
            {"id": "surgery_and_inpatient_care", "labels": ["surgery"], "flows": ["operation theatre scheduling"]},
            {"id": "audit_and_compliance", "labels": ["admin"], "flows": ["audit logging"]},
            {"id": "reporting_analytics", "labels": ["reports"], "flows": ["dashboards"]},
        ],
        domain="hospital",
    )
    by_flow = {str(r.get("flow") or ""): str(r.get("journey") or "") for r in required}
    assert by_flow["consultant round notes"] == "surgery_and_inpatient_care"
    assert by_flow["operation theatre scheduling"] == "surgery_and_inpatient_care"
    assert by_flow["pre-op checklist completion"] == "surgery_and_inpatient_care"
    assert by_flow["post-op monitoring handoff"] == "surgery_and_inpatient_care"
    assert by_flow["inpatient medication tracking"] == "surgery_and_inpatient_care"
    assert by_flow["manage users"] == "audit_and_compliance"
    assert by_flow["consent tracking"] == "audit_and_compliance"
    assert by_flow["audit logging"] == "audit_and_compliance"


def test_surgery_inpatient_critical_flows_promote_to_standalone():
    required_flows = [
        {
            "flow": "pre-op checklist completion",
            "flow_norm": "pre-op checklist completion",
            "capability_name": "Surgery and Inpatient Care",
            "journey": "patient_monitoring",
            "priority": "critical",
        },
        {
            "flow": "post-op monitoring handoff",
            "flow_norm": "post-op monitoring handoff",
            "capability_name": "Surgery and Inpatient Care",
            "journey": "patient_monitoring",
            "priority": "critical",
        },
    ]
    stories = [
        {
            "id": "story_merged",
            "journey": "patient_monitoring",
            "persona": "Nurse",
            "title": "Nurse Surgery Coordination",
            "story": "As a Nurse, I want to coordinate inpatient surgery care, so that ward teams stay aligned.",
            "selected_flow_refs": ["pre-op checklist completion", "post-op monitoring handoff"],
            "ac": ["Care coordination is validated with audit timestamp."],
            "flow": ["Open ward board", "Review surgery tasks", "Confirm handoff"],
        }
    ]

    fixed, post, critical_repairs = _complete_missing_flows_with_repair_stories(
        stories=stories,
        required_flows=required_flows,
        allowed_personas=["Doctor", "Nurse", "Hospital Admin"],
        target_story_count=1,
        core_journeys=["patient_monitoring"],
        context_pack={"domain": "hospital"},
    )

    coverage = {row["flow"]: row["coverage_type"] for row in list(post.get("coverage_by_flow") or [])}
    assert coverage["pre-op checklist completion"] == "standalone_story"
    assert coverage["post-op monitoring handoff"] == "standalone_story"
    assert critical_repairs >= 2
    assert any(list(s.get("selected_flow_refs") or []) == ["pre-op checklist completion"] for s in fixed)
    assert any(list(s.get("selected_flow_refs") or []) == ["post-op monitoring handoff"] for s in fixed)


def test_coverage_target_uses_required_flows_when_soft_cap_missing():
    required_flows = [
        {"flow": "walk-in patient handling", "priority": "critical"},
        {"flow": "returning patient lookup", "priority": "critical"},
        {"flow": "critical result flagging", "priority": "critical"},
        {"flow": "consent tracking", "priority": "normal"},
        {"flow": "insurance claim tagging", "priority": "normal"},
    ]
    core_journeys = ["appointment_management", "audit_and_compliance", "patient_onboarding"]
    target = _coverage_target(required_flows, core_journeys, soft_cap=None)
    assert target["mode"] == "coverage_driven"
    assert target["target_min"] == 6
    assert target["target_recommended"] == 6
    assert target["target_soft_cap"] is None


def test_coverage_target_allows_coverage_override_when_soft_cap_below_min():
    required_flows = [
        {"flow": "walk-in patient handling", "priority": "critical"},
        {"flow": "returning patient lookup", "priority": "critical"},
        {"flow": "critical result flagging", "priority": "critical"},
        {"flow": "consent tracking", "priority": "normal"},
        {"flow": "insurance claim tagging", "priority": "normal"},
    ]
    core_journeys = ["appointment_management", "audit_and_compliance", "patient_onboarding"]
    target = _coverage_target(required_flows, core_journeys, soft_cap=2)
    assert target["target_min"] == 6
    assert target["target_soft_cap"] == 6
    assert target["trim_target"] == 6
