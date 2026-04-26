from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


_STOP_TOKENS = {
    "a",
    "and",
    "for",
    "in",
    "of",
    "the",
    "to",
    "with",
    "workflow",
    "workflows",
    "management",
    "system",
    "module",
    "modules",
}

_SEMANTIC_TOKEN_EXPANSIONS = {
    "appointment": {"appointment", "appointments", "booking", "book", "schedule", "scheduling", "opd", "queue"},
    "clinical": {"clinical", "consultation", "consult", "encounter", "diagnosis", "treatment"},
    "recording": {"recording", "record", "notes", "note", "documentation"},
    "lab": {"lab", "laboratory", "diagnostic", "diagnostics", "sample", "test", "result"},
    "onboarding": {"onboarding", "registration", "register", "admission", "admit", "intake", "emergency", "discharge"},
    "prescription": {"prescription", "prescriptions", "pharmacy", "pharmacist", "medicine", "medication", "dispense"},
    "audit": {"audit", "compliance", "privacy", "administration", "admin", "consent"},
    "compliance": {"compliance", "audit", "privacy", "policy", "administration", "admin"},
    "transaction": {"transaction", "billing", "invoice", "payment", "insurance", "claim", "settlement"},
    "reporting": {"reporting", "reports", "analytics", "dashboard", "metrics", "kpi"},
    "analytics": {"analytics", "reporting", "dashboard", "metrics", "kpi", "trend"},
}

_MIN_RESOLVE_CONFIDENCE = 0.65
_MIN_SCORE_MARGIN = 0.15


@dataclass(frozen=True)
class JourneyResolution:
    raw_journey: str
    resolved_journey: str | None
    confidence: float
    reason: str
    repaired: bool
    error: str | None = None
    candidates: list[dict[str, Any]] | None = None


def slug_key(value: Any) -> str:
    s = str(value or "").strip().lower()
    s = re.sub(r"[^a-z0-9]+", "_", s)
    s = re.sub(r"_+", "_", s)
    return s.strip("_")


def _token_stem(token: str) -> str:
    t = slug_key(token)
    if len(t) > 4 and t.endswith("ies"):
        return t[:-3] + "y"
    if len(t) > 4 and t.endswith("ses"):
        return t[:-2]
    if len(t) > 3 and t.endswith("s"):
        return t[:-1]
    return t


def _tokens(value: Any) -> set[str]:
    raw = slug_key(value)
    base = {
        _token_stem(part)
        for part in raw.split("_")
        if len(part) >= 3 and _token_stem(part) not in _STOP_TOKENS
    }
    expanded = set(base)
    for token in list(base):
        expanded.update(_token_stem(t) for t in _SEMANTIC_TOKEN_EXPANSIONS.get(token, set()))
    return expanded


def _label_from_journey(journey: str) -> str:
    return str(journey or "").replace("_", " ").replace("-", " ").title()


def _capability_name(cap: dict[str, Any]) -> str:
    return str(cap.get("label") or cap.get("name") or cap.get("module_id") or "").strip()


def _capability_flows(cap: dict[str, Any]) -> list[str]:
    return [
        str(flow or "").strip()
        for flow in list(cap.get("selected_flows") or []) + list(cap.get("custom_flows") or [])
        if str(flow or "").strip()
    ]


def _score_text_to_journey(text_parts: list[str], journey_id: str, labels: list[str], flows: list[str]) -> float:
    query_tokens: set[str] = set()
    for part in text_parts:
        query_tokens.update(_tokens(part))
    if not query_tokens:
        return 0.0

    journey_tokens = _tokens(journey_id)
    label_tokens: set[str] = set()
    for label in labels:
        label_tokens.update(_tokens(label))
    flow_tokens: set[str] = set()
    for flow in flows:
        flow_tokens.update(_tokens(flow))

    exact_slug = slug_key(" ".join(text_parts)) == slug_key(journey_id)
    def _overlap_ratio(target_tokens: set[str]) -> float:
        if not target_tokens:
            return 0.0
        return len(query_tokens & target_tokens) / max(1, min(len(query_tokens), len(target_tokens)))

    score = 0.0
    if exact_slug:
        score += 1.0
    score += 0.42 * _overlap_ratio(journey_tokens)
    score += 0.36 * _overlap_ratio(label_tokens)
    score += 0.22 * _overlap_ratio(flow_tokens)
    return round(min(1.0, score), 4)


def _signal_score(parts: list[str], row: dict[str, Any]) -> float:
    return _score_text_to_journey(
        parts,
        str(row.get("id") or ""),
        list(row.get("labels") or []),
        list(row.get("flows") or []),
    )


def _weighted_story_score(story: dict[str, Any], row: dict[str, Any]) -> float:
    signal_parts: list[tuple[float, list[str]]] = [
        (0.40, [str(story.get("journey") or "")]),
        (0.30, [str(story.get("capability_name") or "")]),
        (0.20, [str(x or "") for x in list(story.get("selected_flow_refs") or [])]),
        (0.10, [str(story.get("title") or ""), str(story.get("story") or "")]),
    ]

    weighted = 0.0
    active_weight = 0.0
    for weight, parts in signal_parts:
        usable = [p for p in parts if str(p or "").strip()]
        if not usable:
            continue
        active_weight += weight
        weighted += weight * _signal_score(usable, row)

    if active_weight <= 0:
        return 0.0
    return round(min(1.0, weighted / active_weight), 4)


def _raw_only_generic_patient_label(story: dict[str, Any]) -> bool:
    supporting_parts = [
        str(story.get("capability_name") or ""),
        str(story.get("title") or ""),
        str(story.get("story") or ""),
    ] + [str(x or "") for x in list(story.get("selected_flow_refs") or [])]
    if any(str(p or "").strip() for p in supporting_parts):
        return False
    raw_tokens = _tokens(story.get("journey") or "")
    return bool(raw_tokens) and raw_tokens <= {"patient"}


def _rank_catalog_matches_for_story(
    story: dict[str, Any],
    catalog: list[dict[str, Any]],
) -> list[tuple[float, dict[str, Any]]]:
    scored: list[tuple[float, dict[str, Any]]] = []
    for row in catalog:
        score = _weighted_story_score(story, row)
        scored.append((score, row))
    scored.sort(key=lambda item: (-item[0], str(item[1].get("id") or "")))
    return scored


def _candidate_debug(scored: list[tuple[float, dict[str, Any]]], limit: int = 3) -> list[dict[str, Any]]:
    return [
        {"id": str(row.get("id") or ""), "score": round(float(score), 4)}
        for score, row in scored[: max(1, int(limit or 3))]
    ]


def _best_catalog_match(text_parts: list[str], catalog: list[dict[str, Any]]) -> tuple[dict[str, Any] | None, float, float]:
    scored: list[tuple[float, dict[str, Any]]] = []
    for row in catalog:
        score = _score_text_to_journey(
            text_parts,
            str(row.get("id") or ""),
            list(row.get("labels") or []),
            list(row.get("flows") or []),
        )
        scored.append((score, row))
    scored.sort(key=lambda item: (-item[0], str(item[1].get("id") or "")))
    if not scored or scored[0][0] <= 0:
        return None, 0.0, 0.0
    second = scored[1][0] if len(scored) > 1 else 0.0
    return scored[0][1], scored[0][0], second


def build_ba_journey_catalog(
    context_pack: dict[str, Any] | None,
    rich_capabilities: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    core_journeys = [
        str(j or "").strip()
        for j in list((context_pack or {}).get("core_journeys") or [])
        if str(j or "").strip()
    ]
    rows: dict[str, dict[str, Any]] = {
        journey: {
            "id": journey,
            "labels": [_label_from_journey(journey), journey],
            "flows": [],
            "capabilities": [],
        }
        for journey in core_journeys
    }

    for cap in list(rich_capabilities or []):
        name = _capability_name(cap)
        flows = _capability_flows(cap)
        if not name and not flows:
            continue
        best, best_score, second_score = _best_catalog_match([name] + flows, list(rows.values()))
        if best and best_score >= 0.08 and (best_score - second_score) >= 0.02:
            row = rows[str(best["id"])]
            if name and name not in row["labels"]:
                row["labels"].append(name)
            row["flows"] = sorted(set(list(row.get("flows") or []) + flows))
            if name and name not in row["capabilities"]:
                row["capabilities"].append(name)

    return [rows[j] for j in core_journeys]


def resolve_story_journey(
    story: dict[str, Any],
    catalog: list[dict[str, Any]],
    allowed_journeys: set[str] | None = None,
) -> JourneyResolution:
    allowed = {str(j or "").strip() for j in set(allowed_journeys or set()) if str(j or "").strip()}
    allowed = allowed or {str(row.get("id") or "").strip() for row in catalog if str(row.get("id") or "").strip()}

    raw = str(story.get("journey") or "").strip()
    raw_slug = slug_key(raw)
    allowed_by_slug = {slug_key(j): j for j in allowed}
    if raw_slug in allowed_by_slug:
        canonical = allowed_by_slug[raw_slug]
        return JourneyResolution(
            raw_journey=raw,
            resolved_journey=canonical,
            confidence=1.0,
            reason="exact_allowed_journey",
            repaired=raw != canonical,
            candidates=[{"id": canonical, "score": 1.0}],
        )

    scored = _rank_catalog_matches_for_story(story, catalog)
    candidates = _candidate_debug(scored)
    if scored and scored[0][0] > 0:
        best_score, best = scored[0]
        second_score = scored[1][0] if len(scored) > 1 else 0.0
        resolved = str(best.get("id") or "").strip()
        margin = round(best_score - second_score, 4)
        required_margin = 0.30 if _raw_only_generic_patient_label(story) else _MIN_SCORE_MARGIN
        if resolved in allowed and best_score >= _MIN_RESOLVE_CONFIDENCE and margin >= required_margin:
            return JourneyResolution(
                raw_journey=raw,
                resolved_journey=resolved,
                confidence=best_score,
                reason=f"dynamic_catalog_match:margin={margin}",
                repaired=True,
                candidates=candidates,
            )

        error = f"invalid_journey:{raw}->{resolved or raw}"
        reason = f"low_confidence_or_tie:score={best_score}:margin={margin}"
        return JourneyResolution(
            raw_journey=raw,
            resolved_journey=resolved or None,
            confidence=best_score,
            reason=reason,
            repaired=False,
            error=error,
            candidates=candidates,
        )

    return JourneyResolution(
        raw_journey=raw,
        resolved_journey=None,
        confidence=0.0,
        reason="no_catalog_match",
        repaired=False,
        error=f"invalid_journey:{raw}->{raw_slug or raw}",
        candidates=candidates,
    )


def normalize_af_journeys(
    stories: list[dict[str, Any]] | None,
    catalog: list[dict[str, Any]],
    allowed_journeys: set[str] | None = None,
) -> tuple[list[dict[str, Any]], list[str], list[str], list[dict[str, Any]]]:
    fixed: list[dict[str, Any]] = []
    errors: list[str] = []
    repairs: list[str] = []
    debug: list[dict[str, Any]] = []

    for story in list(stories or []):
        if not isinstance(story, dict):
            errors.append("invalid_story:non_dict")
            debug.append({"error": "invalid_story:non_dict"})
            continue

        result = resolve_story_journey(story, catalog, allowed_journeys)
        debug.append(
            {
                "raw": result.raw_journey,
                "chosen": result.resolved_journey if not result.error else None,
                "raw_journey": result.raw_journey,
                "resolved_journey": result.resolved_journey,
                "confidence": result.confidence,
                "reason": result.reason,
                "repaired": result.repaired,
                "error": result.error,
                "candidates": list(result.candidates or []),
            }
        )
        if result.error:
            errors.append(result.error)
            continue

        out = dict(story)
        if result.resolved_journey:
            out["journey"] = result.resolved_journey
        if result.repaired and result.resolved_journey:
            repairs.append(f"journey_repaired:{result.raw_journey}->{result.resolved_journey}")
        fixed.append(out)

    return fixed, errors, repairs, debug
