# -*- coding: utf-8 -*-
from __future__ import annotations

from collections import Counter
from typing import Any


GROUNDING_COVERAGE_THRESHOLDS: dict[str, float] = {
    "ba": 0.80,
    "ui": 0.80,
    "leaddev": 0.80,
}

DOMINANT_EVIDENCE_RATIO_THRESHOLD = 0.35

_CRITICAL_KEYWORDS = {
    "security",
    "compliance",
    "payment",
    "billing",
    "audit",
    "rbac",
    "auth",
    "authorize",
    "encryption",
    "hipaa",
    "pci",
    "safety",
    "critical",
}

_CRITICAL_TASK_CATEGORIES = {
    "security",
    "compliance",
    "rbac",
    "encryption",
    "auditinfra",
    "secrets",
}


def _norm_ids(raw: Any) -> list[str]:
    out: list[str] = []
    for v in list(raw or []):
        sid = str(v or "").strip()
        if sid:
            out.append(sid)
    return sorted(set(out))


def _grounding_status(item: dict[str, Any], evidence_ids: list[str]) -> str:
    status = str(item.get("grounding_status") or "").strip().lower()
    if status in {"supported", "unverified", "unsupported"}:
        return status
    return "supported" if evidence_ids else "unverified"


def _text_blob(*parts: Any) -> str:
    return " ".join(str(p or "") for p in parts).lower()


def _is_critical_story(story: dict[str, Any]) -> bool:
    tags = [str(t or "").lower() for t in (story.get("tags") or [])]
    blob = _text_blob(story.get("title"), story.get("story"), story.get("objective"), " ".join(story.get("ac") or []))
    return any(k in blob for k in _CRITICAL_KEYWORDS) or any(k in tags for k in _CRITICAL_KEYWORDS)


def _is_critical_screen(screen: dict[str, Any]) -> bool:
    if list(screen.get("permissions_required") or []):
        return True
    blob = _text_blob(screen.get("name"), screen.get("purpose"))
    return any(k in blob for k in _CRITICAL_KEYWORDS)


def _is_critical_endpoint(endpoint: dict[str, Any]) -> bool:
    method = str(endpoint.get("method") or "").upper()
    if method in {"POST", "PUT", "PATCH", "DELETE"}:
        return True
    blob = _text_blob(endpoint.get("path"), endpoint.get("resource"), endpoint.get("summary"), endpoint.get("description"))
    return any(k in blob for k in _CRITICAL_KEYWORDS)


def _is_critical_task(task: dict[str, Any]) -> bool:
    category = str(task.get("category") or "").strip().lower()
    if category in _CRITICAL_TASK_CATEGORIES:
        return True
    blob = _text_blob(task.get("title"), task.get("description"))
    return any(k in blob for k in _CRITICAL_KEYWORDS)


def _item_record(*, kind: str, item_id: str, evidence_ids: list[str], grounding_status: str, critical: bool) -> dict[str, Any]:
    return {
        "kind": kind,
        "id": item_id,
        "evidence_ids": evidence_ids,
        "grounding_status": grounding_status,
        "critical": bool(critical),
    }


def evaluate_rag_grounding(
    *,
    domain: str | None,
    stories: list[dict[str, Any]],
    uiux_pack: dict[str, Any] | None,
    dev_plan: dict[str, Any] | None,
    rag_hits: list[dict[str, Any]] | None,
) -> dict[str, Any]:
    screens = list((uiux_pack or {}).get("screens") or [])
    endpoints = list((dev_plan or {}).get("api_endpoints") or (dev_plan or {}).get("endpoints") or [])
    tasks = list((dev_plan or {}).get("tasks") or [])

    ba_items: list[dict[str, Any]] = []
    ui_items: list[dict[str, Any]] = []
    leaddev_items: list[dict[str, Any]] = []

    for s in stories:
        sid = str(s.get("id") or s.get("story_id") or "unknown")
        eids = _norm_ids(s.get("evidence_ids") or (s.get("links") or {}).get("rag_hit_ids") or [])
        ba_items.append(
            _item_record(
                kind="story",
                item_id=sid,
                evidence_ids=eids,
                grounding_status=_grounding_status(s, eids),
                critical=_is_critical_story(s),
            )
        )

    for sc in screens:
        scid = str(sc.get("screen_id") or sc.get("name") or "unknown")
        eids = _norm_ids(sc.get("evidence_ids") or [])
        ui_items.append(
            _item_record(
                kind="screen",
                item_id=scid,
                evidence_ids=eids,
                grounding_status=_grounding_status(sc, eids),
                critical=_is_critical_screen(sc),
            )
        )

    for ep in endpoints:
        epid = str(ep.get("endpoint_id") or f"{ep.get('method', '?')} {ep.get('path', '?')}")
        eids = _norm_ids(ep.get("evidence_ids") or [])
        leaddev_items.append(
            _item_record(
                kind="endpoint",
                item_id=epid,
                evidence_ids=eids,
                grounding_status=_grounding_status(ep, eids),
                critical=_is_critical_endpoint(ep),
            )
        )

    for t in tasks:
        tid = str(t.get("id") or t.get("title") or "unknown")
        eids = _norm_ids(t.get("evidence_ids") or [])
        leaddev_items.append(
            _item_record(
                kind="task",
                item_id=tid,
                evidence_ids=eids,
                grounding_status=_grounding_status(t, eids),
                critical=_is_critical_task(t),
            )
        )

    def _coverage(items: list[dict[str, Any]]) -> dict[str, Any]:
        total = len(items)
        linked = sum(1 for it in items if it["evidence_ids"])
        ratio = (linked / total) if total else 1.0
        return {
            "total": total,
            "linked": linked,
            "ratio": round(ratio, 4),
        }

    cov_ba = _coverage(ba_items)
    cov_ui = _coverage(ui_items)
    cov_ld = _coverage(leaddev_items)
    cov_all = _coverage([*ba_items, *ui_items, *leaddev_items])

    unsupported_critical_items = [
        {
            "kind": it["kind"],
            "id": it["id"],
            "grounding_status": it["grounding_status"],
        }
        for it in [*ba_items, *ui_items, *leaddev_items]
        if it["critical"] and it["grounding_status"] == "unsupported"
    ]

    all_refs = [eid for it in [*ba_items, *ui_items, *leaddev_items] for eid in it["evidence_ids"]]
    ref_counts = Counter(all_refs)
    top_evidence_id = ""
    top_count = 0
    dominant_ratio = 0.0
    if ref_counts:
        top_evidence_id, top_count = ref_counts.most_common(1)[0]
        dominant_ratio = top_count / max(len(all_refs), 1)

    # Build evidence-id -> domain map from retrieval hits.
    domain_map: dict[str, str] = {}
    for hit in list(rag_hits or []):
        eid = str(hit.get("evidence_id") or hit.get("id") or "").strip()
        d = str(hit.get("domain") or "").strip().lower()
        if eid and d:
            domain_map[eid] = d

    expected_domain = str(domain or "").strip().lower()
    mismatches: list[dict[str, Any]] = []
    checked_refs = 0
    if expected_domain:
        for it in [*ba_items, *ui_items, *leaddev_items]:
            for eid in it["evidence_ids"]:
                hit_domain = domain_map.get(eid)
                if not hit_domain:
                    continue
                checked_refs += 1
                if hit_domain != expected_domain:
                    mismatches.append(
                        {
                            "kind": it["kind"],
                            "id": it["id"],
                            "evidence_id": eid,
                            "evidence_domain": hit_domain,
                            "expected_domain": expected_domain,
                        }
                    )

    thresholds = {
        "ba_min": GROUNDING_COVERAGE_THRESHOLDS["ba"],
        "ui_min": GROUNDING_COVERAGE_THRESHOLDS["ui"],
        "leaddev_min": GROUNDING_COVERAGE_THRESHOLDS["leaddev"],
        "dominant_evidence_max": DOMINANT_EVIDENCE_RATIO_THRESHOLD,
        "unsupported_critical_max": 0,
    }

    coverage_pass = (
        cov_ba["ratio"] >= thresholds["ba_min"]
        and cov_ui["ratio"] >= thresholds["ui_min"]
        and cov_ld["ratio"] >= thresholds["leaddev_min"]
    )
    unsupported_pass = len(unsupported_critical_items) == 0
    dominant_pass = dominant_ratio <= thresholds["dominant_evidence_max"]
    domain_consistency_pass = len(mismatches) == 0

    return {
        "thresholds": thresholds,
        "coverage": {
            "ba": cov_ba,
            "ui": cov_ui,
            "leaddev": cov_ld,
            "overall": cov_all,
        },
        "unsupported_critical": {
            "count": len(unsupported_critical_items),
            "items": unsupported_critical_items,
        },
        "dominant_evidence": {
            "top_evidence_id": top_evidence_id,
            "top_count": top_count,
            "total_references": len(all_refs),
            "ratio": round(dominant_ratio, 4),
            "threshold": DOMINANT_EVIDENCE_RATIO_THRESHOLD,
            "collapse_detected": dominant_ratio > DOMINANT_EVIDENCE_RATIO_THRESHOLD,
        },
        "domain_consistency": {
            "expected_domain": expected_domain,
            "checked_references": checked_refs,
            "mismatch_count": len(mismatches),
            "mismatches": mismatches,
        },
        "gates": {
            "coverage_pass": coverage_pass,
            "unsupported_critical_pass": unsupported_pass,
            "dominant_evidence_pass": dominant_pass,
            "domain_consistency_pass": domain_consistency_pass,
            "overall_pass": (
                coverage_pass
                and unsupported_pass
                and dominant_pass
                and domain_consistency_pass
            ),
        },
    }
