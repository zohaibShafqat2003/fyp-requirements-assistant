from __future__ import annotations

import asyncio
import os
from typing import Any
from unittest.mock import AsyncMock, patch

from af.agents.base import AgentRunResult
from af.agents.business_analyst import StorySchema, StoriesBundle, run_business_analyst_agent_af
from maf.runner import _ba_compute_quality_breakdown


def required_journeys() -> list[str]:
    return [
        "appointment_management",
        "audit_and_compliance",
        "clinical_recording",
        "lab_management",
        "patient_monitoring",
        "patient_onboarding",
        "prescription_management",
        "record_management",
        "reporting_analytics",
        "transaction_processing",
    ]


def canonical_roles() -> list[str]:
    return [
        "Patient",
        "Doctor",
        "Nurse",
        "Receptionist",
        "Lab Technician",
        "Pharmacist",
        "Billing Officer",
        "Hospital Admin",
    ]


def weak_story_dicts() -> list[dict[str, Any]]:
    return [
        StorySchema(
            id="story_seed_1",
            title="Manage Appointment",
            story="As a Doctor, I want to update appointments, so that work continues.",
            journey="appointment_management",
            persona="Doctor",
            objective="Improve efficiency",
            flow=["Open page", "Submit"],
            ac=["Data is displayed"],
            tags=["generic"],
        ).model_dump(),
        StorySchema(
            id="story_seed_2",
            title="View Records",
            story="As a User, I want to view records, so that care improves.",
            journey="clinical_recording",
            persona="User",
            objective="Help users",
            flow=["Open record", "View"],
            ac=["Information is shown"],
            tags=["generic"],
        ).model_dump(),
    ]


def _weak_bundle() -> StoriesBundle:
    return StoriesBundle(stories=[StorySchema.model_validate(x) for x in weak_story_dicts()])


def rag_hits_fixture() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for idx, journey in enumerate(required_journeys(), start=1):
        persona = canonical_roles()[idx % len(canonical_roles())]
        evidence_id = f"US-C2-{3000 + idx}"
        rows.append(
            {
                "id": evidence_id,
                "evidence_id": evidence_id,
                "score": 0.9 - (idx * 0.01),
                "title": f"{journey.replace('_', ' ').title()} Evidence",
                "journey": journey,
                "persona": persona,
                "snippet": f"As a {persona}, I need {journey.replace('_', ' ')} controls with auditability.",
            }
        )
    return rows


def af_quality_breakdown(stories: list[dict[str, Any]], derived_nfrs: list[dict[str, Any]] | None = None) -> dict[str, float]:
    return _ba_compute_quality_breakdown(
        stories=list(stories or []),
        derived_nfrs=list(derived_nfrs or []),
        allowed_journeys=set(required_journeys()),
        allowed_personas=set(canonical_roles()),
    )


def run_af_output() -> dict[str, Any]:
    os.environ["AF_MOCK_MODE"] = "0"

    async def _fake_run_with_schema(**kwargs):
        return AgentRunResult(
            value=_weak_bundle(),
            usage={},
            raw_text=None,
            parse_errors=[],
        )

    async def _run():
        with patch("af.agents.business_analyst.run_with_schema", _fake_run_with_schema), patch(
            "af.agents.business_analyst.emit_trace", new=AsyncMock()
        ):
            result = await run_business_analyst_agent_af(
                db=object(),
                session_id="s-sprint5e",
                run_id="r-sprint5e",
                node_id="Business_Analyze",
                brief={
                    "title": "Hospital Management System Benchmark Edition - Role Governance Test",
                    "scope": "Design a complete hospital management system with strict role governance.",
                    "constraints": ["RBAC required", "Auditability required"],
                },
                context_pack={
                    "domain": "hospital",
                    "core_journeys": required_journeys(),
                    "key_personas": canonical_roles(),
                    "constraints": ["RBAC required", "Auditability required"],
                },
                domain_pack={"domain": "Hospital Management", "journey": "ipd"},
                agent_kit={"agents": [{"role": role} for role in canonical_roles()]},
                rag_hits=rag_hits_fixture(),
                rag_manifest_hash="4" * 64,
            )
            return dict(result.output or {})

    return asyncio.run(_run())
