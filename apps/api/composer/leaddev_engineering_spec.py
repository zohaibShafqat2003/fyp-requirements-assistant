# -*- coding: utf-8 -*-
from __future__ import annotations

import json
from typing import Any, List

from composer.leaddev_traceability import (
    build_traceability_summary,
    build_story_technical_traceability,
)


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
    if not dev_plan:
        return b"# Lead Developer Engineering Specification\n\n> No DevPlan was generated.\n"

    p = _to_dict(dev_plan)

    lines: List[str] = []

    lines.append("# Lead Developer Engineering Specification")
    lines.append("")
    lines.append("> Combined API Specification + Development Plan generated from LeadDev output.")
    lines.append("> This file is the single developer-facing technical implementation artifact.")
    lines.append("")

    lines.append("## 1. Architecture Notes")
    lines.append("")
    for note in p.get("architecture_notes") or []:
        lines.append(f"- {note}")
    lines.append("")

    endpoints = p.get("api_endpoints") or []
    lines.append("## 2. API Specification")
    lines.append("")
    lines.append(f"> {len(endpoints)} endpoint(s) defined.")
    lines.append("")

    by_resource: dict[str, list[dict[str, Any]]] = {}
    for ep in endpoints:
        by_resource.setdefault(ep.get("resource") or "misc", []).append(ep)

    for resource in sorted(by_resource):
        lines.append(f"### Resource: `{resource}`")
        lines.append("")
        lines.append("| Method | Path | Purpose | Authz | Repair Generated |")
        lines.append("|--------|------|---------|-------|------------------|")
        for ep in sorted(by_resource[resource], key=lambda e: (e.get("method", ""), e.get("path", ""))):
            method = ep.get("method") or "?"
            path = ep.get("path") or "?"
            purpose = ep.get("purpose") or ""
            authz = ", ".join(ep.get("authz") or []) or "-"
            repaired = "yes" if str(ep.get("generated_by") or "").strip() else "no"
            lines.append(f"| `{method}` | `{path}` | {purpose} | {authz} | {repaired} |")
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
                constraints = ", ".join(f.get("constraints") or []) or "-"
                lines.append(f"| `{f.get('name')}` | {f.get('type')} | {constraints} |")
            lines.append("")
        relations = model.get("relations") or []
        if relations:
            lines.append("**Relations:**")
            for rel in relations:
                fk = f" (FK: `{rel.get('foreign_key')}`)" if rel.get("foreign_key") else ""
                lines.append(f"- -> `{rel.get('target')}` ({rel.get('type')}){fk}")
            lines.append("")

    lines.append("## 4. Story-to-Technical Traceability")
    lines.append("")
    traceability_summary = build_traceability_summary(
        stories=stories,
        dev_plan=dev_plan,
        uiux_pack=uiux_pack,
    )
    source_check = dict(traceability_summary.get("source_check") or {})
    lines.append("### 4.0 Traceability Source Check")
    lines.append("")
    lines.append(f"- Input story count: {int(source_check.get('input_story_count') or 0)}")
    lines.append(f"- DevPlan story count: {int(source_check.get('devplan_story_count') or 0)}")
    lines.append(
        f"- Story source aligned: {'true' if bool(source_check.get('story_id_source_aligned')) else 'false'}"
    )
    if source_check.get("missing_from_input"):
        lines.append(
            "- Missing from input stories: "
            + ", ".join(list(source_check.get("missing_from_input") or [])[:20])
        )
    lines.append("")

    trace_rows = build_story_technical_traceability(
        stories=stories,
        dev_plan=dev_plan,
        uiux_pack=uiux_pack,
    )
    total_rows = int(traceability_summary.get("trace_row_count") or 0)
    rows_with_endpoints = int(traceability_summary.get("rows_with_endpoint_mapping") or 0)
    rows_with_models = int(traceability_summary.get("rows_with_models") or 0)
    rows_with_screens = int(traceability_summary.get("rows_with_screen_mapping") or 0)
    rows_with_permissions = int(traceability_summary.get("rows_with_permission_mapping") or 0)
    rows_with_audits = int(traceability_summary.get("rows_with_audit_mapping") or 0)

    lines.append("### 4.1 Traceability Coverage Summary")
    lines.append("")
    lines.append(f"- Stories mapped: {total_rows}")
    lines.append(f"- Stories with endpoint mapping: {rows_with_endpoints}/{total_rows}")
    lines.append(f"- Stories with data model mapping: {rows_with_models}/{total_rows}")
    lines.append(f"- Stories with UI screen mapping: {rows_with_screens}/{total_rows}")
    lines.append(f"- Stories with permission mapping: {rows_with_permissions}/{total_rows}")
    lines.append(f"- Stories with audit event mapping: {rows_with_audits}/{total_rows}")
    lines.append(
        f"- Unresolved UI calls: {int(traceability_summary.get('unresolved_ui_call_count') or 0)}"
    )
    unresolved_samples = list(traceability_summary.get("unresolved_ui_calls") or [])[:5]
    if unresolved_samples:
        lines.append("- Unresolved UI call samples:")
        for item in unresolved_samples:
            method = str(item.get("method") or "?")
            path = str(item.get("path") or "?")
            screen = str(item.get("screen_name") or "-")
            contract = str(item.get("contract_id") or "-")
            lines.append(f"  - `{method} {path}` (screen: {screen}, contract: {contract})")
    lines.append("")

    lines.append("### 4.2 Story Mapping Table")
    lines.append("")
    lines.append("| Story ID | Persona | Journey | Endpoint(s) | Data Model(s) | UI Screen(s) | Permission(s) | Audit Event(s) |")
    lines.append("|----------|---------|---------|-------------|---------------|--------------|---------------|----------------|")
    for row in trace_rows:
        endpoint_cells = list(row.get("endpoints") or [])
        if not endpoint_cells:
            endpoint_cells = list(row.get("contract_api_calls") or [])
        lines.append(
            "| {story_id} | {persona} | {journey} | {endpoints} | {models} | {screens} | {permissions} | {audits} |".format(
                story_id=row["story_id"],
                persona=row["persona"],
                journey=row["journey"],
                endpoints="<br>".join(endpoint_cells) or "-",
                models="<br>".join(row["data_models"]) or "-",
                screens="<br>".join(row["screens"]) or "-",
                permissions=", ".join(row["permissions"]) or "-",
                audits="<br>".join(row["audit_events"]) or "-",
            )
        )
    lines.append("")

    lines.append("## 5. Development Tasks")
    lines.append("")
    tasks = p.get("tasks") or []
    by_cat: dict[str, list[dict[str, Any]]] = {}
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

    lines.append("## 6. Non-Functional Controls")
    lines.append("")
    for ctrl in sorted(p.get("nfr_controls") or [], key=lambda c: c.get("category", "")):
        lines.append(f"### {str(ctrl.get('category') or '').replace('_', ' ').title()}")
        lines.append("")
        lines.append(f"**{ctrl.get('requirement') or ''}**")
        for c in ctrl.get("controls") or []:
            lines.append(f"- {c}")
        lines.append("")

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

    lines.append("## 8. Error Envelope")
    lines.append("")
    lines.append("```json")
    lines.append(json.dumps(p.get("error_envelope") or {}, indent=2, ensure_ascii=False))
    lines.append("```")
    lines.append("")

    lines.append("## 9. Deployment Notes")
    lines.append("")
    for note in p.get("deployment_notes") or []:
        lines.append(f"- {note}")
    lines.append("")

    return ("\n".join(lines).strip() + "\n").encode("utf-8")
