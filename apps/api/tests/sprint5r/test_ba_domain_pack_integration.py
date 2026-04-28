from __future__ import annotations

from pathlib import Path

from af.agents.business_analyst import (
    _build_required_flow_catalog,
    _realize_flow_phrase,
    _trace_defaults_for_journey,
)


def test_af_business_analyst_no_longer_imports_maf_journey_persona_map():
    src = Path("apps/api/af/agents/business_analyst.py").read_text(encoding="utf-8")
    assert "JOURNEY_PERSONA_MAP" not in src
    assert "ba_domain_config" in src


def test_realize_flow_phrase_uses_domain_pack_rewrites():
    invoice = _realize_flow_phrase("invoice generation", "Billing Officer", "transaction_processing", domain="hospital")
    assert invoice["action_phrase"] == "generate an invoice"

    prescription = _realize_flow_phrase("prescription generation", "Doctor", "prescription_management", domain="hospital")
    assert prescription["action_phrase"] == "generate a prescription"

    generic_invoice = _realize_flow_phrase("invoice generation", "Billing Officer", "transaction_processing", domain="generic")
    assert generic_invoice["action_phrase"] != "generate an invoice"


def test_required_flow_catalog_resolves_patient_portal_journeys_by_domain_override():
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
        ],
        domain="hospital",
    )
    by_flow = {str(r.get("flow") or ""): str(r.get("journey") or "") for r in required}
    assert by_flow["view appointments"] == "appointment_management"
    assert by_flow["view prescriptions"] == "prescription_management"
    assert by_flow["view lab reports"] == "lab_management"
    assert by_flow["download invoices"] == "transaction_processing"
    assert by_flow["receive reminders and notifications"] == "appointment_management"


def test_trace_defaults_generic_fallback_is_domain_agnostic():
    defaults = _trace_defaults_for_journey("custom_ops", domain="generic")
    assert defaults["api_hints"] == ["/custom-ops/list", "/custom-ops/{id}"]
    assert "Appointment Booking Screen" not in defaults["screen_hints"]

