# -*- coding: utf-8 -*-
"""
Cross-artefact validation checks.

These checks audit consistency across pipeline outputs:
  - Dev plan tasks vs stories  (empty story_ids, over-broad infra mappings)
  - UI contract roles vs story personas  (RBAC catalogue mismatch)

Each function returns a list of WARN-level recommendation strings to be
surfaced in the QualityReport.recommendations.
"""
from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


def _resolve_role(
    raw_role: str,
    allowed_roles: list[str] | None = None,
) -> tuple[str, bool, str]:
    """Lazy wrapper to avoid import cycles with maf.agents package init."""
    from maf.agents.normalize_guard import resolve_persona_to_canonical

    return resolve_persona_to_canonical(
        raw_role=raw_role,
        allowed_roles=allowed_roles,
    )


def _devplan_endpoints(dev_plan: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Return endpoint list from either canonical or legacy dev-plan keys."""
    dp = dev_plan or {}
    return (dp.get("api_endpoints") or dp.get("endpoints") or [])


def _is_internal_endpoint(ep: dict[str, Any]) -> bool:
    path = str(ep.get("path") or "").strip().lower()
    resource = str(ep.get("resource") or "").strip().lower()
    purpose = str(ep.get("purpose") or "").strip().lower()
    endpoint_id = str(ep.get("endpoint_id") or "").strip().lower()
    if bool(ep.get("internal_only")):
        return True
    if path.endswith("/internal") or "/internal/" in path:
        return True
    if path in {"/v1/audit-events/internal", "/v1/system/internal"}:
        return True
    if resource in {"audit-events", "audit-logs-internal"}:
        return True
    if "internal" in endpoint_id:
        return True
    if "system-only" in purpose or "internal ingestion" in purpose:
        return True
    return False


# ── 1. Tasks with empty story_ids ────────────────────────────────────────────

# Categories that represent NFR-driven cross-cutting infrastructure.
# After the LeadDev fix, these tasks intentionally have empty story_ids.
_INFRA_CATEGORIES = {
    # AF-generated broad names
    "infrastructure", "infra", "cross-cutting",
    # Native code specific category names
    "db", "rbac", "encryption", "secrets", "auditinfra",
    "pagination", "errormiddleware", "apigateway",
    "ratelimiting", "cache", "compliance",
    # Supporting cross-cutting tasks
    "tests", "docs",
}


def check_empty_story_mapping(dev_plan: dict[str, Any] | None) -> list[str]:
    """Return warnings for dev-plan tasks that have no story_ids.

    Infrastructure tasks are intentionally skipped — they are NFR-driven
    cross-cutting concerns and do not trace to individual user stories.

    Example output:
      "WARN: task 'task_feature_system_settings' has empty story_ids — either
       add a story (e.g. 'Admin manages system settings') or remove the task."
    """
    if not dev_plan:
        return []

    tasks = dev_plan.get("tasks") or []
    warnings: list[str] = []
    for task in tasks:
        task_id = task.get("id") or task.get("title") or "unknown"
        story_ids = task.get("story_ids") or []
        category = (task.get("category") or "").strip().lower()

        # Infrastructure tasks intentionally have empty story_ids — skip.
        if category in _INFRA_CATEGORIES:
            continue

        if not story_ids:
            warnings.append(
                f"WARN: task '{task_id}' has empty story_ids — either add a "
                f"corresponding story or remove the task if it is not needed."
            )
    return warnings

# Threshold: if a task is mapped to > this fraction of total stories, flag it.
_BROAD_MAPPING_THRESHOLD = 0.75


def check_over_broad_task_mapping(
    dev_plan: dict[str, Any] | None,
    total_stories: int,
) -> list[str]:
    """Return warnings for tasks mapped to an unusually high fraction of stories.

    Infrastructure tasks often legitimately apply broadly, but mapping them to
    *every* story reduces traceability value.  Recommend mapping to NFR IDs or
    specific journeys instead.
    """
    if not dev_plan or total_stories == 0:
        return []

    tasks = dev_plan.get("tasks") or []
    warnings: list[str] = []

    for task in tasks:
        task_id = task.get("id") or task.get("title") or "unknown"
        story_ids = task.get("story_ids") or []
        category = (task.get("category") or "").strip().lower()

        if len(story_ids) <= 1:
            continue

        ratio = len(story_ids) / total_stories

        if ratio >= _BROAD_MAPPING_THRESHOLD:
            is_infra = category in _INFRA_CATEGORIES

            if is_infra:
                warnings.append(
                    f"WARN: infrastructure task '{task_id}' is mapped to "
                    f"{len(story_ids)}/{total_stories} stories ({ratio:.0%}). "
                    f"Consider mapping infra tasks to NFR IDs or specific "
                    f"security/compliance journeys instead of every story."
                )
            else:
                warnings.append(
                    f"WARN: task '{task_id}' (category={category or 'unset'}) is mapped to "
                    f"{len(story_ids)}/{total_stories} stories ({ratio:.0%}), "
                    f"which reduces traceability quality."
                )
    return warnings


# ── 3. Role catalogue mismatch ───────────────────────────────────────────────

def check_role_catalogue_consistency(
    uiux_pack: dict[str, Any] | None,
    story_personas: set[str] | None = None,
    key_personas: list[str] | None = None,
) -> list[str]:
    """Detect roles used in UI contract permissions that are missing from
    the story persona set / key_personas catalogue.

    This catches issues like "Compliance Officer" appearing in a screen's
    `permissions_required` but not being defined in any user story.
    """
    if not uiux_pack:
        return []

    # Build the "official" role catalogue from key personas + story personas
    catalogue: set[str] = set()
    for p in (key_personas or []):
        catalogue.add(p.strip().lower())
    for p in (story_personas or set()):
        catalogue.add(p.strip().lower())

    if not catalogue:
        return []

    resolver_allowed = list(key_personas or [])
    if not resolver_allowed:
        resolver_allowed = [p.strip().title() for p in (story_personas or set()) if p.strip()]

    # Collect all roles referenced in UI contracts (screens)
    screens = uiux_pack.get("screens") or []
    ui_roles: dict[str, list[str]] = {}  # role → list of screen names

    for screen in screens:
        screen_name = screen.get("name") or screen.get("screen_name") or "unknown"
        perms = screen.get("permissions_required") or []
        for role in perms:
            resolved, _mapped, _reason = _resolve_role(
                raw_role=str(role or ""),
                allowed_roles=resolver_allowed or None,
            )
            role_lower = str(resolved or role).strip().lower()
            if role_lower == "*":
                continue  # wildcard — skip
            ui_roles.setdefault(role_lower, []).append(screen_name)

    # Also check top-level ui_contracts if present
    for contract in uiux_pack.get("ui_contracts") or []:
        screen_name = contract.get("screen_name") or "unknown"
        perms = contract.get("permissions_required") or []
        for role in perms:
            resolved, _mapped, _reason = _resolve_role(
                raw_role=str(role or ""),
                allowed_roles=resolver_allowed or None,
            )
            role_lower = str(resolved or role).strip().lower()
            if role_lower == "*":
                continue
            ui_roles.setdefault(role_lower, []).append(screen_name)

    warnings: list[str] = []
    for role_lower, screen_names in sorted(ui_roles.items()):
        if role_lower not in catalogue:
            unique_screens = sorted(set(screen_names))[:3]  # limit for readability
            warnings.append(
                f"WARN: role '{role_lower.title()}' appears in UI contracts "
                f"({', '.join(unique_screens)}) but is not in the story persona / "
                f"RBAC catalogue. Add this role to the official role list or "
                f"update the UI contract."
            )

    return warnings


# ─────────────────────────────────────────────────────────────────────────────
# Phase 4 – Cross-artifact traceability: orphan checks + summary report
# ─────────────────────────────────────────────────────────────────────────────

from pydantic import BaseModel  # noqa: E402  (late import to avoid disturbing existing top-level)


class TraceabilityIssue(BaseModel):
    """A single traceability warning produced by the cross-artifact analysis."""
    type: str          # "orphan_story" | "orphan_screen" | "orphan_contract" | "orphan_endpoint"
    severity: str      # "high" | "medium" | "low"
    id: str            # the ID of the orphaned artifact
    message: str       # human-readable description


class CrossArtifactReport(BaseModel):
    """Aggregated report of cross-artifact traceability issues."""
    orphan_count: int = 0
    high_severity_count: int = 0
    issues: list[TraceabilityIssue] = []


def check_orphan_stories(
    stories: list[dict[str, Any]],
    screens: list[dict[str, Any]],
    endpoints: list[dict[str, Any]],
) -> list[TraceabilityIssue]:
    """Stories not referenced by any screen or endpoint are orphaned."""
    referenced: set[str] = set()
    for sc in screens:
        for sid in (sc.get("derived_from_story_ids") or []):
            referenced.add(str(sid))
    for ep in endpoints:
        for sid in (ep.get("derived_from_story_ids") or []):
            referenced.add(str(sid))

    issues: list[TraceabilityIssue] = []
    for story in stories:
        sid = str(story.get("id") or story.get("story_id") or "")
        if not sid:
            continue
        if sid not in referenced:
            issues.append(TraceabilityIssue(
                type="orphan_story",
                severity="medium",
                id=sid,
                message=(
                    f"Story '{sid}' ({story.get('title', '')}) is not referenced by "
                    f"any screen or API endpoint — consider linking or removing it."
                ),
            ))
    return issues


def check_orphan_screens(screens: list[dict[str, Any]]) -> list[TraceabilityIssue]:
    """Screens with no story derivation (empty derived_from_story_ids) are orphaned."""
    issues: list[TraceabilityIssue] = []
    for sc in screens:
        sc_id = str(sc.get("screen_id") or sc.get("name") or "unknown")
        if not (sc.get("derived_from_story_ids") or []):
            issues.append(TraceabilityIssue(
                type="orphan_screen",
                severity="medium",
                id=sc_id,
                message=(
                    f"Screen '{sc_id}' ({sc.get('name', '')}) has no derived_from_story_ids — "
                    f"link it to at least one user story for full traceability."
                ),
            ))
    return issues


def check_orphan_contracts(ui_contracts: list[dict[str, Any]]) -> list[TraceabilityIssue]:
    """UI contracts with no story derivation and no screen_id are orphaned."""
    issues: list[TraceabilityIssue] = []
    for ctr in ui_contracts:
        ctr_id = str(ctr.get("contract_id") or ctr.get("screen_name") or "unknown")
        if not ctr.get("derived_from_story_ids") and not ctr.get("screen_id"):
            issues.append(TraceabilityIssue(
                type="orphan_contract",
                severity="low",
                id=ctr_id,
                message=(
                    f"UI contract '{ctr_id}' has neither derived_from_story_ids nor a screen_id — "
                    f"it cannot be traced back to requirements."
                ),
            ))
    return issues


def check_orphan_endpoints(endpoints: list[dict[str, Any]]) -> list[TraceabilityIssue]:
    """Endpoints with no story, screen, or contract back-links are orphaned."""
    issues: list[TraceabilityIssue] = []
    for ep in endpoints:
        ep_id = str(ep.get("endpoint_id") or f"{ep.get('method', '?')} {ep.get('path', '?')}")
        has_any = (
            bool(ep.get("derived_from_story_ids"))
            or bool(ep.get("derived_from_screen_ids"))
            or bool(ep.get("derived_from_contract_ids"))
        )
        if not has_any:
            issues.append(TraceabilityIssue(
                type="orphan_endpoint",
                severity="high",
                id=ep_id,
                message=(
                    f"API endpoint '{ep_id}' has no traceability links to any story, screen, "
                    f"or UI contract — this indicates an undocumented requirement."
                ),
            ))
    return issues


def run_cross_artifact_checks(
    *,
    stories: list[dict[str, Any]],
    uiux_pack: dict[str, Any] | None,
    dev_plan: dict[str, Any] | None,
) -> CrossArtifactReport:
    """Run all cross-artifact orphan checks and return a structured report."""
    screens: list[dict[str, Any]] = (uiux_pack or {}).get("screens") or []
    ui_contracts: list[dict[str, Any]] = (uiux_pack or {}).get("ui_contracts") or []
    endpoints: list[dict[str, Any]] = _devplan_endpoints(dev_plan)

    issues: list[TraceabilityIssue] = []
    issues.extend(check_orphan_stories(stories, screens, endpoints))
    issues.extend(check_orphan_screens(screens))
    issues.extend(check_orphan_contracts(ui_contracts))
    issues.extend(check_orphan_endpoints(endpoints))

    high_sev = sum(1 for i in issues if i.severity == "high")
    return CrossArtifactReport(
        orphan_count=len(issues),
        high_severity_count=high_sev,
        issues=issues,
    )


# ── Phase 7A — Early Persona / Domain / Role Hard Gates ─────────────────────


def check_persona_governance(
    stories: list[dict[str, Any]],
    allowed_roles: set[str],
) -> list[dict[str, Any]]:
    """Return violations for story personas not in the canonical allowed role set."""
    violations: list[dict[str, Any]] = []
    for s in stories:
        persona = str(s.get("persona") or "").strip()
        if not persona:
            continue
        resolved, _mapped, reason = _resolve_role(
            raw_role=persona,
            allowed_roles=sorted(allowed_roles),
        )
        if resolved in allowed_roles:
            continue
        if persona:
            violations.append({
                "rule": "persona_not_in_allowed_roles",
                "severity": "high",
                "story_id": s.get("id"),
                "persona": persona,
                "resolved": resolved,
                "reason": reason,
                "allowed": sorted(allowed_roles),
            })
            logger.warning(
                "7a_persona_not_in_allowed_roles: story=%s persona=%s resolved=%s reason=%s",
                s.get("id"), persona, resolved, reason,
            )
    return violations


def check_domain_consistency(state: dict[str, Any]) -> list[dict[str, Any]]:
    """Return a violation if context_pack.domain diverges from state.domain_id."""
    canonical = str(state.get("domain_id") or "").strip()
    cp_domain = str((state.get("context_pack") or {}).get("domain") or "").strip()
    if canonical and cp_domain and cp_domain != canonical:
        logger.warning(
            "7a_context_pack_domain_mismatch: canonical=%s context_pack=%s",
            canonical, cp_domain,
        )
        return [{
            "rule": "context_pack_domain_mismatch",
            "severity": "high",
            "canonical": canonical,
            "context_pack": cp_domain,
        }]
    return []


def check_endpoint_roles(
    dev_plan: dict[str, Any] | None,
    allowed_roles: set[str],
) -> list[dict[str, Any]]:
    """Return violations for endpoint authz roles not in the canonical allowed set."""
    system_auth_scopes = {
        "authenticated",
        "authenticated_user",
        "logged_in",
        "any_authenticated",
        "public",
        "service",
        "system",
        "anonymous",
        "guest",
        "unauthenticated",
    }
    violations: list[dict[str, Any]] = []
    for ep in _devplan_endpoints(dev_plan):
        for role in (ep.get("authz") or ep.get("authz_roles") or []):
            role_l = str(role or "").strip().lower()
            if role_l == "system_internal":
                if _is_internal_endpoint(ep):
                    violations.append({
                        "rule": "internal_authz_role_allowed",
                        "severity": "info",
                        "endpoint_id": ep.get("endpoint_id"),
                        "role": "system_internal",
                        "reason": "internal_endpoint_allowed",
                    })
                    logger.info(
                        "internal_authz_role_allowed: endpoint=%s role=system_internal",
                        ep.get("endpoint_id"),
                    )
                    continue
                violations.append({
                    "rule": "endpoint_authz_role_not_allowed",
                    "severity": "high",
                    "endpoint_id": ep.get("endpoint_id"),
                    "role": role,
                    "resolved": "system_internal",
                    "reason": "system_internal_on_public_endpoint",
                })
                logger.warning(
                    "7a_endpoint_authz_role_not_allowed: endpoint=%s role=%s resolved=%s reason=%s",
                    ep.get("endpoint_id"), role, "system_internal", "system_internal_on_public_endpoint",
                )
                continue
            if role_l in system_auth_scopes:
                continue
            resolved, _mapped, reason = _resolve_role(
                raw_role=str(role or ""),
                allowed_roles=sorted(allowed_roles),
            )
            if resolved in allowed_roles:
                continue
            if role not in allowed_roles:
                violations.append({
                    "rule": "endpoint_authz_role_not_allowed",
                    "severity": "high",
                    "endpoint_id": ep.get("endpoint_id"),
                    "role": role,
                    "resolved": resolved,
                    "reason": reason,
                })
                logger.warning(
                    "7a_endpoint_authz_role_not_allowed: endpoint=%s role=%s resolved=%s reason=%s",
                    ep.get("endpoint_id"), role, resolved, reason,
                )
    return violations


def check_uiux_roles(
    uiux_pack: dict[str, Any] | None,
    allowed_roles: set[str],
) -> list[dict[str, Any]]:
    """Return violations for UIUX permission roles not in the canonical allowed set."""
    violations: list[dict[str, Any]] = []
    for screen in ((uiux_pack or {}).get("screens") or []):
        for role in (screen.get("permissions_required") or []):
            resolved, _mapped, reason = _resolve_role(
                raw_role=str(role or ""),
                allowed_roles=sorted(allowed_roles),
            )
            if resolved in allowed_roles:
                continue
            if role not in allowed_roles:
                violations.append({
                    "rule": "uiux_permission_role_not_allowed",
                    "severity": "medium",
                    "screen_id": screen.get("screen_id"),
                    "role": role,
                    "resolved": resolved,
                    "reason": reason,
                })
                logger.warning(
                    "7a_uiux_permission_role_not_allowed: screen=%s role=%s resolved=%s reason=%s",
                    screen.get("screen_id"), role, resolved, reason,
                )
    return violations


def run_governance_checks(
    *,
    state_dict: dict[str, Any],
    stories: list[dict[str, Any]],
    uiux_pack: dict[str, Any] | None,
    dev_plan: dict[str, Any] | None,
    allowed_roles: set[str],
) -> list[dict[str, Any]]:
    """Run all Phase 7A governance checks and return combined violation list."""
    violations: list[dict[str, Any]] = []
    violations.extend(check_domain_consistency(state_dict))
    violations.extend(check_persona_governance(stories, allowed_roles))
    violations.extend(check_endpoint_roles(dev_plan, allowed_roles))
    violations.extend(check_uiux_roles(uiux_pack, allowed_roles))
    return violations


# ── Phase 7B — Late Validator Gates (Traceability + Story/Journey Conflict) ──


def check_story_journey_persona_conflicts(
    stories: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Phase 7B: Flag stories where the persona and journey are contradictory.

    Uses JOURNEY_PERSONA_MAP from maf.agents.business_analyst as the source
    of truth for allowed personas per journey.  Non-blocking (severity medium).
    """
    # Lazy import to avoid circular dependency at module load time.
    try:
        from maf.agents.business_analyst import JOURNEY_PERSONA_MAP
    except ImportError:
        logger.warning("7b_journey_persona_map_unavailable: skipping conflict check")
        return []

    violations: list[dict[str, Any]] = []
    for s in stories:
        journey = str(s.get("journey") or "").strip()
        persona = str(s.get("persona") or "").strip()
        if not journey or not persona:
            continue
        allowed = JOURNEY_PERSONA_MAP.get(journey)
        if allowed and persona not in allowed:
            violations.append({
                "rule": "story_journey_persona_conflict",
                "severity": "medium",
                "story_id": s.get("id"),
                "journey": journey,
                "persona": persona,
                "expected_one_of": allowed,
            })
            logger.warning(
                "7b_story_journey_persona_conflict: story=%s journey=%s persona=%s allowed=%s",
                s.get("id"), journey, persona, allowed,
            )
    return violations


def check_traceability_link_health(
    stories: list[dict[str, Any]],
    trace_rows: list[list[str]],
) -> list[dict[str, Any]]:
    """Phase 7B: Fail silently-broken traceability exports.

    Checks that the trace matrix actually has linked rows when stories and
    endpoints are present.  Depends on Phase 8 join normalization being in place.
    """
    _ENDPOINT_COL = 10  # endpoint_id column index in trace row
    _STATUS_COL = 17    # trace_status column index

    violations: list[dict[str, Any]] = []

    if stories and trace_rows:
        linked_ep = [r for r in trace_rows if len(r) > _ENDPOINT_COL and r[_ENDPOINT_COL]]
        if not linked_ep:
            violations.append({
                "rule": "traceability_zero_endpoint_links_despite_stories_present",
                "severity": "high",
                "story_count": len(stories),
            })
            logger.warning("7b_traceability_zero_endpoint_links_despite_stories_present")

        orphan_count = sum(
            1 for r in trace_rows
            if len(r) > _STATUS_COL and r[_STATUS_COL] == "orphan"
        )
        if orphan_count == len(trace_rows) and len(trace_rows) > 0:
            violations.append({
                "rule": "traceability_all_stories_orphaned",
                "severity": "high",
                "orphan_count": orphan_count,
            })
            logger.warning("7b_traceability_all_stories_orphaned: count=%d", orphan_count)

    return violations
