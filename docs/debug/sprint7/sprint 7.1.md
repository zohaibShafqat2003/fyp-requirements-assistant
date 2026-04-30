Sprint 7.1 Implementation Guide
LeadDev Artifact Consistency, Traceability Repair, Checker Alignment, and Soft-Delete Cleanup

Your Sprint 7 base is working now. The unified artifact leaddev_engineering_spec.md is generated and contains the required sections: architecture notes, API specification, data models, story-to-technical traceability, tasks, NFRs, UI contracts, error envelope, and deployment notes. It also shows a rich API section with 119 endpoints and 26 data models.

Sprint 7.1 should not change DDA, RAG, System Analyst, or BA generation. This sprint is a LeadDev consistency and artifact-quality patch.

🎯 Sprint 7.1 Goal

By the end of Sprint 7.1:

✅ leaddev_engineering_spec.md remains the single combined API + DevPlan artifact
✅ story IDs in traceability match DevPlan tasks and UI contracts
✅ traceability table shows screen names, permissions, and audit events
✅ PATCH/DELETE repair only applies to real resources, not action/query endpoints
✅ soft-delete endpoints align with deleted_at model fields
✅ LeadDev readiness checker and old completeness checker use the same logic
✅ dependency warnings are removed
✅ bundle output is developer-ready and internally consistent

Phase 0 — Create branch and freeze current failing baseline
Problem

You already have a good Sprint 7 output, but Section 4 of the markdown is not reliable. The artifact exists, but the traceability table contains mismatched story IDs and many empty values for endpoints, screens, permissions, and audit events.

Solution

Create a dedicated patch branch:

git checkout main
git pull origin main
git checkout -b sprint7-1-leaddev-consistency-fixes

Save the current failing files:

leaddev_engineering_spec.md
GET /maf/threads/{run_id}/leaddev_agent
GET /maf/debug/state/{run_id}/LeadDev_Plan
GET /maf/download/{run_id}/info

These will be your before/after comparison.

Phase 1 — Fix traceability story ID mismatch
Problem

In the markdown, the traceability table uses story IDs such as:

story_126ec022
story_790c767b
story_e1bee57d

But the DevPlan tasks and UI contracts use different story IDs such as:

story_3216ab76
story_a8315671
story_c51c35fc
story_8aa5df01
story_145984a9

This means the traceability composer is probably using an older or different story list.

Solution

Make leaddev_engineering_spec.md use the same final state stories that LeadDev used.

File to check
apps/api/maf/tools/compose.py

Find where this is called:

compose_leaddev_engineering_spec(...)

Make sure it passes final state.stories, not old/native stories.

Expected pattern:

leaddev_engineering_spec_bytes = compose_leaddev_engineering_spec(
    dev_plan=state.dev_plan,
    stories=state.stories,
    uiux_pack=state.uiux_pack,
)

Avoid this:

stories=native_stories
stories=initial_stories
stories=old_story_artifact
stories=business_stories_before_repair
Add guard check

Create or update:

apps/api/composer/leaddev_traceability.py

Add:

from __future__ import annotations

from typing import Any


def _to_dict(obj: Any) -> dict:
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    if hasattr(obj, "dict"):
        return obj.dict()
    if isinstance(obj, dict):
        return obj
    return {}


def collect_devplan_story_ids(dev_plan: Any) -> set[str]:
    dp = _to_dict(dev_plan)

    task_story_ids = {
        sid
        for task in dp.get("tasks", []) or []
        for sid in task.get("story_ids", []) or []
    }

    contract_story_ids = {
        sid
        for contract in dp.get("ui_contracts", []) or []
        for sid in contract.get("derived_from_story_ids", []) or []
    }

    endpoint_story_ids = {
        sid
        for endpoint in dp.get("api_endpoints", []) or []
        for sid in endpoint.get("derived_from_story_ids", []) or []
    }

    return task_story_ids | contract_story_ids | endpoint_story_ids


def validate_traceability_story_source(
    *,
    stories: list[dict[str, Any]],
    dev_plan: Any,
) -> dict[str, Any]:
    story_ids = {str(s.get("id")) for s in stories if s.get("id")}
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

In compose_leaddev_engineering_spec, run this before rendering Section 4:

traceability_source_check = validate_traceability_story_source(
    stories=stories,
    dev_plan=dev_plan,
)

Add it near the top of the markdown:

## Traceability Source Check

- Input story count:
- DevPlan story count:
- Story source aligned:

For acceptance:

story_id_source_aligned = true
Phase 2 — Rebuild traceability from UI contracts first
Problem

The UI Contracts section is strong and has:

screen_name
derived_from_story_ids
permissions_required
audit_events_emitted
api_calls

But the traceability table shows many rows like:

UI Screen(s) = -
Audit Event(s) = -
Permission(s) = -

That means the traceability builder is not using dev_plan.ui_contracts properly.

Solution

Use ui_contracts as the primary mapping source.

Replace or update:

apps/api/composer/leaddev_traceability.py

Use this logic:

from __future__ import annotations

from typing import Any


def _to_dict(obj: Any) -> dict:
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    if hasattr(obj, "dict"):
        return obj.dict()
    if isinstance(obj, dict):
        return obj
    return {}


def normalize_path(path: str) -> str:
    path = str(path or "").strip()
    path = path.split("?")[0]
    return path.rstrip("/")


def endpoint_label(endpoint: dict[str, Any]) -> str:
    return f"{endpoint.get('method')} {endpoint.get('path')}"


def call_label(call: dict[str, Any]) -> str:
    return f"{call.get('method')} {normalize_path(call.get('path'))}"


def build_story_catalog(stories: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {
        str(story.get("id")): story
        for story in stories
        if story.get("id")
    }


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

    devplan_story_ids = sorted({
        sid
        for task in tasks
        for sid in task.get("story_ids", []) or []
    } | {
        sid
        for contract in contracts
        for sid in contract.get("derived_from_story_ids", []) or []
    } | {
        sid
        for endpoint in endpoints
        for sid in endpoint.get("derived_from_story_ids", []) or []
    })

    ordered_story_ids = [
        sid for sid in story_catalog.keys()
        if sid in set(devplan_story_ids)
    ]

    for sid in devplan_story_ids:
        if sid not in ordered_story_ids:
            ordered_story_ids.append(sid)

    rows: list[dict[str, Any]] = []

    for sid in ordered_story_ids:
        story = story_catalog.get(sid, {})

        matched_contracts = [
            contract for contract in contracts
            if sid in (contract.get("derived_from_story_ids") or [])
        ]

        contract_api_calls = []
        for contract in matched_contracts:
            contract_api_calls.extend(contract.get("api_calls") or [])

        contract_call_keys = {
            (
                str(call.get("method") or "").upper(),
                normalize_path(call.get("path") or ""),
            )
            for call in contract_api_calls
        }

        matched_endpoints = [
            ep for ep in endpoints
            if sid in (ep.get("derived_from_story_ids") or [])
        ]

        if not matched_endpoints and contract_call_keys:
            matched_endpoints = [
                ep for ep in endpoints
                if (
                    str(ep.get("method") or "").upper(),
                    normalize_path(ep.get("path") or ""),
                ) in contract_call_keys
            ]

        entity_hints = set(story.get("entities") or [])
        trace_hints = story.get("trace_hints") or {}
        entity_hints |= set(trace_hints.get("entity_hints") or [])

        matched_models = [
            model for model in models
            if model.get("name") in entity_hints
        ]

        permissions = sorted({
            role
            for contract in matched_contracts
            for role in contract.get("permissions_required", []) or []
        } | {
            role
            for ep in matched_endpoints
            for role in ep.get("authz", []) or []
        })

        audit_events = sorted({
            event
            for contract in matched_contracts
            for event in contract.get("audit_events_emitted", []) or []
        })

        screen_names = sorted({
            contract.get("screen_name")
            for contract in matched_contracts
            if contract.get("screen_name")
        })

        rows.append({
            "story_id": sid,
            "title": story.get("title") or "",
            "persona": story.get("persona") or "",
            "journey": story.get("journey") or "",
            "endpoints": [endpoint_label(ep) for ep in matched_endpoints],
            "data_models": [model.get("name") for model in matched_models],
            "screens": screen_names,
            "permissions": permissions,
            "audit_events": audit_events,
        })

    return rows
Phase 3 — Improve traceability table rendering
Problem

Even after mapping is fixed, the table can become too wide and hard to read.

Solution

Keep the table, but add summary metrics above it.

In:

apps/api/composer/leaddev_engineering_spec.py

Before rendering the traceability table, add:

trace_rows = build_story_technical_traceability(
    stories=stories,
    dev_plan=dev_plan,
    uiux_pack=uiux_pack,
)

total_rows = len(trace_rows)
rows_with_endpoints = sum(1 for r in trace_rows if r["endpoints"])
rows_with_models = sum(1 for r in trace_rows if r["data_models"])
rows_with_screens = sum(1 for r in trace_rows if r["screens"])
rows_with_permissions = sum(1 for r in trace_rows if r["permissions"])
rows_with_audits = sum(1 for r in trace_rows if r["audit_events"])

lines.append("### 4.1 Traceability Coverage Summary")
lines.append("")
lines.append(f"- Stories mapped: {total_rows}")
lines.append(f"- Stories with endpoint mapping: {rows_with_endpoints}/{total_rows}")
lines.append(f"- Stories with data model mapping: {rows_with_models}/{total_rows}")
lines.append(f"- Stories with UI screen mapping: {rows_with_screens}/{total_rows}")
lines.append(f"- Stories with permission mapping: {rows_with_permissions}/{total_rows}")
lines.append(f"- Stories with audit event mapping: {rows_with_audits}/{total_rows}")
lines.append("")

Acceptance target:

stories with endpoint mapping >= 90%
stories with UI screen mapping >= 90%
stories with permission mapping >= 90%
stories with audit event mapping >= 90%
Phase 4 — Stop adding PATCH/DELETE to action/query endpoints
Problem

The repair logic is over-aggressive. It creates endpoints like:

DELETE /v1/audit-logs/verify/{id}
PATCH /v1/audit-logs/query/{id}
DELETE /v1/users/{id}/roles/{id}
DELETE /v1/drugs/{drug1},{drug2}/interactions/{id}
DELETE /v1/admissions/{id}/bed/{id}

These are not clean REST resource endpoints. They are actions, queries, or nested operations.

Solution

Only add PATCH/DELETE to real resource collections.

Update:

apps/api/maf/agents/leaddev_readiness.py

Add:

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

Add helper:

def is_repairable_resource(resource: str) -> bool:
    resource = str(resource or "").strip().strip("/")

    if not resource:
        return False

    if "/" in resource:
        return False

    if resource in ACTION_OR_QUERY_RESOURCE_PARTS:
        return False

    if resource not in REPAIRABLE_RESOURCE_ALLOWLIST:
        return False

    return True

Then inside add_patch_delete_endpoints():

resources = sorted({
    str(ep.get("resource") or "").strip().strip("/")
    for ep in endpoints
    if is_repairable_resource(str(ep.get("resource") or ""))
})

Acceptance check:

No generated PATCH/DELETE for:
audit-logs/verify
audit-logs/query
users/{id}/roles
admissions/{id}/bed
admissions/{id}/transfer
payments/{id}/receipt
prescriptions/{id}/dispense
drugs/{drug1},{drug2}/interactions
Phase 5 — Align soft-delete endpoints with data models
Problem

The API section says many records support soft delete, but the data models often do not include:

deleted_at

For example, models like Appointment, Admission, Invoice, Payment, Prescription, LabOrder, and LabResult do not show deleted_at, while DELETE endpoints exist for some of them.

Solution

Add deleted_at to mutable business models, except audit/log/integrity models.

Update:

apps/api/maf/agents/leaddev_readiness.py

Add:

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


def repair_soft_delete_fields(dev_plan: dict) -> tuple[dict, dict]:
    fixed = 0

    for model in dev_plan.get("data_models", []) or []:
        name = str(model.get("name") or "")

        if name in SOFT_DELETE_EXEMPT_MODELS:
            continue

        fields = list(model.get("fields") or [])
        field_names = {
            str(field.get("name") or "")
            for field in fields
        }

        if "deleted_at" not in field_names:
            fields.append(dict(SOFT_DELETE_FIELD))
            model["fields"] = fields
            fixed += 1

    return dev_plan, {
        "soft_delete_fields_added": fixed
    }

Apply it in runner after endpoint repair:

dev_plan_dict, soft_delete_summary = repair_soft_delete_fields(dev_plan_dict)

Include it in readiness summary:

state.leaddev_readiness_summary = {
    **endpoint_repair_summary,
    **task_repair_summary,
    **soft_delete_summary,
    **readiness_summary,
}

Acceptance:

All mutable models have deleted_at.
AuditLogs may remain exempt.
No DELETE endpoint exists for a model that cannot soft-delete.
Phase 6 — Fix task dependency warnings
Problem

The readiness checker still reported missing dependencies for:

task_001_db_setup
task_004_secrets_management
task_006_api_gateway
task_010_cache_infra

task_001_db_setup is the root task, so it should not be counted. The others need deterministic dependencies.

Solution

Update dependency repair.

In:

apps/api/maf/agents/leaddev_readiness.py

Use:

ROOT_TASK_IDS = {
    "task_001_db_setup",
    "infra_db",
    "task_db_setup",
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
}

Update missing dependency check:

def missing_dependency_task_ids(tasks: list[dict]) -> list[str]:
    return [
        str(task.get("id") or "")
        for task in tasks
        if str(task.get("id") or "") not in ROOT_TASK_IDS
        and not list(task.get("depends_on") or [])
    ]

Acceptance:

"missing_dependency_task_ids": []
Phase 7 — Fix old completeness checker false positives
Problem

The old checker still says:

Missing mandatory task category: rbac
Missing mandatory task category: encryption
Missing mandatory task category: secrets
Missing mandatory task category: compliance
Missing mandatory task category: ratelimiting
Missing mandatory task category: errormiddleware

But the readiness checker already detects these capabilities as true. The old checker is incorrectly looking at task.category.

Solution

Make old checker import the same capability detector.

Wherever dev_plan_completeness_warnings is generated, replace category-only checks with:

from maf.agents.leaddev_readiness import detect_task_capabilities

Then:

task_capabilities = detect_task_capabilities(tasks)

for capability, present in task_capabilities.items():
    if not present:
        warnings.append(f"Missing mandatory task capability: {capability}.")

Remove this old logic:

required_categories = {"rbac", "encryption", "secrets", ...}
task_categories = {task["category"] for task in tasks}

Acceptance:

No false missing category warnings for RBAC/encryption/secrets/compliance/rate limiting/error middleware.
Phase 8 — Fix feature task story ID checker
Problem

The old checker says many feature tasks are missing story IDs, but actual feature API tasks already have story IDs.

It is probably treating infrastructure, UI, testing, and documentation tasks as feature tasks.

Solution

Use strict feature detection.

In:

apps/api/maf/agents/leaddev_readiness.py

Add:

def is_feature_task(task: dict) -> bool:
    category = str(task.get("category") or "").lower()
    task_id = str(task.get("id") or "").lower()
    title = str(task.get("title") or "").lower()

    if category != "feature":
        return False

    return (
        "_api" in task_id
        or "api endpoint" in title
        or "api endpoints" in title
    )


def feature_tasks_missing_story_ids(tasks: list[dict]) -> list[str]:
    return [
        str(task.get("id") or "")
        for task in tasks
        if is_feature_task(task)
        and not list(task.get("story_ids") or [])
    ]

Use this function in both:

leaddev_readiness_checked
dev_plan_completeness_warnings

Acceptance:

"missing_story_id_task_ids": []
Phase 9 — Re-run LeadDev readiness after all repairs
Problem

Earlier, readiness repair and old checker were running independently, causing different warning counts.

Solution

Run all deterministic repairs before both checkers.

Correct order in LeadDev_Plan runner:

dev_plan_dict, endpoint_repair_summary = add_patch_delete_endpoints(dev_plan_dict)
dev_plan_dict, task_repair_summary = repair_task_dependencies(dev_plan_dict)
dev_plan_dict, soft_delete_summary = repair_soft_delete_fields(dev_plan_dict)

readiness_summary = summarize_leaddev_readiness(dev_plan_dict)
completeness_summary = summarize_devplan_completeness(dev_plan_dict)

Then save the repaired plan:

state = state.model_copy(update={
    "dev_plan": DevPlan.model_validate(dev_plan_dict),
    "leaddev_readiness_summary": {
        **endpoint_repair_summary,
        **task_repair_summary,
        **soft_delete_summary,
        **readiness_summary,
    },
})

Acceptance:

"leaddev_readiness_checked": {
  "warning_count": 0,
  "has_patch_endpoints": true,
  "has_delete_endpoints": true
}

And old checker should ideally be:

"dev_plan_completeness_warnings": {
  "warning_count": 0
}

A maximum of 1–2 minor warnings is acceptable only if they are real and not false positives.

Phase 10 — Add tests
Test 1 — traceability story IDs match DevPlan

Create:

apps/api/tests/sprint7_1/test_traceability_story_ids.py
def test_traceability_story_ids_match_devplan(stories, dev_plan):
    rows = build_story_technical_traceability(
        stories=stories,
        dev_plan=dev_plan,
        uiux_pack=None,
    )

    row_ids = {row["story_id"] for row in rows}

    devplan_ids = collect_devplan_story_ids(dev_plan)

    assert devplan_ids.issubset(row_ids)
Test 2 — traceability uses UI contracts
def test_traceability_uses_ui_contracts_for_screens_and_audits(stories, dev_plan):
    rows = build_story_technical_traceability(
        stories=stories,
        dev_plan=dev_plan,
        uiux_pack=None,
    )

    rows_with_contracts = [
        row for row in rows
        if row["screens"] or row["audit_events"]
    ]

    assert rows_with_contracts
    assert any(row["screens"] for row in rows)
    assert any(row["audit_events"] for row in rows)
Test 3 — endpoint repair skips action resources
def test_endpoint_repair_skips_action_resources(dev_plan):
    repaired, _ = add_patch_delete_endpoints(dev_plan)

    bad_paths = [
        "/audit-logs/verify/{id}",
        "/audit-logs/query/{id}",
        "/users/{id}/roles/{id}",
        "/admissions/{id}/bed/{id}",
        "/payments/{id}/receipt/{id}",
        "/prescriptions/{id}/dispense/{id}",
    ]

    endpoint_paths = {
        ep["path"].replace("/v1", "")
        for ep in repaired["api_endpoints"]
    }

    for bad in bad_paths:
        assert bad not in endpoint_paths
Test 4 — soft-delete fields align with DELETE endpoints
def test_soft_delete_fields_added_to_mutable_models(dev_plan):
    repaired, summary = repair_soft_delete_fields(dev_plan)

    for model in repaired["data_models"]:
        if model["name"] in SOFT_DELETE_EXEMPT_MODELS:
            continue

        field_names = {field["name"] for field in model.get("fields", [])}
        assert "deleted_at" in field_names
Test 5 — task dependency repair
def test_task_dependency_repair_removes_missing_dependency_warnings(dev_plan):
    repaired, _ = repair_task_dependencies(dev_plan)

    missing = missing_dependency_task_ids(repaired["tasks"])

    assert missing == []
Test 6 — old checker and readiness checker agree
def test_old_checker_uses_same_capability_logic(dev_plan):
    readiness = summarize_leaddev_readiness(dev_plan)
    completeness = summarize_devplan_completeness(dev_plan)

    false_category_warnings = [
        warning for warning in completeness["warnings"]
        if "Missing mandatory task category" in warning
    ]

    assert false_category_warnings == []
    assert readiness["task_capabilities"]["rbac"] is True
    assert readiness["task_capabilities"]["errormiddleware"] is True
Phase 11 — Manual verification using Postman
11.1 Run benchmark
POST http://localhost:8000/maf/hello
Content-Type: application/json

Save:

run_id
session_id
11.2 Check LeadDev source
GET /maf/threads/{run_id}/leaddev_agent

Expected:

{
  "content": "leaddev_source_selected",
  "content_json": {
    "mode": "active",
    "source": "llm",
    "fallback_reason": null,
    "af_called": true,
    "af_ok": true
  }
}
11.3 Check readiness
GET /maf/threads/{run_id}/leaddev_agent
GET /maf/debug/state/{run_id}/LeadDev_Plan

Expected:

{
  "content": "leaddev_readiness_checked",
  "content_json": {
    "warning_count": 0,
    "has_patch_endpoints": true,
    "has_delete_endpoints": true,
    "missing_story_id_task_ids": [],
    "missing_dependency_task_ids": [],
    "task_capabilities": {
      "rbac": true,
      "secrets": true,
      "compliance": true,
      "encryption": true,
      "ratelimiting": true,
      "errormiddleware": true
    }
  }
}
11.4 Check old warnings
GET /maf/threads/{run_id}/leaddev_agent

Expected:

{
  "content": "dev_plan_completeness_warnings",
  "content_json": {
    "warning_count": 0
  }
}

Acceptable temporarily:

warning_count <= 2

Only if warnings are real, not false positives.

11.5 Check bundle
GET /maf/download/{run_id}/info

Expected file:

leaddev_engineering_spec.md
11.6 Open leaddev_engineering_spec.md

Check Section 4.

Expected:

Story IDs match Development Tasks and UI Contracts.
UI Screen(s) are populated.
Permission(s) are populated.
Audit Event(s) are populated.
Endpoint(s) are populated for most stories.

Bad signs:

Most UI Screen(s) = -
Most Audit Event(s) = -
Many Endpoint(s) = -
Story IDs do not appear in tasks or UI contracts.
Sprint 7.1 Acceptance Matrix
Area	Pass condition
Unified artifact	leaddev_engineering_spec.md exists in bundle
Artifact sections	Contains sections 1–9
LeadDev source	thread shows leaddev_source_selected.source = llm or valid fallback reason
Traceability story IDs	Section 4 story IDs match DevPlan tasks/UI contracts
Screen mapping	At least 90% rows have UI screen mapping
Permission mapping	At least 90% rows have permission mapping
Audit mapping	At least 90% rows have audit event mapping
Endpoint mapping	At least 90% rows have endpoint mapping
PATCH/DELETE repair	No fake PATCH/DELETE for action/query endpoints
Soft-delete consistency	DELETE endpoints align with models containing deleted_at
Dependency readiness	only root DB setup task may have empty depends_on
Old checker	no false mandatory category warnings
Feature task checker	only category=feature API tasks require story IDs
Determinism	rerunning same brief gives stable ordering and stable sections
Recommended implementation order

Follow this order exactly:

1. Fix compose.py to pass final state.stories into leaddev_engineering_spec.
2. Add traceability story source validation.
3. Rewrite build_story_technical_traceability() to use ui_contracts first.
4. Add traceability coverage summary to markdown.
5. Restrict PATCH/DELETE repair to real resource collections.
6. Add soft-delete repair for mutable models.
7. Fix ROOT_TASK_IDS and DEFAULT_DEPENDENCIES.
8. Update old completeness checker to reuse readiness capability logic.
9. Fix feature task story_id detection.
10. Add Sprint 7.1 tests.
11. Rerun hospital benchmark.
12. Verify LeadDev thread, debug state, bundle info, and Section 4 markdown.
Final Sprint 7.1 target

After the patch, your LeadDev thread should look like this:

{
  "content": "leaddev_readiness_checked",
  "content_json": {
    "warning_count": 0,
    "has_patch_endpoints": true,
    "has_delete_endpoints": true,
    "missing_story_id_task_ids": [],
    "missing_dependency_task_ids": [],
    "task_capabilities": {
      "rbac": true,
      "secrets": true,
      "compliance": true,
      "encryption": true,
      "ratelimiting": true,
      "errormiddleware": true
    }
  }
}
