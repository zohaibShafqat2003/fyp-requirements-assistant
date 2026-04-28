from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from maf.agents.leaddev_agent import build_dev_plan


def test_leaddev_endpoint_authz_uses_canonical_allowed_roles():
    stories = [
        {
            "id": "US-1",
            "title": "Patient Onboarding: Admin - manage",
            "story": "As an Admin, I want to onboard patients.",
            "objective": "Allow onboarding",
            "journey": "patient_onboarding",
            "persona": "Admin",
            "ac": ["Only authorized roles can access this workflow."],
        }
    ]
    context_pack = {
        "domain": "hospital",
        "key_personas": ["Hospital Admin", "Receptionist", "Patient"],
    }

    plan = build_dev_plan(stories=stories, derived_nfrs=[], uiux_pack=None, context_pack=context_pack, domain_pack=None)
    endpoints = plan.get("api_endpoints") or []
    assert endpoints

    roles = {role for ep in endpoints for role in (ep.get("authz") or [])}
    assert "Admin" not in roles
    assert "Hospital Admin" in roles


def test_leaddev_does_not_inject_or_fallback_unallowed_authz_roles():
    stories = [
        {
            "id": "US-2",
            "title": "Appointment Management: Receptionist - review",
            "story": "As a Receptionist, I want to review appointments.",
            "objective": "Keep schedules accurate",
            "journey": "appointment_management",
            "persona": "Receptionist",
            "ac": ["Only authorized roles can access this workflow."],
        }
    ]
    context_pack = {
        "domain": "hospital",
        "key_personas": ["Patient", "Receptionist", "Billing Officer"],
    }

    plan = build_dev_plan(stories=stories, derived_nfrs=[], uiux_pack=None, context_pack=context_pack, domain_pack=None)
    endpoints = plan.get("api_endpoints") or []
    assert endpoints

    allowed = set(context_pack["key_personas"])
    all_roles = {role for ep in endpoints for role in (ep.get("authz") or [])}
    assert all_roles.issubset(allowed)
    assert "Compliance Officer" not in all_roles

    audit_verify = next(ep for ep in endpoints if ep.get("path") == "/audit-logs/verify")
    assert "Compliance Officer" not in (audit_verify.get("authz") or [])
    assert "Billing Officer" not in (audit_verify.get("authz") or [])
