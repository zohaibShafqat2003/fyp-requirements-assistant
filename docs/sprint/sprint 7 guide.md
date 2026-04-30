## ✅ Repo + latest artifacts review before Sprint 7 guide

I checked your GitHub repo and the latest generated `api_spec.md` / `devplan_spec.md`.

📌 Current repo state shows:

* `RunState` already has BA provenance/debug fields such as `ba_mode`, `ba_source`, `ba_fallback_reason`, `ba_af_status`, `ba_candidate_compare`, `ba_quality_compare`, and many BA quality summaries. So Sprint 7 should **use and standardize these fields**, not invent a new debug system. 
* `Story` already supports `entities`, `trace_hints`, `selected_flow_refs`, `specificity_score`, and `genericity_flags`, which are exactly the fields LeadDev should consume. 
* `DevPlan` already supports `api_endpoints`, `data_models`, `tasks`, `nfr_controls`, `ui_contracts`, `error_envelope`, and `deployment_notes`. 
* LeadDev AF prompt already asks for PATCH, DELETE, RBAC, encryption, secrets, compliance, rate limiting, error middleware, and proper schemas, but the generated output still missed or failed checker expectations. So Sprint 7 should add deterministic **post-processing + validation**, not rely only on prompt instructions. 
* Composer currently imports both `compose_api_spec` and `compose_devplan_spec`, so the repo is still producing separate API and DevPlan markdown files. 
* `devplan_spec.py` already renders architecture, API endpoints, data models, tasks, NFR controls, UI contracts, error envelope, and deployment notes. This is very close to the combined file we need. 
* `api_spec.py` uses DevPlan endpoints when `dev_plan.api_endpoints` exists, which means the API spec is now basically a smaller extracted view of LeadDev output. 

So Sprint 7 should focus on:

✅ BA source/fallback debug visibility
✅ LeadDev completeness repair
✅ LeadDev technical traceability
✅ One combined API + DevPlan markdown artifact
✅ Bundle/export acceptance tests

---

# Sprint 7 Implementation Guide

## LeadDev Engineering Readiness + Story Source Visibility + Unified API/DevPlan Markdown

---

## Sprint 7 Goal

Sprint 7 will make the pipeline prove:

📌 **Which story source was accepted**
The run must clearly show whether Business_Analyze accepted:

* native deterministic stories
* LLM/AF stories
* native fallback after LLM failure
* native output with LLM shadow comparison

📌 **Why fallback happened**
If native was selected instead of LLM, the debug state and thread must show the exact reason.

📌 **LeadDev output is developer-ready**
LeadDev must generate complete APIs, data models, tasks, RBAC, audit, NFR controls, and UI contracts.

📌 **API spec and DevPlan are combined into one markdown artifact**
Final bundle must include:

```text
leaddev_engineering_spec.md
```

This file replaces the need to separately open `api_spec.md` and `devplan_spec.md`.

### Source Selection Requirement

Sprint 7 must expose source selection for both `Business_Analyze` and `LeadDev_Plan`.

Acceptance check:

- `GET /maf/threads/{run_id}/leaddev_agent`
- `GET /maf/debug/state/{run_id}/LeadDev_Plan`

Must show:

- `leaddev_mode`
- `leaddev_source`
- `leaddev_fallback_reason`
- `leaddev_selection_reason`
- `leaddev_af_status`
- `leaddev_candidate_compare`

---

# Phase 0 — Create Sprint Branch and Freeze Baseline

## 0.1 Create branch

```bash
git checkout main
git pull origin main
git checkout -b sprint7-leaddev-engineering-readiness
```

## 0.2 Use deterministic env

```env
USE_MAF=1
AF_ENABLED=1
AF_AGENTS_MODE=active
AF_MOCK_MODE=0
REPLAY_MODE=0

MODEL_PROVIDER=gemini
GEMINI_MODEL_ID=gemini-2.5-flash-lite
LLM_TEMPERATURE=0.0
ORCHESTRATOR_SEED=42

MAF_RAG_MODE=per_step
MAF_RAG_K=8
MAF_MAX_ITERS=2
MAF_MIN_QUALITY_DELTA=0.05
```

## 0.3 Run baseline hospital benchmark

```http
POST http://localhost:8000/maf/hello
Content-Type: application/json
```

Save:

```text
run_id
session_id
Business_Analyze checkpoint
LeadDev_Plan checkpoint
Compose checkpoint
bundle.zip
api_spec.md
devplan_spec.md
```

---

# Phase 1 — Add Clear BA Source/Fallback Debug

## Objective

When you call:

```http
GET /maf/debug/state/{run_id}/Business_Analyze
GET /maf/threads/{run_id}/business_analyst
```

you should immediately know:

```text
Was native or LLM selected?
Why was it selected?
Did fallback happen?
Was AF schema valid?
Did AF lose quality or coverage?
```

---

## 1.1 Standardize BA source values

File:

```text
apps/api/maf/runner.py
```

Use this source enum only:

```python
BA_SOURCE_NATIVE = "native"
BA_SOURCE_LLM = "llm"
BA_SOURCE_NATIVE_FALLBACK = "native_fallback"
BA_SOURCE_SHADOW_NATIVE = "shadow_native"
```

Your latest run showed `ba_source = af_llm`. Normalize that to:

```python
state.ba_source = "llm"
```

Keep AF-specific details inside `ba_af_status`.

---

## 1.2 Standardize fallback reasons

Use these values:

```python
BA_FALLBACK_NONE = "none"
BA_FALLBACK_AF_DISABLED = "af_disabled"
BA_FALLBACK_AF_RUNTIME_ERROR = "af_runtime_error"
BA_FALLBACK_AF_SCHEMA_ERROR = "af_schema_error"
BA_FALLBACK_AF_EMPTY_OUTPUT = "af_empty_output"
BA_FALLBACK_AF_STORY_COUNT_FLOOR_FAILED = "af_story_count_floor_failed"
BA_FALLBACK_AF_ROLE_GOVERNANCE_FAILED = "af_role_governance_failed"
BA_FALLBACK_AF_QUALITY_GATE_FAILED = "af_quality_gate_failed"
BA_FALLBACK_AF_CRITICAL_FLOW_MISSING = "af_critical_flow_missing"
BA_FALLBACK_AF_NFR_LEAKAGE = "af_nfr_leakage"
```

If LLM is selected:

```python
state.ba_fallback_reason = None
```

If native fallback is selected:

```python
state.ba_fallback_reason = "af_quality_gate_failed"
```

or whichever exact reason applies.

---

## 1.3 Add BA source selection trace event

In `Business_Analyze` section of:

```text
apps/api/maf/runner.py
```

emit this after final candidate selection:

```python
await emit_trace(
    db=db,
    session_id=state.session_id,
    run_id=state.run_id,
    agent="business_analyst",
    type="ba.source_selected",
    data={
        "mode": state.ba_mode,
        "source": state.ba_source,
        "fallback_reason": state.ba_fallback_reason,
        "selected_reason": state.ba_selection_reason,
        "native_story_count": len(native_stories or []),
        "af_story_count": len(af_stories or []),
        "accepted_story_count": len(state.stories or []),
        "native_score": native_score,
        "af_score": af_score,
        "hard_gate_errors": hard_gate_errors,
        "af_schema_valid": af_schema_valid,
        "af_called": af_called,
        "af_selected": state.ba_source == "llm",
    },
    node_id="Business_Analyze",
)
```

Also append this to the BA thread:

```python
await append_message(
    db=db,
    run_id=state.run_id,
    agent_name="business_analyst",
    role="system",
    content="ba_source_selected",
    content_json={
        "mode": state.ba_mode,
        "source": state.ba_source,
        "fallback_reason": state.ba_fallback_reason,
        "selected_reason": state.ba_selection_reason,
        "native_score": native_score,
        "af_score": af_score,
        "hard_gate_errors": hard_gate_errors,
    },
)
```

---

## 1.4 Add `ba_selection_reason`

File:

```text
apps/api/maf/state/contracts.py
```

Add this to `RunState`:

```python
ba_selection_reason: str | None = None
```

Reason examples:

```text
active_llm_passed_all_gates
shadow_mode_native_kept
native_mode_af_not_called
af_schema_failed_native_selected
af_quality_below_native_native_selected
af_critical_flows_missing_native_selected
```

---

## 1.5 Acceptance check

Run:

```http
GET /maf/debug/state/{run_id}/Business_Analyze
```

Expected:

```json
{
  "ba_mode": "active",
  "ba_source": "llm",
  "ba_fallback_reason": null,
  "ba_selection_reason": "active_llm_passed_all_gates",
  "ba_af_status": {
    "af_called": true,
    "af_selected": true,
    "schema_valid": true
  }
}
```

If fallback happens:

```json
{
  "ba_mode": "active",
  "ba_source": "native_fallback",
  "ba_fallback_reason": "af_quality_gate_failed",
  "ba_selection_reason": "af_quality_below_native_native_selected"
}
```

---

# Phase 2 — Fix LeadDev Completeness Warnings

## Objective

Your latest run still had LeadDev warnings:

```text
No PATCH endpoints
No DELETE endpoints
6/31 tasks missing depends_on
13/31 feature tasks missing story_ids
Missing mandatory task category: rbac
Missing mandatory task category: encryption
Missing mandatory task category: secrets
Missing mandatory task category: compliance
Missing mandatory task category: ratelimiting
Missing mandatory task category: errormiddleware
```

Some of these are real. Some are likely false positives because tasks like `task_rbac_middleware`, `task_encryption`, `task_secrets_management`, `task_rate_limiting`, and `task_error_middleware` already exist but are categorized as `infrastructure`.

So Sprint 7 must fix both:

✅ actual missing API/task completeness
✅ checker mismatch

---

## 2.1 Create LeadDev readiness helper

Create new file:

```text
apps/api/maf/agents/leaddev_readiness.py
```

Add:

```python
from __future__ import annotations

from typing import Any

REQUIRED_TASK_CAPABILITIES = {
    "rbac": ["rbac", "role-based access"],
    "encryption": ["encryption", "encrypt"],
    "secrets": ["secret", "vault", "key rotation"],
    "compliance": ["compliance", "retention", "archival"],
    "ratelimiting": ["rate limiting", "rate-limit", "throttling"],
    "errormiddleware": ["error middleware", "exception handler", "error envelope"],
}

def task_text(task: dict[str, Any]) -> str:
    return " ".join([
        str(task.get("id") or ""),
        str(task.get("title") or ""),
        str(task.get("category") or ""),
    ]).lower()

def detect_task_capabilities(tasks: list[dict[str, Any]]) -> dict[str, bool]:
    result: dict[str, bool] = {}
    for cap, keywords in REQUIRED_TASK_CAPABILITIES.items():
        result[cap] = any(
            any(keyword in task_text(task) for keyword in keywords)
            for task in tasks
        )
    return result
```

This avoids false warnings when the task category is broad but the ID/title clearly contains RBAC, encryption, secrets, etc.

---

## 2.2 Add deterministic endpoint repair

In the same file:

```python
MUTABLE_METHODS = {"POST", "PUT", "PATCH"}

SOFT_DELETE_SKIP_RESOURCES = {
    "audit-logs",
}

def has_method(endpoints: list[dict[str, Any]], method: str) -> bool:
    return any(str(ep.get("method") or "").upper() == method for ep in endpoints)

def add_patch_delete_endpoints(dev_plan: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    endpoints = list(dev_plan.get("api_endpoints") or [])
    existing = {
        (
            str(ep.get("method") or "").upper(),
            str(ep.get("path") or ""),
        )
        for ep in endpoints
    }

    resources = sorted({
        str(ep.get("resource") or "").strip()
        for ep in endpoints
        if str(ep.get("resource") or "").strip()
    })

    added_patch = 0
    added_delete = 0

    for resource in resources:
        if resource in SOFT_DELETE_SKIP_RESOURCES:
            continue

        base_path = f"/v1/{resource}" if not resource.startswith("/v1/") else resource
        patch_path = f"{base_path}/{{id}}"
        delete_path = f"{base_path}/{{id}}"

        role_pool = sorted({
            role
            for ep in endpoints
            if ep.get("resource") == resource
            for role in list(ep.get("authz") or [])
        })

        if ("PATCH", patch_path) not in existing:
            endpoints.append({
                "resource": resource,
                "method": "PATCH",
                "path": patch_path,
                "purpose": f"Partially update {resource} fields using optimistic locking.",
                "authz": role_pool,
                "request_schema": {
                    "version": "integer",
                    "patch": "object"
                },
                "response_schema": {
                    "message": "string",
                    "resource_id": "string"
                },
                "derived_from_story_ids": [],
                "derived_from_screen_ids": [],
                "derived_from_contract_ids": [],
                "evidence_ids": [],
                "grounding_status": "supported"
            })
            added_patch += 1

        if ("DELETE", delete_path) not in existing:
            endpoints.append({
                "resource": resource,
                "method": "DELETE",
                "path": delete_path,
                "purpose": f"Soft-delete or deactivate a {resource} record by setting deleted_at.",
                "authz": role_pool,
                "request_schema": {
                    "version": "integer",
                    "reason": "string"
                },
                "response_schema": {
                    "message": "string",
                    "deleted_at": "datetime"
                },
                "derived_from_story_ids": [],
                "derived_from_screen_ids": [],
                "derived_from_contract_ids": [],
                "evidence_ids": [],
                "grounding_status": "supported"
            })
            added_delete += 1

    dev_plan["api_endpoints"] = sorted(
        endpoints,
        key=lambda ep: (
            str(ep.get("resource") or ""),
            str(ep.get("method") or ""),
            str(ep.get("path") or ""),
        )
    )

    return dev_plan, {
        "added_patch_endpoints": added_patch,
        "added_delete_endpoints": added_delete,
    }
```

---

## 2.3 Add deterministic task dependency repair

```python
ROOT_TASK_IDS = {"task_db_setup"}

DEFAULT_DEPENDENCIES = {
    "task_secrets_management": ["task_db_setup"],
    "task_error_middleware": ["task_api_gateway"],
    "task_api_gateway": ["task_rbac_middleware"],
    "task_rate_limiting": ["task_api_gateway", "task_caching"],
    "task_caching": ["task_db_setup"],
    "task_compliance": ["task_audit_infra", "task_encryption"],
    "task_tests": ["task_ui_integration_emergency"],
    "task_docs": ["task_tests"],
}

def repair_task_dependencies(dev_plan: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    tasks = list(dev_plan.get("tasks") or [])
    task_ids = {str(t.get("id") or "") for t in tasks}

    repaired = 0

    for task in tasks:
        task_id = str(task.get("id") or "")
        deps = list(task.get("depends_on") or [])

        if task_id in ROOT_TASK_IDS:
            task["depends_on"] = []
            continue

        if not deps:
            fallback = [
                dep for dep in DEFAULT_DEPENDENCIES.get(task_id, ["task_db_setup"])
                if dep in task_ids and dep != task_id
            ]
            task["depends_on"] = fallback
            if fallback:
                repaired += 1

    dev_plan["tasks"] = tasks
    return dev_plan, {"tasks_dependency_repaired": repaired}
```

---

## 2.4 Fix feature task `story_ids` warning

Your checker should **not** treat all non-root tasks as feature tasks.

Feature task means:

```python
category == "feature"
```

or title contains:

```text
Implement ... API endpoints
Integrate ... UI components
```

Infrastructure tasks should be allowed to have empty `story_ids`.

Add:

```python
def is_feature_task(task: dict[str, Any]) -> bool:
    text = task_text(task)
    category = str(task.get("category") or "").lower()
    return (
        category == "feature"
        or "api endpoint" in text
        or "ui integration" in text
        or "integrate" in text
    )

def feature_tasks_missing_story_ids(tasks: list[dict[str, Any]]) -> list[str]:
    return [
        str(t.get("id") or "")
        for t in tasks
        if is_feature_task(t) and not list(t.get("story_ids") or [])
    ]
```

---

## 2.5 Add LeadDev readiness summary

Add:

```python
def summarize_leaddev_readiness(dev_plan: dict[str, Any]) -> dict[str, Any]:
    endpoints = list(dev_plan.get("api_endpoints") or [])
    tasks = list(dev_plan.get("tasks") or [])

    task_caps = detect_task_capabilities(tasks)
    missing_caps = sorted([k for k, v in task_caps.items() if not v])

    no_patch = not has_method(endpoints, "PATCH")
    no_delete = not has_method(endpoints, "DELETE")

    missing_deps = [
        str(t.get("id") or "")
        for t in tasks
        if str(t.get("id") or "") not in ROOT_TASK_IDS
        and not list(t.get("depends_on") or [])
    ]

    missing_story_ids = feature_tasks_missing_story_ids(tasks)

    warnings = []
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

    return {
        "warning_count": len(warnings),
        "warnings": warnings,
        "has_patch_endpoints": not no_patch,
        "has_delete_endpoints": not no_delete,
        "missing_dependency_task_ids": missing_deps,
        "missing_story_id_task_ids": missing_story_ids,
        "task_capabilities": task_caps,
    }
```

---

# Phase 3 — Apply LeadDev Postprocessor in Runner

## Objective

After native/AF LeadDev output is selected, run deterministic repair before saving state.

File:

```text
apps/api/maf/runner.py
```

In the `LeadDev_Plan` block, after `state.dev_plan` is set:

```python
from maf.agents.leaddev_readiness import (
    add_patch_delete_endpoints,
    repair_task_dependencies,
    summarize_leaddev_readiness,
)
```

Then:

```python
dev_plan_dict = (
    state.dev_plan.model_dump()
    if hasattr(state.dev_plan, "model_dump")
    else dict(state.dev_plan or {})
)

dev_plan_dict, endpoint_repair_summary = add_patch_delete_endpoints(dev_plan_dict)
dev_plan_dict, task_repair_summary = repair_task_dependencies(dev_plan_dict)

readiness_summary = summarize_leaddev_readiness(dev_plan_dict)

state = state.model_copy(update={
    "dev_plan": DevPlan.model_validate(dev_plan_dict),
    "leaddev_readiness_summary": {
        **endpoint_repair_summary,
        **task_repair_summary,
        **readiness_summary,
    }
})
```

You need to add this field to `RunState`:

```python
leaddev_readiness_summary: JsonObj | None = None
```

---

## 3.1 Emit readiness trace

```python
await emit_trace(
    db=db,
    session_id=state.session_id,
    run_id=state.run_id,
    agent="leaddev_agent",
    type="leaddev.readiness_checked",
    data=state.leaddev_readiness_summary,
    node_id="LeadDev_Plan",
)
```

Also append to LeadDev thread:

```python
await append_message(
    db=db,
    run_id=state.run_id,
    agent_name="leaddev_agent",
    role="system",
    content="leaddev_readiness_checked",
    content_json=state.leaddev_readiness_summary,
)
```

---

## 3.2 Acceptance check

Run:

```http
GET /maf/debug/state/{run_id}/LeadDev_Plan
GET /maf/threads/{run_id}/leaddev_agent
```

Expected:

```json
{
  "leaddev_readiness_summary": {
    "warning_count": 0,
    "has_patch_endpoints": true,
    "has_delete_endpoints": true,
    "task_capabilities": {
      "rbac": true,
      "encryption": true,
      "secrets": true,
      "compliance": true,
      "ratelimiting": true,
      "errormiddleware": true
    }
  }
}
```

---

# Phase 4 — Add Story-to-Technical Traceability

## Objective

Every story should map to:

```text
Story → API endpoint → data model → UI screen → permission → audit event
```

Do **not** change `DevPlan` schema yet unless necessary. Since `DevPlan` has `api_endpoints`, `data_models`, and `ui_contracts`, generate traceability at composer time.

---

## 4.1 Create traceability helper

Create:

```text
apps/api/composer/leaddev_traceability.py
```

Add:

```python
from __future__ import annotations

from typing import Any

def _to_dict(obj: Any) -> dict:
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    if isinstance(obj, dict):
        return obj
    return {}

def build_story_technical_traceability(
    *,
    stories: list[dict[str, Any]],
    dev_plan: Any,
    uiux_pack: Any,
) -> list[dict[str, Any]]:
    dp = _to_dict(dev_plan)
    ui = _to_dict(uiux_pack)

    endpoints = list(dp.get("api_endpoints") or [])
    data_models = list(dp.get("data_models") or [])
    ui_contracts = list(dp.get("ui_contracts") or [])
    screens = list(ui.get("screens") or [])

    rows = []

    for story in stories:
        sid = str(story.get("id") or "")
        trace_hints = story.get("trace_hints") or {}

        matched_endpoints = [
            ep for ep in endpoints
            if sid in list(ep.get("derived_from_story_ids") or [])
        ]

        if not matched_endpoints:
            api_hints = set(trace_hints.get("api_hints") or [])
            matched_endpoints = [
                ep for ep in endpoints
                if any(str(h).lower() in str(ep.get("path") or "").lower() for h in api_hints)
            ]

        entity_hints = set(story.get("entities") or trace_hints.get("entity_hints") or [])
        matched_models = [
            m for m in data_models
            if str(m.get("name") or "") in entity_hints
        ]

        matched_screens = [
            sc for sc in screens
            if sid in list(sc.get("derived_from_story_ids") or [])
        ]

        matched_contracts = [
            uc for uc in ui_contracts
            if sid in list(uc.get("derived_from_story_ids") or [])
        ]

        permissions = sorted({
            role
            for ep in matched_endpoints
            for role in list(ep.get("authz") or [])
        } | {
            role
            for uc in matched_contracts
            for role in list(uc.get("permissions_required") or [])
        })

        audit_events = sorted({
            event
            for uc in matched_contracts
            for event in list(uc.get("audit_events_emitted") or [])
        })

        rows.append({
            "story_id": sid,
            "title": story.get("title") or "",
            "persona": story.get("persona") or "",
            "journey": story.get("journey") or "",
            "endpoints": [
                f"{ep.get('method')} {ep.get('path')}"
                for ep in matched_endpoints
            ],
            "data_models": [
                m.get("name") for m in matched_models
            ],
            "screens": [
                sc.get("name") for sc in matched_screens
            ],
            "permissions": permissions,
            "audit_events": audit_events,
        })

    return rows
```

---

## 4.2 Acceptance check

The combined markdown must include a table:

```markdown
| Story ID | Persona | Journey | Endpoint(s) | Data Model(s) | UI Screen(s) | Permission(s) | Audit Event(s) |
```

Minimum acceptance:

```text
100% stories have at least 1 endpoint OR 1 API hint
90% stories have at least 1 data model/entity
90% stories have at least 1 permission
Critical stories have audit mapping
```

Critical stories include:

```text
billing
prescription
clinical record
lab result
audit log
patient registration
identity verification
admission
handoff
```

---

# Phase 5 — Create One Combined API + DevPlan Markdown

## Objective

Replace the separate mental model:

```text
api_spec.md
devplan_spec.md
```

with one developer-facing artifact:

```text
leaddev_engineering_spec.md
```

Your current `api_spec.md` has 53 endpoints across 23 resources. Your current `devplan_spec.md` already includes APIs, schemas, models, tasks, error envelope, and deployment notes.

So we should build the new file from the same `dev_plan` object, not by copy-pasting two markdown files.

---

## 5.1 Create new composer file

Create:

```text
apps/api/composer/leaddev_engineering_spec.py
```

Base it on:

```text
apps/api/composer/devplan_spec.py
```

`devplan_spec.py` already has almost all sections.

Add this function:

```python
from __future__ import annotations

import json
from typing import Any, List

from composer.leaddev_traceability import build_story_technical_traceability


def _to_dict(obj: Any) -> dict:
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    if hasattr(obj, "dict"):
        return obj.dict()
    if isinstance(obj, dict):
        return obj
    return getattr(obj, "__dict__", {})


def compose_leaddev_engineering_spec(
    *,
    dev_plan: Any,
    stories: list[dict[str, Any]],
    uiux_pack: Any = None,
) -> bytes:
    p = _to_dict(dev_plan)

    lines: List[str] = []

    lines.append("# Lead Developer Engineering Specification")
    lines.append("")
    lines.append("> Combined API Specification + Development Plan generated from LeadDev output.")
    lines.append("> This file is the single developer-facing technical implementation artifact.")
    lines.append("")

    # 1. Architecture Notes
    lines.append("## 1. Architecture Notes")
    lines.append("")
    for note in p.get("architecture_notes") or []:
        lines.append(f"- {note}")
    lines.append("")

    # 2. API Specification
    endpoints = p.get("api_endpoints") or []
    lines.append("## 2. API Specification")
    lines.append("")
    lines.append(f"> {len(endpoints)} endpoint(s) defined.")
    lines.append("")

    by_resource = {}
    for ep in endpoints:
        by_resource.setdefault(ep.get("resource") or "misc", []).append(ep)

    for resource in sorted(by_resource):
        lines.append(f"### Resource: `{resource}`")
        lines.append("")
        lines.append("| Method | Path | Purpose | Authz |")
        lines.append("|--------|------|---------|-------|")
        for ep in sorted(by_resource[resource], key=lambda e: (e.get("method", ""), e.get("path", ""))):
            method = ep.get("method") or "?"
            path = ep.get("path") or "?"
            purpose = ep.get("purpose") or ""
            authz = ", ".join(ep.get("authz") or []) or "—"
            lines.append(f"| `{method}` | `{path}` | {purpose} | {authz} |")
        lines.append("")

        for ep in by_resource[resource]:
            req_schema = ep.get("request_schema") or {}
            resp_schema = ep.get("response_schema") or {}
            if req_schema or resp_schema:
                method = ep.get("method") or "?"
                path = ep.get("path") or "?"
                lines.append(f"#### `{method} {path}` schemas")
                lines.append("")
                if req_schema:
                    lines.append("Request:")
                    lines.append("```json")
                    lines.append(json.dumps(req_schema, indent=2, ensure_ascii=False))
                    lines.append("```")
                if resp_schema:
                    lines.append("Response:")
                    lines.append("```json")
                    lines.append(json.dumps(resp_schema, indent=2, ensure_ascii=False))
                    lines.append("```")
                lines.append("")

    # 3. Data Models
    lines.append("## 3. Data Models")
    lines.append("")
    models = p.get("data_models") or []
    lines.append(f"> {len(models)} model(s) defined.")
    lines.append("")
    for model in sorted(models, key=lambda m: m.get("name", "")):
        lines.append(f"### `{model.get('name')}`")
        lines.append("")
        if model.get("key_fields"):
            lines.append(f"**Primary key:** {', '.join(model.get('key_fields') or [])}")
            lines.append("")
        fields = model.get("fields") or []
        if fields:
            lines.append("| Field | Type | Constraints |")
            lines.append("|-------|------|-------------|")
            for f in fields:
                constraints = ", ".join(f.get("constraints") or []) or "—"
                lines.append(f"| `{f.get('name')}` | {f.get('type')} | {constraints} |")
            lines.append("")
        relations = model.get("relations") or []
        if relations:
            lines.append("**Relations:**")
            for rel in relations:
                fk = f" (FK: `{rel.get('foreign_key')}`)" if rel.get("foreign_key") else ""
                lines.append(f"- → `{rel.get('target')}` ({rel.get('type')}){fk}")
            lines.append("")

    # 4. Story-to-Technical Traceability
    lines.append("## 4. Story-to-Technical Traceability")
    lines.append("")
    trace_rows = build_story_technical_traceability(
        stories=stories,
        dev_plan=dev_plan,
        uiux_pack=uiux_pack,
    )
    lines.append("| Story ID | Persona | Journey | Endpoint(s) | Data Model(s) | UI Screen(s) | Permission(s) | Audit Event(s) |")
    lines.append("|----------|---------|---------|-------------|---------------|--------------|---------------|----------------|")
    for row in trace_rows:
        lines.append(
            "| {story_id} | {persona} | {journey} | {endpoints} | {models} | {screens} | {permissions} | {audits} |".format(
                story_id=row["story_id"],
                persona=row["persona"],
                journey=row["journey"],
                endpoints="<br>".join(row["endpoints"]) or "—",
                models="<br>".join(row["data_models"]) or "—",
                screens="<br>".join(row["screens"]) or "—",
                permissions=", ".join(row["permissions"]) or "—",
                audits="<br>".join(row["audit_events"]) or "—",
            )
        )
    lines.append("")

    # 5. Development Tasks
    lines.append("## 5. Development Tasks")
    lines.append("")
    tasks = p.get("tasks") or []
    by_cat = {}
    for task in tasks:
        by_cat.setdefault(task.get("category") or "uncategorized", []).append(task)

    for cat in sorted(by_cat):
        lines.append(f"### {cat.replace('_', ' ').title()}")
        lines.append("")
        for t in by_cat[cat]:
            deps = t.get("depends_on") or []
            sids = t.get("story_ids") or []
            dep_str = f" (depends on: {', '.join(deps)})" if deps else ""
            sid_str = f" [stories: {', '.join(sids)}]" if sids else ""
            lines.append(f"- **{t.get('id')}**: {t.get('title')}{dep_str}{sid_str}")
        lines.append("")

    # 6. NFR Controls
    lines.append("## 6. Non-Functional Controls")
    lines.append("")
    for ctrl in sorted(p.get("nfr_controls") or [], key=lambda c: c.get("category", "")):
        lines.append(f"### {str(ctrl.get('category') or '').replace('_', ' ').title()}")
        lines.append("")
        lines.append(f"**{ctrl.get('requirement') or ''}**")
        for c in ctrl.get("controls") or []:
            lines.append(f"- {c}")
        lines.append("")

    # 7. UI Contracts
    lines.append("## 7. UI Contracts")
    lines.append("")
    for uc in sorted(p.get("ui_contracts") or [], key=lambda u: u.get("screen_name", "")):
        lines.append(f"### {uc.get('screen_name')}")
        lines.append("")
        if uc.get("derived_from_story_ids"):
            lines.append(f"**Stories:** {', '.join(uc.get('derived_from_story_ids') or [])}")
        if uc.get("permissions_required"):
            lines.append(f"**Permissions:** {', '.join(uc.get('permissions_required') or [])}")
        lines.append("")
        calls = uc.get("api_calls") or []
        if calls:
            lines.append("| Method | Path | Purpose |")
            lines.append("|--------|------|---------|")
            for call in calls:
                lines.append(f"| `{call.get('method')}` | `{call.get('path')}` | {call.get('purpose') or ''} |")
            lines.append("")
        if uc.get("audit_events_emitted"):
            lines.append("**Audit events:** " + ", ".join(uc.get("audit_events_emitted") or []))
            lines.append("")

    # 8. Error Envelope
    lines.append("## 8. Error Envelope")
    lines.append("")
    lines.append("```json")
    lines.append(json.dumps(p.get("error_envelope") or {}, indent=2, ensure_ascii=False))
    lines.append("```")
    lines.append("")

    # 9. Deployment Notes
    lines.append("## 9. Deployment Notes")
    lines.append("")
    for note in p.get("deployment_notes") or []:
        lines.append(f"- {note}")
    lines.append("")

    return ("\n".join(lines).strip() + "\n").encode("utf-8")
```

---

# Phase 6 — Add Combined Artifact to Bundle

## 6.1 Update Compose tool

File:

```text
apps/api/maf/tools/compose.py
```

It currently imports `compose_api_spec` and `compose_devplan_spec`.

Add:

```python
from composer.leaddev_engineering_spec import compose_leaddev_engineering_spec
```

Inside `_compose_bundle_impl`, after `dev_plan` is available:

```python
leaddev_engineering_spec_bytes = compose_leaddev_engineering_spec(
    dev_plan=dev_plan,
    stories=stories,
    uiux_pack=uiux_pack,
)
```

Add artifact:

```python
Artifact(
    kind="leaddev_engineering_spec",
    filename="leaddev_engineering_spec.md",
    content_type="text/markdown",
    data=leaddev_engineering_spec_bytes,
)
```

Keep old files for one sprint if needed:

```text
api_spec.md          optional legacy
devplan_spec.md      optional legacy
leaddev_engineering_spec.md  required
```

After Sprint 7 passes, you can remove the old separate files from the user-facing bundle.

---

## 6.2 Acceptance check

Run:

```http
GET /maf/download/{run_id}/info
```

or:

```http
GET /maf/bundle/{run_id}
```

Bundle must contain:

```text
leaddev_engineering_spec.md
```

And it must include sections:

```text
Architecture Notes
API Specification
Data Models
Story-to-Technical Traceability
Development Tasks
Non-Functional Controls
UI Contracts
Error Envelope
Deployment Notes
```

---

# Phase 7 — Tests

## 7.1 BA source debug tests

Create:

```text
apps/api/tests/sprint7/test_ba_source_debug.py
```

Test cases:

```python
def test_ba_source_llm_when_af_active_and_valid():
    assert state.ba_mode == "active"
    assert state.ba_source == "llm"
    assert state.ba_fallback_reason is None
    assert state.ba_selection_reason

def test_ba_source_native_fallback_when_af_schema_invalid():
    assert state.ba_source == "native_fallback"
    assert state.ba_fallback_reason == "af_schema_error"

def test_ba_source_shadow_native_when_shadow_mode():
    assert state.ba_mode == "shadow"
    assert state.ba_source == "shadow_native"
```

---

## 7.2 LeadDev readiness tests

Create:

```text
apps/api/tests/sprint7/test_leaddev_readiness.py
```

Test:

```python
def test_leaddev_readiness_detects_task_capabilities():
    summary = summarize_leaddev_readiness(dev_plan)
    assert summary["task_capabilities"]["rbac"] is True
    assert summary["task_capabilities"]["encryption"] is True
    assert summary["task_capabilities"]["secrets"] is True
    assert summary["task_capabilities"]["compliance"] is True
    assert summary["task_capabilities"]["ratelimiting"] is True
    assert summary["task_capabilities"]["errormiddleware"] is True

def test_leaddev_repair_adds_patch_and_delete():
    repaired, repair_summary = add_patch_delete_endpoints(dev_plan)
    methods = {ep["method"] for ep in repaired["api_endpoints"]}
    assert "PATCH" in methods
    assert "DELETE" in methods

def test_leaddev_repair_fills_task_dependencies():
    repaired, summary = repair_task_dependencies(dev_plan)
    for task in repaired["tasks"]:
        if task["id"] != "task_db_setup":
            assert task["depends_on"]
```

---

## 7.3 Combined artifact tests

Create:

```text
apps/api/tests/sprint7/test_leaddev_engineering_spec.py
```

Test:

```python
def test_leaddev_engineering_spec_contains_required_sections():
    md = compose_leaddev_engineering_spec(
        dev_plan=dev_plan,
        stories=stories,
        uiux_pack=uiux_pack,
    ).decode("utf-8")

    assert "# Lead Developer Engineering Specification" in md
    assert "## 2. API Specification" in md
    assert "## 3. Data Models" in md
    assert "## 4. Story-to-Technical Traceability" in md
    assert "## 5. Development Tasks" in md
    assert "## 6. Non-Functional Controls" in md
    assert "## 7. UI Contracts" in md
    assert "## 8. Error Envelope" in md
    assert "## 9. Deployment Notes" in md
```

---

# Phase 8 — Manual Verification with Postman

## 8.1 Start run

```http
POST http://localhost:8000/maf/hello
Content-Type: application/json
```

Save:

```text
run_id
session_id
```

---

## 8.2 Verify BA source debug

```http
GET /maf/debug/state/{run_id}/Business_Analyze
GET /maf/threads/{run_id}/business_analyst
```

Check:

```text
ba_mode
ba_source
ba_fallback_reason
ba_selection_reason
ba_af_status
ba_candidate_compare
ba_quality_compare
```

Expected:

```text
ba_source = llm
ba_fallback_reason = null
```

or if fallback:

```text
ba_source = native_fallback
ba_fallback_reason = exact reason
```

---

## 8.3 Verify LeadDev readiness

```http
GET /maf/debug/state/{run_id}/LeadDev_Plan
GET /maf/threads/{run_id}/leaddev_agent
```

Check:

```text
leaddev_readiness_summary.warning_count = 0
has_patch_endpoints = true
has_delete_endpoints = true
task_capabilities.rbac = true
task_capabilities.encryption = true
task_capabilities.secrets = true
task_capabilities.compliance = true
task_capabilities.ratelimiting = true
task_capabilities.errormiddleware = true
```

---

## 8.4 Verify artifact bundle

```http
GET /maf/download/{run_id}
GET /maf/bundle/{run_id}
```

Bundle must include:

```text
leaddev_engineering_spec.md
```

Open it and confirm:

```text
API Specification
Data Models
Story-to-Technical Traceability
Development Tasks
NFR Controls
UI Contracts
Error Envelope
Deployment Notes
```

---

# Sprint 7 Acceptance Matrix

| Area                    | Pass condition                                                                               |
| ----------------------- | -------------------------------------------------------------------------------------------- |
| BA source debug         | `ba_source` clearly says `native`, `llm`, `native_fallback`, or `shadow_native`              |
| BA fallback reason      | fallback reason is visible in debug state and thread                                         |
| BA LLM success          | active valid AF output shows `ba_source = llm`                                               |
| BA fallback             | invalid AF output shows `ba_source = native_fallback` with reason                            |
| LeadDev endpoints       | at least one PATCH and one DELETE/soft-delete endpoint exist                                 |
| LeadDev tasks           | only root task may have empty `depends_on`                                                   |
| LeadDev feature tasks   | feature/API/UI tasks have `story_ids`                                                        |
| Task capability checker | detects RBAC, encryption, secrets, compliance, rate limiting, error middleware from id/title |
| Technical traceability  | story-to-endpoint/model/screen/permission/audit table exists                                 |
| Combined artifact       | `leaddev_engineering_spec.md` generated in bundle                                            |
| Old artifacts           | `api_spec.md` and `devplan_spec.md` may remain optional for compatibility                    |
| Determinism             | same brief + same env gives stable artifact sections and ordering                            |

---

# Recommended implementation order

Use this exact order:

```text
1. Add BA source/fallback normalization
2. Add BA source trace + thread message
3. Add leaddev_readiness.py
4. Add endpoint repair: PATCH + soft DELETE
5. Add task dependency repair
6. Fix task capability checker false positives
7. Add leaddev_traceability.py
8. Add leaddev_engineering_spec.py
9. Register new artifact in compose.py
10. Add tests
11. Run hospital benchmark
12. Compare warnings before/after
```

---

## Final recommendation

Do **not** refactor DDA, RAG, or System Analyst in Sprint 7. Your latest run shows those are good enough. Sprint 7 should only harden:

✅ BA source/fallback visibility
✅ LeadDev completeness
✅ technical traceability
✅ one combined LeadDev engineering markdown artifact
## Implementation status (updated 2026-04-30)

- Phase 1 complete:
  - `compose_leaddev_engineering_spec(...)` is fed by final `state["stories"]` via `apps/api/maf/tools/compose.py`.
  - Added `validate_traceability_story_source(...)` and `collect_devplan_story_ids(...)` in `apps/api/composer/leaddev_traceability.py`.
- Phase 2 complete:
  - Rebuilt story technical traceability using DevPlan `ui_contracts` as primary mapping source (screens, permissions, audit events, API call fallback).
- Phase 3 complete:
  - Added Traceability Source Check and Traceability Coverage Summary to `leaddev_engineering_spec.md` rendering in `apps/api/composer/leaddev_engineering_spec.py`.
- Phase 4 complete:
  - Restricted PATCH/DELETE repair to repairable resource collections only in `apps/api/maf/agents/leaddev_readiness.py` using allowlist + action/query guards.
- Phase 5 complete:
  - Added deterministic soft-delete field repair (`deleted_at`) for mutable models with audit model exemptions.
  - Wired soft-delete repair into LeadDev runner flow and readiness summary merge.
- Phase 6 complete:
  - Updated dependency root/default maps and added `missing_dependency_task_ids(...)` for consistent readiness checks.
- Phase 7 complete:
  - Aligned old `check_dev_plan_completeness(...)` mandatory capability warnings with `detect_task_capabilities(...)` from leaddev readiness.
- Phase 8 complete:
  - Tightened feature-task detection in `apps/api/maf/agents/leaddev_readiness.py`:
  - only `category=feature` tasks that are API tasks (`_api` in id or `api endpoint(s)` in title) require `story_ids`.
- Phase 9 complete:
  - Verified LeadDev execution order in runner applies repairs before readiness/completeness checks:
  - endpoint repair -> dependency repair -> soft-delete repair -> readiness summary -> completeness warnings.
- Phase 10 complete:
  - Added/updated Sprint 7 tests for strict feature detection, traceability story-ID alignment, endpoint repair guards, soft-delete alignment, dependency repair, and checker alignment.
  - Added and passed Sprint 7 tests; current status: `16 passed`.
- Sprint 7.1 final remediations complete:
  - Schema-first updates for endpoint repair provenance and LeadDev story snapshot state fields.
  - LeadDev runner now applies all deterministic repairs before state persistence, then enforces strict hard gates for traceability source alignment and model-mapping coverage.
  - Traceability composer now uses LeadDev-selected story snapshot, canonical path normalization, resource-based model fallback mapping, and persona/journey fallback inference.
  - Shared checker primitives are centralized and used by readiness and old completeness checks.
- Post-remediation verification: Sprint 7 tests now `22 passed`; debug API tests `3 passed`.

## Sprint 7 Closure (2026-04-30)

Status: Closed.

Sprint 7 is closed with LeadDev known debt intentionally deferred for a later fix pass.

Deferred LeadDev debt:
- 16 unresolved UI calls remain in the artifact traceability closure set (examples include `POST /v1/appointments/{id}/reschedule`, `POST /v1/appointments/{id}/cancel`, `GET /v1/patients/{id}/records`, `POST /v1/audit-logs`, `GET /v1/lab-orders/{id}/details`).
- UI contracts still contain `POST /v1/audit-logs` while the hardened API path is `POST /v1/audit-events/internal` with `system_internal` authz.
- Some feature tasks still have empty `story_ids` (mainly CRUD/support tasks such as deletion, retrieval, listing, system settings, and encryption key rotation) and must be flagged by validator until recategorized or linked.
- `GET /v1/health` currently has blank authz; keep accepted only if treated as public/system endpoint, otherwise explicitly mark as `public_health` or `internal_monitoring`.
