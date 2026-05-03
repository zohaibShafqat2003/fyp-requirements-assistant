# -*- coding: utf-8 -*-
from __future__ import annotations

import hashlib
import re
from typing import Any


NFR_JOURNEY_IDS = {
    "availability",
    "performance",
    "reliability",
    "scalability",
    "scalability_and_resilience",
    "backup",
    "recovery",
}

NFR_COVERAGE_TITLE_TERMS = {
    "coverage: availability nfr",
    "coverage: performance nfr",
    "coverage: reliability nfr",
    "coverage: scalability nfr",
    "system availability",
    "system performance",
    "high reliability",
    "responsiveness under load",
    "scalable diagnostic data handling",
    "load management for clinical workflows",
}

STRONG_NFR_TERMS = {
    "uptime",
    "99.9",
    "p95",
    "p99",
    "latency",
    "response time",
    "concurrent users",
    "throughput",
    "under load",
    "failover",
    "recovery time",
    "backup",
    "restore",
    "error rate",
}

FUNCTIONAL_FLOW_TERMS = {
    "registration",
    "appointment",
    "triage",
    "prescription",
    "lab",
    "billing",
    "consent",
    "discharge",
    "admission",
    "tracking",
    "handoff",
    "order",
}


def _lower_set(values: Any) -> set[str]:
    return {str(v).strip().lower() for v in (values or []) if str(v).strip()}


def _story_blob(story: dict[str, Any]) -> str:
    return " ".join(
        [
            str(story.get("journey") or ""),
            str(story.get("title") or ""),
            str(story.get("objective") or ""),
            str(story.get("story") or ""),
            str(story.get("capability_name") or ""),
            " ".join(str(t) for t in story.get("tags") or []),
            " ".join(str(a) for a in story.get("ac") or []),
            " ".join(str(a) for a in story.get("acceptance_criteria") or []),
        ]
    ).lower()


def _has_functional_shape(story: dict[str, Any], allowed_journeys: set[str] | None) -> bool:
    journey = str(story.get("journey") or "").strip().lower()
    persona = str(story.get("persona") or "").strip()
    flow = list(story.get("flow") or [])
    selected_flows = list(story.get("selected_flow_refs") or [])
    text = str(story.get("story") or "").strip().lower()

    if not journey or not persona:
        return False
    if allowed_journeys and journey not in allowed_journeys:
        return False
    has_story_format = ("as a " in text and " i want to " in text and " so that " in text)
    return bool(flow or selected_flows or has_story_format)


def _selected_functional_flow_protected(story: dict[str, Any], allowed_journeys: set[str] | None) -> bool:
    refs = [str(x).strip().lower() for x in list(story.get("selected_flow_refs") or []) if str(x).strip()]
    if not refs:
        return False
    journey = str(story.get("journey") or "").strip().lower()
    if allowed_journeys and journey and journey not in allowed_journeys:
        return False
    if journey in NFR_JOURNEY_IDS:
        return False
    links = dict(story.get("links") or {})
    selected_mode = bool(story.get("capability_name")) or bool(links.get("flow_matrix"))
    if not selected_mode and not allowed_journeys:
        return False
    return any(any(term in ref for term in FUNCTIONAL_FLOW_TERMS) for ref in refs)


def looks_like_nfr_story(story: dict[str, Any], allowed_journeys: set[str] | None = None) -> tuple[bool, str | None]:
    if bool(story.get("_route_to_derived_nfr")):
        return True, "explicit_route_flag"
    tags = _lower_set(story.get("tags"))
    title = str(story.get("title") or "").strip().lower()
    journey = str(story.get("journey") or "").strip().lower()
    blob = _story_blob(story)
    flow = list(story.get("flow") or [])
    selected_flows = list(story.get("selected_flow_refs") or [])
    links = dict(story.get("links") or {})

    if isinstance(links.get("nfr"), dict) and str((links.get("nfr") or {}).get("category") or "").strip():
        return True, "links_nfr_category"
    if _selected_functional_flow_protected(story, allowed_journeys):
        return False, "selected_functional_flow_protected"
    if journey in NFR_JOURNEY_IDS:
        return True, "nfr_only_journey"
    if any(term in title for term in NFR_COVERAGE_TITLE_TERMS):
        return True, "nfr_coverage_title"
    if _has_functional_shape(story, allowed_journeys):
        return False, "functional_story_protected"
    if "nfr" in tags:
        return True, "explicit_nfr_tag_non_functional"

    quality_attribute_tags = {"performance", "reliability", "scalability", "availability"}
    if tags & quality_attribute_tags:
        return True, "quality_attribute_tags_non_functional"

    has_metric_signal = any(term in blob for term in STRONG_NFR_TERMS) or bool(
        re.search(r"\b(p95|p99|99\.9%|uptime|concurrent users?|response times?|latency|throughput|failover)\b", blob)
    )
    if not flow and not selected_flows and has_metric_signal:
        return True, "empty_flow_metric_nfr"
    return False, None


def _detect_nfr_category(story: dict[str, Any]) -> str:
    tags = _lower_set(story.get("tags"))
    blob = _story_blob(story)
    category_order = [
        ("availability", ["availability", "uptime", "99.9"]),
        ("performance", ["performance", "latency", "response time", "p95", "p99"]),
        ("scalability", ["scalability", "scalable", "concurrent", "load", "throughput"]),
        ("reliability", ["reliability", "error rate", "data integrity", "failover"]),
        ("security", ["security", "rbac", "unauthorized", "403"]),
        ("auditability", ["audit", "retention", "actor id", "timestamp"]),
        ("backup_recovery", ["backup", "recovery", "restore"]),
    ]
    for category, terms in category_order:
        if category in tags:
            return category
        if any(term in blob for term in terms):
            return category
    return "quality"


def convert_story_to_derived_nfr(story: dict[str, Any]) -> dict[str, Any]:
    title = str(story.get("title") or "Derived Non-Functional Requirement").strip()
    category = _detect_nfr_category(story)
    ac = list(story.get("ac") or story.get("acceptance_criteria") or [])
    statement = str(story.get("story") or story.get("objective") or title).strip()
    raw_key = "|".join([category, title.lower(), statement.lower()])
    stable = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()[:8]
    return {
        "id": f"NFR-GAP-{category.upper()}-{stable}",
        "category": category,
        "title": title,
        "statement": statement,
        "acceptance_criteria": ac,
        "source": "gap_quarantine",
        "source_story_id": story.get("id"),
        "source_capability": story.get("capability_name"),
        "persona_context": story.get("persona"),
        "tags": sorted(_lower_set(story.get("tags")) | {"nfr", category}),
    }


def merge_dedupe_derived_nfrs(existing: list[dict[str, Any]] | None, added: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    seen: set[Any] = set()
    for nfr in list(existing or []) + list(added or []):
        item = dict(nfr or {})
        nid = str(item.get("id") or "").strip().lower()
        key: Any = nid or (
            str(item.get("category") or "").strip().lower(),
            str(item.get("title") or "").strip().lower(),
            str(item.get("statement") or "").strip().lower(),
        )
        if key in seen:
            continue
        seen.add(key)
        result.append(item)
    return result


def quarantine_nfr_like_stories_with_reasons(
    stories: list[dict[str, Any]] | None,
    *,
    allowed_journeys: set[str] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str], list[dict[str, str]]]:
    clean_stories: list[dict[str, Any]] = []
    routed_nfrs: list[dict[str, Any]] = []
    routed_ids: list[str] = []
    routed_items: list[dict[str, str]] = []
    for raw in list(stories or []):
        story = dict(raw or {})
        should_route, reason = looks_like_nfr_story(story, allowed_journeys=allowed_journeys)
        if should_route:
            routed_nfrs.append(convert_story_to_derived_nfr(story))
            if story.get("id"):
                routed_ids.append(str(story.get("id")))
            routed_items.append(
                {
                    "id": str(story.get("id") or ""),
                    "title": str(story.get("title") or ""),
                    "reason": str(reason or ""),
                }
            )
        else:
            clean_stories.append(story)
    return clean_stories, routed_nfrs, routed_ids, routed_items


def quarantine_nfr_like_stories(
    stories: list[dict[str, Any]] | None,
    *,
    allowed_journeys: set[str] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    clean_stories, routed_nfrs, routed_ids, _ = quarantine_nfr_like_stories_with_reasons(
        stories,
        allowed_journeys=allowed_journeys,
    )
    return clean_stories, routed_nfrs, routed_ids
