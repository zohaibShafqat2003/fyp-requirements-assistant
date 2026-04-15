# -*- coding: utf-8 -*-
"""Sprint 1 state diff helper.

Computes a compact, deterministic view of which important RunState fields
changed across a node execution.
"""

from __future__ import annotations

from typing import Any


IMPORTANT_STATE_FIELDS: tuple[str, ...] = (
    "domain_pack",
    "rag_hits",
    "context_pack",
    "stories",
    "story_set",
    "uiux_pack",
    "dev_plan",
    "quality_report",
    "gap_report",
    "artifacts",
    "routing",
    "iter_no",
    "run_warnings",
)


def _safe_get(data: dict[str, Any], key: str) -> Any:
    return data.get(key) if isinstance(data, dict) else None


def compute_state_diff_summary(
    *,
    before_state: dict[str, Any],
    after_state: dict[str, Any],
    fields: tuple[str, ...] = IMPORTANT_STATE_FIELDS,
) -> dict[str, Any]:
    """Return changed field names plus before/after snippets for important keys."""

    changed_fields: list[str] = []
    before_snippets: dict[str, Any] = {}
    after_snippets: dict[str, Any] = {}

    for key in fields:
        before_value = _safe_get(before_state, key)
        after_value = _safe_get(after_state, key)
        if before_value != after_value:
            changed_fields.append(key)
            before_snippets[key] = before_value
            after_snippets[key] = after_value

    return {
        "changed_fields": changed_fields,
        "before": before_snippets,
        "after": after_snippets,
    }


__all__ = ["IMPORTANT_STATE_FIELDS", "compute_state_diff_summary"]
