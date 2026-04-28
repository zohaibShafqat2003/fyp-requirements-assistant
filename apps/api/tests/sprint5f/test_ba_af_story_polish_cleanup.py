from __future__ import annotations

from af.agents.business_analyst import (
    _polish_af_story,
    _preferred_persona_for_flow,
    _repair_story_shape_for_journey,
    _repair_generic_story,
    _sanitize_story_text_persona,
    _sanitize_story_title,
    _story_from_capability,
)


def test_sanitize_story_title_collapses_repetition():
    story = {
        "persona": "Doctor",
        "journey": "appointment_management",
        "selected_flow_refs": ["doctor schedule setup"],
        "title": "Doctor Schedule Doctor Schedule",
    }
    fixed, changed = _sanitize_story_title(story, ["Doctor", "Receptionist", "Patient"], domain="hospital")
    assert changed is True
    assert fixed["title"] == "Doctor Set Up Schedules"


def test_sanitize_story_title_removes_extra_persona_tokens():
    story = {
        "persona": "Receptionist",
        "journey": "appointment_management",
        "selected_flow_refs": ["cancel appointment"],
        "title": "Receptionist Doctor Cancel Appointment",
    }
    fixed, changed = _sanitize_story_title(story, ["Doctor", "Receptionist"], domain="hospital")
    assert changed is True
    assert fixed["title"].startswith("Receptionist ")
    assert "Doctor" not in fixed["title"].split(" ", 2)[1]


def test_sanitize_story_text_persona_alignment():
    story = {
        "persona": "Doctor",
        "story": "As a Nurse, I want to review records, so that care quality improves.",
    }
    fixed, changed = _sanitize_story_text_persona(story)
    assert changed is True
    assert fixed["story"].startswith("As a Doctor, I want to ")


def test_preferred_persona_for_flow_invoice_generation():
    persona = _preferred_persona_for_flow(
        flow_refs=["invoice generation"],
        allowed_personas=["Patient", "Billing Officer", "Hospital Admin"],
        journey="transaction_processing",
    )
    assert persona == "Billing Officer"


def test_preferred_persona_for_flow_lab_test_ordering():
    persona = _preferred_persona_for_flow(
        flow_refs=["lab test ordering"],
        allowed_personas=["Patient", "Doctor", "Lab Technician"],
        journey="lab_management",
    )
    assert persona == "Doctor"


def test_preferred_persona_for_flow_emergency_intake():
    persona = _preferred_persona_for_flow(
        flow_refs=["emergency intake"],
        allowed_personas=["Patient", "Receptionist", "Nurse"],
        journey="patient_onboarding",
    )
    assert persona in {"Receptionist", "Nurse"}


def test_preferred_persona_for_flow_doctor_schedule_not_patient():
    persona = _preferred_persona_for_flow(
        flow_refs=["doctor schedule setup"],
        allowed_personas=["Patient", "Doctor", "Hospital Admin", "Receptionist"],
        journey="appointment_management",
    )
    assert persona == "Doctor"


def test_repair_story_shape_keeps_existing_ac_and_appends_missing():
    story = {
        "journey": "appointment_management",
        "persona": "Receptionist",
        "title": "Receptionist Update Queue",
        "story": "As a Receptionist, I want to update queue order, so that waiting times are reduced.",
        "flow": ["Open queue", "Reorder token", "Save update"],
        "ac": [
            "Queue updates validate duplicate token numbers before submission.",
            "Queue update writes actor ID and UTC timestamp to audit log.",
        ],
        "selected_flow_refs": ["token and queue management"],
    }
    fixed = _repair_story_shape_for_journey(
        story,
        journey="appointment_management",
        persona="Receptionist",
        domain="hospital",
    )
    ac = list(fixed.get("ac") or [])
    assert len(ac) == 3
    assert ac[0] == "Queue updates validate duplicate token numbers before submission."
    assert ac[1] == "Queue update writes actor ID and UTC timestamp to audit log."


def test_repair_story_shape_uses_full_fallback_when_ac_is_empty():
    story = {
        "journey": "clinical_recording",
        "persona": "Doctor",
        "title": "Doctor Capture Clinical Notes",
        "story": "As a Doctor, I want to capture clinical notes, so that records stay complete.",
        "flow": ["Open encounter", "Enter findings", "Save note"],
        "ac": [],
        "selected_flow_refs": ["doctor consultation record"],
    }
    fixed = _repair_story_shape_for_journey(
        story,
        journey="clinical_recording",
        persona="Doctor",
        domain="hospital",
    )
    ac = list(fixed.get("ac") or [])
    assert len(ac) == 3
    assert "Role-based access is enforced" in ac[1]


def test_story_from_capability_uses_flow_based_persona_selection():
    cap = {
        "cap_name": "Billing and Insurance",
        "flows": ["invoice generation", "payment receipt generation"],
        "journey_id": "transaction_processing",
    }
    story = _story_from_capability(cap, ["Patient", "Billing Officer", "Hospital Admin"], domain="hospital")
    assert story["persona"] == "Billing Officer"
    assert story["title"].startswith("Billing Officer ")


def test_generic_value_repair_is_unconditional():
    story = {
        "persona": "Hospital Admin",
        "journey": "reporting_analytics",
        "primary_action": "review",
        "business_value": "operations stay reliable",
        "selected_flow_refs": [],
        "capability_name": "",
    }
    fixed = _repair_generic_story(story)
    assert fixed["business_value"] != "operations stay reliable"
    assert "operations stay reliable" not in fixed["business_value"].lower()


def test_polish_af_story_summary_tracks_repairs():
    story = {
        "persona": "Doctor",
        "journey": "appointment_management",
        "title": "Doctor Schedule Doctor Schedule",
        "story": "As a Nurse, I want to doctor schedule setup, so that operations stay reliable.",
        "business_value": "operations stay reliable",
        "selected_flow_refs": ["doctor schedule setup"],
        "capability_name": "Appointments and OPD",
    }
    fixed, summary = _polish_af_story(
        story,
        allowed_personas=["Doctor", "Hospital Admin", "Receptionist"],
        domain="hospital",
    )
    assert summary["titles_repaired"] == 1
    assert summary["business_values_repaired"] == 1
    assert summary["story_texts_repaired"] == 1
    assert fixed["title"] == "Doctor Set Up Schedules"
    assert fixed["story"].startswith("As a Doctor, I want to ")


def test_polish_removes_perform_and_article_less_generation():
    story = {
        "persona": "Billing Officer",
        "journey": "transaction_processing",
        "title": "Billing Officer Generate Invoice",
        "story": "As a Billing Officer, I want to perform invoice generation, so that billing is correct.",
        "objective": "Enable Billing Officer to perform invoice generation.",
        "selected_flow_refs": ["invoice generation"],
        "business_value": "charges are billed accurately",
    }
    fixed, _summary = _polish_af_story(
        story,
        allowed_personas=["Billing Officer", "Patient"],
        domain="hospital",
    )
    low_story = str(fixed.get("story") or "").lower()
    low_objective = str(fixed.get("objective") or "").lower()
    assert "i want to perform " not in low_story
    assert "generate invoice" not in low_story
    assert "generate an invoice" in low_story
    assert "perform invoice generation" not in low_objective


def test_sanitize_story_title_fixes_prescription_repetition():
    story = {
        "persona": "Doctor",
        "journey": "prescription_management",
        "selected_flow_refs": ["prescription generation"],
        "title": "Doctor Prescription Prescription",
    }
    fixed, changed = _sanitize_story_title(story, ["Doctor", "Pharmacist"], domain="hospital")
    assert changed is True
    assert fixed["title"] == "Doctor Generate Prescription"


def test_polish_rewrites_pharmacist_prescription_write_to_dispensing():
    story = {
        "persona": "Pharmacist",
        "journey": "prescription_management",
        "title": "Pharmacist Generate Prescription",
        "story": "As a Pharmacist, I want to generate a prescription, so that medication can be issued.",
        "objective": "Enable Pharmacist to generate a prescription quickly.",
        "selected_flow_refs": ["prescription generation"],
        "business_value": "medication orders are issued accurately",
    }
    fixed, summary = _polish_af_story(
        story,
        allowed_personas=["Doctor", "Pharmacist", "Nurse"],
        governance_restricted_prescription_roles={"pharmacist"},
        domain="hospital",
    )
    low_story = str(fixed.get("story") or "").lower()
    refs = [str(x).lower() for x in list(fixed.get("selected_flow_refs") or [])]
    assert summary["governance_rewrites"] == 1
    assert "generate a prescription" not in low_story
    assert any(("dispens" in r) or ("verify prescription" in r) for r in refs)


def test_polish_repairs_malformed_receptionist_registration_ac():
    story = {
        "persona": "Receptionist",
        "journey": "patient_onboarding",
        "title": "Receptionist Register New Patient",
        "story": "As a Receptionist, I want to register a new patient, so that records are complete.",
        "objective": "Enable Receptionist to register new patients with validated data.",
        "selected_flow_refs": ["new patient registration"],
        "business_value": "new patient registration is completed accurately",
        "ac": [
            "The Receptionist role is required to the new Receptionist registration action."
        ],
    }
    fixed, _summary = _polish_af_story(
        story,
        allowed_personas=["Receptionist", "Nurse"],
        domain="hospital",
    )
    ac_blob = " ".join(str(x) for x in list(fixed.get("ac") or [])).lower()
    assert "required to perform the" in ac_blob
    assert "new patient registration action" in ac_blob


def test_polish_rewrites_patient_consultant_round_notes_to_doctor():
    story = {
        "persona": "Patient",
        "journey": "clinical_recording",
        "title": "Patient Consultant Round Notes",
        "story": "As a Patient, I want to manage consultant round notes, so that care teams stay informed.",
        "objective": "Enable Patient to update consultant round notes.",
        "selected_flow_refs": ["consultant round notes"],
        "business_value": "consultant decisions remain traceable",
    }
    fixed, summary = _polish_af_story(
        story,
        allowed_personas=["Patient", "Doctor", "Nurse"],
        domain="hospital",
    )
    assert summary["persona_policy_rewrites"] == 1
    assert fixed["persona"] == "Doctor"
    assert fixed["title"] == "Doctor Consultant Round Notes"
    assert fixed["story"].startswith("As a Doctor, I want to record consultant round notes")


def test_polish_rewrites_nurse_registration_to_receptionist():
    story = {
        "persona": "Nurse",
        "journey": "patient_onboarding",
        "title": "Nurse New Patient Registration",
        "story": "As a Nurse, I want to register new patients, so that records are created.",
        "objective": "Enable Nurse to register new patients.",
        "selected_flow_refs": ["new patient registration"],
        "business_value": "patient records are created accurately",
    }
    fixed, summary = _polish_af_story(
        story,
        allowed_personas=["Receptionist", "Nurse", "Patient"],
        domain="hospital",
    )
    assert summary["persona_policy_rewrites"] == 1
    assert fixed["persona"] == "Receptionist"
    assert fixed["title"].startswith("Receptionist ")
    assert fixed["story"].startswith("As a Receptionist, I want to register new patients")


def test_polish_resolves_bed_allocation_ac_actor_conflict():
    story = {
        "persona": "Receptionist",
        "journey": "patient_monitoring",
        "title": "Receptionist Allocates Bed",
        "story": "As a Receptionist, I want to allocate beds, so that inpatient placement is managed.",
        "objective": "Enable Receptionist to allocate beds.",
        "selected_flow_refs": ["bed allocation"],
        "business_value": "patients are assigned safe inpatient capacity",
        "ac": ["Only users with the Hospital Admin role can perform bed allocation."],
    }
    fixed, summary = _polish_af_story(
        story,
        allowed_personas=["Receptionist", "Hospital Admin", "Nurse"],
        domain="hospital",
    )
    assert summary["persona_policy_rewrites"] == 0
    assert fixed["persona"] == "Receptionist"
    assert fixed["title"].startswith("Receptionist ")
    ac_blob = " ".join(str(x) for x in list(fixed.get("ac") or []))
    assert "Receptionist" in ac_blob
    assert "Hospital Admin" not in ac_blob


def test_polish_rewrites_doctor_dispense_history_to_pharmacist():
    story = {
        "persona": "Doctor",
        "journey": "prescription_management",
        "title": "Doctor Dispense History",
        "story": "As a Doctor, I want to review medication dispense history, so that prior dispensing remains traceable.",
        "objective": "Enable Doctor to review dispense history.",
        "selected_flow_refs": ["dispense history"],
        "business_value": "prior dispensing remains traceable",
    }
    fixed, summary = _polish_af_story(
        story,
        allowed_personas=["Doctor", "Pharmacist", "Nurse"],
        domain="hospital",
    )
    assert summary["persona_policy_rewrites"] == 1
    assert fixed["persona"] == "Pharmacist"
    assert fixed["title"] == "Pharmacist Dispense History"
    assert fixed["story"].startswith("As a Pharmacist, I want to review medication dispense history")
