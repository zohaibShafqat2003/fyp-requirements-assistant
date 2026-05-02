# -*- coding: utf-8 -*-
from maf.agents.leaddev_readiness import (
    SOFT_DELETE_EXEMPT_MODELS,
    add_missing_endpoints_from_ui_contracts,
    add_patch_delete_endpoints,
    canonicalize_dev_plan_endpoints,
    ensure_model_relations,
    enforce_system_internal_role_scope,
    harden_audit_endpoints_system_internal,
    feature_tasks_missing_story_ids,
    is_feature_task,
    missing_dependency_task_ids,
    normalize_ui_contract_api_paths,
    repair_ui_contract_call_aliases,
    repair_task_dependencies,
    repair_ui_contract_permissions,
    repair_nfr_controls_categories,
    repair_missing_response_schemas,
    repair_soft_delete_fields,
    summarize_leaddev_readiness,
)
from composer.leaddev_traceability import build_traceability_summary
from validate.rules import check_dev_plan_completeness


def _sample_dev_plan() -> dict:
    return {
        "api_endpoints": [
            {
                "resource": "patients",
                "method": "GET",
                "path": "/api/v1/patients",
                "authz": ["Doctor", "Nurse"],
            },
            {
                "resource": "patients",
                "method": "POST",
                "path": "/api/v1/patients",
                "authz": ["Receptionist"],
            },
        ],
        "tasks": [
            {"id": "task_db_setup", "title": "DB setup", "category": "infrastructure", "depends_on": []},
            {"id": "task_rbac_middleware", "title": "RBAC middleware", "category": "infrastructure", "depends_on": []},
            {"id": "task_encryption", "title": "Encryption at rest", "category": "infrastructure", "depends_on": []},
            {"id": "task_secrets_management", "title": "Secrets vault integration", "category": "infrastructure", "depends_on": []},
            {"id": "task_compliance", "title": "Compliance retention policy", "category": "infrastructure", "depends_on": []},
            {"id": "task_rate_limiting", "title": "Rate limiting", "category": "infrastructure", "depends_on": []},
            {"id": "task_error_middleware", "title": "Error middleware", "category": "infrastructure", "depends_on": []},
        ],
    }


def test_leaddev_readiness_detects_task_capabilities() -> None:
    summary = summarize_leaddev_readiness(_sample_dev_plan())
    assert summary["task_capabilities"]["rbac"] is True
    assert summary["task_capabilities"]["encryption"] is True
    assert summary["task_capabilities"]["secrets"] is True
    assert summary["task_capabilities"]["compliance"] is True
    assert summary["task_capabilities"]["ratelimiting"] is True
    assert summary["task_capabilities"]["errormiddleware"] is True


def test_leaddev_readiness_warns_for_unresolved_ui_calls_from_traceability() -> None:
    summary = summarize_leaddev_readiness(
        _sample_dev_plan(),
        traceability_summary={
            "unresolved_ui_call_count": 3,
            "unresolved_ui_calls": [{"method": "GET", "path": "/api/v1/x", "screen_id": "s1", "screen_name": "S", "contract_id": "c1"}],
        },
    )
    assert int(summary.get("unresolved_ui_call_count") or 0) == 3
    assert any("3 UI contract API calls do not resolve" in str(w) for w in list(summary.get("warnings") or []))
    assert isinstance(summary.get("unresolved_ui_calls"), list)


def test_leaddev_repair_adds_patch_and_delete() -> None:
    repaired, _repair_summary = add_patch_delete_endpoints(_sample_dev_plan())
    methods = {ep["method"] for ep in repaired["api_endpoints"]}
    assert "PATCH" in methods
    assert "DELETE" in methods


def test_leaddev_repair_fills_task_dependencies() -> None:
    repaired, _summary = repair_task_dependencies(_sample_dev_plan())
    for task in repaired["tasks"]:
        if task["id"] != "task_db_setup":
            assert task["depends_on"]


def test_endpoint_repair_skips_action_resources() -> None:
    plan = {
        "api_endpoints": [
            {"resource": "patients", "method": "GET", "path": "/api/v1/patients", "authz": ["Doctor"]},
            {"resource": "audit-logs/verify", "method": "GET", "path": "/api/v1/audit-logs/verify/{id}", "authz": ["Hospital Admin"]},
            {"resource": "audit-logs/query", "method": "GET", "path": "/api/v1/audit-logs/query", "authz": ["Hospital Admin"]},
            {"resource": "users/{id}/roles", "method": "POST", "path": "/api/v1/users/{id}/roles", "authz": ["Hospital Admin"]},
        ]
    }
    repaired, _ = add_patch_delete_endpoints(plan)
    generated_paths = {
        (str(ep.get("method") or "").upper(), str(ep.get("path") or ""))
        for ep in repaired["api_endpoints"]
    }
    assert ("PATCH", "/api/v1/patients/{id}") in generated_paths
    assert ("DELETE", "/api/v1/patients/{id}") in generated_paths
    assert ("PATCH", "/api/v1/audit-logs/verify/{id}/{id}") not in generated_paths
    assert ("DELETE", "/api/v1/audit-logs/query/{id}") not in generated_paths
    assert ("PATCH", "/api/v1/users/{id}/roles/{id}") not in generated_paths


def test_soft_delete_fields_added_to_mutable_models() -> None:
    plan = {
        "data_models": [
            {"name": "Patient", "fields": [{"name": "id", "type": "uuid", "constraints": ["PRIMARY KEY"]}]},
            {"name": "Invoice", "fields": [{"name": "id", "type": "uuid", "constraints": ["PRIMARY KEY"]}]},
            {"name": "AuditLog", "fields": [{"name": "id", "type": "uuid", "constraints": ["PRIMARY KEY"]}]},
        ]
    }
    repaired, summary = repair_soft_delete_fields(plan)
    assert int(summary.get("soft_delete_fields_added") or 0) >= 2
    for model in repaired["data_models"]:
        fields = {str(f.get("name") or "") for f in list(model.get("fields") or [])}
        if model["name"] in SOFT_DELETE_EXEMPT_MODELS:
            continue
        assert "deleted_at" in fields


def test_missing_dependency_task_ids_empty_after_repair() -> None:
    repaired, _ = repair_task_dependencies(_sample_dev_plan())
    assert missing_dependency_task_ids(repaired["tasks"]) == []


def test_devplan_completeness_uses_capability_logic() -> None:
    warnings = check_dev_plan_completeness(_sample_dev_plan())
    category_warnings = [w for w in warnings if "Missing mandatory task category:" in str(w)]
    assert category_warnings == []


def test_feature_task_detection_is_strict_api_only() -> None:
    tasks = [
        {"id": "task_patient_api", "title": "Implement API endpoint for patient", "category": "feature", "story_ids": []},
        {"id": "task_patient_ui", "title": "Build patient dashboard UI", "category": "feature", "story_ids": []},
        {"id": "task_docs_api", "title": "Document API endpoints", "category": "docs", "story_ids": []},
    ]

    assert is_feature_task(tasks[0]) is True
    assert is_feature_task(tasks[1]) is False
    assert is_feature_task(tasks[2]) is False

    missing = feature_tasks_missing_story_ids(tasks)
    assert "task_patient_api" in missing
    assert "task_patient_ui" not in missing
    assert "task_docs_api" not in missing


def test_patch_delete_dedup_semantic_path_templates() -> None:
    plan = {
        "api_endpoints": [
            {
                "resource": "appointments",
                "method": "PATCH",
                "path": "/api/v1/appointments/{appointment_id}",
                "authz": ["Doctor"],
            },
            {
                "resource": "appointments",
                "method": "DELETE",
                "path": "/api/v1/appointments/{appointment_id}",
                "authz": ["Doctor"],
            },
        ]
    }
    repaired, summary = add_patch_delete_endpoints(plan)
    assert int(summary.get("added_patch_endpoints") or 0) == 0
    assert int(summary.get("added_delete_endpoints") or 0) == 0
    paths = {(ep["method"], ep["path"]) for ep in repaired["api_endpoints"]}
    assert ("PATCH", "/api/v1/appointments/{appointment_id}") in paths
    assert ("PATCH", "/api/v1/appointments/{id}") not in paths


def test_ui_contract_paths_normalize_to_v1_and_id() -> None:
    plan = {
        "ui_contracts": [
            {
                "screen_name": "Lab Result Entry",
                "derived_from_story_ids": ["story_1"],
                "permissions_required": ["Lab Technician"],
                "api_calls": [{"method": "GET", "path": "/lab-results/{resultId}", "purpose": "load"}],
            }
        ]
    }
    repaired, _ = normalize_ui_contract_api_paths(plan)
    call = repaired["ui_contracts"][0]["api_calls"][0]
    assert call["method"] == "GET"
    assert call["path"] == "/api/v1/lab-results/{id}"


def test_ui_contract_call_aliases_rewritten() -> None:
    plan = {
        "ui_contracts": [
            {
                "screen_name": "Audit Console",
                "derived_from_story_ids": ["story_1"],
                "permissions_required": ["Hospital Admin"],
                "api_calls": [{"method": "GET", "path": "/api/v1/audit/logs/query", "purpose": "search"}],
            }
        ]
    }
    repaired, summary = repair_ui_contract_call_aliases(plan)
    assert int(summary.get("ui_call_aliases_rewritten") or 0) == 1
    call = repaired["ui_contracts"][0]["api_calls"][0]
    assert call["path"] == "/api/v1/audit-logs/query"


def test_system_internal_only_for_internal_endpoints() -> None:
    plan = {
        "api_endpoints": [
            {"resource": "audit-logs", "method": "POST", "path": "/api/v1/audit-logs", "authz": ["Hospital Admin"]},
            {"resource": "patients", "method": "GET", "path": "/api/v1/patients", "authz": ["Doctor", "system_internal"]},
        ]
    }
    repaired, _ = harden_audit_endpoints_system_internal(plan)
    repaired, _ = enforce_system_internal_role_scope(repaired)
    endpoint_by_path = {ep["path"]: ep for ep in repaired["api_endpoints"]}
    assert endpoint_by_path["/api/v1/audit-events/internal"]["authz"] == ["system_internal"]
    assert endpoint_by_path["/api/v1/audit-events/internal"]["internal_only"] is True
    assert "system_internal" not in endpoint_by_path["/api/v1/patients"]["authz"]


def test_readiness_traceability_payload_uses_shared_summary_snapshot() -> None:
    stories = [{"id": "story_1", "persona": "Doctor", "journey": "appointment_management"}]
    dev_plan = {
        "tasks": [{"id": "task_1", "story_ids": ["story_1"]}],
        "ui_contracts": [
            {
                "screen_name": "Appointments",
                "derived_from_story_ids": ["story_1"],
                "permissions_required": ["Doctor"],
                "api_calls": [{"method": "GET", "path": "/appointments"}],
                "audit_events_emitted": ["appointment_viewed"],
            }
        ],
        "api_endpoints": [
            {
                "resource": "appointments",
                "method": "GET",
                "path": "/api/v1/appointments",
                "authz": ["Doctor"],
                "derived_from_story_ids": ["story_1"],
            }
        ],
        "data_models": [{"name": "Appointment", "fields": []}],
    }
    summary = build_traceability_summary(stories=stories, dev_plan=dev_plan, uiux_pack=None)

    readiness_payload = {
        "traceability_source_check": dict(summary.get("source_check") or {}),
        "model_mapping_coverage": summary.get("model_mapping_coverage"),
        "trace_blank_persona_count": summary.get("blank_persona_count"),
        "trace_blank_journey_count": summary.get("blank_journey_count"),
        "trace_unresolved_ui_calls": summary.get("unresolved_ui_calls"),
        "traceability_summary": dict(summary),
    }

    assert readiness_payload["traceability_summary"] == summary
    assert readiness_payload["traceability_source_check"] == summary["source_check"]
    assert readiness_payload["model_mapping_coverage"] == summary["model_mapping_coverage"]


def test_repair_missing_response_schemas_adds_default_and_provenance() -> None:
    plan = {
        "api_endpoints": [
            {
                "resource": "patients",
                "method": "GET",
                "path": "/api/v1/patients",
                "authz": ["Doctor"],
                "request_schema": {},
                "response_schema": {},
            }
        ]
    }
    repaired, summary = repair_missing_response_schemas(plan)
    assert int(summary.get("response_schemas_added") or 0) == 1
    endpoint = repaired["api_endpoints"][0]
    assert endpoint["response_schema"] == {
        "status": "string",
        "message": "string",
        "correlation_id": "string",
    }
    assert endpoint["generated_by"] == "leaddev_readiness_repair"
    assert endpoint["repair_reason"] == "missing_response_schema"


def test_completeness_response_schema_warning_removed_after_repair() -> None:
    plan = {
        "api_endpoints": [
            {
                "resource": "patients",
                "method": "POST",
                "path": "/api/v1/patients",
                "authz": ["Doctor"],
                "request_schema": {"name": "string"},
                "response_schema": {},
            }
        ],
        "data_models": [{"name": "Patient", "fields": [{"name": "id"}], "relations": []}],
        "tasks": [],
        "nfr_controls": [{"category": "security", "requirement": "x", "controls": ["a", "b", "c"]}],
        "error_envelope": {"code": "string"},
        "deployment_notes": ["note"],
    }
    repaired, _ = repair_missing_response_schemas(plan)
    warnings = check_dev_plan_completeness(repaired)
    assert not any("missing response_schema" in str(w).lower() for w in warnings)


def test_fk_relation_inference_supports_unicode_arrow() -> None:
    plan = {
        "data_models": [
            {
                "name": "Invoice",
                "fields": [{"name": "patient_id", "constraints": ["FK→Patient"]}],
                "relations": [],
            }
        ]
    }
    repaired, summary = ensure_model_relations(plan)
    assert int(summary.get("models_relations_inferred") or 0) == 1
    rels = repaired["data_models"][0]["relations"]
    assert rels and rels[0]["target"] == "Patient"


def test_completeness_excludes_query_only_models_from_relations_warning() -> None:
    plan = {
        "api_endpoints": [
            {
                "resource": "dashboards",
                "method": "GET",
                "path": "/api/v1/dashboards/operational",
                "authz": ["Hospital Admin"],
                "request_schema": {},
                "response_schema": {"status": "string"},
            }
        ],
        "data_models": [
            {"name": "DashboardSnapshot", "query_only": True, "fields": [{"name": "id"}], "relations": []},
            {"name": "OperationalReport", "query_only": True, "fields": [{"name": "id"}], "relations": []},
        ],
        "tasks": [],
        "nfr_controls": [{"category": "security", "requirement": "x", "controls": ["a", "b", "c"]}],
        "error_envelope": {"code": "string"},
        "deployment_notes": ["note"],
    }
    warnings = check_dev_plan_completeness(plan)
    assert not any("have no relations defined" in str(w) for w in warnings)


def test_nfr_category_alias_normalization_and_fill() -> None:
    plan = {
        "nfr_controls": [
            {"category": "privacy", "requirement": "Protect PII", "controls": ["a", "b", "c"]},
            {"category": "api_error_handling", "requirement": "Use envelope", "controls": ["a", "b", "c"]},
        ]
    }
    repaired, summary = repair_nfr_controls_categories(plan)
    assert int(summary.get("nfr_categories_normalized") or 0) >= 1
    assert int(summary.get("nfr_controls_added") or 0) >= 1
    cats = {str(c.get("category") or "") for c in repaired.get("nfr_controls") or []}
    assert "data_protection" in cats
    assert "error_handling" in cats
    assert "secrets_management" in cats


def test_completeness_missing_nfr_categories_removed_after_repair() -> None:
    plan = {
        "api_endpoints": [
            {
                "resource": "patients",
                "method": "GET",
                "path": "/api/v1/patients",
                "authz": ["Doctor"],
                "request_schema": {},
                "response_schema": {"status": "string"},
            }
        ],
        "data_models": [{"name": "Patient", "fields": [{"name": "id"}], "relations": [{"target": "User", "type": "many-to-one"}]}],
        "tasks": [],
        "nfr_controls": [
            {"category": "privacy", "requirement": "Protect PII", "controls": ["a", "b", "c"]},
            {"category": "security", "requirement": "Security controls", "controls": ["a", "b", "c"]},
            {"category": "performance", "requirement": "Performance controls", "controls": ["a", "b", "c"]},
            {"category": "audit", "requirement": "Audit controls", "controls": ["a", "b", "c"]},
            {"category": "concurrency", "requirement": "Concurrency controls", "controls": ["a", "b", "c"]},
            {"category": "compliance", "requirement": "Compliance controls", "controls": ["a", "b", "c"]},
        ],
        "error_envelope": {"code": "string"},
        "deployment_notes": ["note"],
    }
    repaired, _ = repair_nfr_controls_categories(plan)
    warnings = check_dev_plan_completeness(repaired)
    assert not any("NFR controls missing categories" in str(w) for w in warnings)
