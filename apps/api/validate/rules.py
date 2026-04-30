# -*- coding: utf-8 -*-
from __future__ import annotations

from typing import List, Tuple

from validate.models import (
    StoryForValidation,
    InvestScores,
    IsoScores,
)


# -----------------------------
# Helper utilities
# -----------------------------


import re as _re

_AS_A_RE = _re.compile(r"^As an?\s+([^,]+),", _re.IGNORECASE)


def _contains_any(text: str, needles: List[str]) -> bool:
    lowered = text.lower()
    return any(n in lowered for n in needles)


def check_persona_story_alignment(story: StoryForValidation) -> str | None:
    """Return an issue string if the persona field doesn't match the 'As a X' subject,
    or None if they are consistent (or if the story text has no 'As a' clause)."""
    story_text = (story.story or "").strip()
    persona = (story.persona or "").strip()
    m = _AS_A_RE.match(story_text)
    if not m:
        return None  # no "As a" clause — can't check
    story_actor = m.group(1).strip()
    if story_actor.lower() != persona.lower():
        return (
            f"Persona mismatch: persona='{persona}' but story says "
            f"'As a {story_actor}'. They must match."
        )
    return None


def _length_penalty(text: str, min_len: int, max_len: int) -> float:
    """
    Simple heuristic: 1.0 if inside range, lower if too short/long.
    """
    length = len(text.strip())
    if length <= 0:
        return 0.0
    if min_len <= length <= max_len:
        return 1.0
    # Mild penalty outside range
    return max(0.3, 1.0 - abs(length - max_len) / max_len)


# ── Weak-AC detection ─────────────────────────────────────────────────────────
# Patterns that indicate a vague, untestable acceptance criterion.
_WEAK_AC_PATTERNS: list[str] = [
    "system confirms",
    "data is displayed",
    "functionality exists",
    "functionality works",
    "works as expected",
    "user can view",
    "information is shown",
    "data is presented",
    "is displayed clearly",
    "is shown correctly",
    "should work",
    "feature is available",
    "system handles",
    "is updated accordingly",
    "is processed successfully",
]


def _is_weak_ac(ac: str) -> bool:
    """Return True if the AC matches a known weak/generic pattern or is too short."""
    low = ac.strip().lower()
    if len(low.split()) < 6:
        return True
    return any(p in low for p in _WEAK_AC_PATTERNS)


def _count_weak_acs(acs: list[str]) -> int:
    """Count how many ACs in the list are weak/generic."""
    return sum(1 for ac in acs if _is_weak_ac(ac))


def check_weak_acs(stories: list[dict]) -> list[dict]:
    """Return per-story weak-AC findings.

    Each finding: {story_id, weak_acs: [str], count, total}
    """
    findings: list[dict] = []
    for s in stories:
        acs = list(s.get("ac") or s.get("acceptance_criteria") or [])
        weak = [ac for ac in acs if _is_weak_ac(ac)]
        if weak:
            findings.append({
                "story_id": s.get("id", "?"),
                "weak_acs": weak,
                "count": len(weak),
                "total": len(acs),
            })
    return findings


# -----------------------------
# INVEST scoring
# -----------------------------


def score_invest(story: StoryForValidation) -> InvestScores:
    """
    Score a single story on INVEST, using simple rule-based heuristics.
    All sub-scores are between 0.0–1.0; total = sum.
    """

    # Combine text
    text = f"{story.title}\n{story.story}\n" + "\n".join(story.ac)
    lowered = text.lower()

    # I — Independent:
    # penalty if it references "above story", "previous story" etc.
    independent_penalty_terms = ["above story", "previous story", "as mentioned above"]
    independent = 1.0
    if _contains_any(text, independent_penalty_terms):
        independent = 0.4

    # N — Negotiable:
    # bonus if language is not too rigid ("must always", "never change" → bad).
    non_negotiable_terms = ["must always", "never change", "cannot ever"]
    negotiable = 1.0
    if _contains_any(text, non_negotiable_terms):
        negotiable = 0.5

    # V — Valuable:
    # require some "so that" or explicit benefit, or presence of objective.
    if story.objective:
        valuable = 1.0
    elif "so that" in lowered or "in order to" in lowered:
        valuable = 0.9
    else:
        valuable = 0.5

    # E — Estimable:
    # easier to estimate if story is not huge + ACs exist.
    estimable = _length_penalty(story.story, min_len=40, max_len=280)
    if story.ac:
        estimable = min(1.0, estimable + 0.1)

    # S — Small:
    # penalty if story is extremely long or ACs > 6.
    small = 1.0
    if len(story.ac) > 6:
        small = 0.5
    if len(story.story) > 600:
        small = min(small, 0.5)

    # T — Testable:
    # require at least 1–2 ACs + presence of measurable terms.
    # Also penalise weak/generic ACs.
    testable_keywords = ["within", "at least", "at most", "no more than", "%", "ms", "seconds",
                         "timestamp", "audit log", "rbac", "role", "status change", "rejected",
                         "validated", "blocked", "403", "error message", "p95", "p99"]
    ac_text = "\n".join(story.ac)
    _weak_count = _count_weak_acs(story.ac)
    if len(story.ac) >= 2 and _contains_any(ac_text, testable_keywords):
        testable = 1.0
    elif len(story.ac) >= 1:
        testable = 0.7
    else:
        testable = 0.3
    # Penalise proportionally to the fraction of weak ACs
    if story.ac and _weak_count > 0:
        _weak_ratio = _weak_count / len(story.ac)
        testable = max(0.2, testable - 0.3 * _weak_ratio)

    total = independent + negotiable + valuable + estimable + small + testable

    return InvestScores(
        independent=round(independent, 2),
        negotiable=round(negotiable, 2),
        valuable=round(valuable, 2),
        estimable=round(estimable, 2),
        small=round(small, 2),
        testable=round(testable, 2),
        total_invest=round(total, 2),
    )


# -----------------------------
# ISO-29148-like scoring
# -----------------------------


def score_iso(story: StoryForValidation) -> IsoScores:
    """
    Score a story against simplified ISO-29148 criteria.
    Scores 0.0–1.0 per dimension; total 0–5.
    """

    text = f"{story.title}\n{story.story}\n" + "\n".join(story.ac)
    lowered = text.lower()

    # Necessary:
    # penalize if story contains "nice-to-have" language.
    nice_to_have_terms = ["nice to have", "maybe", "if possible"]
    necessary = 1.0
    if _contains_any(lowered, nice_to_have_terms):
        necessary = 0.6

    # Unambiguous:
    # penalize if ambiguous terms present.
    ambiguous_terms = ["fast", "quick", "user-friendly", "robust", "reliable", "secure"]
    unambiguous = 1.0
    if _contains_any(lowered, ambiguous_terms):
        unambiguous = 0.5

    # Verifiable:
    # tied to testability: presence of ACs and measurable language.
    # Also penalise weak/vague AC patterns.
    verifiable_keywords = ["shall", "must", "within", "at least", "no more than", "ms", "seconds", "%",
                           "timestamp", "audit", "log", "rbac", "role", "status", "validated",
                           "rejected", "blocked", "403", "error", "p95"]
    _weak_ac_count = _count_weak_acs(story.ac)
    if story.ac and _contains_any("\n".join(story.ac), verifiable_keywords):
        verifiable = 1.0
    elif story.ac:
        verifiable = 0.7
    else:
        verifiable = 0.3
    if story.ac and _weak_ac_count > 0:
        _w_ratio = _weak_ac_count / len(story.ac)
        verifiable = max(0.2, verifiable - 0.25 * _w_ratio)

    # Achievable:
    # rough heuristic: avoid impossible phrases ("always 100%", "never fail")
    impossible_terms = ["never fail", "100% uptime", "zero downtime forever"]
    achievable = 1.0
    if _contains_any(lowered, impossible_terms):
        achievable = 0.5

    # Traceable:
    # better if journey/persona present or tags include requirement ids.
    if story.persona or story.journey or story.tags:
        traceable = 1.0
    else:
        traceable = 0.6

    total = necessary + unambiguous + verifiable + achievable + traceable

    return IsoScores(
        necessary=round(necessary, 2),
        unambiguous=round(unambiguous, 2),
        verifiable=round(verifiable, 2),
        achievable=round(achievable, 2),
        traceable=round(traceable, 2),
        total_iso=round(total, 2),
    )


# -----------------------------
# Aggregation helpers
# -----------------------------


def aggregate_scores(
    invest_scores,
    iso_scores,
    invest_threshold: float = 4.3,
    iso_threshold: float = 3.5,
) -> Tuple[float, float, str, bool]:
    """Aggregate INVEST/ISO totals and derive a global status.

    Supports either single InvestScores/IsoScores objects (per-story)
    or lists of them (batch).

    Returns: (avg_invest, avg_iso, status, thresholds_met)
    """

    if isinstance(invest_scores, InvestScores):
        avg_invest = float(invest_scores.total_invest)
        avg_iso = float(iso_scores.total_iso)
    else:
        if not invest_scores or not iso_scores:
            avg_invest = 0.0
            avg_iso = 0.0
        else:
            n = len(invest_scores)
            avg_invest = sum(s.total_invest for s in invest_scores) / n
            avg_iso = sum(s.total_iso for s in iso_scores) / n

    thresholds_met = (avg_invest >= invest_threshold) and (avg_iso >= iso_threshold)

    if thresholds_met:
        status = "pass"
    elif avg_invest >= invest_threshold - 0.5 and avg_iso >= iso_threshold - 0.5:
        # Both dimensions are close to threshold — borderline quality
        status = "warn"
    else:
        status = "fail"

    return round(avg_invest, 2), round(avg_iso, 2), status, thresholds_met


# -----------------------------
# DevPlan completeness check
# -----------------------------


def check_dev_plan_completeness(dev_plan: dict) -> list[str]:
    """Validate that DevPlan is not shallow.

    Returns a list of warning strings for missing/incomplete sections.
    An empty list means the plan passes completeness checks.
    """
    warnings: list[str] = []

    endpoints = dev_plan.get("api_endpoints") or []
    if not endpoints:
        warnings.append("DevPlan has no api_endpoints.")
    else:
        no_authz = sum(1 for e in endpoints if not (e.get("authz") or []))
        if no_authz:
            warnings.append(
                f"{no_authz}/{len(endpoints)} endpoints missing authz (RBAC roles)."
            )
        # GET/DELETE endpoints legitimately have no request body — only flag others
        need_body = [e for e in endpoints if (e.get("method") or "").upper() not in ("GET", "DELETE")]
        no_req = sum(1 for e in need_body if not (e.get("request_schema") or {}))
        if no_req:
            warnings.append(
                f"{no_req}/{len(need_body)} non-GET/DELETE endpoints missing request_schema."
            )
        no_resp = sum(1 for e in endpoints if not (e.get("response_schema") or {}))
        if no_resp:
            warnings.append(
                f"{no_resp}/{len(endpoints)} endpoints missing response_schema."
            )
        # Check for PATCH endpoints
        methods_present = {(e.get("method") or "").upper() for e in endpoints}
        if "PATCH" not in methods_present:
            warnings.append("No PATCH endpoints (partial updates missing).")
        if "DELETE" not in methods_present:
            warnings.append("No DELETE endpoints (soft-delete missing).")

        # Check for audit verify endpoint
        _has_audit_verify = any(
            "audit" in (e.get("path") or "").lower() and "verify" in (e.get("path") or "").lower()
            and (e.get("method") or "").upper() == "GET"
            for e in endpoints
        )
        if not _has_audit_verify:
            warnings.append("Missing GET /audit-logs/verify endpoint (audit non-repudiation).")

        # Check for idempotency_key on payment/billing/integration POST endpoints
        _IDEMPOTENT_RESOURCES = {"payment", "billing", "transaction", "integration"}
        for e in endpoints:
            if (e.get("method") or "").upper() != "POST":
                continue
            _path_low = (e.get("path") or "").lower()
            if any(r in _path_low for r in _IDEMPOTENT_RESOURCES):
                _req = e.get("request_schema") or {}
                if "idempotency_key" not in _req:
                    warnings.append(
                        f"POST {e.get('path')} missing idempotency_key in request_schema."
                    )

    models = dev_plan.get("data_models") or []
    if not models:
        warnings.append("DevPlan has no data_models.")
    else:
        no_fields = sum(1 for m in models if not (m.get("fields") or []))
        if no_fields:
            warnings.append(
                f"{no_fields}/{len(models)} data models missing field definitions."
            )
        persistent_models = [m for m in models if not bool(m.get("query_only"))]
        no_rels = sum(1 for m in persistent_models if not (m.get("relations") or []))
        if persistent_models and no_rels > len(persistent_models) // 2:
            warnings.append(
                f"{no_rels}/{len(persistent_models)} data models have no relations defined."
            )
        # Check for mandatory infrastructure models
        model_names_lower = {(m.get("name") or "").lower() for m in models}
        if "user" not in model_names_lower:
            warnings.append("Mandatory model 'user' not present in data_models.")
        if "auditlogs" not in model_names_lower and "auditlog" not in model_names_lower:
            warnings.append("Mandatory model 'AuditLogs' not present in data_models.")
        # Check for soft-delete and version columns
        models_without_deleted_at = sum(
            1 for m in models
            if not any(
                (f.get("name") or "") == "deleted_at"
                for f in (m.get("fields") or [])
            )
        )
        if models_without_deleted_at > len(models) // 2:
            warnings.append(
                f"{models_without_deleted_at}/{len(models)} models missing soft-delete (deleted_at) column."
            )
        models_without_version = sum(
            1 for m in models
            if not any(
                (f.get("name") or "") == "version"
                for f in (m.get("fields") or [])
            )
        )
        if models_without_version > len(models) // 2:
            warnings.append(
                f"{models_without_version}/{len(models)} models missing optimistic lock (version) column."
            )

    tasks = dev_plan.get("tasks") or []
    if tasks:
        no_deps = sum(1 for t in tasks if not (t.get("depends_on") or []))
        if no_deps > 1:
            warnings.append(
                f"{no_deps}/{len(tasks)} tasks missing depends_on (only root task should have none)."
            )
        # Infrastructure tasks legitimately have no story link
        _INFRA_CATS = {"db", "tests", "docs", "infra", "devops", "rbac", "encryption",
                       "auditinfra", "apigateway", "cache", "secrets",
                       "ratelimiting", "pagination", "errormiddleware", "compliance"}
        feature_tasks = [
            t for t in tasks
            if (t.get("category") or "").lower() not in _INFRA_CATS
        ]
        no_stories = sum(1 for t in feature_tasks if not (t.get("story_ids") or []))
        if no_stories:
            warnings.append(
                f"{no_stories}/{len(feature_tasks)} feature tasks missing story_ids traceability."
            )
        # Check for mandatory infra tasks
        task_cats_lower = {(t.get("category") or "").lower() for t in tasks}
        for required_cat in ("rbac", "encryption", "secrets", "compliance", "ratelimiting", "errormiddleware"):
            if required_cat not in task_cats_lower:
                warnings.append(f"Missing mandatory task category: {required_cat}.")

    # Align completeness checker with shared LeadDev helper logic.
    if tasks:
        warnings = [
            warning
            for warning in warnings
            if "Missing mandatory task category:" not in str(warning)
            and "feature tasks missing story_ids traceability." not in str(warning)
            and "tasks missing depends_on (only root task should have none)." not in str(warning)
        ]
        try:
            from maf.agents.leaddev_shared_checks import (
                detect_task_capabilities,
                feature_tasks_missing_story_ids,
                is_feature_task,
                missing_dependency_task_ids,
            )

            strict_missing_deps = missing_dependency_task_ids(tasks)
            if strict_missing_deps:
                warnings.append(
                    f"{len(strict_missing_deps)}/{len(tasks)} tasks missing depends_on (only root task should have none)."
                )

            missing_feature_story_ids = feature_tasks_missing_story_ids(tasks)
            if missing_feature_story_ids:
                feature_count = sum(1 for task in tasks if is_feature_task(task))
                warnings.append(
                    f"{len(missing_feature_story_ids)}/{max(feature_count, 1)} feature tasks missing story_ids traceability."
                )

            task_capabilities = detect_task_capabilities(tasks)
            for capability, present in task_capabilities.items():
                if not present:
                    warnings.append(f"Missing mandatory task capability: {capability}.")
        except Exception:
            pass

    nfr_controls = dev_plan.get("nfr_controls") or []
    if not nfr_controls:
        warnings.append("DevPlan has no structured nfr_controls.")
    else:
        required_cats = {"security", "performance", "audit", "error_handling", "data_protection", "concurrency", "secrets_management", "compliance"}
        nfr_category_alias_map = {
            "privacy": "data_protection",
            "phi_protection": "data_protection",
            "pii_protection": "data_protection",
            "encryption": "data_protection",
            "field_level_encryption": "data_protection",
            "errors": "error_handling",
            "error_envelope": "error_handling",
            "api_error_handling": "error_handling",
            "exception_handling": "error_handling",
            "secrets": "secrets_management",
            "secret_management": "secrets_management",
            "vault": "secrets_management",
            "env_injection": "secrets_management",
        }

        def _normalize_nfr_category(value: str) -> str:
            norm = str(value or "").strip().lower().replace("-", "_").replace(" ", "_")
            return nfr_category_alias_map.get(norm, norm)
        found_cats = {_normalize_nfr_category(str(n.get("category") or "")) for n in nfr_controls}
        missing_cats = required_cats - found_cats
        if missing_cats:
            warnings.append(
                f"NFR controls missing categories: {sorted(missing_cats)}."
            )
        shallow = sum(1 for n in nfr_controls if len(n.get("controls") or []) < 3)
        if shallow:
            warnings.append(
                f"{shallow}/{len(nfr_controls)} nfr_controls have fewer than 3 controls."
            )

    if not dev_plan.get("error_envelope"):
        warnings.append("DevPlan missing error_envelope template.")

    if not dev_plan.get("deployment_notes"):
        warnings.append("DevPlan missing deployment_notes.")

    return warnings


def check_stories_nfr_coverage(stories: list[dict]) -> list[str]:
    """Warn about stories with empty linked_nfr_ids.

    Returns a list of warning strings. Empty list = all stories have NFR links.
    """
    warnings: list[str] = []
    empty = [s for s in stories if not (s.get("linked_nfr_ids") or [])]
    if empty:
        ids = [s.get("id", "?") for s in empty]
        warnings.append(
            f"{len(empty)} stories have empty linked_nfr_ids: {ids[:5]}{'...' if len(ids) > 5 else ''}"
        )
    return warnings
