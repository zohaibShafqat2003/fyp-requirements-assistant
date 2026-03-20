# -*- coding: utf-8 -*-
"""Tests for validator cross-checks and AF override guard.



Covers:

  1. cross_checks.check_empty_story_mapping

  2. cross_checks.check_over_broad_task_mapping

  3. cross_checks.check_role_catalogue_consistency

  4. validate_outputs integration with dev_plan / uiux_pack / key_personas

  5. AF output structural validation guard

"""

from __future__ import annotations



import pytest



from validate.cross_checks import (

    check_empty_story_mapping,

    check_over_broad_task_mapping,

    check_role_catalogue_consistency,

)

from maf.agents.validator import validate_outputs





# ─── Fixtures ────────────────────────────────────────────────────────────────



STORY_IDS = [f"story_{i:04d}" for i in range(1, 29)]



MINIMAL_STORIES = [

    {

        "id": f"story_{i:04d}",

        "title": f"Test Story {i}",

        "story": f"As a User, I want feature {i}, so that I get value.",

        "persona": "Admin" if i % 3 == 0 else ("Doctor" if i % 3 == 1 else "Clerk"),

        "journey": "test_journey",

        "ac": ["Given X, when Y, then Z."],

        "tags": [],

    }

    for i in range(1, 29)

]





DEV_PLAN_WITH_EMPTY_TASK = {

    "tasks": [

        {"id": "task_feature_patients", "title": "Patient Module", "category": "API", "story_ids": ["story_0001"]},

        {"id": "task_feature_system_settings", "title": "System Settings", "category": "API", "story_ids": []},

    ]

}



DEV_PLAN_WITH_BROAD_INFRA = {

    "tasks": [

        {"id": "task_db_setup", "title": "Database Setup", "category": "Infrastructure", "story_ids": STORY_IDS},

        {"id": "task_rbac_middleware", "title": "RBAC Middleware", "category": "Infrastructure", "story_ids": STORY_IDS},

        {"id": "task_feature_patients", "title": "Patient Module", "category": "API", "story_ids": ["story_0001", "story_0002"]},

    ]

}



DEV_PLAN_NON_INFRA_BROAD = {

    "tasks": [

        {"id": "task_tests", "title": "Unit Tests", "category": "Testing", "story_ids": STORY_IDS},

    ]

}



UIUX_PACK_WITH_COMPLIANCE_OFFICER = {

    "screens": [

        {"name": "Audit Log Viewer", "permissions_required": ["Admin", "Compliance Officer"]},

        {"name": "Patient Dashboard", "permissions_required": ["Patient"]},

    ],

}



UIUX_PACK_ALL_MATCHING = {

    "screens": [

        {"name": "Admin Dashboard", "permissions_required": ["Admin"]},

        {"name": "Patient Dashboard", "permissions_required": ["Patient"]},

    ],

}





# ─── Test check_empty_story_mapping ──────────────────────────────────────────



def test_empty_story_mapping_detects_empty():

    warnings = check_empty_story_mapping(DEV_PLAN_WITH_EMPTY_TASK)

    assert len(warnings) == 1

    assert "task_feature_system_settings" in warnings[0]

    assert "WARN" in warnings[0]





def test_empty_story_mapping_no_false_positive():

    plan = {"tasks": [{"id": "task_a", "story_ids": ["story_0001"]}]}

    warnings = check_empty_story_mapping(plan)

    assert warnings == []





def test_empty_story_mapping_none_plan():

    assert check_empty_story_mapping(None) == []





def test_empty_story_mapping_no_tasks():

    assert check_empty_story_mapping({"tasks": []}) == []





# ─── Test check_over_broad_task_mapping ──────────────────────────────────────



def test_broad_infra_tasks_detected():

    warnings = check_over_broad_task_mapping(DEV_PLAN_WITH_BROAD_INFRA, total_stories=28)

    # Should flag task_db_setup and task_rbac_middleware, NOT task_feature_patients

    assert len(warnings) == 2

    assert any("task_db_setup" in w for w in warnings)

    assert any("task_rbac_middleware" in w for w in warnings)

    # Should contain "infrastructure" keyword

    assert all("infrastructure" in w.lower() or "infra" in w.lower() for w in warnings)





def test_broad_non_infra_tasks_detected():

    warnings = check_over_broad_task_mapping(DEV_PLAN_NON_INFRA_BROAD, total_stories=28)

    assert len(warnings) == 1

    assert "task_tests" in warnings[0]

    assert "traceability" in warnings[0].lower()





def test_narrow_tasks_no_warning():

    plan = {"tasks": [{"id": "task_a", "category": "API", "story_ids": ["s1", "s2"]}]}

    warnings = check_over_broad_task_mapping(plan, total_stories=28)

    assert warnings == []





def test_broad_task_none_plan():

    assert check_over_broad_task_mapping(None, total_stories=28) == []





def test_broad_task_zero_stories():

    assert check_over_broad_task_mapping(DEV_PLAN_WITH_BROAD_INFRA, total_stories=0) == []





# ─── Test check_role_catalogue_consistency ───────────────────────────────────



def test_role_mismatch_detected():

    warnings = check_role_catalogue_consistency(

        UIUX_PACK_WITH_COMPLIANCE_OFFICER,

        story_personas={"admin", "doctor", "clerk", "patient"},

        key_personas=["Admin", "Doctor", "Clerk", "Patient"],

    )

    assert len(warnings) == 1

    assert "Compliance Officer" in warnings[0]

    assert "Audit Log Viewer" in warnings[0]

    assert "WARN" in warnings[0]





def test_role_match_no_warning():

    warnings = check_role_catalogue_consistency(

        UIUX_PACK_ALL_MATCHING,

        story_personas={"admin", "patient"},

        key_personas=["Admin", "Patient"],

    )

    assert warnings == []





def test_role_check_none_uiux():

    assert check_role_catalogue_consistency(None) == []





def test_role_check_no_catalogue():

    # Empty catalogue → no warnings (nothing to compare against)

    assert check_role_catalogue_consistency(UIUX_PACK_WITH_COMPLIANCE_OFFICER) == []





def test_role_check_wildcard_ignored():

    pack = {"screens": [{"name": "Login", "permissions_required": ["*"]}]}

    warnings = check_role_catalogue_consistency(

        pack,

        story_personas={"admin"},

        key_personas=["Admin"],

    )

    assert warnings == []





def test_role_check_ui_contracts_field():

    """Also checks top-level ui_contracts (legacy devplan format)."""

    pack = {

        "screens": [],

        "ui_contracts": [

            {"screen_name": "Audit Viewer", "permissions_required": ["Compliance Officer"]},

        ],

    }

    warnings = check_role_catalogue_consistency(

        pack,

        story_personas={"admin"},

        key_personas=["Admin"],

    )

    assert len(warnings) == 1

    assert "Compliance Officer" in warnings[0]





# ─── Test validate_outputs with cross-checks ─────────────────────────────────



def test_validate_outputs_includes_empty_story_warning():

    quality_report, _ = validate_outputs(

        stories=MINIMAL_STORIES,

        domain="hospital",

        ontology_ref="hospital-v1",

        dev_plan=DEV_PLAN_WITH_EMPTY_TASK,

    )

    recs = quality_report.get("recommendations", [])

    assert any("task_feature_system_settings" in r for r in recs), f"Expected empty story warning in: {recs}"





def test_validate_outputs_includes_broad_infra_warning():

    quality_report, _ = validate_outputs(

        stories=MINIMAL_STORIES,

        domain="hospital",

        ontology_ref="hospital-v1",

        dev_plan=DEV_PLAN_WITH_BROAD_INFRA,

    )

    recs = quality_report.get("recommendations", [])

    assert any("task_db_setup" in r for r in recs), f"Expected broad infra warning in: {recs}"





def test_validate_outputs_includes_role_mismatch_warning():

    quality_report, _ = validate_outputs(

        stories=MINIMAL_STORIES,

        domain="hospital",

        ontology_ref="hospital-v1",

        uiux_pack=UIUX_PACK_WITH_COMPLIANCE_OFFICER,

        key_personas=["Admin", "Doctor", "Clerk", "Patient"],

    )

    recs = quality_report.get("recommendations", [])

    assert any("Compliance Officer" in r for r in recs), f"Expected role mismatch warning in: {recs}"





def test_validate_outputs_no_cross_check_warnings_when_clean():

    """When dev_plan/uiux_pack are None, no cross-check warnings appear."""

    quality_report, _ = validate_outputs(

        stories=MINIMAL_STORIES,

        domain="hospital",

        ontology_ref="hospital-v1",

    )

    recs = quality_report.get("recommendations", [])

    cross_warns = [r for r in recs if r.startswith("WARN:")]

    assert cross_warns == [], f"Unexpected cross-check warnings: {cross_warns}"





# ─── Test AF override structural guard ───────────────────────────────────────



def test_af_guard_rejects_empty_quality_report():

    """Simulate what runner.py does: check that empty AF output is rejected."""

    af_qr = {}

    af_gr = {"NFR-AUD-001": ["some constraint"]}

    

    # Replicate the structural check from runner.py

    _qr_valid = isinstance(af_qr, dict) and "global_summary" in af_qr and "story_scores" in af_qr

    _gr_valid = isinstance(af_gr, dict) and "coverage" in af_gr and "dedupe" in af_gr

    

    assert not _qr_valid, "Empty quality_report should fail structural check"

    assert not _gr_valid, "NFR-keyed gap_report should fail structural check"





def test_af_guard_accepts_valid_output():

    """Valid native-format output should pass the structural check."""

    af_qr = {

        "story_scores": [],

        "global_summary": {"avg_invest": 4.5, "avg_iso": 3.8, "status": "pass", "thresholds_met": True},

        "ambiguity_findings": [],

        "recommendations": [],

    }

    af_gr = {

        "dedupe": {"merges": [], "clusters": []},

        "coverage": {"summary": {"journeys_covered": [], "journeys_missing": []}, "gaps": []},

    }

    

    _qr_valid = isinstance(af_qr, dict) and "global_summary" in af_qr and "story_scores" in af_qr

    _gr_valid = isinstance(af_gr, dict) and "coverage" in af_gr and "dedupe" in af_gr

    

    assert _qr_valid, "Valid quality_report should pass structural check"

    assert _gr_valid, "Valid gap_report should pass structural check"





def test_af_guard_rejects_partial_quality_report():

    """quality_report with only global_summary but no story_scores should be rejected."""

    af_qr = {"global_summary": {"avg_invest": 0, "avg_iso": 0}}

    _qr_valid = isinstance(af_qr, dict) and "global_summary" in af_qr and "story_scores" in af_qr

    assert not _qr_valid


def test_phase5_rag_grounding_emitted_and_low_coverage_fails():

    stories = [

        {

            "id": "story_1001",

            "title": "Patient onboarding",

            "story": "As a Clerk, I want to onboard a patient so that records are complete.",

            "persona": "Clerk",

            "journey": "registration",

            "ac": ["Fields are validated"],

            "tags": [],

            "grounding_status": "unverified",

            "evidence_ids": [],

        }

    ]

    uiux_pack = {

        "screens": [

            {

                "screen_id": "screen_registration",

                "name": "Registration",

                "permissions_required": ["Clerk"],

                "evidence_ids": [],

                "grounding_status": "unverified",

            }

        ]

    }

    dev_plan = {

        "api_endpoints": [

            {

                "endpoint_id": "POST /patients",

                "method": "POST",

                "path": "/patients",

                "evidence_ids": [],

                "grounding_status": "unverified",

            }

        ],

        "tasks": [],

    }



    quality_report, _ = validate_outputs(

        stories=stories,

        domain="hospital",

        ontology_ref="hospital-v1",

        uiux_pack=uiux_pack,

        dev_plan=dev_plan,

    )



    rg = quality_report.get("rag_grounding") or {}

    assert rg, "Expected rag_grounding block in quality report"

    assert float((((rg.get("coverage") or {}).get("overall") or {}).get("ratio") or 0.0)) < 0.8

    assert ((quality_report.get("global_summary") or {}).get("status") == "fail")

    assert ((quality_report.get("global_summary") or {}).get("thresholds_met") is False)



def test_phase5_unsupported_critical_and_domain_mismatch_block_run():

    stories = [

        {

            "id": "story_2001",

            "title": "Security audit review",

            "story": "As an Admin, I want to review audit logs so that compliance is maintained.",

            "persona": "Admin",

            "journey": "audit",

            "ac": ["Audit log is immutable"],

            "tags": ["security"],

            "grounding_status": "unsupported",

            "evidence_ids": ["ev-fin-01"],

        }

    ]

    rag_hits = [

        {

            "id": "hit-fin-01",

            "evidence_id": "ev-fin-01",

            "domain": "finance",

            "score": 0.91,

        }

    ]



    quality_report, _ = validate_outputs(

        stories=stories,

        domain="hospital",

        ontology_ref="hospital-v1",

        rag_hits=rag_hits,

    )



    rg = quality_report.get("rag_grounding") or {}

    assert ((rg.get("unsupported_critical") or {}).get("count") or 0) >= 1

    assert ((rg.get("domain_consistency") or {}).get("mismatch_count") or 0) >= 1

    assert ((quality_report.get("global_summary") or {}).get("status") == "fail")



def test_phase5_dominant_evidence_collapse_detected():

    stories = [

        {

            "id": "story_3001",

            "title": "Patient search",

            "story": "As a Doctor, I want patient search so that I can find records quickly.",

            "persona": "Doctor",

            "journey": "search",

            "ac": ["Search returns matches"],

            "tags": [],

            "grounding_status": "supported",

            "evidence_ids": ["ev-1"],

        },

        {

            "id": "story_3002",

            "title": "Patient update",

            "story": "As a Doctor, I want patient update so that records stay current.",

            "persona": "Doctor",

            "journey": "update",

            "ac": ["Updates are persisted"],

            "tags": [],

            "grounding_status": "supported",

            "evidence_ids": ["ev-1"],

        },

    ]

    uiux_pack = {

        "screens": [

            {

                "screen_id": "screen_patient",

                "name": "Patient",

                "permissions_required": ["Doctor"],

                "evidence_ids": ["ev-1"],

                "grounding_status": "supported",

            }

        ]

    }

    dev_plan = {

        "api_endpoints": [

            {

                "endpoint_id": "GET /patients",

                "method": "GET",

                "path": "/patients",

                "evidence_ids": ["ev-1"],

                "grounding_status": "supported",

            }

        ],

        "tasks": [],

    }



    quality_report, _ = validate_outputs(

        stories=stories,

        domain="hospital",

        ontology_ref="hospital-v1",

        uiux_pack=uiux_pack,

        dev_plan=dev_plan,

    )



    dom = (quality_report.get("rag_grounding") or {}).get("dominant_evidence") or {}

    assert bool(dom.get("collapse_detected")) is True

    assert float(dom.get("ratio") or 0.0) > 0.35

