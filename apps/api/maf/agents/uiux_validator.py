# -*- coding: utf-8 -*-
from __future__ import annotations

from typing import Any

from maf.agents.uiux_repair import semantic_bucket_for_screen, semantic_bucket_for_story


REQUIRED_UI_STATES = {
    "loading",
    "empty",
    "error",
    "success",
    "validation_error",
    "permission_denied",
}

GENERIC_COMPONENT_SET = {"Header", "Content", "Primary Action"}
ROLE_HINTS = {
    "patient",
    "doctor",
    "nurse",
    "receptionist",
    "lab technician",
    "pharmacist",
    "billing officer",
    "hospital admin",
}


def _as_dict(obj: Any) -> dict[str, Any]:
    if obj is None:
        return {}
    if isinstance(obj, dict):
        return dict(obj)
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    return {}


def _screen_requires_reporting_story(screen: dict[str, Any]) -> bool:
    text = " ".join([
        str(screen.get("name") or ""),
        str(screen.get("purpose") or ""),
        str(screen.get("journey") or ""),
    ]).lower()
    return any(k in text for k in [
        "operational report",
        "reporting and analytics",
        "reporting analytics",
        "analytics dashboard",
        "kpi dashboard",
        "operational dashboard",
    ])


def _story_supports_reporting(story: dict[str, Any]) -> bool:
    text = " ".join([
        str(story.get("title") or ""),
        str(story.get("story") or ""),
        str(story.get("objective") or ""),
        str(story.get("capability_name") or ""),
        " ".join(str(x) for x in story.get("selected_flow_refs") or []),
    ]).lower()
    return any(k in text for k in ["operational dashboards", "reporting", "analytics", "kpi", "report generation", "dashboard"])


def validate_uiux_semantics(
    *,
    pack: dict[str, Any],
    stories: list[dict[str, Any]],
) -> dict[str, Any]:
    stories_by_id = {
        str(story.get("id")).strip(): story
        for story in stories
        if str(story.get("id") or "").strip()
    }
    warnings: list[dict[str, Any]] = []

    for screen in list(pack.get("screens") or []):
        screen_d = _as_dict(screen)
        screen_bucket = semantic_bucket_for_screen(screen_d)
        screen_name = str(screen_d.get("name") or "")
        permissions = {str(p).strip() for p in list(screen_d.get("permissions_required") or []) if str(p).strip()}
        derived_personas = {str(p).strip() for p in list(screen_d.get("derived_from_personas") or []) if str(p).strip()}

        ac_blob = " ".join(str(x) for x in list(screen_d.get("ui_acceptance_criteria") or [])).lower()
        for role in sorted(ROLE_HINTS):
            if role in ac_blob and role.title() not in derived_personas and role not in {x.lower() for x in derived_personas}:
                warnings.append({
                    "severity": "warning",
                    "type": "ui_ac_role_not_grounded",
                    "screen": screen_name,
                    "role": role,
                })

        for sid in list(screen_d.get("derived_from_story_ids") or []):
            sid_t = str(sid).strip()
            story = stories_by_id.get(sid_t)
            if not story:
                continue
            story_bucket = semantic_bucket_for_story(story)
            if story_bucket and screen_bucket and story_bucket != screen_bucket:
                warnings.append({
                    "severity": "warning",
                    "type": "possible_wrong_semantic_mapping",
                    "screen": screen_name,
                    "screen_bucket": screen_bucket,
                    "story_id": sid_t,
                    "story_title": story.get("title"),
                    "story_bucket": story_bucket,
                })

            persona = str(story.get("persona") or "").strip()
            if persona and persona not in permissions:
                warnings.append({
                    "severity": "warning",
                    "type": "persona_permission_mismatch",
                    "screen": screen_name,
                    "story_id": sid_t,
                    "persona": persona,
                    "permissions": sorted(permissions),
                })

        if _screen_requires_reporting_story(screen_d):
            linked = [
                stories_by_id.get(str(sid).strip())
                for sid in list(screen_d.get("derived_from_story_ids") or [])
                if stories_by_id.get(str(sid).strip())
            ]
            if not any(_story_supports_reporting(s) for s in linked):
                warnings.append({
                    "severity": "warning",
                    "type": "reporting_screen_without_reporting_story",
                    "screen": screen_name,
                    "story_ids": list(screen_d.get("derived_from_story_ids") or []),
                })

        journey_votes: dict[str, int] = {}
        for sid in list(screen_d.get("derived_from_story_ids") or []):
            story = stories_by_id.get(str(sid).strip()) or {}
            journey = str(story.get("journey") or "").strip()
            if journey:
                journey_votes[journey] = int(journey_votes.get(journey, 0)) + 1
        screen_journey = str(screen_d.get("journey") or "").strip()
        if journey_votes and screen_journey:
            majority = sorted(journey_votes.items(), key=lambda item: (-item[1], item[0].lower()))[0][0]
            if majority != screen_journey:
                warnings.append({
                    "severity": "warning",
                    "type": "screen_journey_majority_mismatch",
                    "screen": screen_name,
                    "screen_journey": screen_journey,
                    "majority_story_journey": majority,
                })

    return {
        "ok": True,
        "semantic_error_count": 0,
        "semantic_warning_count": len(warnings),
        "semantic_errors": [],
        "semantic_warnings": warnings[:50],
    }


def validate_uiux_pack(
    *,
    pack: Any,
    stories: list[dict[str, Any]] | None,
    allowed_roles: list[str] | None,
    required_mapping_coverage: float = 1.0,
) -> dict[str, Any]:
    pack_d = _as_dict(pack)
    stories_l = list(stories or [])

    story_ids = {str(s.get("id")).strip() for s in stories_l if str(s.get("id") or "").strip()}
    allowed = {str(role).strip() for role in list(allowed_roles or []) if str(role).strip()}

    screens = [_as_dict(screen) for screen in list(pack_d.get("screens") or [])]
    contracts = [_as_dict(contract) for contract in list(pack_d.get("ui_contracts") or [])]
    problems: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    mapped_story_ids: set[str] = set()
    screen_ids: set[str] = set()

    for screen in screens:
        screen_name = str(screen.get("name") or "").strip()
        screen_id = str(screen.get("screen_id") or "").strip()
        if not screen_id:
            problems.append({"severity": "error", "type": "blank_screen_id", "screen": screen_name or "unnamed_screen"})
        elif screen_id in screen_ids:
            problems.append({"severity": "error", "type": "duplicate_screen_id", "screen_id": screen_id})
        else:
            screen_ids.add(screen_id)

        story_refs = {str(sid).strip() for sid in list(screen.get("derived_from_story_ids") or []) if str(sid).strip()}
        mapped_story_ids |= story_refs
        if not story_refs:
            problems.append({"severity": "error", "type": "screen_without_story_trace", "screen": screen_name})
        unknown_story_ids = sorted(story_refs - story_ids)
        if unknown_story_ids:
            problems.append({"severity": "error", "type": "unknown_story_id", "screen": screen_name, "ids": unknown_story_ids})

        states = set(dict(screen.get("states") or {}).keys())
        missing_states = sorted(REQUIRED_UI_STATES - states)
        if missing_states:
            problems.append({"severity": "error", "type": "missing_ui_states", "screen": screen_name, "missing": missing_states})

        components = {str(c).strip() for c in list(screen.get("components") or []) if str(c).strip()}
        if not components:
            problems.append({"severity": "error", "type": "missing_components", "screen": screen_name})
        elif components <= GENERIC_COMPONENT_SET:
            problems.append({"severity": "error", "type": "generic_components", "screen": screen_name, "components": sorted(components)})

        permissions = {str(r).strip() for r in list(screen.get("permissions_required") or []) if str(r).strip()}
        if not permissions:
            problems.append({"severity": "error", "type": "missing_permissions", "screen": screen_name})
        if allowed:
            invalid_roles = sorted(permissions - allowed)
            if invalid_roles:
                problems.append({"severity": "error", "type": "invalid_permission_role", "screen": screen_name, "roles": invalid_roles})

        if not screen.get("derived_from_journeys"):
            problems.append({"severity": "error", "type": "missing_derived_journeys", "screen": screen_name})
        if not screen.get("derived_from_personas"):
            warnings.append({"severity": "warning", "type": "missing_derived_personas", "screen": screen_name})
        if not screen.get("evidence_ids"):
            problems.append({"severity": "error", "type": "missing_screen_evidence", "screen": screen_name})
        if screen.get("grounding_status") != "supported":
            problems.append({"severity": "error", "type": "screen_not_supported", "screen": screen_name, "grounding_status": screen.get("grounding_status")})

    contract_screen_ids: set[str] = set()
    for contract in contracts:
        contract_id = str(contract.get("contract_id") or "").strip()
        screen_id = str(contract.get("screen_id") or "").strip()
        screen_name = str(contract.get("screen_name") or "").strip()
        if not contract_id:
            problems.append({"severity": "error", "type": "blank_contract_id", "screen": screen_name})
        if not screen_id:
            problems.append({"severity": "error", "type": "blank_contract_screen_id", "screen": screen_name})
        elif screen_id not in screen_ids:
            problems.append({"severity": "error", "type": "contract_screen_id_not_found", "screen": screen_name, "screen_id": screen_id})
        if not contract.get("evidence_ids"):
            problems.append({"severity": "error", "type": "missing_contract_evidence", "screen": screen_name})
        if contract.get("grounding_status") != "supported":
            problems.append({"severity": "error", "type": "contract_not_supported", "screen": screen_name, "grounding_status": contract.get("grounding_status")})
        contract_story_refs = {str(sid).strip() for sid in list(contract.get("derived_from_story_ids") or []) if str(sid).strip()}
        if not contract_story_refs:
            problems.append({"severity": "error", "type": "contract_without_story_trace", "screen": screen_name})
        contract_screen_ids.add(screen_id)

    unmapped_story_ids = sorted(story_ids - mapped_story_ids)
    mapping_coverage = round(len(story_ids & mapped_story_ids) / max(1, len(story_ids)), 4)
    if mapping_coverage < required_mapping_coverage:
        problems.append({
            "severity": "error",
            "type": "low_story_mapping_coverage",
            "mapping_coverage": mapping_coverage,
            "required": required_mapping_coverage,
            "unmapped_story_ids": unmapped_story_ids[:50],
        })
    screens_without_contract = sorted(screen_ids - contract_screen_ids)
    if screens_without_contract:
        problems.append({"severity": "error", "type": "screens_without_contract", "screen_ids": screens_without_contract[:50]})

    semantic = validate_uiux_semantics(pack=pack_d, stories=stories_l)
    warnings.extend(list(semantic.get("semantic_warnings") or []))
    hard_problems = [p for p in problems if str(p.get("severity") or "error") == "error"]

    return {
        "ok": len(hard_problems) == 0,
        "screen_count": len(screens),
        "contract_count": len(contracts),
        "story_count": len(story_ids),
        "mapped_story_count": len(story_ids & mapped_story_ids),
        "unmapped_story_count": len(unmapped_story_ids),
        "unmapped_story_ids": unmapped_story_ids,
        "story_mapping_coverage": mapping_coverage,
        "required_mapping_coverage": required_mapping_coverage,
        "problem_count": len(hard_problems),
        "problems": hard_problems[:100],
        "semantic_error_count": int(semantic.get("semantic_error_count") or 0),
        "semantic_warning_count": len(warnings),
        "semantic_warnings": warnings[:100],
    }
