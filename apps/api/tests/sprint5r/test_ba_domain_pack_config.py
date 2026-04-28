from __future__ import annotations

from af.agents.ba_domain_config import (
    canonical_ba_domain,
    get_flow_allowed_personas,
    get_flow_forbidden_personas,
    get_flow_journey_override,
    get_flow_persona_rule,
    get_flow_preferred_personas,
    get_flow_rewrite,
    get_journey_persona_map,
    get_must_be_standalone_flows,
    get_trace_defaults,
)


def test_domain_aliases_and_unknowns_canonicalize_to_expected_ids():
    assert canonical_ba_domain("education") == "school"
    assert canonical_ba_domain("Finance Platform") == "finance"
    assert canonical_ba_domain("Hospital Management") == "hospital"
    assert canonical_ba_domain("unknown") == "generic"
    assert canonical_ba_domain("nonsense-domain") == "generic"


def test_hospital_flow_rewrite_is_served_from_domain_pack():
    rewrite = get_flow_rewrite("hospital", "invoice generation")
    assert rewrite is not None
    action, obj, _value = rewrite
    assert action == "generate an invoice"
    assert obj == "Invoice"


def test_domain_maps_exist_for_supported_non_hospital_domains():
    assert "account_management" in get_journey_persona_map("finance")
    assert "checkout" in get_journey_persona_map("ecommerce")
    assert "admissions" in get_journey_persona_map("school")


def test_patient_portal_flow_override_uses_hospital_pack():
    assert get_flow_journey_override("hospital", "view prescriptions") == "prescription_management"
    assert get_flow_journey_override("hospital", "download invoices") == "transaction_processing"


def test_front_desk_flow_override_and_aliases_use_patient_onboarding():
    assert get_flow_journey_override("hospital", "guardian and emergency contact capture") == "patient_onboarding"
    assert get_flow_journey_override("hospital", "capture guardian and emergency contacts") == "patient_onboarding"
    assert get_flow_journey_override("hospital", "returning patient lookup") == "patient_onboarding"
    assert get_flow_journey_override("hospital", "lookup returning patients") == "patient_onboarding"
    assert get_flow_journey_override("hospital", "walk in patient handling") == "patient_onboarding"
    assert get_flow_journey_override("hospital", "bed allocation") == "patient_onboarding"
    assert get_flow_journey_override("hospital", "update demographic information") == "patient_onboarding"


def test_generic_trace_defaults_do_not_contain_hospital_paths():
    defaults = get_trace_defaults("generic", "custom_ops")
    assert defaults == {}


def test_hospital_variant_flow_rewrites_are_served_from_domain_pack():
    assert get_flow_rewrite("hospital", "consultant round notes")[0] == "record consultant round notes"
    assert get_flow_rewrite("hospital", "pre-op checklist completion")[0] == "complete pre-op checklists"
    assert get_flow_rewrite("hospital", "post-op monitoring handoff")[0] == "handoff post-op monitoring"
    assert get_flow_rewrite("hospital", "discharge bill clearance")[0] == "clear discharge bills"


def test_hospital_variant_flow_journey_overrides_are_served_from_domain_pack():
    assert get_flow_journey_override("hospital", "consultant round notes") == "surgery_and_inpatient_care"
    assert get_flow_journey_override("hospital", "manages users") == "audit_and_compliance"
    assert get_flow_journey_override("hospital", "consent tracking") == "audit_and_compliance"
    assert get_flow_journey_override("hospital", "post op monitoring handoff") == "surgery_and_inpatient_care"
    assert get_flow_journey_override("hospital", "department and user administration") == "audit_and_compliance"
    assert get_flow_journey_override("hospital", "view medical records") == "record_management"
    assert get_flow_journey_override("hospital", "clinical note access by authorized roles") == "clinical_recording"


def test_hospital_variant_flow_persona_policies_are_served_from_domain_pack():
    assert get_flow_preferred_personas("hospital", "consultant round notes") == ["Doctor"]
    assert get_flow_preferred_personas("hospital", "new patient registration") == ["Receptionist"]
    assert get_flow_preferred_personas("hospital", "dispense history") == ["Pharmacist"]
    assert "Patient" in get_flow_forbidden_personas("hospital", "consultant round notes")
    assert "Doctor" in get_flow_forbidden_personas("hospital", "dispense history")


def test_hospital_flow_persona_rules_and_allowed_personas_are_available():
    rule = get_flow_persona_rule("hospital", "triage prioritization")
    assert rule.get("preferred") == "Nurse"
    assert "Doctor" in list(rule.get("allowed") or [])
    assert "Patient" in list(rule.get("forbidden") or [])
    assert get_flow_allowed_personas("hospital", "emergency intake") == ["Receptionist", "Nurse"]


def test_hospital_journey_persona_map_is_tightened_for_operational_ownership():
    mapping = get_journey_persona_map("hospital")
    assert "Patient" not in list(mapping.get("patient_onboarding") or [])
    assert "Hospital Admin" not in list(mapping.get("surgery_and_inpatient_care") or [])
    assert "Patient" not in list(mapping.get("record_management") or [])


def test_bed_allocation_no_longer_forbids_receptionist():
    forbidden = get_flow_forbidden_personas("hospital", "bed allocation")
    assert "Patient" in forbidden
    assert "Receptionist" not in forbidden


def test_hospital_must_be_standalone_flows_include_sprint5_closure_set():
    must = get_must_be_standalone_flows("hospital")
    assert "walk-in patient handling" in must
    assert "reschedule appointment" in must
    assert "pre-op checklist completion" in must
    assert "post-op monitoring handoff" in must
    assert "triage prioritization" in must
    assert "admission approval" in must
    assert "insurance claim tagging" in must


def test_generic_domain_does_not_inherit_hospital_flow_policies():
    assert get_flow_rewrite("generic", "consultant round notes") is None
    assert get_flow_journey_override("generic", "consultant round notes") is None
    assert get_flow_preferred_personas("generic", "consultant round notes") == []
    assert get_flow_forbidden_personas("generic", "consultant round notes") == set()
