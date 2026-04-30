# -*- coding: utf-8 -*-
from __future__ import annotations

from maf.agents.validator import validate_outputs


def _story_reason_codes(story_scores: list[dict], story_id: str) -> set[str]:
    for s in story_scores:
        if str(s.get("story_id") or "") == story_id:
            return {
                str(r.get("code") or "").strip()
                for r in list(s.get("reasons") or [])
                if str(r.get("code") or "").strip()
            }
    return set()


def test_persona_objective_role_drift_is_emitted() -> None:
    stories = [
        {
            "id": "story_admin_1",
            "title": "Hospital Admin views medical records",
            "story": "As a Hospital Admin, I want to view medical records for audit readiness.",
            "persona": "Hospital Admin",
            "journey": "records_governance",
            "objective": "Grant doctors comprehensive access to patient records quickly.",
            "business_value": "Ensures Doctor-facing access is complete and auditable.",
            "flow": ["Open audit workspace", "Search patient", "Review record history"],
            "ac": [
                "Access events are logged with actor id and UTC timestamp.",
                "Unauthorized actions return 403 with correlation id.",
                "Record view includes patient identity and source trace.",
            ],
            "selected_flow_refs": ["record access review"],
            "evidence_ids": ["ev-1"],
            "trace_hints": {"api_hints": ["/v1/medical-records"], "screen_hints": ["Records"], "entity_hints": ["MedicalRecord"]},
        }
    ]
    quality, _gaps = validate_outputs(
        stories=stories,
        domain="hospital",
        ontology_ref="hospital-v1",
        key_personas=["Hospital Admin", "Doctor", "Patient", "Receptionist", "Nurse"],
    )
    codes = _story_reason_codes(list(quality.get("story_scores") or []), "story_admin_1")
    assert "persona_objective_role_drift" in codes


def test_persona_flow_role_drift_is_emitted() -> None:
    stories = [
        {
            "id": "story_reception_1",
            "title": "Receptionist schedules appointments",
            "story": "As a Receptionist, I want to schedule appointments so that front desk manages visit traffic.",
            "persona": "Receptionist",
            "journey": "appointment_management",
            "objective": "Book slots accurately and quickly.",
            "flow": [
                "Receptionist opens scheduler.",
                "Nurse can search for patients by MRN.",
                "Nurse confirms booking and prints token.",
            ],
            "ac": [
                "Nurse confirms booking with slot validation and actor audit.",
                "Receptionist receives booking confirmation with appointment id.",
                "Unauthorized role actions are rejected with 403.",
            ],
            "selected_flow_refs": ["appointment booking"],
            "evidence_ids": ["ev-2"],
            "trace_hints": {"api_hints": ["/v1/appointments"], "screen_hints": ["Scheduler"], "entity_hints": ["Appointment"]},
        }
    ]
    quality, _gaps = validate_outputs(
        stories=stories,
        domain="hospital",
        ontology_ref="hospital-v1",
        key_personas=["Hospital Admin", "Doctor", "Patient", "Receptionist", "Nurse"],
    )
    codes = _story_reason_codes(list(quality.get("story_scores") or []), "story_reception_1")
    assert "persona_flow_role_drift" in codes


def test_persona_subject_domain_drift_is_emitted() -> None:
    stories = [
        {
            "id": "story_nurse_1",
            "title": "Nurse updates my personal and medical information",
            "story": "As a Nurse, I want to update my personal and medical information from the profile screen.",
            "persona": "Nurse",
            "journey": "profile_management",
            "objective": "Keep my personal profile details current.",
            "flow": [
                "Open profile settings.",
                "Edit my personal profile fields.",
                "Save updated medical information.",
            ],
            "ac": [
                "Profile update validates required fields before save.",
                "Profile update persists with audit entry and UTC timestamp.",
                "System shows success message with correlation id.",
            ],
            "selected_flow_refs": ["profile update"],
            "evidence_ids": ["ev-3"],
            "trace_hints": {"api_hints": ["/v1/patients/profile"], "screen_hints": ["Profile"], "entity_hints": ["Patient"]},
        }
    ]
    quality, _gaps = validate_outputs(
        stories=stories,
        domain="hospital",
        ontology_ref="hospital-v1",
        key_personas=["Hospital Admin", "Doctor", "Patient", "Receptionist", "Nurse"],
    )
    codes = _story_reason_codes(list(quality.get("story_scores") or []), "story_nurse_1")
    assert "persona_subject_domain_drift" in codes

