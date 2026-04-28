# -*- coding: utf-8 -*-
"""AF runner - Phase E central dispatcher.

``run_node()`` is the ONLY function maf/runner.py should call to execute an AF
agent.  It:

  1. Reads AFConfig to decide native/shadow/active.
  2. Looks up the right private handler in ``_AGENT_MAP``.
  3. Delegates to the corresponding Phase-E agent wrapper.
  4. Returns a canonical result dict - or ``None`` in native mode.

Canonical result shape (when not None)::

    {
        "ok":          bool,          # False when shadow silently failed
        "node_id":     str,
        "mode":        "shadow" | "active",
        "output":      Any,           # AgentResult.output - dict, list, ...
        "usage":       dict,
        "parse_errors": list[str],
    }

``maf/runner.py`` inspects ``mode`` to decide whether to use or discard the
value, and calls ``_af_shadow_compare()`` (defined in ``maf/runner.py``) to
emit the ``af.shadow_compare`` trace.
"""
from __future__ import annotations

import logging
from typing import Any

from af.config import get_af_settings
from af.tools.policies import ROLE_ALLOWLISTS
from maf.workflow import (
    SYSTEM_ANALYZE,
    BUSINESS_ANALYZE,
    UIUX_DESIGN,
    LEADDEV_PLAN,
    VALIDATE,
    GAP_APPLY,
)

logger = logging.getLogger(__name__)


def _is_transient_provider_error(exc: Exception) -> bool:
    """Return True for retryable upstream/model provider outages.

    Active mode should degrade to native for transient provider failures
    (e.g. 503/UNAVAILABLE) rather than aborting the whole workflow.
    """
    text = str(exc or "").lower()
    return any(tok in text for tok in (
        "503",
        "unavailable",
        "deadline_exceeded",
        "timeout",
        "temporarily unavailable",
    ))


def _build_tools_for_role(role: str) -> list[Any]:
    """Return AF tool instances for the given role.

    Phase E: tools are resolved from the AF tools modules.
    Adding a tool here automatically makes it available for that role.
    """
    tools: list[Any] = []
    allowed = ROLE_ALLOWLISTS.get(role, set())

    if "tool_rag_search" in allowed:
        try:
            from af.tools.rag_tools import tool_rag_search
            tools.append(tool_rag_search)
        except Exception:
            pass

    if "tool_dda_prepare" in allowed:
        try:
            from af.tools.dda_tools import tool_dda_prepare
            tools.append(tool_dda_prepare)
        except Exception:
            pass

    if "tool_validate_quality" in allowed:
        try:
            from af.tools.validate_tools import tool_validate_quality
            tools.append(tool_validate_quality)
        except Exception:
            pass

    if "tool_compose_bundle" in allowed:
        try:
            from af.tools.compose_tools import tool_compose_bundle
            tools.append(tool_compose_bundle)
        except Exception:
            pass

    return tools


# --- per-node handler wrappers -----------------------------------------------

async def _run_system_analyze(*, db: Any, state: Any, brief: dict, run_id: str, session_id: str) -> Any:
    from af.agents.system_analyst import run_system_analyst_agent_af

    rag_hits_dicts: list[dict[str, Any]] = []
    if state.rag_hits is not None:
        rag_hits_dicts = [h.model_dump() for h in state.rag_hits.hits]

    return await run_system_analyst_agent_af(
        db=db,
        session_id=session_id,
        run_id=run_id,
        node_id=SYSTEM_ANALYZE,
        brief=brief,
        domain_pack=(state.domain_pack or None),
        agent_kit=(state.agent_kit or None),
        rag_hits=rag_hits_dicts,
        rag_manifest_hash=state.pins.rag_manifest_hash,
    )


async def _run_business_analyze(*, db: Any, state: Any, brief: dict, run_id: str, session_id: str) -> Any:
    from af.agents.business_analyst import run_business_analyst_agent_af

    rag_hits_dicts: list[dict[str, Any]] = []
    if state.rag_hits is not None:
        rag_hits_dicts = [h.model_dump() for h in state.rag_hits.hits]

    return await run_business_analyst_agent_af(
        db=db,
        session_id=session_id,
        run_id=run_id,
        node_id=BUSINESS_ANALYZE,
        brief=brief,
        context_pack=(state.context_pack or None),
        domain_pack=(state.domain_pack or None),
        agent_kit=(state.agent_kit or None),
        rag_hits=rag_hits_dicts,
        rag_manifest_hash=state.pins.rag_manifest_hash,
        # V2 rich fields
        rich_roles=getattr(state, "rich_roles", None),
        rich_capabilities=getattr(state, "rich_capabilities", None),
        max_stories=getattr(state, "max_stories", None),
        primary_objective=getattr(state, "primary_objective", None),
    )


async def _run_uiux_design(*, db: Any, state: Any, brief: dict, run_id: str, session_id: str) -> Any:
    from af.agents.uiux_agent import run_uiux_agent_af

    rag_hits_dicts: list[dict[str, Any]] = []
    if state.rag_hits is not None:
        rag_hits_dicts = [h.model_dump() for h in state.rag_hits.hits]

    return await run_uiux_agent_af(
        db=db,
        session_id=session_id,
        run_id=run_id,
        node_id=UIUX_DESIGN,
        brief=brief,
        stories=list(state.stories or []),
        context_pack=(state.context_pack or None),
        domain_pack=(state.domain_pack or None),
        rag_hits=rag_hits_dicts,
        rag_manifest_hash=state.pins.rag_manifest_hash,
    )


async def _run_leaddev_plan(*, db: Any, state: Any, brief: dict, run_id: str, session_id: str) -> Any:
    from af.agents.leaddev_agent import run_leaddev_agent_af

    rag_hits_dicts: list[dict[str, Any]] = []
    if state.rag_hits is not None:
        rag_hits_dicts = [h.model_dump() for h in state.rag_hits.hits]

    return await run_leaddev_agent_af(
        db=db,
        session_id=session_id,
        run_id=run_id,
        node_id=LEADDEV_PLAN,
        brief=brief,
        stories=list(state.stories or []),
        derived_nfrs=list(state.derived_nfrs or []),
        uiux_pack=(state.uiux_pack.model_dump() if state.uiux_pack is not None else None),
        context_pack=(state.context_pack or None),
        domain_pack=(state.domain_pack or None),
        rag_hits=rag_hits_dicts,
        rag_manifest_hash=state.pins.rag_manifest_hash,
        # V2 rich fields
        rich_quality_flags=getattr(state, "rich_quality_flags", None),
        rich_capabilities=getattr(state, "rich_capabilities", None),
    )


async def _run_validate(*, db: Any, state: Any, brief: dict, run_id: str, session_id: str) -> Any:
    from af.agents.validator_agent import run_validator_agent_af

    rag_hits_dicts: list[dict[str, Any]] = []
    if state.rag_hits is not None:
        rag_hits_dicts = [h.model_dump() for h in state.rag_hits.hits]

    domain = None
    ontology_ref = None
    if state.domain_pack:
        domain = state.domain_pack.get("domain")
        ontology_ref = state.domain_pack.get("ontology_ref")

    return await run_validator_agent_af(
        db=db,
        session_id=session_id,
        run_id=run_id,
        node_id=VALIDATE,
        brief=brief,
        stories=list(state.stories or []),
        domain=(str(domain) if domain is not None else None),
        ontology_ref=(str(ontology_ref) if ontology_ref is not None else None),
        rag_hits=rag_hits_dicts,
        rag_manifest_hash=state.pins.rag_manifest_hash,
    )


async def _run_gap_apply(*, db: Any, state: Any, brief: dict, run_id: str, session_id: str) -> Any:
    from af.agents.gap_agent import run_gap_agent_af

    rag_hits_dicts: list[dict[str, Any]] = []
    if state.rag_hits is not None:
        rag_hits_dicts = [h.model_dump() for h in state.rag_hits.hits]

    return await run_gap_agent_af(
        db=db,
        session_id=session_id,
        run_id=run_id,
        node_id=GAP_APPLY,
        brief=brief,
        gap_report=(state.gap_report or None),
        quality_report=(state.quality_report or None),
        stories=list(state.stories or []),
        domain_pack=(state.domain_pack or None),
        max_patches=5,
        max_stories=int(state.max_stories or 50),
        rag_hits=rag_hits_dicts,
        rag_manifest_hash=state.pins.rag_manifest_hash,
        rich_roles=getattr(state, "rich_roles", None),
    )


# Node-id -> handler mapping
_AGENT_MAP = {
    SYSTEM_ANALYZE: _run_system_analyze,
    BUSINESS_ANALYZE: _run_business_analyze,
    UIUX_DESIGN: _run_uiux_design,
    LEADDEV_PLAN: _run_leaddev_plan,
    VALIDATE: _run_validate,
    GAP_APPLY: _run_gap_apply,
}


async def run_node(
    node_id: str,
    *,
    db: Any,
    state: Any,
    brief: dict,
    run_id: str,
    session_id: str,
) -> dict[str, Any] | None:
    """Dispatch an AF agent run for *node_id* and return a canonical result dict.

    Returns ``None`` in native mode (or when AF is disabled / no handler).

    In shadow mode exceptions are swallowed and ``{"ok": False, ...}`` is
    returned so the native path always wins.  In active mode exceptions
    propagate - the caller must decide how to handle them.

    Canonical return when not None::

        {
            "ok":          bool,
            "node_id":     str,
            "mode":        "shadow" | "active",
            "output":      Any,
            "usage":       dict,
            "parse_errors": list[str],
        }
    """
    cfg = get_af_settings()
    mode = cfg.AF_AGENTS_MODE

    # Phase F: hard replay guard - run_node must never call LLM during replay.
    if cfg.REPLAY_MODE:
        raise RuntimeError("REPLAY_MODE=1: AF agent calls are blocked in run_node()")

    if not (cfg.AF_ENABLED and mode in ("shadow", "active")):
        return None

    handler = _AGENT_MAP.get(node_id)
    if handler is None:
        logger.debug("run_node: no AF handler for node_id=%s", node_id)
        return None

    try:
        agent_result = await handler(
            db=db,
            state=state,
            brief=brief,
            run_id=run_id,
            session_id=session_id,
        )
        return {
            "ok": True,
            "node_id": node_id,
            "mode": mode,
            "output": agent_result.output,
            "usage": agent_result.usage,
            "parse_errors": [],
        }
    except Exception as exc:
        if mode == "active" and _is_transient_provider_error(exc):
            logger.warning(
                "run_node active transient error [%s]: %s - falling back to native",
                node_id,
                exc,
            )
            return {
                "ok": False,
                "node_id": node_id,
                "mode": mode,
                "output": None,
                "usage": {},
                "parse_errors": [str(exc)],
            }
        if mode == "shadow":
            logger.warning("run_node shadow error [%s]: %s", node_id, exc)
            return {"ok": False, "node_id": node_id, "mode": mode, "output": None, "usage": {}, "parse_errors": [str(exc)]}
        raise  # active mode - propagate to caller
