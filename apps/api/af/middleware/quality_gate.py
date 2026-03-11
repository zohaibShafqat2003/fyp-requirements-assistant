# -*- coding: utf-8 -*-
"""AF middleware: quality gate - Phase E.

Applied as a post-call hook to every AF agent run.  Responsibilities:
  - Log token_usage + latency_ms into a trace event.
  - Optionally run "vague language" checks on the parsed output.
  - Never mutate outputs silently; warn only (or hard-fail behind AF_FAIL_ON_SCHEMA_ERROR).

Usage (called from BaseAFAgent.run after a successful agent call):

    from af.middleware.quality_gate import run_post_call_hooks
    await run_post_call_hooks(db=db, ..., output=result.output, usage=result.usage)
"""
from __future__ import annotations

import logging
from typing import Any

from orchestrator.trace import emit_trace

logger = logging.getLogger(__name__)

# Vague language fragments worth flagging in requirements output.
_VAGUE_TOKENS = frozenset(
    {
        "should be",
        "might",
        "could be",
        "as needed",
        "etc",
        "and so on",
        "or similar",
        "todo",
        "tbd",
        "tbd",
        "fixme",
        "possibly",
        "probably",
        "may be",
    }
)


def _check_vague_language(output: Any) -> list[str]:
    """Return a list of vague-language warnings found in the output text."""
    if output is None:
        return []
    import json

    try:
        text = json.dumps(output, ensure_ascii=False).lower()
    except Exception:
        text = str(output).lower()

    return [tok for tok in _VAGUE_TOKENS if tok in text]


async def run_post_call_hooks(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    agent_name: str,
    output: Any,
    usage: dict[str, Any],
    latency_ms: float | None = None,
    enabled: bool = True,
) -> None:
    """Execute all post-call quality hooks.

    Currently:
    1. Emit af.quality_gate trace event with token usage + latency.
    2. Check for vague language in the output and warn (trace only, no mutation).
    """
    if not enabled:
        return

    vague = _check_vague_language(output)

    data: dict[str, Any] = {
        "node_id": node_id,
        "agent": agent_name,
        "token_usage": usage,
        "latency_ms": latency_ms,
        "vague_language_warnings": vague,
    }

    try:
        await emit_trace(
            db=db,
            session_id=session_id,
            run_id=run_id,
            agent="af.quality_gate",
            type="af.quality_gate",
            data=data,
            node_id=node_id,
            latency_ms=int(latency_ms) if latency_ms is not None else None,
        )
    except Exception as exc:  # pragma: no cover
        logger.warning("quality_gate: emit_trace failed: %s", exc)

    if vague:
        logger.warning(
            "AF quality gate: vague language detected in %s output: %s",
            agent_name,
            vague,
        )
