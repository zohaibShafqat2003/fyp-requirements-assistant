from __future__ import annotations

from af.agents.business_analyst import (
    _polish_af_story,
    _preferred_persona_for_flow,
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
    fixed, changed = _sanitize_story_title(story, ["Doctor", "Receptionist", "Patient"])
    assert changed is True
    assert fixed["title"] == "Doctor Set Up Schedules"


def test_sanitize_story_title_removes_extra_persona_tokens():
    story = {
        "persona": "Receptionist",
        "journey": "appointment_management",
        "selected_flow_refs": ["cancel appointment"],
        "title": "Receptionist Doctor Cancel Appointment",
    }
    fixed, changed = _sanitize_story_title(story, ["Doctor", "Receptionist"])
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


def test_story_from_capability_uses_flow_based_persona_selection():
    cap = {
        "cap_name": "Billing and Insurance",
        "flows": ["invoice generation", "payment receipt generation"],
        "journey_id": "transaction_processing",
    }
    story = _story_from_capability(cap, ["Patient", "Billing Officer", "Hospital Admin"])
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
    fixed, summary = _polish_af_story(story, allowed_personas=["Doctor", "Hospital Admin", "Receptionist"])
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
    fixed, _summary = _polish_af_story(story, allowed_personas=["Billing Officer", "Patient"])
    low_story = str(fixed.get("story") or "").lower()
    low_objective = str(fixed.get("objective") or "").lower()
    assert "i want to perform " not in low_story
    assert "generate invoice" not in low_story
    assert "generate an invoice" in low_story
    assert "perform invoice generation" not in low_objective
