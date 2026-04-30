# -*- coding: utf-8 -*-
from composer.leaddev_traceability import build_traceability_summary, evaluate_traceability_quality
from maf.state.contracts import ApiEndpoint


def test_api_endpoint_schema_accepts_repair_metadata() -> None:
    endpoint = ApiEndpoint.model_validate(
        {
            "resource": "appointments",
            "method": "PATCH",
            "path": "/v1/appointments/{id}",
            "purpose": "repair endpoint",
            "authz": ["Doctor"],
            "request_schema": {},
            "response_schema": {},
            "generated_by": "leaddev_readiness_repair",
            "repair_reason": "missing_patch_endpoint",
            "query_only": False,
            "internal_only": False,
        }
    )
    assert endpoint.generated_by == "leaddev_readiness_repair"
    assert endpoint.repair_reason == "missing_patch_endpoint"


def test_traceability_quality_detects_source_alignment_failure() -> None:
    stories = [{"id": "story_1", "persona": "Doctor", "journey": "appointment_management"}]
    dev_plan = {
        "tasks": [{"id": "task_1", "story_ids": ["story_2"]}],
        "ui_contracts": [],
        "api_endpoints": [],
        "data_models": [],
    }
    summary = build_traceability_summary(stories=stories, dev_plan=dev_plan, uiux_pack=None)
    assert summary["source_check"]["story_id_source_aligned"] is False


def test_traceability_quality_model_mapping_threshold_signal() -> None:
    stories = [{"id": "story_1", "persona": "Doctor", "journey": "appointment_management"}]
    dev_plan = {
        "tasks": [{"id": "task_1", "story_ids": ["story_1"]}],
        "ui_contracts": [],
        "api_endpoints": [
            {
                "resource": "appointments",
                "method": "GET",
                "path": "/v1/appointments",
                "authz": ["Doctor"],
                "derived_from_story_ids": ["story_1"],
            }
        ],
        "data_models": [{"name": "Appointment", "fields": []}],
    }
    summary = build_traceability_summary(stories=stories, dev_plan=dev_plan, uiux_pack=None)
    assert summary["model_mapping_coverage"] >= 0.9


def test_traceability_quality_wrapper_matches_shared_summary() -> None:
    stories = [{"id": "story_1", "persona": "Doctor", "journey": "appointment_management"}]
    dev_plan = {
        "tasks": [{"id": "task_1", "story_ids": ["story_1"]}],
        "ui_contracts": [
            {
                "screen_name": "Appointments",
                "derived_from_story_ids": ["story_1"],
                "permissions_required": ["Doctor"],
                "api_calls": [{"method": "GET", "path": "/appointments"}],
                "audit_events_emitted": [],
            }
        ],
        "api_endpoints": [
            {
                "resource": "appointments",
                "method": "GET",
                "path": "/v1/appointments",
                "authz": ["Doctor"],
                "derived_from_story_ids": ["story_1"],
            }
        ],
        "data_models": [{"name": "Appointment", "fields": []}],
    }
    summary = build_traceability_summary(stories=stories, dev_plan=dev_plan, uiux_pack=None)
    quality = evaluate_traceability_quality(stories=stories, dev_plan=dev_plan, uiux_pack=None)
    assert quality == summary
    assert summary["unresolved_ui_call_count"] == len(summary["unresolved_ui_calls"])
