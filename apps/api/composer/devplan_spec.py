# -*- coding: utf-8 -*-
"""
L5 – DevPlan Specification Composer
Renders a DevPlan (architecture, endpoints, models, tasks, NFR controls,
UI contracts) to Markdown.
"""

from __future__ import annotations

from typing import Any, Dict, List


def _plan_to_dict(plan: Any) -> dict:
    """Safely convert a DevPlan (Pydantic or plain dict) to a dict."""
    if hasattr(plan, "model_dump"):
        return plan.model_dump()
    if hasattr(plan, "dict"):
        return plan.dict()
    if isinstance(plan, dict):
        return plan
    return getattr(plan, "__dict__", {})


def compose_devplan_spec(dev_plan: Any) -> bytes:
    """
    Render a DevPlan to a human-readable Markdown document.

    Sections:
    1. Architecture Notes
    2. API Endpoints (grouped by resource)
    3. Data Models
    4. Dev Tasks (with dependencies + story traceability)
    5. NFR Controls
    6. UI Contracts (screen → API mapping)
    7. Error Envelope
    8. Deployment Notes

    Returns UTF-8 encoded Markdown bytes.
    """
    if not dev_plan:
        return b"# Development Plan (Draft)\n\n> No DevPlan was generated.\n"

    p = _plan_to_dict(dev_plan)

    lines: List[str] = []
    lines.append("# Development Plan (Draft)")
    lines.append("")
    lines.append("> Auto-generated from the Lead Developer agent output.")
    lines.append("> Intended as a starting point for the development team.")
    lines.append("")

    # ── 1. Architecture Notes ────────────────────────────────────────────────
    arch_notes = p.get("architecture_notes") or []
    if arch_notes:
        lines.append("## 1. Architecture Notes")
        lines.append("")
        for note in arch_notes:
            lines.append(f"- {note}")
        lines.append("")

    # ── 2. API Endpoints ─────────────────────────────────────────────────────
    endpoints = p.get("api_endpoints") or []
    lines.append("## 2. API Endpoints")
    lines.append("")

    if not endpoints:
        lines.append("_No API endpoints defined._")
        lines.append("")
    else:
        lines.append(f"> {len(endpoints)} endpoint(s) defined.")
        lines.append("")

        # Group by resource
        by_resource: Dict[str, List[dict]] = {}
        for ep in endpoints:
            res = ep.get("resource") or "misc"
            by_resource.setdefault(res, []).append(ep)

        for resource in sorted(by_resource.keys()):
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

            # Show request/response schemas for POST/PATCH if present
            for ep in by_resource[resource]:
                req_schema = ep.get("request_schema") or {}
                resp_schema = ep.get("response_schema") or {}
                if req_schema or resp_schema:
                    method = ep.get("method") or "?"
                    path = ep.get("path") or "?"
                    lines.append(f"**`{method} {path}` schemas:**")
                    if req_schema:
                        lines.append("")
                        lines.append("Request:")
                        lines.append("```json")
                        for field, ftype in sorted(req_schema.items()):
                            lines.append(f'  "{field}": "{ftype}"')
                        lines.append("```")
                    if resp_schema:
                        lines.append("")
                        lines.append("Response:")
                        lines.append("```json")
                        for field, ftype in sorted(resp_schema.items()):
                            lines.append(f'  "{field}": "{ftype}"')
                        lines.append("```")
                    lines.append("")

    # ── 3. Data Models ───────────────────────────────────────────────────────
    models = p.get("data_models") or []
    lines.append("## 3. Data Models")
    lines.append("")

    if not models:
        lines.append("_No data models defined._")
        lines.append("")
    else:
        lines.append(f"> {len(models)} model(s) defined.")
        lines.append("")

        for model in sorted(models, key=lambda m: m.get("name", "")):
            name = model.get("name") or "(unnamed)"
            key_fields = model.get("key_fields") or []
            fields = model.get("fields") or []
            relations = model.get("relations") or []

            lines.append(f"### `{name}`")
            lines.append("")
            if key_fields:
                lines.append(f"**Primary key:** {', '.join(key_fields)}")
                lines.append("")

            if fields:
                lines.append("| Field | Type | Constraints |")
                lines.append("|-------|------|-------------|")
                for f in fields:
                    fname = f.get("name") or "?"
                    ftype = f.get("type") or "string"
                    constraints = ", ".join(f.get("constraints") or []) or "—"
                    lines.append(f"| `{fname}` | {ftype} | {constraints} |")
                lines.append("")

            if relations:
                lines.append("**Relations:**")
                for rel in relations:
                    target = rel.get("target") or "?"
                    rtype = rel.get("type") or "many-to-one"
                    fk = rel.get("foreign_key")
                    fk_str = f" (FK: `{fk}`)" if fk else ""
                    lines.append(f"- → `{target}` ({rtype}){fk_str}")
                lines.append("")

    # ── 4. Dev Tasks ─────────────────────────────────────────────────────────
    tasks = p.get("tasks") or []
    lines.append("## 4. Development Tasks")
    lines.append("")

    if not tasks:
        lines.append("_No tasks defined._")
        lines.append("")
    else:
        lines.append(f"> {len(tasks)} task(s) defined.")
        lines.append("")

        # Group by category
        by_cat: Dict[str, List[dict]] = {}
        for t in tasks:
            cat = t.get("category") or "uncategorized"
            by_cat.setdefault(cat, []).append(t)

        for cat in sorted(by_cat.keys()):
            cat_label = cat.replace("_", " ").title()
            lines.append(f"### {cat_label}")
            lines.append("")
            for t in by_cat[cat]:
                tid = t.get("id") or "?"
                title = t.get("title") or "(untitled)"
                deps = t.get("depends_on") or []
                sids = t.get("story_ids") or []
                dep_str = f" (depends on: {', '.join(deps)})" if deps else ""
                sid_str = f" [stories: {', '.join(sids)}]" if sids else ""
                lines.append(f"- **{tid}**: {title}{dep_str}{sid_str}")
            lines.append("")

    # ── 5. NFR Controls ──────────────────────────────────────────────────────
    nfr_controls = p.get("nfr_controls") or []
    nfp_list = p.get("non_functional_plan") or []

    if nfr_controls or nfp_list:
        lines.append("## 5. Non-Functional Requirements")
        lines.append("")

        if nfp_list:
            for item in nfp_list:
                lines.append(f"- {item}")
            lines.append("")

        if nfr_controls:
            # Group by category
            by_nfr_cat: Dict[str, List[dict]] = {}
            for ctrl in nfr_controls:
                cat = ctrl.get("category") or "general"
                by_nfr_cat.setdefault(cat, []).append(ctrl)

            for cat in sorted(by_nfr_cat.keys()):
                cat_label = cat.replace("_", " ").title()
                lines.append(f"### {cat_label}")
                lines.append("")
                for ctrl in by_nfr_cat[cat]:
                    req = ctrl.get("requirement") or ""
                    controls = ctrl.get("controls") or []
                    lines.append(f"**{req}**")
                    for c in controls:
                        lines.append(f"  - {c}")
                    lines.append("")

    # ── 6. UI Contracts ──────────────────────────────────────────────────────
    ui_contracts = p.get("ui_contracts") or []
    if ui_contracts:
        lines.append("## 6. UI Contracts (Screen → API Mapping)")
        lines.append("")
        lines.append(f"> {len(ui_contracts)} contract(s) defined.")
        lines.append("")

        for uc in sorted(ui_contracts, key=lambda u: u.get("screen_name", "")):
            screen_name = uc.get("screen_name") or "(unnamed)"
            story_ids = uc.get("derived_from_story_ids") or []
            api_calls = uc.get("api_calls") or []
            perms = uc.get("permissions_required") or []
            audits = uc.get("audit_events_emitted") or []

            lines.append(f"### {screen_name}")
            lines.append("")
            if story_ids:
                lines.append(f"**Stories:** {', '.join(story_ids)}")
                lines.append("")
            if perms:
                lines.append(f"**Permissions:** {', '.join(perms)}")
                lines.append("")

            if api_calls:
                lines.append("| Method | Path | Purpose |")
                lines.append("|--------|------|---------|")
                for call in api_calls:
                    m = call.get("method") or "?"
                    pa = call.get("path") or "?"
                    pu = call.get("purpose") or ""
                    lines.append(f"| `{m}` | `{pa}` | {pu} |")
                lines.append("")

            if audits:
                lines.append("**Audit events:** " + ", ".join(audits))
                lines.append("")

    # ── 7. Error Envelope ────────────────────────────────────────────────────
    error_envelope = p.get("error_envelope") or {}
    if error_envelope:
        lines.append("## 7. Error Envelope")
        lines.append("")
        lines.append("Standard API error response template:")
        lines.append("")
        lines.append("```json")
        import json
        lines.append(json.dumps(error_envelope, indent=2, ensure_ascii=False))
        lines.append("```")
        lines.append("")

    # ── 8. Deployment Notes ──────────────────────────────────────────────────
    dep_notes = p.get("deployment_notes") or []
    if dep_notes:
        lines.append("## 8. Deployment Notes")
        lines.append("")
        for note in dep_notes:
            lines.append(f"- {note}")
        lines.append("")

    markdown = "\n".join(lines).strip() + "\n"
    return markdown.encode("utf-8")
