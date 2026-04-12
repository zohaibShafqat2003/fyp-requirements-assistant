# -*- coding: utf-8 -*-
"""
L5 – Traceability Matrix Composer (Phase 5)
Builds a deterministic full-chain CSV traceability matrix and JSON summary.
"""

import logging
from typing import Any, List
from io import StringIO
import csv
import json

from orchestrator.state import StorySet

logger = logging.getLogger(__name__)


def _normalize_id(raw: Any) -> str:
    """Phase 8: Normalize a join-key ID to lowercase snake_case for consistent joins."""
    return str(raw or "").strip().lower().replace(" ", "_")


def _story_to_dict(story: Any) -> dict:
    if hasattr(story, "model_dump"):
        return story.model_dump()
    if hasattr(story, "dict"):
        return story.dict()
    if isinstance(story, dict):
        return story
    return getattr(story, "__dict__", {})


def _sort_stories(stories: List[Any]) -> List[Any]:
    def key(story_obj: Any):
        s = _story_to_dict(story_obj)
        return (
            s.get("id") or "",
            (s.get("journey") or "").lower(),
            (s.get("title") or "").lower(),
        )
    return sorted(stories, key=key)


def _normalize(val: Any) -> str:
    """Flatten a list or scalar to a comma-joined string."""
    if isinstance(val, list):
        return ",".join(str(v) for v in val if v)
    if val is None:
        return ""
    return str(val)


def _grounding_with_fallback(*candidates: Any) -> str:
    for candidate in candidates:
        v = str(candidate or "").strip().lower()
        if v in {"supported", "unverified", "unsupported"}:
            return v
    return "unverified"


def _devplan_endpoints(dev_plan: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Return endpoint list from either canonical or legacy dev-plan keys."""
    dp = dev_plan or {}
    return (dp.get("api_endpoints") or dp.get("endpoints") or [])


def _build_traceability_rows(
    story_set: StorySet,
    uiux_pack: dict[str, Any] | None,
    dev_plan: dict[str, Any] | None,
) -> list[list[str]]:
    """Build one row per story, enriched with screen/contract/endpoint/task columns.

    Cross-join strategy:
    - Each story gets the first matching screen_id, contract_id, and endpoint_id
      (based on derived_from_story_ids back-links in the UIUX / DevPlan data).
    - Stories with no corresponding screen/endpoint still appear with empty columns.
    """
    _screens: list[dict] = (uiux_pack or {}).get("screens") or []
    _contracts: list[dict] = (uiux_pack or {}).get("ui_contracts") or []
    _endpoints: list[dict] = _devplan_endpoints(dev_plan)
    _tasks: list[dict] = (dev_plan or {}).get("tasks") or []

    # Phase 8: Build story → screens/contracts/endpoints look-up maps with normalized keys
    _sid_to_screens: dict[str, list[dict]] = {}
    for sc in _screens:
        for sid in (sc.get("derived_from_story_ids") or []):
            _sid_to_screens.setdefault(_normalize_id(sid), []).append(sc)

    _sid_to_contracts: dict[str, list[dict]] = {}
    for ctr in _contracts:
        for sid in (ctr.get("derived_from_story_ids") or []):
            _sid_to_contracts.setdefault(_normalize_id(sid), []).append(ctr)

    _sid_to_endpoints: dict[str, list[dict]] = {}
    for ep in _endpoints:
        for sid in (ep.get("derived_from_story_ids") or []):
            _sid_to_endpoints.setdefault(_normalize_id(sid), []).append(ep)

    _sid_to_tasks: dict[str, list[dict]] = {}
    for task in _tasks:
        for sid in (task.get("story_ids") or []):
            _sid_to_tasks.setdefault(_normalize_id(sid), []).append(task)

    rows: list[list[str]] = []
    for story_obj in _sort_stories(story_set.stories):
        s = _story_to_dict(story_obj)
        sid = s.get("id") or ""
        str_sid = _normalize_id(sid)  # Phase 8: normalize for consistent join

        # Story base columns
        title = s.get("title") or ""
        persona = s.get("persona") or s.get("role") or ""
        journey = s.get("journey") or ""
        tags = s.get("tags") or []
        ac_list = s.get("ac") or s.get("acceptance_criteria") or []
        linked_nfr_ids = s.get("linked_nfr_ids") or []
        story_evidence = s.get("evidence_ids") or (s.get("links") or {}).get("rag_hit_ids") or []
        nfr_tags = _normalize(tags)
        linked_nfrs = _normalize(linked_nfr_ids)
        ac_joined = " || ".join(str(ac) for ac in ac_list)

        # Determine trace_status
        has_screen = bool(_sid_to_screens.get(str_sid))
        has_endpoint = bool(_sid_to_endpoints.get(str_sid))
        if has_screen and has_endpoint:
            trace_status = "full"
        elif has_screen or has_endpoint:
            trace_status = "partial"
        else:
            trace_status = "orphan"

        # Pick the first screen/contract/endpoint for this story (fanout is 1 row per story)
        sc_first = (_sid_to_screens.get(str_sid) or [{}])[0]
        ctr_first = (_sid_to_contracts.get(str_sid) or [{}])[0]
        ep_first = (_sid_to_endpoints.get(str_sid) or [{}])[0]
        task_first = (_sid_to_tasks.get(str_sid) or [{}])[0]

        screen_id = sc_first.get("screen_id") or ""
        screen_name = sc_first.get("name") or sc_first.get("title") or ""
        contract_id = ctr_first.get("contract_id") or ""
        endpoint_id = ep_first.get("endpoint_id") or ""
        ep_method = ep_first.get("method") or ""
        ep_path = ep_first.get("path") or ""
        task_id = task_first.get("id") or ""
        task_title = task_first.get("title") or ""
        permissions = _normalize(sc_first.get("permissions_required") or ctr_first.get("permissions_required"))
        audit_events = _normalize(ctr_first.get("audit_events_emitted"))
        evidence_ids = _normalize(
            story_evidence
            or sc_first.get("evidence_ids")
            or ctr_first.get("evidence_ids")
            or ep_first.get("evidence_ids")
            or task_first.get("evidence_ids")
            or []
        )
        grounding_status = _grounding_with_fallback(
            s.get("grounding_status"),
            sc_first.get("grounding_status"),
            ctr_first.get("grounding_status"),
            ep_first.get("grounding_status"),
            task_first.get("grounding_status"),
        )

        rows.append([
            str_sid, title, persona, journey,
            nfr_tags, linked_nfrs, ac_joined,
            screen_id, screen_name, contract_id,
            endpoint_id, ep_method, ep_path,
            task_id, task_title,
            permissions, audit_events,
            evidence_ids, grounding_status, trace_status,
        ])
    return rows


def export_traceability_csv(
    story_set: StorySet,
    uiux_pack: dict[str, Any] | None = None,
    dev_plan: dict[str, Any] | None = None,
) -> bytes:
    """Export full-chain traceability matrix as CSV bytes.

        Columns (20):
      story_id, title, persona, journey, nfr_tags, linked_nfr_ids, acceptance_criteria,
      screen_id, screen_name, contract_id,
      endpoint_id, method, path,
      task_id, task_title,
            permissions_required, audit_events, evidence_ids, grounding_status, trace_status
    """
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "story_id", "title", "persona", "journey",
        "nfr_tags", "linked_nfr_ids", "acceptance_criteria",
        "screen_id", "screen_name", "contract_id",
        "endpoint_id", "method", "path",
        "task_id", "task_title",
        "permissions_required", "audit_events", "evidence_ids", "grounding_status", "trace_status",
    ])
    for row in _build_traceability_rows(story_set, uiux_pack, dev_plan):
        writer.writerow(row)
    return output.getvalue().encode("utf-8")


def build_traceability_summary(
    story_set: StorySet,
    uiux_pack: dict[str, Any] | None = None,
    dev_plan: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return a JSON-serialisable traceability summary dict."""
    rows = _build_traceability_rows(story_set, uiux_pack, dev_plan)
    total = len(rows)
    _STATUS_COL = 19  # 0-based index of trace_status
    _EVIDENCE_COL = 17
    _GROUNDING_COL = 18
    full = sum(1 for r in rows if r[_STATUS_COL] == "full")
    partial = sum(1 for r in rows if r[_STATUS_COL] == "partial")
    orphan = sum(1 for r in rows if r[_STATUS_COL] == "orphan")
    evidence_linked = sum(1 for r in rows if str(r[_EVIDENCE_COL]).strip())
    grounding_supported = sum(1 for r in rows if r[_GROUNDING_COL] == "supported")
    grounding_unverified = sum(1 for r in rows if r[_GROUNDING_COL] == "unverified")
    grounding_unsupported = sum(1 for r in rows if r[_GROUNDING_COL] == "unsupported")
    coverage_pct = round((full + partial) / total * 100, 1) if total else 0.0
    evidence_coverage_pct = round(evidence_linked / total * 100, 1) if total else 0.0
    return {
        "total_stories": total,
        "full_trace": full,
        "partial_trace": partial,
        "orphan_stories": orphan,
        "coverage_pct": coverage_pct,
        "evidence_linked_stories": evidence_linked,
        "evidence_coverage_pct": evidence_coverage_pct,
        "grounding_supported": grounding_supported,
        "grounding_unverified": grounding_unverified,
        "grounding_unsupported": grounding_unsupported,
        "screens": len((uiux_pack or {}).get("screens") or []),
        "contracts": len((uiux_pack or {}).get("ui_contracts") or []),
        "endpoints": len(_devplan_endpoints(dev_plan)),
        "tasks": len((dev_plan or {}).get("tasks") or []),
    }


# ── Phase 8: Health assertions ────────────────────────────────────────────────


def assert_trace_health(
    trace_rows: list[list[str]],
    dev_plan: dict[str, Any] | None,
    story_set_size: int = 0,
) -> list[str]:
    """Phase 8: Assert that traceability rows are internally consistent.

    Returns a list of warning strings for any broken invariants.
    Logs each warning so it surfaces in structured observability.
    """
    warnings: list[str] = []
    _STATUS_COL = 19  # trace_status column index
    _ENDPOINT_COL = 10  # endpoint_id column index
    _STORY_COL = 0  # story_id column index

    endpoints = _devplan_endpoints(dev_plan)
    linked_ep = [r for r in trace_rows if r[_ENDPOINT_COL]]
    if endpoints and not linked_ep:
        msg = "traceability_zero_endpoint_links_despite_endpoints_present"
        warnings.append(msg)
        logger.warning("phase8_%s", msg)

    story_linked = [r for r in trace_rows if r[_STORY_COL]]
    if story_set_size > 0 and not story_linked:
        msg = "traceability_zero_story_links_despite_stories_present"
        warnings.append(msg)
        logger.warning("phase8_%s", msg)

    orphan_count = sum(1 for r in trace_rows if r[_STATUS_COL] == "orphan")
    if trace_rows and orphan_count == len(trace_rows):
        msg = "traceability_all_stories_orphaned"
        warnings.append(msg)
        logger.warning("phase8_%s", msg)

    return warnings


def assert_spec_parity(
    json_artifact: dict[str, Any],
    markdown_text: str,
    id_field: str,
    items_key: str = "items",
) -> list[str]:
    """Phase 8: Check every canonical ID in json_artifact appears in markdown_text.

    Catches cases where the markdown export looks clean but the machine-join
    layer has missing or different IDs.
    """
    warnings: list[str] = []
    items = json_artifact.get(items_key) or []
    for item in items:
        item_id = str(item.get(id_field) or "").strip()
        if item_id and item_id not in markdown_text:
            msg = f"spec_parity_missing_id: {id_field}={item_id} not in markdown export"
            warnings.append(msg)
            logger.warning("phase8_%s", msg)
    return warnings
