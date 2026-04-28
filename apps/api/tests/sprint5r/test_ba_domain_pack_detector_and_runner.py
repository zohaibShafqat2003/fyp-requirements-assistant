from __future__ import annotations

import asyncio

from dda.detector import detect_domain, detect_domain_from_brief
from dda.factory import _make_generic_agent
from dda.models import BriefInput
from maf.agents.system_analyst import build_context_pack, canonicalize_journeys
from tests.sprint5c.test_ba_af_source_observability import _run_ba_scenario, _stories


def test_dda_detector_no_evidence_falls_back_to_generic():
    result = detect_domain_from_brief("lorem ipsum random terms without any domain signals")
    assert result.domain == "generic"


def test_detect_domain_returns_generic_pack_when_no_signals():
    brief = BriefInput(
        title="Ambiguous System",
        scope="Build a platform with broad workflows and no domain-specific terms.",
        constraints=["Operational consistency is required."],
        domain_hint=None,
        roles=["User"],
    )
    pack = detect_domain(brief)
    assert pack.domain_id == "generic"
    assert pack.ontology_ref == "generic-v1"


def test_runner_state_still_exposes_af_debug_summaries_after_refactor():
    af_contract = {"stories": _stories("af-r5"), "derived_nfrs": []}
    state = asyncio.run(_run_ba_scenario(af_mode="active", af_output=af_contract, af_ok=True))

    af_status = dict(state.get("ba_af_status") or {})
    assert isinstance(af_status.get("flow_coverage_summary"), dict)
    assert isinstance(af_status.get("story_grammar_summary"), dict)
    assert isinstance(af_status.get("story_semantic_repair_summary"), dict)
    assert isinstance(af_status.get("ba_af_duplicate_summary"), dict)
    assert isinstance(af_status.get("ba_af_flow_stability_summary"), dict)
    assert isinstance(af_status.get("ba_af_semantic_repair_summary"), dict)


def test_system_analyze_adds_surgery_journey_for_perioperative_scope():
    pack = build_context_pack(
        brief={
            "title": "Hospital Surgery Coordination",
            "scope": "Support operation theatre scheduling with pre-op checklist and post-op handoff.",
            "constraints": ["Perioperative safety and auditability are mandatory."],
            "capabilities": [
                {
                    "name": "Surgery and Inpatient Care",
                    "selected_flows": [
                        "operation theatre scheduling",
                        "pre-op checklist completion",
                        "post-op monitoring handoff",
                    ],
                }
            ],
        },
        domain_pack={"domain": "hospital"},
        agent_kit=None,
        rag_hits=[],
        rag_manifest_hash=None,
    )
    journeys = set(pack.get("core_journeys") or [])
    assert "surgery_and_inpatient_care" in journeys


def test_system_analyze_hospital_core_journeys_include_surgery_in_deterministic_expansion():
    pack = build_context_pack(
        brief={
            "title": "Hospital Management Baseline",
            "scope": "Design a complete hospital management system for a large urban hospital.",
            "constraints": ["Role-based access and auditability are mandatory."],
            "capabilities": [
                {
                    "name": "Appointments and OPD",
                    "selected_flows": ["doctor schedule setup", "reschedule appointment"],
                },
                {
                    "name": "Diagnostics and Lab",
                    "selected_flows": ["lab test ordering", "result entry"],
                },
            ],
        },
        domain_pack={"domain": "hospital"},
        agent_kit=None,
        rag_hits=[],
        rag_manifest_hash=None,
    )
    journeys = set(pack.get("core_journeys") or [])
    assert "surgery_and_inpatient_care" in journeys


def test_system_analyst_inpatient_synonyms_map_to_new_canonical_journeys():
    journeys = set(
        canonicalize_journeys(
            [
                "admission_approval",
                "bed_allocation",
                "ward_transfer",
                "discharge_processing",
            ]
        )
    )
    assert "patient_onboarding" in journeys
    assert "surgery_and_inpatient_care" in journeys
    assert "patient_monitoring" not in journeys


def test_system_analyst_inpatient_aliases_map_to_new_canonical_journeys():
    journeys = set(
        canonicalize_journeys(
            [
                "bed_assignment",
                "ward_handoff",
                "discharge_readiness_review",
                "admission_intake_approval",
            ]
        )
    )
    assert "patient_onboarding" in journeys
    assert "surgery_and_inpatient_care" in journeys
    assert "patient_monitoring" not in journeys


def test_hospital_generic_agent_uses_functional_role_goals():
    agent = _make_generic_agent("hospital", "Front Desk Coordinator")
    goals_blob = " ".join(str(x) for x in list(agent.goals or [])).lower()
    assert "fulfil front desk coordinator responsibilities" not in goals_blob
    assert "register" in goals_blob or "walk-in" in goals_blob
