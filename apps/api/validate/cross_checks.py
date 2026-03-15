"""
Cross-artefact validation checks.

These checks audit consistency across pipeline outputs:
  - Dev plan tasks vs stories  (empty story_ids, over-broad infra mappings)
  - UI contract roles vs story personas  (RBAC catalogue mismatch)

Each function returns a list of WARN-level recommendation strings to be
surfaced in the QualityReport.recommendations.
"""
from __future__ import annotations

from typing import Any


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

    # Collect all roles referenced in UI contracts (screens)
    screens = uiux_pack.get("screens") or []
    ui_roles: dict[str, list[str]] = {}  # role → list of screen names

    for screen in screens:
        screen_name = screen.get("name") or screen.get("screen_name") or "unknown"
        perms = screen.get("permissions_required") or []
        for role in perms:
            role_lower = role.strip().lower()
            if role_lower == "*":
                continue  # wildcard — skip
            ui_roles.setdefault(role_lower, []).append(screen_name)

    # Also check top-level ui_contracts if present
    for contract in uiux_pack.get("ui_contracts") or []:
        screen_name = contract.get("screen_name") or "unknown"
        perms = contract.get("permissions_required") or []
        for role in perms:
            role_lower = role.strip().lower()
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
