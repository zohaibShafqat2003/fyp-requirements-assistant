# -*- coding: utf-8 -*-
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Sequence


class AfToolPolicyError(RuntimeError):
    pass


@dataclass(frozen=True)
class AfToolPolicies:
    """Phase B: explicit allowlist for AF-exposed tools."""

    allowed_tools: frozenset[str] = frozenset(
        {
            "tool_dda_prepare",
            "tool_rag_search",
            "tool_compose_bundle",
            "tool_validate_quality",  # not wired into MAF runner; for future AF agents
        }
    )


def get_af_tool_policies() -> AfToolPolicies:
    return AfToolPolicies()


def assert_tool_allowed(tool_name: str) -> None:
    if tool_name not in get_af_tool_policies().allowed_tools:
        raise AfToolPolicyError(f"AF tool not allowlisted: {tool_name}")


# Phase E: per-role allowlists - hard gate before every agent run
ROLE_ALLOWLISTS: dict[str, set[str]] = {
    "System_Analyze": {"tool_rag_search"},
    "Business_Analyze": {"tool_rag_search"},
    "UIUX_Design": {"tool_rag_search"},
    "LeadDev_Plan": {"tool_rag_search"},
    "Validate": {"tool_validate_quality"},
    "Gap_Apply": set(),
    "Compose": {"tool_compose_bundle"},
    "DDA_Prepare": {"tool_dda_prepare"},
}


def _tool_name(tool: Any) -> str:
    name = getattr(tool, "__name__", None)
    if name:
        return str(name)
    return str(getattr(tool, "name", None) or str(tool))


def enforce_allowlist(tools: Sequence[Any], allowlist: set[str]) -> None:
    """Raise AfToolPolicyError if any tool is not in the allowlist.

    Phase E hard gate - called at the top of every agent run.
    """
    for t in tools:
        name = _tool_name(t)
        if name not in allowlist:
            raise AfToolPolicyError(
                f"AF tool '{name}' not in role allowlist {sorted(allowlist)}"
            )
