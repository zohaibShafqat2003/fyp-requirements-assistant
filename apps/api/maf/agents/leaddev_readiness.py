# -*- coding: utf-8 -*-
from __future__ import annotations

import re
from typing import Any

from maf.agents.leaddev_shared_checks import (
    ROOT_TASK_IDS,
    detect_task_capabilities,
    feature_tasks_missing_story_ids,
    is_feature_task,
    missing_dependency_task_ids,
)

MUTABLE_METHODS = {"POST", "PUT", "PATCH"}
API_PREFIX = "/api/v1"

REPAIRABLE_RESOURCE_ALLOWLIST = {
    "admissions",
    "appointments",
    "clinical-notes",
    "critical-alerts",
    "dispense-records",
    "doctor-schedules",
    "emergency-contacts",
    "insurance-claims",
    "invoices",
    "lab-orders",
    "lab-reports",
    "lab-results",
    "notifications",
    "patients",
    "payments",
    "prescriptions",
    "surgery-cases",
    "users",
}

ACTION_OR_QUERY_RESOURCE_PARTS = {
    "approve",
    "bed",
    "cancel",
    "discharge-clearance",
    "discharge-readiness",
    "dispense",
    "escalate",
    "interactions",
    "query",
    "receipt",
    "records",
    "results",
    "roles",
    "transfer",
    "verify",
}

DEFAULT_DEPENDENCIES = {
    "task_002_rbac_middleware": ["task_001_db_setup"],
    "task_003_encryption_service": ["task_001_db_setup"],
    "task_004_secrets_management": ["task_001_db_setup"],
    "task_005_audit_infra": ["task_001_db_setup", "task_004_secrets_management"],
    "task_006_api_gateway": ["task_002_rbac_middleware"],
    "task_007_rate_limiting": ["task_006_api_gateway", "task_010_cache_infra"],
    "task_008_pagination": ["task_001_db_setup"],
    "task_009_error_middleware": ["task_006_api_gateway"],
    "task_010_cache_infra": ["task_001_db_setup"],
    "task_011_compliance_infra": ["task_005_audit_infra", "task_004_secrets_management"],
    "infra_rbac": ["infra_db"],
    "infra_encryption": ["infra_db"],
    "infra_secrets": ["infra_db"],
    "infra_audit": ["infra_db", "infra_secrets"],
    "infra_api_gateway": ["infra_rbac"],
    "infra_rate_limiting": ["infra_api_gateway", "infra_caching"],
    "infra_error_middleware": ["infra_api_gateway"],
    "infra_caching": ["infra_db"],
    "infra_pagination": ["infra_db"],
    "infra_compliance": ["infra_db", "infra_audit"],
    # Backward compatibility with prior IDs.
    "task_rbac_middleware": ["task_db_setup"],
    "task_encryption": ["task_db_setup"],
    "task_secrets_management": ["task_db_setup"],
    "task_audit_infra": ["task_db_setup", "task_secrets_management"],
    "task_api_gateway": ["task_rbac_middleware"],
    "task_rate_limiting": ["task_api_gateway", "task_caching"],
    "task_error_middleware": ["task_api_gateway"],
    "task_caching": ["task_db_setup"],
    "task_pagination": ["task_db_setup"],
    "task_compliance": ["task_db_setup", "task_audit_infra"],
    "task_tests": ["task_ui_integration_emergency"],
    "task_docs": ["task_tests"],
}

SOFT_DELETE_EXEMPT_MODELS = {
    "AuditLog",
    "AuditLogs",
    "AuditEvent",
    "AuditEvents",
}

SOFT_DELETE_FIELD = {
    "name": "deleted_at",
    "type": "timestamp",
    "constraints": ["NULLABLE", "INDEX"],
}

RESOURCE_NORMALIZATION_MAP = {
    "admission": "admissions",
    "appointment": "appointments",
    "claim": "claims",
    "invoice": "invoices",
    "notification": "notifications",
    "patient": "patients",
    "payment": "payments",
    "prescription": "prescriptions",
    "surgery": "surgery-cases",
    "user": "users",
}

RESOURCE_TO_MODEL_MAP = {
    "appointments": ["Appointment"],
    "patients": ["Patient"],
    "lab-orders": ["LabOrder", "LabTest"],
    "lab-results": ["LabResult", "LabTest"],
    "prescriptions": ["Prescription", "DispenseRecord"],
    "invoices": ["Invoice"],
    "payments": ["Payment"],
    "claims": ["InsuranceClaim"],
    "users": ["User"],
    "audit-logs": ["AuditLogs"],
    "notifications": ["Notification"],
    "admissions": ["Admission", "BedAssignment", "TransferLog", "DischargeReadiness"],
    "surgery-cases": ["SurgeryCase", "PreOpChecklist", "PostOpHandoff"],
    "medical-records": ["MedicalRecord", "Encounter"],
    "doctor-schedules": ["DoctorSchedule"],
    "critical-alerts": ["CriticalAlert"],
    "reports": ["OperationalReport"],
    "dashboards": ["DashboardSnapshot"],
    "drug-interactions": ["DrugInteraction", "Drug"],
    "clinical-notes": ["ClinicalNote"],
    "medication-administration": ["MedicationAdministration"],
}

MISSING_UI_CONTRACT_ENDPOINTS = {
    ("GET", "/api/v1/doctors/{id}/schedule"): {
        "resource": "doctor-schedules",
        "purpose": "Fetch doctor schedule details for UI schedule views.",
        "query_only": True,
    },
    ("GET", "/api/v1/patients/{id}/appointments"): {
        "resource": "appointments",
        "purpose": "Fetch appointments scoped to patient timeline view.",
        "query_only": True,
    },
    ("GET", "/api/v1/reports/operational"): {
        "resource": "reports",
        "purpose": "Fetch operational report payload for reporting screens.",
        "query_only": True,
    },
    ("GET", "/api/v1/dashboards/operational"): {
        "resource": "dashboards",
        "purpose": "Fetch operational dashboard KPI aggregates.",
        "query_only": True,
    },
    ("GET", "/api/v1/patients/{id}/invoices/download"): {
        "resource": "invoices",
        "purpose": "Download invoice documents for patient billing workflow.",
        "query_only": True,
    },
}

UI_API_ALIAS_MAP = {
    "/api/v1/audit/logs": "/api/v1/audit-logs",
    "/api/v1/audit/logs/verify": "/api/v1/audit-logs/verify",
    "/api/v1/audit/logs/query": "/api/v1/audit-logs/query",
    "/api/v1/billing/invoices/generate": "/api/v1/invoices",
    "/api/v1/billing/payments/process": "/api/v1/payments",
    "/api/v1/billing/claims/{id}/reconcile": "/api/v1/insurance-claims/{id}/reconcile",
    "/api/v1/labs/results/{id}": "/api/v1/lab-results/{id}",
    "/api/v1/labs/results/{id}/release": "/api/v1/lab-results/{id}/release",
    "/api/v1/labs/critical-alerts/{id}/acknowledge": "/api/v1/critical-alerts/{id}/acknowledge",
    "/api/v1/surgery/theatre-slots": "/api/v1/surgery-cases/theatre-slots",
    "/api/v1/surgery/pre-op-checklists/{id}/complete": "/api/v1/pre-op-checklists/{id}/complete",
    "/api/v1/surgery/post-op-handoffs/{id}": "/api/v1/post-op-handoffs/{id}",
}

NFR_CATEGORY_ALIAS_MAP = {
    "privacy": "data_protection",
    "phi_protection": "data_protection",
    "pii_protection": "data_protection",
    "encryption": "data_protection",
    "field_level_encryption": "data_protection",
    "errors": "error_handling",
    "error_envelope": "error_handling",
    "api_error_handling": "error_handling",
    "exception_handling": "error_handling",
    "secrets": "secrets_management",
    "secret_management": "secrets_management",
    "vault": "secrets_management",
    "env_injection": "secrets_management",
}

PHI_PII_FIELDS = {
    "first_name": "ENCRYPTED_PII",
    "last_name": "ENCRYPTED_PII",
    "date_of_birth": "ENCRYPTED_PII",
    "contact_number": "ENCRYPTED_PII",
    "email": "ENCRYPTED_PII",
    "address": "ENCRYPTED_PII",
    "guardian_contact": "ENCRYPTED_PII",
    "record_data": "ENCRYPTED_PHI",
    "drug_name": "ENCRYPTED_PHI",
    "dosage": "ENCRYPTED_PHI",
    "instructions": "ENCRYPTED_PHI",
}

INTENTIONAL_RELATIONLESS_MODELS = {
    "SystemSetting",
    "OperationalReport",
    "DashboardSnapshot",
    "DoctorSchedule",
}


def has_method(endpoints: list[dict[str, Any]], method: str) -> bool:
    return any(str(ep.get("method") or "").upper() == method for ep in endpoints)


def normalize_path_template(path: str) -> str:
    clean = str(path or "").strip().split("?", 1)[0].strip()

    if not clean:
        clean = "/"

    if not clean.startswith("/"):
        clean = "/" + clean

    clean = re.sub(r"/+", "/", clean)

    # Normalize broken or duplicate version prefixes.
    # /v1/api/v1/patients     -> /api/v1/patients
    # /api/v1/v1/patients     -> /api/v1/patients
    # /api/v1/api/v1/patients -> /api/v1/patients
    # /v1/patients            -> /api/v1/patients
    clean = re.sub(r"^/v1/api/v1(?=/|$)", API_PREFIX, clean)
    clean = re.sub(r"^/api/v1/v1(?=/|$)", API_PREFIX, clean)
    clean = re.sub(r"^/api/v1/api/v1(?=/|$)", API_PREFIX, clean)
    clean = re.sub(r"^/v1(?=/|$)", API_PREFIX, clean)

    if not clean.startswith(API_PREFIX + "/") and clean != API_PREFIX:
        clean = API_PREFIX + clean

    clean = clean.rstrip("/") or API_PREFIX
    clean = re.sub(r"\{[^/]+\}", "{id}", clean)
    return clean


def normalize_ui_path(path: str) -> str:
    return normalize_path_template(path)


def normalize_nfr_category(category: str) -> str:
    value = str(category or "").strip().lower().replace("-", "_").replace(" ", "_")
    return NFR_CATEGORY_ALIAS_MAP.get(value, value)


def canonicalize_resource_name(resource: str) -> str:
    clean = str(resource or "").strip().strip("/").lower()
    return RESOURCE_NORMALIZATION_MAP.get(clean, clean)


def infer_resource_from_path(path: str) -> str:
    norm = normalize_path_template(path)
    parts = [p for p in norm.split("/") if p]

    # Canonical path is /api/v1/{resource}
    if len(parts) >= 3 and parts[0] == "api" and parts[1] == "v1":
        return canonicalize_resource_name(parts[2])

    # Backward-compatible fallback, should rarely be used after normalization.
    if len(parts) >= 2 and parts[0] == "v1":
        return canonicalize_resource_name(parts[1])

    return ""


def is_internal_endpoint(endpoint: dict[str, Any]) -> bool:
    if bool(endpoint.get("internal_only")):
        return True
    path = str(endpoint.get("path") or "").lower()
    return "/internal" in path


def is_repairable_resource(resource: str) -> bool:
    clean = canonicalize_resource_name(resource)
    if not clean:
        return False
    if "/" in clean:
        return False
    if clean in ACTION_OR_QUERY_RESOURCE_PARTS:
        return False
    if clean not in REPAIRABLE_RESOURCE_ALLOWLIST:
        return False
    return True


def canonicalize_dev_plan_endpoints(dev_plan: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    endpoints = list(dev_plan.get("api_endpoints") or [])
    changed = 0
    for ep in endpoints:
        method = str(ep.get("method") or "").upper()
        path = normalize_path_template(str(ep.get("path") or ""))
        resource = canonicalize_resource_name(str(ep.get("resource") or "")) or infer_resource_from_path(path)
        if method != str(ep.get("method") or ""):
            changed += 1
        if path != str(ep.get("path") or ""):
            changed += 1
        if resource != str(ep.get("resource") or ""):
            changed += 1
        ep["method"] = method
        ep["path"] = path
        ep["resource"] = resource
    dev_plan["api_endpoints"] = endpoints
    return dev_plan, {"endpoint_canonicalized_fields": changed}


def add_missing_endpoints_from_ui_contracts(dev_plan: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    endpoints = list(dev_plan.get("api_endpoints") or [])
    contracts = list(dev_plan.get("ui_contracts") or [])
    existing_keys = {
        (str(ep.get("method") or "").upper(), normalize_path_template(str(ep.get("path") or "")))
        for ep in endpoints
    }
    added = 0
    for contract in contracts:
        for call in list(contract.get("api_calls") or []):
            method = str(call.get("method") or "").upper()
            path = normalize_ui_path(str(call.get("path") or ""))
            key = (method, path)
            if key in existing_keys:
                continue
            spec = MISSING_UI_CONTRACT_ENDPOINTS.get(key)
            if spec is None:
                continue
            endpoints.append(
                {
                    "resource": str(spec.get("resource") or infer_resource_from_path(path)),
                    "method": method,
                    "path": path,
                    "purpose": str(spec.get("purpose") or call.get("purpose") or "UI contract derived endpoint."),
                    "authz": list(contract.get("permissions_required") or []),
                    "request_schema": {},
                    "response_schema": {},
                    "endpoint_id": "",
                    "derived_from_story_ids": list(contract.get("derived_from_story_ids") or []),
                    "derived_from_screen_ids": [str(contract.get("screen_id") or "")] if str(contract.get("screen_id") or "") else [],
                    "derived_from_contract_ids": [str(contract.get("contract_id") or "")] if str(contract.get("contract_id") or "") else [],
                    "evidence_ids": list(contract.get("evidence_ids") or []),
                    "grounding_status": str(contract.get("grounding_status") or "supported"),
                    "generated_by": "leaddev_readiness_repair",
                    "repair_reason": "missing_ui_contract_endpoint",
                    "query_only": bool(spec.get("query_only")),
                    "internal_only": False,
                }
            )
            existing_keys.add(key)
            added += 1
    dev_plan["api_endpoints"] = endpoints
    return dev_plan, {"ui_contract_endpoints_added": added}


def add_patch_delete_endpoints(dev_plan: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    endpoints = list(dev_plan.get("api_endpoints") or [])
    existing_normalized = {
        (str(ep.get("method") or "").upper(), normalize_path_template(str(ep.get("path") or "")))
        for ep in endpoints
    }

    resources = sorted(
        {
            canonicalize_resource_name(str(ep.get("resource") or ""))
            for ep in endpoints
            if is_repairable_resource(str(ep.get("resource") or ""))
        }
    )

    added_patch = 0
    added_delete = 0

    for resource in resources:
        base_path = f"{API_PREFIX}/{resource}"
        patch_path = normalize_path_template(f"{base_path}/{{id}}")
        delete_path = normalize_path_template(f"{base_path}/{{id}}")

        role_pool = sorted(
            {
                str(role).strip()
                for ep in endpoints
                if canonicalize_resource_name(str(ep.get("resource") or "")) == resource
                for role in list(ep.get("authz") or [])
                if str(role).strip()
            }
        )

        if ("PATCH", patch_path) not in existing_normalized:
            endpoints.append(
                {
                    "resource": resource,
                    "method": "PATCH",
                    "path": patch_path,
                    "purpose": f"Partially update {resource} fields using optimistic locking.",
                    "authz": role_pool,
                    "request_schema": {"version": "integer", "patch": "object"},
                    "response_schema": {"message": "string", "resource_id": "string"},
                    "derived_from_story_ids": [],
                    "derived_from_screen_ids": [],
                    "derived_from_contract_ids": [],
                    "evidence_ids": [],
                    "grounding_status": "supported",
                    "generated_by": "leaddev_readiness_repair",
                    "repair_reason": "missing_patch_endpoint",
                    "query_only": False,
                    "internal_only": False,
                }
            )
            existing_normalized.add(("PATCH", patch_path))
            added_patch += 1

        if ("DELETE", delete_path) not in existing_normalized:
            endpoints.append(
                {
                    "resource": resource,
                    "method": "DELETE",
                    "path": delete_path,
                    "purpose": f"Soft-delete or deactivate a {resource} record by setting deleted_at.",
                    "authz": role_pool,
                    "request_schema": {"version": "integer", "reason": "string"},
                    "response_schema": {"message": "string", "deleted_at": "datetime"},
                    "derived_from_story_ids": [],
                    "derived_from_screen_ids": [],
                    "derived_from_contract_ids": [],
                    "evidence_ids": [],
                    "grounding_status": "supported",
                    "generated_by": "leaddev_readiness_repair",
                    "repair_reason": "missing_delete_endpoint",
                    "query_only": False,
                    "internal_only": False,
                }
            )
            existing_normalized.add(("DELETE", delete_path))
            added_delete += 1

    dev_plan["api_endpoints"] = sorted(
        endpoints,
        key=lambda ep: (
            str(ep.get("resource") or ""),
            str(ep.get("method") or ""),
            str(ep.get("path") or ""),
        ),
    )
    return dev_plan, {
        "added_patch_endpoints": added_patch,
        "added_delete_endpoints": added_delete,
    }


def recategorize_system_settings_tasks(dev_plan: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    changed = 0
    tasks = list(dev_plan.get("tasks") or [])
    for task in tasks:
        title = str(task.get("title") or "").lower()
        task_id = str(task.get("id") or "")
        if task_id == "task_017" or title.startswith("develop system settings"):
            if str(task.get("category") or "").lower() == "feature":
                task["category"] = "Infrastructure"
                changed += 1
    dev_plan["tasks"] = tasks
    return dev_plan, {"recategorized_system_settings_tasks": changed}


def repair_task_dependencies(dev_plan: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    tasks = list(dev_plan.get("tasks") or [])
    task_ids = {str(t.get("id") or "") for t in tasks}
    repaired = 0
    root_candidates = [tid for tid in ("task_001_db_setup", "task_db_setup", "infra_db") if tid in task_ids]
    default_root = root_candidates[0] if root_candidates else None

    for task in tasks:
        task_id = str(task.get("id") or "")
        deps = [str(d).strip() for d in list(task.get("depends_on") or []) if str(d).strip()]

        if task_id in ROOT_TASK_IDS:
            if deps:
                task["depends_on"] = []
                repaired += 1
            else:
                task["depends_on"] = []
            continue

        original = list(deps)
        deps = [dep for dep in deps if dep in task_ids and dep != task_id]
        if not deps:
            deps = [dep for dep in DEFAULT_DEPENDENCIES.get(task_id, []) if dep in task_ids and dep != task_id]
            if not deps and default_root and default_root != task_id:
                deps = [default_root]

        if deps != original:
            repaired += 1
        task["depends_on"] = deps

    dev_plan["tasks"] = tasks
    return dev_plan, {"tasks_dependency_repaired": repaired}


def infer_relations_from_fk_constraints(model: dict[str, Any]) -> list[dict[str, Any]]:
    relations: list[dict[str, Any]] = []
    for field in list(model.get("fields") or []):
        field_name = str(field.get("name") or "")
        constraints = list(field.get("constraints") or [])
        for constraint in constraints:
            value = str(constraint or "")
            if value.startswith("FK->") or value.startswith("FK→"):
                target = value.replace("FK->", "").replace("FK→", "").strip()
                relations.append(
                    {
                        "target": target,
                        "type": "many-to-one",
                        "foreign_key": field_name,
                    }
                )
    return relations


def infer_relations_from_fk_constraints_v2(model: dict[str, Any]) -> list[dict[str, Any]]:
    relations: list[dict[str, Any]] = []
    for field in list(model.get("fields") or []):
        field_name = str(field.get("name") or "")
        constraints = list(field.get("constraints") or [])
        for constraint in constraints:
            value = str(constraint or "")
            if not value.startswith("FK"):
                continue
            if ("->" not in value) and ("→" not in value) and ("â†’" not in value):
                continue
            target = (
                value.replace("FK->", "")
                .replace("FK→", "")
                .replace("FKâ†’", "")
                .replace("FK", "", 1)
                .strip()
            )
            if not target:
                continue
            relations.append(
                {
                    "target": target,
                    "type": "many-to-one",
                    "foreign_key": field_name,
                }
            )
    return relations


def ensure_model_relations(dev_plan: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    models = list(dev_plan.get("data_models") or [])
    filled = 0
    query_only_marked = 0
    for model in models:
        name = str(model.get("name") or "").strip()
        if name in INTENTIONAL_RELATIONLESS_MODELS and not bool(model.get("query_only")):
            model["query_only"] = True
            query_only_marked += 1
        if list(model.get("relations") or []):
            continue
        inferred = infer_relations_from_fk_constraints_v2(model)
        if inferred:
            model["relations"] = inferred
            filled += 1
    dev_plan["data_models"] = models
    return dev_plan, {
        "models_relations_inferred": filled,
        "models_query_only_marked": query_only_marked,
    }


def ensure_required_models(dev_plan: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    models = list(dev_plan.get("data_models") or [])
    existing = {str(model.get("name") or "").strip() for model in models if str(model.get("name") or "").strip()}

    resources = {
        canonicalize_resource_name(str(ep.get("resource") or ""))
        for ep in list(dev_plan.get("api_endpoints") or [])
        if canonicalize_resource_name(str(ep.get("resource") or ""))
    }
    required = set()
    for resource in resources:
        required.update(RESOURCE_TO_MODEL_MAP.get(resource, []))

    added = 0
    for model_name in sorted(required):
        if model_name in existing:
            continue
        models.append(
            {
                "name": model_name,
                "query_only": bool(model_name in INTENTIONAL_RELATIONLESS_MODELS),
                "key_fields": ["id"],
                "fields": [
                    {"name": "id", "type": "uuid", "constraints": ["PRIMARY KEY"]},
                    {"name": "created_at", "type": "timestamp", "constraints": ["NOT NULL"]},
                    {"name": "updated_at", "type": "timestamp", "constraints": ["NOT NULL"]},
                ],
                "relations": [],
            }
        )
        existing.add(model_name)
        added += 1
    dev_plan["data_models"] = models
    return dev_plan, {"required_models_added": added}


def enrich_sensitive_field_constraints(dev_plan: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    models = list(dev_plan.get("data_models") or [])
    touched = 0
    for model in models:
        for field in list(model.get("fields") or []):
            name = str(field.get("name") or "").strip().lower()
            if name not in PHI_PII_FIELDS:
                continue
            constraints = [str(c) for c in list(field.get("constraints") or [])]
            marker = PHI_PII_FIELDS[name]
            if marker not in constraints:
                constraints.append(marker)
            if "MASK_IN_LOGS" not in constraints:
                constraints.append("MASK_IN_LOGS")
            field["constraints"] = constraints
            touched += 1
    dev_plan["data_models"] = models
    return dev_plan, {"sensitive_fields_enriched": touched}


def repair_soft_delete_fields(dev_plan: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    fixed = 0
    for model in list(dev_plan.get("data_models") or []):
        name = str(model.get("name") or "")
        if name in SOFT_DELETE_EXEMPT_MODELS:
            continue
        fields = list(model.get("fields") or [])
        field_names = {str(field.get("name") or "") for field in fields}
        if "deleted_at" not in field_names:
            fields.append(dict(SOFT_DELETE_FIELD))
            model["fields"] = fields
            fixed += 1
    return dev_plan, {"soft_delete_fields_added": fixed}


def repair_missing_response_schemas(dev_plan: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    fixed = 0
    endpoints = list(dev_plan.get("api_endpoints") or [])
    for endpoint in endpoints:
        response_schema = endpoint.get("response_schema") or {}
        if response_schema:
            continue
        endpoint["response_schema"] = {
            "status": "string",
            "message": "string",
            "correlation_id": "string",
        }
        endpoint["generated_by"] = endpoint.get("generated_by") or "leaddev_readiness_repair"
        endpoint["repair_reason"] = endpoint.get("repair_reason") or "missing_response_schema"
        fixed += 1
    dev_plan["api_endpoints"] = endpoints
    return dev_plan, {"response_schemas_added": fixed}


def repair_nfr_controls_categories(dev_plan: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    controls = list(dev_plan.get("nfr_controls") or [])
    normalized = 0
    for control in controls:
        current = str(control.get("category") or "")
        normalized_category = normalize_nfr_category(current)
        if normalized_category and normalized_category != current:
            control["category"] = normalized_category
            normalized += 1

    found = {
        normalize_nfr_category(str(control.get("category") or ""))
        for control in controls
        if str(control.get("category") or "").strip()
    }
    added = 0
    if "data_protection" not in found:
        controls.append(
            {
                "category": "data_protection",
                "requirement": "Protect PHI/PII using field-level encryption and logging hygiene.",
                "controls": [
                    "Encrypt PHI/PII fields at rest with managed keys.",
                    "Mask sensitive fields in logs and traces.",
                    "Restrict data export to authorized roles and audited paths.",
                ],
            }
        )
        added += 1
    if "error_handling" not in found:
        controls.append(
            {
                "category": "error_handling",
                "requirement": "All API failures must use the standard error contract.",
                "controls": [
                    "Return standard error envelope including correlation_id.",
                    "Classify errors into deterministic application codes.",
                    "Capture structured error logs for incident triage.",
                ],
            }
        )
        added += 1
    if "secrets_management" not in found:
        controls.append(
            {
                "category": "secrets_management",
                "requirement": "Application secrets must be managed outside source code.",
                "controls": [
                    "Load secrets from managed secret storage.",
                    "Rotate credentials on a scheduled cadence.",
                    "Block plaintext secrets from repository and build logs.",
                ],
            }
        )
        added += 1

    dev_plan["nfr_controls"] = controls
    return dev_plan, {
        "nfr_categories_normalized": normalized,
        "nfr_controls_added": added,
    }


def normalize_ui_contract_api_paths(dev_plan: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    contracts = list(dev_plan.get("ui_contracts") or [])
    changed = 0
    for contract in contracts:
        calls = list(contract.get("api_calls") or [])
        normalized_calls: list[dict[str, str]] = []
        for call in calls:
            method = str(call.get("method") or "").upper()
            path = normalize_ui_path(str(call.get("path") or ""))
            if method != str(call.get("method") or "") or path != str(call.get("path") or ""):
                changed += 1
            normalized_calls.append(
                {
                    "method": method,
                    "path": path,
                    "purpose": str(call.get("purpose") or ""),
                }
            )
        contract["api_calls"] = normalized_calls
    dev_plan["ui_contracts"] = contracts
    return dev_plan, {"ui_contract_api_paths_normalized": changed}


def repair_ui_contract_call_aliases(dev_plan: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    contracts = list(dev_plan.get("ui_contracts") or [])
    rewritten = 0
    for contract in contracts:
        calls = list(contract.get("api_calls") or [])
        patched: list[dict[str, str]] = []
        for call in calls:
            method = str(call.get("method") or "").upper()
            path = normalize_ui_path(str(call.get("path") or ""))
            aliased = normalize_ui_path(UI_API_ALIAS_MAP.get(path, path))
            if aliased != path:
                rewritten += 1
            patched.append(
                {
                    "method": method,
                    "path": aliased,
                    "purpose": str(call.get("purpose") or ""),
                }
            )
        contract["api_calls"] = patched
    dev_plan["ui_contracts"] = contracts
    return dev_plan, {"ui_call_aliases_rewritten": rewritten}


def repair_ui_contract_permissions(
    dev_plan: dict[str, Any],
    stories: list[dict[str, Any]],
    allowed_roles: list[str],
) -> tuple[dict[str, Any], dict[str, Any]]:
    contracts = list(dev_plan.get("ui_contracts") or [])
    endpoints = list(dev_plan.get("api_endpoints") or [])
    stories_by_id = {
        str(story.get("id") or "").strip(): story
        for story in stories
        if str(story.get("id") or "").strip()
    }
    canonical_roles = {str(role).strip() for role in list(allowed_roles or []) if str(role).strip()}
    endpoint_by_key = {
        (str(ep.get("method") or "").upper(), normalize_path_template(str(ep.get("path") or ""))): ep
        for ep in endpoints
    }

    touched = 0
    for contract in contracts:
        role_set = {str(role).strip() for role in list(contract.get("permissions_required") or []) if str(role).strip()}
        for sid in list(contract.get("derived_from_story_ids") or []):
            story = stories_by_id.get(str(sid).strip()) or {}
            persona = str(story.get("persona") or "").strip()
            if persona:
                role_set.add(persona)
        for call in list(contract.get("api_calls") or []):
            key = (str(call.get("method") or "").upper(), normalize_ui_path(str(call.get("path") or "")))
            endpoint = endpoint_by_key.get(key) or {}
            for role in list(endpoint.get("authz") or []):
                r = str(role).strip()
                if r:
                    role_set.add(r)
        if canonical_roles:
            role_set = role_set & canonical_roles
        new_roles = sorted(role_set)
        if new_roles != list(contract.get("permissions_required") or []):
            touched += 1
        contract["permissions_required"] = new_roles

    dev_plan["ui_contracts"] = contracts
    return dev_plan, {"ui_contract_permissions_repaired": touched}


def harden_audit_endpoints_system_internal(dev_plan: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    endpoints = list(dev_plan.get("api_endpoints") or [])
    changed = 0
    has_internal_ingest = False
    for ep in endpoints:
        path = normalize_path_template(str(ep.get("path") or ""))
        method = str(ep.get("method") or "").upper()
        if method == "POST" and path == f"{API_PREFIX}/audit-events/internal":
            ep["authz"] = ["system_internal"]
            ep["internal_only"] = True
            ep["generated_by"] = ep.get("generated_by") or "leaddev_readiness_repair"
            ep["repair_reason"] = ep.get("repair_reason") or "audit_internal_ingestion_enforced"
            has_internal_ingest = True
            changed += 1
            continue

        if method == "POST" and path == f"{API_PREFIX}/audit-logs":
            ep["path"] = f"{API_PREFIX}/audit-events/internal"
            ep["resource"] = "audit-logs"
            ep["purpose"] = "System-only audit event ingestion endpoint."
            ep["authz"] = ["system_internal"]
            ep["internal_only"] = True
            ep["generated_by"] = "leaddev_readiness_repair"
            ep["repair_reason"] = "audit_log_public_write_hardened"
            has_internal_ingest = True
            changed += 1

    if not has_internal_ingest:
        endpoints.append(
            {
                "resource": "audit-logs",
                "method": "POST",
                "path": f"{API_PREFIX}/audit-events/internal",
                "purpose": "System-only audit event ingestion endpoint.",
                "authz": ["system_internal"],
                "request_schema": {"event_type": "string", "payload": "object"},
                "response_schema": {"message": "string"},
                "endpoint_id": "",
                "derived_from_story_ids": [],
                "derived_from_screen_ids": [],
                "derived_from_contract_ids": [],
                "evidence_ids": [],
                "grounding_status": "supported",
                "generated_by": "leaddev_readiness_repair",
                "repair_reason": "audit_internal_ingestion_added",
                "query_only": False,
                "internal_only": True,
            }
        )
        changed += 1

    dev_plan["api_endpoints"] = endpoints
    return dev_plan, {"audit_endpoints_hardened": changed}


def enforce_system_internal_role_scope(dev_plan: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    endpoints = list(dev_plan.get("api_endpoints") or [])
    dropped = 0
    for ep in endpoints:
        authz = [str(r).strip() for r in list(ep.get("authz") or []) if str(r).strip()]
        if "system_internal" in authz and not is_internal_endpoint(ep):
            authz = [r for r in authz if r != "system_internal"]
            dropped += 1
        if is_internal_endpoint(ep):
            authz = ["system_internal"]
            ep["internal_only"] = True
        ep["authz"] = sorted(set(authz))
    dev_plan["api_endpoints"] = endpoints
    return dev_plan, {"system_internal_removed_from_public_endpoints": dropped}


def _normalize_story_ref(value: Any) -> str:
    return str(value or "").strip()


def _clean_story_ref_list(refs: Any, valid_story_ids: set[str]) -> tuple[list[str], list[str]]:
    normalized: list[str] = []
    removed: list[str] = []
    seen: set[str] = set()
    for raw in list(refs or []):
        sid = _normalize_story_ref(raw)
        if not sid or sid in seen:
            continue
        seen.add(sid)
        if sid in valid_story_ids:
            normalized.append(sid)
        else:
            removed.append(sid)
    return normalized, removed


def repair_devplan_story_refs(
    *,
    dev_plan: dict[str, Any],
    valid_story_ids: set[str],
) -> tuple[dict[str, Any], dict[str, Any]]:
    repaired = dict(dev_plan or {})
    removed: dict[str, list[dict[str, Any]]] = {
        "tasks": [],
        "endpoints": [],
        "ui_contracts": [],
    }

    for task in list(repaired.get("tasks") or []):
        original = list(task.get("story_ids") or [])
        cleaned, missing = _clean_story_ref_list(original, valid_story_ids)
        task["story_ids"] = cleaned
        if missing:
            removed["tasks"].append(
                {
                    "id": str(task.get("id") or task.get("title") or "unknown"),
                    "removed_story_ids": missing,
                }
            )

    endpoints = list(repaired.get("api_endpoints") or repaired.get("endpoints") or [])
    for ep in endpoints:
        original = list(ep.get("derived_from_story_ids") or [])
        cleaned, missing = _clean_story_ref_list(original, valid_story_ids)
        ep["derived_from_story_ids"] = cleaned
        if missing:
            removed["endpoints"].append(
                {
                    "id": str(ep.get("endpoint_id") or f"{ep.get('method', '?')} {ep.get('path', '?')}"),
                    "removed_story_ids": missing,
                }
            )
    if repaired.get("api_endpoints") is not None:
        repaired["api_endpoints"] = endpoints
    elif repaired.get("endpoints") is not None:
        repaired["endpoints"] = endpoints

    for contract in list(repaired.get("ui_contracts") or []):
        original = list(contract.get("derived_from_story_ids") or [])
        cleaned, missing = _clean_story_ref_list(original, valid_story_ids)
        contract["derived_from_story_ids"] = cleaned
        if missing:
            removed["ui_contracts"].append(
                {
                    "id": str(contract.get("contract_id") or contract.get("screen_name") or "unknown"),
                    "removed_story_ids": missing,
                }
            )

    removed_count = sum(len(item.get("removed_story_ids") or []) for group in removed.values() for item in group)
    return repaired, {
        "repaired": removed_count > 0,
        "removed_invalid_story_ref_count": removed_count,
        "removed_invalid_story_refs": removed,
    }


def check_leaddev_source_alignment(
    *,
    dev_plan: dict[str, Any],
    valid_story_ids: set[str],
) -> dict[str, Any]:
    refs: set[str] = set()

    for task in list(dev_plan.get("tasks") or []):
        for sid in list(task.get("story_ids") or []):
            story_id = _normalize_story_ref(sid)
            if story_id:
                refs.add(story_id)

    for ep in list(dev_plan.get("api_endpoints") or dev_plan.get("endpoints") or []):
        for sid in list(ep.get("derived_from_story_ids") or []):
            story_id = _normalize_story_ref(sid)
            if story_id:
                refs.add(story_id)

    for contract in list(dev_plan.get("ui_contracts") or []):
        for sid in list(contract.get("derived_from_story_ids") or []):
            story_id = _normalize_story_ref(sid)
            if story_id:
                refs.add(story_id)

    missing_from_input = sorted(refs - valid_story_ids)
    referenced_valid = sorted(refs & valid_story_ids)
    ratio = round(len(referenced_valid) / len(refs), 6) if refs else 1.0
    return {
        "input_story_count": len(valid_story_ids),
        "devplan_story_ref_count": len(refs),
        "missing_from_input": missing_from_input,
        "missing_from_input_count": len(missing_from_input),
        "referenced_valid_story_count": len(referenced_valid),
        "source_alignment_ratio": ratio,
        "story_id_source_aligned": len(missing_from_input) == 0,
    }


def summarize_leaddev_readiness(
    dev_plan: dict[str, Any],
    traceability_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    endpoints = list(dev_plan.get("api_endpoints") or [])
    tasks = list(dev_plan.get("tasks") or [])

    task_caps = detect_task_capabilities(tasks)
    missing_caps = sorted([k for k, v in task_caps.items() if not v])

    no_patch = not has_method(endpoints, "PATCH")
    no_delete = not has_method(endpoints, "DELETE")

    missing_deps = missing_dependency_task_ids(tasks)
    missing_story_ids = feature_tasks_missing_story_ids(tasks)

    warnings: list[str] = []
    if no_patch:
        warnings.append("No PATCH endpoints.")
    if no_delete:
        warnings.append("No DELETE endpoints.")
    if missing_deps:
        warnings.append(f"{len(missing_deps)} tasks missing depends_on.")
    if missing_story_ids:
        warnings.append(f"{len(missing_story_ids)} feature tasks missing story_ids.")
    for cap in missing_caps:
        warnings.append(f"Missing mandatory task capability: {cap}.")
    unresolved_ui_calls = list((traceability_summary or {}).get("unresolved_ui_calls") or [])
    unresolved_ui_call_count = int((traceability_summary or {}).get("unresolved_ui_call_count") or len(unresolved_ui_calls))
    if unresolved_ui_call_count > 0:
        warnings.append(
            f"{unresolved_ui_call_count} UI contract API calls do not resolve to canonical API endpoints."
        )

    return {
        "warning_count": len(warnings),
        "warnings": warnings,
        "has_patch_endpoints": not no_patch,
        "has_delete_endpoints": not no_delete,
        "missing_dependency_task_ids": missing_deps,
        "missing_story_id_task_ids": missing_story_ids,
        "task_capabilities": task_caps,
        "unresolved_ui_call_count": unresolved_ui_call_count,
        "unresolved_ui_calls": unresolved_ui_calls[:50],
    }
