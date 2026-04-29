# -*- coding: utf-8 -*-
from __future__ import annotations

import hashlib
import re
from typing import Any


REQUIRED_UI_STATES = {
    "loading": "Skeleton placeholder shown while screen data loads.",
    "empty": "Informational message shown when no matching records exist.",
    "error": "Error banner with retry action shown when the request fails.",
    "success": "Confirmation shown after the action completes successfully.",
    "validation_error": "Inline field errors are shown beside invalid or missing inputs before submission.",
    "permission_denied": "Access is blocked unless the user has the required role.",
}


def _slug(text: str) -> str:
    text = re.sub(r"[^a-zA-Z0-9]+", "_", str(text or "").strip().lower())
    return text.strip("_") or "item"


def _stable_hash(*parts: Any, length: int = 10) -> str:
    raw = "|".join(str(p or "") for p in parts)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:length]


def _as_dict(obj: Any) -> dict[str, Any]:
    if obj is None:
        return {}
    if isinstance(obj, dict):
        return dict(obj)
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    return {}


def _story_text(story: dict[str, Any]) -> str:
    return " ".join([
        str(story.get("title") or ""),
        str(story.get("story") or ""),
        str(story.get("objective") or ""),
        str(story.get("journey") or ""),
        str(story.get("capability_name") or ""),
        str(story.get("primary_action") or ""),
        " ".join(str(x) for x in story.get("selected_flow_refs") or []),
        " ".join(str(x) for x in story.get("entities") or []),
    ]).lower()


def _screen_text(screen: dict[str, Any]) -> str:
    return " ".join([
        str(screen.get("name") or ""),
        str(screen.get("purpose") or ""),
        str(screen.get("journey") or ""),
        " ".join(str(x) for x in screen.get("components") or []),
    ]).lower()


def semantic_bucket_for_story(story: dict[str, Any]) -> str | None:
    text = _story_text(story)

    if any(k in text for k in ["consent", "privacy", "audit", "rbac", "role-based", "compliance", "department", "user administration"]):
        return "audit"
    if any(k in text for k in ["invoice", "billing", "payment", "receipt", "insurance", "claim", "discharge bill", "advance payment"]):
        return "billing"
    if any(k in text for k in ["operational dashboard", "operational dashboards", "reporting analytics", "kpi", "operational report", "performance dashboard"]):
        return "reporting"
    if any(k in text for k in ["lab", "diagnostic", "specimen", "sample", "critical result", "lab result", "lab report"]):
        return "lab"
    if any(k in text for k in ["prescription", "pharmacy", "dispense", "drug", "medication"]):
        return "prescription"
    if any(k in text for k in ["appointment", "schedule", "reschedule", "cancel appointment", "queue", "token", "follow-up booking"]):
        return "appointment"
    if any(k in text for k in ["surgery", "pre-op", "post-op", "operation theatre", "inpatient", "round", "handoff"]):
        return "surgery"
    if any(k in text for k in ["registration", "onboarding", "admission", "bed allocation", "ward transfer", "walk-in", "emergency intake", "guardian", "identity verification"]):
        return "onboarding"
    if any(k in text for k in ["monitoring", "vital", "discharge readiness", "alert", "discharge reminders"]):
        return "monitoring"
    if any(k in text for k in ["clinical", "diagnosis", "symptom", "consultation", "treatment plan", "clinical note"]):
        return "clinical"
    return None


def semantic_bucket_for_screen(screen: dict[str, Any]) -> str | None:
    text = _screen_text(screen)

    if any(k in text for k in ["billing", "payment", "invoice", "insurance", "transaction"]):
        return "billing"
    if any(k in text for k in ["operational dashboard", "operational dashboards", "reporting", "analytics", "kpi", "performance dashboard"]):
        return "reporting"
    if any(k in text for k in ["audit", "rbac", "compliance", "privacy", "administration"]):
        return "audit"
    if any(k in text for k in ["lab", "diagnostic", "specimen", "sample", "result"]):
        return "lab"
    if any(k in text for k in ["prescription", "pharmacy", "dispense", "drug", "medication"]):
        return "prescription"
    if any(k in text for k in ["appointment", "scheduler", "schedule", "opd", "queue"]):
        return "appointment"
    if any(k in text for k in ["surgery", "inpatient", "pre-op", "post-op", "theatre"]):
        return "surgery"
    if any(k in text for k in ["registration", "onboarding", "admission", "front desk", "emergency"]):
        return "onboarding"
    if any(k in text for k in ["monitoring", "discharge", "vital", "alert"]):
        return "monitoring"
    if any(k in text for k in ["clinical", "consultation", "diagnosis", "medical record", "patient record"]):
        return "clinical"
    return None


def _semantic_bucket_for_story(story: dict[str, Any]) -> str | None:
    return semantic_bucket_for_story(story)


def _semantic_bucket_for_screen(screen: dict[str, Any]) -> str | None:
    return semantic_bucket_for_screen(screen)


def _story_index(stories: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {
        str(story.get("id")).strip(): story
        for story in stories
        if str(story.get("id") or "").strip()
    }


def _union_story_values(
    story_ids: list[str],
    stories_by_id: dict[str, dict[str, Any]],
    field: str,
) -> list[str]:
    values: list[str] = []

    for sid in story_ids:
        story = stories_by_id.get(str(sid).strip()) or {}

        if field == "evidence_ids":
            raw = story.get("evidence_ids") or story.get("links", {}).get("rag_hit_ids") or []
        else:
            raw = story.get(field)

        if isinstance(raw, list):
            values.extend(str(x).strip() for x in raw if str(x).strip())
        elif raw:
            values.append(str(raw).strip())

    return sorted(set(values), key=lambda x: x.lower())


def repair_uiux_pack_from_stories(
    *,
    pack: Any,
    stories: list[dict[str, Any]],
    allowed_roles: list[str] | None = None,
) -> dict[str, Any]:
    """
    Deterministically repair UIUX output before validation.

    This is used for both AF and native outputs.
    It does not invent business requirements; it only normalizes traceability.
    """
    pack_d = _as_dict(pack)
    stories_by_id = _story_index(stories)

    allowed = {
        str(role).strip()
        for role in list(allowed_roles or [])
        if str(role).strip()
    }

    repaired_screens: list[dict[str, Any]] = []

    for raw_screen in list(pack_d.get("screens") or []):
        screen = _as_dict(raw_screen)

        story_ids = [
            str(sid).strip()
            for sid in list(screen.get("derived_from_story_ids") or [])
            if str(sid).strip()
        ]

        valid_story_ids = [sid for sid in story_ids if sid in stories_by_id]
        # Keep invalid IDs for validator visibility, but use valid ones for repair.
        repair_story_ids = valid_story_ids or story_ids

        name = str(screen.get("name") or "Unnamed Screen").strip()
        journey = str(screen.get("journey") or "").strip()

        if not journey:
            journeys = _union_story_values(repair_story_ids, stories_by_id, "journey")
            journey = journeys[0] if journeys else "general"

        personas = _union_story_values(repair_story_ids, stories_by_id, "persona")
        evidence_ids = _union_story_values(repair_story_ids, stories_by_id, "evidence_ids")
        entities = _union_story_values(repair_story_ids, stories_by_id, "entities")
        journeys = _union_story_values(repair_story_ids, stories_by_id, "journey")

        permissions = [
            str(role).strip()
            for role in list(screen.get("permissions_required") or [])
            if str(role).strip()
        ]
        if not permissions:
            permissions = personas
        if allowed:
            permissions = [role for role in permissions if role in allowed]

        states = dict(screen.get("states") or {})
        for key, value in REQUIRED_UI_STATES.items():
            states.setdefault(key, value)

        screen_id = str(screen.get("screen_id") or "").strip()
        if not screen_id:
            screen_id = "scr_" + _stable_hash(_slug(name), _slug(journey), ",".join(sorted(repair_story_ids)))

        screen.update({
            "screen_id": screen_id,
            "journey": journey,
            "states": states,
            "permissions_required": permissions,
            "derived_from_story_ids": story_ids,
            "derived_from_journeys": journeys or ([journey] if journey else []),
            "derived_from_personas": personas,
            "linked_entity_hints": entities,
            "evidence_ids": evidence_ids,
            "grounding_status": "supported" if evidence_ids else "unverified",
        })

        repaired_screens.append(screen)

    screen_by_name = {
        str(screen.get("name") or "").strip(): screen
        for screen in repaired_screens
        if str(screen.get("name") or "").strip()
    }
    screen_by_id = {
        str(screen.get("screen_id") or "").strip(): screen
        for screen in repaired_screens
        if str(screen.get("screen_id") or "").strip()
    }

    repaired_contracts: list[dict[str, Any]] = []
    for raw_contract in list(pack_d.get("ui_contracts") or []):
        contract = _as_dict(raw_contract)
        screen_name = str(contract.get("screen_name") or "").strip()
        screen_id = str(contract.get("screen_id") or "").strip()

        screen = screen_by_name.get(screen_name) or screen_by_id.get(screen_id)
        if screen:
            contract["screen_id"] = screen["screen_id"]
            contract["screen_name"] = screen.get("name") or screen_name
            contract["derived_from_story_ids"] = list(screen.get("derived_from_story_ids") or [])
            contract["permissions_required"] = list(screen.get("permissions_required") or [])
            contract["evidence_ids"] = list(screen.get("evidence_ids") or [])
            contract["grounding_status"] = screen.get("grounding_status") or "unverified"

        contract_id = str(contract.get("contract_id") or "").strip()
        if not contract_id:
            contract_id = "uic_" + _stable_hash(
                contract.get("screen_id"),
                contract.get("screen_name"),
                ",".join(contract.get("derived_from_story_ids") or []),
            )
        contract["contract_id"] = contract_id
        repaired_contracts.append(contract)

    pack_d["screens"] = repaired_screens
    pack_d["ui_contracts"] = repaired_contracts
    pack_d = ensure_contracts_for_screens(pack_d)
    return pack_d


def backfill_unmapped_stories_into_existing_screens(
    *,
    pack: dict[str, Any],
    stories: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Attach only currently-unmapped stories onto existing screens.
    Existing AF mappings are preserved and never cleared.
    """
    screens = list(pack.get("screens") or [])
    mapped = {
        str(sid).strip()
        for screen in screens
        for sid in list(screen.get("derived_from_story_ids") or [])
        if str(sid).strip()
    }
    unmapped = [
        story
        for story in stories
        if str(story.get("id") or "").strip() not in mapped
    ]

    def score_screen(story: dict[str, Any], screen: dict[str, Any]) -> int:
        score = 0
        story_journey = str(story.get("journey") or "").lower()
        story_persona = str(story.get("persona") or "").lower()
        story_title = str(story.get("title") or "").lower()
        story_text = " ".join(
            [
                str(story.get("title") or ""),
                str(story.get("objective") or ""),
                " ".join(str(x) for x in story.get("selected_flow_refs") or []),
            ]
        ).lower()

        screen_journey = str(screen.get("journey") or "").lower()
        screen_name = str(screen.get("name") or "").lower()
        screen_purpose = str(screen.get("purpose") or "").lower()
        screen_permissions = [str(x).lower() for x in screen.get("permissions_required") or []]

        if story_journey and story_journey == screen_journey:
            score += 10
        if story_persona and story_persona in screen_permissions:
            score += 4

        if any(k in story_title for k in ["billing", "invoice", "payment"]):
            if any(k in screen_name for k in ["billing", "transaction", "payment"]):
                score += 20
            if "lab" in screen_name:
                score -= 30

        if any(k in story_title for k in ["dashboard", "report", "analytics"]):
            if any(k in screen_name for k in ["report", "analytics", "dashboard"]):
                score += 20
            if "lab" in screen_name and "lab report" not in story_title:
                score -= 20

        if any(k in story_title for k in ["prescription", "drug", "dispense"]):
            if any(k in screen_name for k in ["prescription", "pharmacy"]):
                score += 20

        if any(k in story_title for k in ["lab", "result", "diagnostic"]):
            if "lab" in screen_name:
                score += 20

        if any(k in story_title for k in ["appointment", "queue", "schedule"]):
            if any(k in screen_name for k in ["appointment", "opd", "queue"]):
                score += 20

        if any(k in story_title for k in ["surgery", "pre op", "post op", "inpatient"]):
            if any(k in screen_name for k in ["surgery", "inpatient"]):
                score += 20

        if any(k in story_title for k in ["registration", "admission", "bed"]):
            if any(k in screen_name for k in ["registration", "admission", "onboarding"]):
                score += 20

        if any(k in story_title for k in ["audit", "rbac", "consent"]):
            if any(k in screen_name for k in ["audit", "compliance"]):
                score += 20

        for token in story_text.split():
            if len(token) >= 5 and (token in screen_name or token in screen_purpose):
                score += 1
        return score

    for story in unmapped:
        best_idx = None
        best_score = -999
        for idx, screen in enumerate(screens):
            score = score_screen(story, screen)
            if score > best_score:
                best_score = score
                best_idx = idx
        if best_idx is not None and best_score > 0:
            sid = str(story.get("id") or "").strip()
            screens[best_idx].setdefault("derived_from_story_ids", [])
            if sid and sid not in screens[best_idx]["derived_from_story_ids"]:
                screens[best_idx]["derived_from_story_ids"].append(sid)
            ac = story.get("ac") or []
            screens[best_idx].setdefault("ui_acceptance_criteria", [])
            for item in ac[:2]:
                if item not in screens[best_idx]["ui_acceptance_criteria"]:
                    screens[best_idx]["ui_acceptance_criteria"].append(item)

    pack["screens"] = screens
    return pack


def backfill_unmapped_stories_into_grouped_screens(
    *,
    pack: dict[str, Any],
    stories: list[dict[str, Any]],
) -> dict[str, Any]:
    # Backward-compatible alias.
    return backfill_unmapped_stories_into_existing_screens(pack=pack, stories=stories)


def remap_all_stories_to_best_screens(
    *,
    pack: dict[str, Any],
    stories: list[dict[str, Any]],
    prefer_grouped: bool = True,
) -> dict[str, Any]:
    screens = list(pack.get("screens") or [])
    if not screens:
        return pack

    def score_screen(story: dict[str, Any], screen: dict[str, Any], current_load: int) -> int:
        score = 0
        story_journey = str(story.get("journey") or "").lower()
        story_persona = str(story.get("persona") or "").lower()
        story_bucket = semantic_bucket_for_story(story)

        screen_journey = str(screen.get("journey") or "").lower()
        screen_name = str(screen.get("name") or "").lower()
        screen_purpose = str(screen.get("purpose") or "").lower()
        screen_bucket = semantic_bucket_for_screen(screen)
        screen_permissions = [str(x).lower() for x in screen.get("permissions_required") or []]

        if story_journey and story_journey == screen_journey:
            score += 8
        if story_persona and story_persona in screen_permissions:
            score += 6
        if story_bucket and screen_bucket:
            score += 14 if story_bucket == screen_bucket else -14

        story_text = _story_text(story)
        for token in story_text.split():
            if len(token) >= 6 and (token in screen_name or token in screen_purpose):
                score += 1
        if prefer_grouped:
            score -= int(current_load * 1.5)
        else:
            score -= int(current_load * 0.5)
        return score

    for screen in screens:
        screen["derived_from_story_ids"] = []
    story_load: dict[int, int] = {idx: 0 for idx in range(len(screens))}

    for story in stories:
        sid = str(story.get("id") or "").strip()
        if not sid:
            continue
        scored = sorted(
            [
                (score_screen(story, screens[idx], story_load.get(idx, 0)), idx)
                for idx in range(len(screens))
            ],
            key=lambda item: (-item[0], item[1]),
        )
        best_idx = scored[0][1]
        screens[best_idx].setdefault("derived_from_story_ids", [])
        screens[best_idx]["derived_from_story_ids"].append(sid)
        story_load[best_idx] = int(story_load.get(best_idx, 0)) + 1

    pack["screens"] = screens
    return pack


def fix_cross_domain_story_assignments(
    *,
    pack: dict[str, Any],
    stories: list[dict[str, Any]],
) -> dict[str, Any]:
    stories_by_id = _story_index(stories)
    screens = list(pack.get("screens") or [])

    def find_target_screen(bucket: str) -> dict[str, Any] | None:
        for screen in screens:
            if semantic_bucket_for_screen(screen) == bucket:
                return screen
        return None

    for screen in screens:
        kept_story_ids: list[str] = []
        screen_bucket = semantic_bucket_for_screen(screen)
        for sid in list(screen.get("derived_from_story_ids") or []):
            sid_t = str(sid).strip()
            story = stories_by_id.get(sid_t)
            if not story:
                kept_story_ids.append(sid)
                continue

            story_bucket = semantic_bucket_for_story(story)
            if story_bucket and screen_bucket and story_bucket != screen_bucket:
                target = find_target_screen(story_bucket)
                if target:
                    target.setdefault("derived_from_story_ids", [])
                    if sid_t and sid_t not in target["derived_from_story_ids"]:
                        target["derived_from_story_ids"].append(sid_t)
                    continue

            kept_story_ids.append(sid_t)
        screen["derived_from_story_ids"] = kept_story_ids

    pack["screens"] = screens
    return pack


def hydrate_empty_grouped_screens(
    *,
    pack: dict[str, Any],
    stories: list[dict[str, Any]],
) -> dict[str, Any]:
    screens = list(pack.get("screens") or [])
    for screen in screens:
        current_ids = [
            str(sid).strip()
            for sid in screen.get("derived_from_story_ids") or []
            if str(sid).strip()
        ]
        if current_ids:
            continue
        bucket = semantic_bucket_for_screen(screen)
        if not bucket:
            continue
        matching_story_ids: list[str] = []
        for story in stories:
            sid = str(story.get("id") or "").strip()
            if not sid:
                continue
            if semantic_bucket_for_story(story) == bucket:
                matching_story_ids.append(sid)
        if matching_story_ids:
            screen["derived_from_story_ids"] = sorted(set(matching_story_ids))
    pack["screens"] = screens
    return pack


def prune_orphan_screens_and_contracts(pack: dict[str, Any]) -> dict[str, Any]:
    screens = list(pack.get("screens") or [])
    contracts = list(pack.get("ui_contracts") or [])
    kept_screens: list[dict[str, Any]] = []
    kept_screen_ids: set[str] = set()
    kept_screen_names: set[str] = set()

    for screen in screens:
        story_ids = [
            str(sid).strip()
            for sid in screen.get("derived_from_story_ids") or []
            if str(sid).strip()
        ]
        if not story_ids:
            continue
        kept_screens.append(screen)
        screen_id = str(screen.get("screen_id") or "").strip()
        screen_name = str(screen.get("name") or "").strip()
        if screen_id:
            kept_screen_ids.add(screen_id)
        if screen_name:
            kept_screen_names.add(screen_name)

    kept_contracts: list[dict[str, Any]] = []
    for contract in contracts:
        screen_id = str(contract.get("screen_id") or "").strip()
        screen_name = str(contract.get("screen_name") or "").strip()
        if screen_id in kept_screen_ids or screen_name in kept_screen_names:
            kept_contracts.append(contract)

    pack["screens"] = kept_screens
    pack["ui_contracts"] = kept_contracts
    return pack


def ensure_contracts_for_screens(pack: dict[str, Any]) -> dict[str, Any]:
    screens = list(pack.get("screens") or [])
    contracts = list(pack.get("ui_contracts") or [])
    contracts_by_screen_name = {
        str(c.get("screen_name") or "").strip(): c
        for c in contracts
        if str(c.get("screen_name") or "").strip()
    }
    repaired_contracts: list[dict[str, Any]] = []
    for screen in screens:
        screen_name = str(screen.get("name") or "").strip()
        screen_id = str(screen.get("screen_id") or "").strip()
        contract = dict(contracts_by_screen_name.get(screen_name) or {})
        contract["screen_name"] = screen_name
        contract["screen_id"] = screen_id
        contract["derived_from_story_ids"] = list(screen.get("derived_from_story_ids") or [])
        contract["permissions_required"] = list(screen.get("permissions_required") or [])
        contract["evidence_ids"] = list(screen.get("evidence_ids") or [])
        contract["grounding_status"] = screen.get("grounding_status") or "unverified"
        if not str(contract.get("contract_id") or "").strip():
            contract["contract_id"] = "uic_" + _stable_hash(
                screen_id,
                screen_name,
                ",".join(contract["derived_from_story_ids"]),
            )
        repaired_contracts.append(contract)
    pack["ui_contracts"] = repaired_contracts
    return pack
