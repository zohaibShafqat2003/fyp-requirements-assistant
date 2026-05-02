# -*- coding: utf-8 -*-
from __future__ import annotations

import re
from typing import Any

API_PREFIX = "/api/v1"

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


def _to_dict(obj: Any) -> dict[str, Any]:
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    if hasattr(obj, "dict"):
        return obj.dict()
    if isinstance(obj, dict):
        return obj
    return {}


def canonicalize_resource_name(resource: str) -> str:
    raw = str(resource or "").strip().strip("/").lower()
    mapping = {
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
    return mapping.get(raw, raw)


def normalize_path(path: str) -> str:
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


def resolve_ui_api_alias(path: str) -> str:
    normalized = normalize_path(path)
    alias_target = UI_API_ALIAS_MAP.get(normalized)
    if alias_target:
        return normalize_path(alias_target)
    return normalized


def infer_resource_from_path(path: str) -> str:
    norm = normalize_path(path)
    parts = [p for p in norm.split("/") if p]

    # Canonical path is /api/v1/{resource}
    if len(parts) >= 3 and parts[0] == "api" and parts[1] == "v1":
        return canonicalize_resource_name(parts[2])

    # Backward-compatible fallback.
    if len(parts) >= 2 and parts[0] == "v1":
        return canonicalize_resource_name(parts[1])

    return ""


def endpoint_label(endpoint: dict[str, Any]) -> str:
    method = str(endpoint.get("method") or "").upper() or "?"
    path = normalize_path(str(endpoint.get("path") or ""))
    return f"{method} {path}"


def call_label(call: dict[str, Any]) -> str:
    method = str(call.get("method") or "").upper() or "?"
    path = normalize_path(str(call.get("path") or ""))
    return f"{method} {path}"


def build_story_catalog(stories: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    catalog: dict[str, dict[str, Any]] = {}
    for story in stories:
        sid = str(story.get("id") or "").strip()
        if sid:
            catalog[sid] = story
    return catalog


def collect_devplan_story_ids(dev_plan: Any) -> set[str]:
    dp = _to_dict(dev_plan)

    task_story_ids = {
        str(sid).strip()
        for task in list(dp.get("tasks") or [])
        for sid in list(task.get("story_ids") or [])
        if str(sid).strip()
    }

    contract_story_ids = {
        str(sid).strip()
        for contract in list(dp.get("ui_contracts") or [])
        for sid in list(contract.get("derived_from_story_ids") or [])
        if str(sid).strip()
    }

    endpoint_story_ids = {
        str(sid).strip()
        for endpoint in list(dp.get("api_endpoints") or [])
        for sid in list(endpoint.get("derived_from_story_ids") or [])
        if str(sid).strip()
    }

    return task_story_ids | contract_story_ids | endpoint_story_ids


def validate_traceability_story_source(
    *,
    stories: list[dict[str, Any]],
    dev_plan: Any,
) -> dict[str, Any]:
    story_ids = {
        str(s.get("id") or "").strip()
        for s in stories
        if str(s.get("id") or "").strip()
    }
    devplan_story_ids = collect_devplan_story_ids(dev_plan)

    missing_from_input = sorted(devplan_story_ids - story_ids)
    extra_in_input = sorted(story_ids - devplan_story_ids)

    return {
        "input_story_count": len(story_ids),
        "devplan_story_count": len(devplan_story_ids),
        "missing_from_input": missing_from_input,
        "extra_in_input": extra_in_input,
        "story_id_source_aligned": len(missing_from_input) == 0,
    }


def _infer_persona_from_permissions(
    *,
    matched_contracts: list[dict[str, Any]],
    matched_endpoints: list[dict[str, Any]],
) -> str:
    roles: list[str] = []
    for contract in matched_contracts:
        roles.extend([str(r).strip() for r in list(contract.get("permissions_required") or []) if str(r).strip()])
    for endpoint in matched_endpoints:
        roles.extend([str(r).strip() for r in list(endpoint.get("authz") or []) if str(r).strip()])
    if not roles:
        return ""
    return sorted(set(roles), key=lambda x: x.lower())[0]


def _infer_journey_from_screen(matched_contracts: list[dict[str, Any]]) -> str:
    for contract in matched_contracts:
        screen = str(contract.get("screen_name") or "").strip().lower()
        if "appointment" in screen:
            return "appointment_management"
        if "lab" in screen:
            return "lab_management"
        if "billing" in screen or "invoice" in screen or "payment" in screen:
            return "billing_and_payments"
        if "audit" in screen or "compliance" in screen:
            return "audit_and_compliance"
        if "monitor" in screen or "discharge" in screen:
            return "patient_monitoring"
    return ""


def build_story_technical_traceability(
    *,
    stories: list[dict[str, Any]],
    dev_plan: Any,
    uiux_pack: Any = None,
) -> list[dict[str, Any]]:
    dp = _to_dict(dev_plan)
    endpoints = list(dp.get("api_endpoints") or [])
    models = list(dp.get("data_models") or [])
    contracts = list(dp.get("ui_contracts") or [])
    tasks = list(dp.get("tasks") or [])
    story_catalog = build_story_catalog(stories)
    available_model_names = {
        str(model.get("name") or "").strip()
        for model in models
        if str(model.get("name") or "").strip()
    }

    for endpoint in endpoints:
        endpoint["method"] = str(endpoint.get("method") or "").upper()
        endpoint["path"] = normalize_path(str(endpoint.get("path") or ""))
        endpoint["resource"] = canonicalize_resource_name(
            str(endpoint.get("resource") or "") or infer_resource_from_path(str(endpoint.get("path") or ""))
        )
    for contract in contracts:
        calls = []
        for call in list(contract.get("api_calls") or []):
            calls.append(
                {
                    "method": str(call.get("method") or "").upper(),
                    "path": normalize_path(str(call.get("path") or "")),
                    "purpose": str(call.get("purpose") or ""),
                }
            )
        contract["api_calls"] = calls

    devplan_story_ids = sorted(
        {
            str(sid).strip()
            for task in tasks
            for sid in list(task.get("story_ids") or [])
            if str(sid).strip()
        }
        | {
            str(sid).strip()
            for contract in contracts
            for sid in list(contract.get("derived_from_story_ids") or [])
            if str(sid).strip()
        }
        | {
            str(sid).strip()
            for endpoint in endpoints
            for sid in list(endpoint.get("derived_from_story_ids") or [])
            if str(sid).strip()
        }
    )

    devplan_story_id_set = set(devplan_story_ids)
    ordered_story_ids = [sid for sid in story_catalog.keys() if sid in devplan_story_id_set]
    for sid in devplan_story_ids:
        if sid not in ordered_story_ids:
            ordered_story_ids.append(sid)

    rows: list[dict[str, Any]] = []
    unresolved_by_key: dict[tuple[str, str, str, str], dict[str, Any]] = {}

    endpoint_by_key = {
        (str(endpoint.get("method") or "").upper(), normalize_path(str(endpoint.get("path") or ""))): endpoint
        for endpoint in endpoints
    }

    for sid in ordered_story_ids:
        story = story_catalog.get(sid, {})

        matched_contracts = [
            contract
            for contract in contracts
            if sid in {str(x).strip() for x in list(contract.get("derived_from_story_ids") or []) if str(x).strip()}
        ]

        contract_calls_with_context: list[dict[str, str]] = []
        for contract in matched_contracts:
            screen_id = str(contract.get("screen_id") or "").strip()
            screen_name = str(contract.get("screen_name") or "").strip()
            contract_id = str(contract.get("contract_id") or "").strip()
            for call in list(contract.get("api_calls") or []):
                method = str(call.get("method") or "").upper()
                path = resolve_ui_api_alias(str(call.get("path") or ""))
                contract_calls_with_context.append(
                    {
                        "method": method,
                        "path": path,
                        "screen_id": screen_id,
                        "screen_name": screen_name,
                        "contract_id": contract_id,
                    }
                )

        contract_call_keys = {
            (
                str(call.get("method") or "").upper(),
                str(call.get("path") or ""),
            )
            for call in contract_calls_with_context
        }

        matched_endpoints = [
            endpoint
            for endpoint in endpoints
            if sid in {str(x).strip() for x in list(endpoint.get("derived_from_story_ids") or []) if str(x).strip()}
        ]
        matched_endpoint_keys = {
            (str(endpoint.get("method") or "").upper(), normalize_path(str(endpoint.get("path") or "")))
            for endpoint in matched_endpoints
        }
        if contract_call_keys:
            for key in sorted(contract_call_keys):
                endpoint = endpoint_by_key.get(key)
                if endpoint:
                    if key not in matched_endpoint_keys:
                        matched_endpoints.append(endpoint)
                        matched_endpoint_keys.add(key)
        for call in contract_calls_with_context:
            call_key = (
                call["method"],
                call["path"],
                call["screen_id"],
                call["contract_id"],
            )
            if (call["method"], call["path"]) not in endpoint_by_key:
                unresolved_by_key[call_key] = {
                    "method": call["method"],
                    "path": call["path"],
                    "screen_id": call["screen_id"],
                    "screen_name": call["screen_name"],
                    "contract_id": call["contract_id"],
                }

        trace_hints = story.get("trace_hints") or {}
        entity_hints = set(story.get("entities") or [])
        entity_hints |= set(trace_hints.get("entity_hints") or [])

        matched_model_names: set[str] = set()
        for endpoint in matched_endpoints:
            resource = canonicalize_resource_name(str(endpoint.get("resource") or ""))
            matched_model_names.update(RESOURCE_TO_MODEL_MAP.get(resource, []))
        matched_model_names.update(entity_hints)
        matched_model_names = matched_model_names & available_model_names

        permissions = sorted(
            {
                role
                for endpoint in matched_endpoints
                for role in list(endpoint.get("authz") or [])
                if str(role).strip()
            }
            | {
                role
                for contract in matched_contracts
                for role in list(contract.get("permissions_required") or [])
                if str(role).strip()
            }
        )

        audit_events = sorted(
            {
                event
                for contract in matched_contracts
                for event in list(contract.get("audit_events_emitted") or [])
                if str(event).strip()
            }
        )
        screen_names = sorted(
            {
                str(contract.get("screen_name") or "").strip()
                for contract in matched_contracts
                if str(contract.get("screen_name") or "").strip()
            }
        )

        if not story:
            story = {
                "id": sid,
                "persona": _infer_persona_from_permissions(
                    matched_contracts=matched_contracts,
                    matched_endpoints=matched_endpoints,
                ),
                "journey": _infer_journey_from_screen(matched_contracts),
                "title": "",
            }

        rows.append(
            {
                "story_id": sid,
                "title": story.get("title") or "",
                "persona": story.get("persona") or "",
                "journey": story.get("journey") or "",
                "endpoints": [endpoint_label(endpoint) for endpoint in matched_endpoints],
                "contract_api_calls": [
                    f"{method} {path}"
                    for method, path in sorted(
                        {
                            (str(c.get("method") or ""), str(c.get("path") or ""))
                            for c in contract_calls_with_context
                        }
                    )
                ],
                "data_models": sorted(matched_model_names),
                "screens": screen_names,
                "permissions": permissions,
                "audit_events": audit_events,
            }
        )

    unresolved_ui_calls = list(unresolved_by_key.values())
    # attach unresolved metadata for evaluators that inspect returned rows only
    if rows:
        rows[0]["_unresolved_ui_calls"] = list(unresolved_ui_calls)
        rows[0]["_unresolved_ui_call_count"] = len(unresolved_ui_calls)
    return rows


def evaluate_traceability_quality(
    *,
    stories: list[dict[str, Any]],
    dev_plan: Any,
    uiux_pack: Any = None,
) -> dict[str, Any]:
    return build_traceability_summary(
        stories=stories,
        dev_plan=dev_plan,
        uiux_pack=uiux_pack,
    )


def build_traceability_summary(
    *,
    stories: list[dict[str, Any]],
    dev_plan: Any,
    uiux_pack: Any = None,
) -> dict[str, Any]:
    source = validate_traceability_story_source(stories=stories, dev_plan=dev_plan)
    rows = build_story_technical_traceability(stories=stories, dev_plan=dev_plan, uiux_pack=uiux_pack)
    total = len(rows)
    rows_with_endpoints = sum(
        1 for row in rows if list(row.get("endpoints") or []) or list(row.get("contract_api_calls") or [])
    )
    with_models = sum(1 for row in rows if list(row.get("data_models") or []))
    rows_with_screens = sum(1 for row in rows if list(row.get("screens") or []))
    rows_with_permissions = sum(1 for row in rows if list(row.get("permissions") or []))
    rows_with_audits = sum(1 for row in rows if list(row.get("audit_events") or []))
    endpoint_mapping_coverage = round(rows_with_endpoints / max(1, total), 4)
    model_mapping_coverage = round(with_models / max(1, total), 4)
    screen_mapping_coverage = round(rows_with_screens / max(1, total), 4)
    permission_mapping_coverage = round(rows_with_permissions / max(1, total), 4)
    audit_mapping_coverage = round(rows_with_audits / max(1, total), 4)
    blank_persona_count = sum(1 for row in rows if not str(row.get("persona") or "").strip())
    blank_journey_count = sum(1 for row in rows if not str(row.get("journey") or "").strip())
    unresolved_ui_calls: list[dict[str, Any]] = []
    if rows:
        unresolved_ui_calls = list(rows[0].get("_unresolved_ui_calls") or [])
    unresolved_ui_call_count = len(unresolved_ui_calls)
    return {
        "source_check": source,
        "trace_row_count": total,
        "rows_with_endpoint_mapping": rows_with_endpoints,
        "rows_with_models": with_models,
        "rows_with_screen_mapping": rows_with_screens,
        "rows_with_permission_mapping": rows_with_permissions,
        "rows_with_audit_mapping": rows_with_audits,
        "endpoint_mapping_coverage": endpoint_mapping_coverage,
        "model_mapping_coverage": model_mapping_coverage,
        "screen_mapping_coverage": screen_mapping_coverage,
        "permission_mapping_coverage": permission_mapping_coverage,
        "audit_mapping_coverage": audit_mapping_coverage,
        "blank_persona_count": blank_persona_count,
        "blank_journey_count": blank_journey_count,
        "unresolved_ui_calls": unresolved_ui_calls,
        "unresolved_ui_call_count": unresolved_ui_call_count,
    }
