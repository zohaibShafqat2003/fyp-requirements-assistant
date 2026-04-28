# -*- coding: utf-8 -*-
"""
Phase E: Verify all 6 AF agent wrappers call run_with_schema()
when AF_MOCK_MODE=0 (i.e. non-mock / production mode).

Rules:
  - AF_MOCK_MODE=0  → wrapper must call run_with_schema (Phase E path)
  - AF_MOCK_MODE=1  → wrapper uses _forced_response_text (legacy mock path)

This test patches run_with_schema at the module level in each wrapper so we
can assert it was reached without needing a real LLM provider.
"""
from __future__ import annotations

import asyncio
import os
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_BRIEF: dict[str, Any] = {"title": "Test Project", "scope": "Test scope"}
_DB = object()
_RUN_KW: dict[str, Any] = dict(
    db=_DB,
    session_id="s-test",
    run_id="r-test",
    node_id="TestNode",
    brief=_BRIEF,
)


def _make_fake_run_with_schema(calls: dict[str, int]):
    """Return an async fake for run_with_schema that records invocations."""
    from af.agents.base import AgentRunResult

    async def _fake(**kwargs) -> AgentRunResult:  # type: ignore[return]
        agent = kwargs.get("agent_name", "?")
        calls[agent] = calls.get(agent, 0) + 1
        # Return value=None; wrappers handle None gracefully (return empty) except
        # system_analyst which raises RuntimeError — that is also acceptable.
        return AgentRunResult(value=None, usage={}, raw_text=None, parse_errors=[])

    return _fake


# ---------------------------------------------------------------------------
# Business Analyst
# ---------------------------------------------------------------------------


def test_business_analyst_calls_run_with_schema_in_non_mock_mode():
    os.environ["AF_MOCK_MODE"] = "0"
    calls: dict[str, int] = {}

    async def _run():
        from af.agents.business_analyst import run_business_analyst_agent_af

        with patch("af.agents.business_analyst.run_with_schema", _make_fake_run_with_schema(calls)), \
             patch("af.agents.business_analyst.emit_trace", new=AsyncMock()):
            return await run_business_analyst_agent_af(
                **_RUN_KW,
                context_pack=None,
                domain_pack=None,
                agent_kit=None,
                rag_hits=[],
                rag_manifest_hash=None,
            )

    asyncio.run(_run())
    assert calls.get("business_analyst", 0) == 1, "run_with_schema not called by business_analyst wrapper"


# ---------------------------------------------------------------------------
# UIUX Agent
# ---------------------------------------------------------------------------


def test_uiux_agent_calls_run_with_schema_in_non_mock_mode():
    os.environ["AF_MOCK_MODE"] = "0"
    calls: dict[str, int] = {}

    async def _run():
        from af.agents.uiux_agent import run_uiux_agent_af

        with patch("af.agents.uiux_agent.run_with_schema", _make_fake_run_with_schema(calls)), \
             patch("af.agents.uiux_agent.emit_trace", new=AsyncMock()):
            return await run_uiux_agent_af(
                **_RUN_KW,
                stories=[],
                derived_nfrs=[],
                context_pack=None,
                domain_pack=None,
                rag_hits=[],
                rag_manifest_hash=None,
            )

    asyncio.run(_run())
    assert calls.get("uiux_agent", 0) == 1, "run_with_schema not called by uiux_agent wrapper"


# ---------------------------------------------------------------------------
# LeadDev Agent
# ---------------------------------------------------------------------------


def test_leaddev_agent_calls_run_with_schema_in_non_mock_mode():
    os.environ["AF_MOCK_MODE"] = "0"
    calls: dict[str, int] = {}

    async def _run():
        from af.agents.leaddev_agent import run_leaddev_agent_af

        with patch("af.agents.leaddev_agent.run_with_schema", _make_fake_run_with_schema(calls)), \
             patch("af.agents.leaddev_agent.emit_trace", new=AsyncMock()):
            return await run_leaddev_agent_af(
                **_RUN_KW,
                stories=[],
                uiux_pack=None,
                context_pack=None,
                domain_pack=None,
                rag_hits=[],
                rag_manifest_hash=None,
            )

    asyncio.run(_run())
    assert calls.get("leaddev_agent", 0) == 1, "run_with_schema not called by leaddev_agent wrapper"


# ---------------------------------------------------------------------------
# Validator Agent
# ---------------------------------------------------------------------------


def test_validator_agent_calls_run_with_schema_in_non_mock_mode():
    os.environ["AF_MOCK_MODE"] = "0"
    calls: dict[str, int] = {}

    async def _run():
        from af.agents.validator_agent import run_validator_agent_af

        with patch("af.agents.validator_agent.run_with_schema", _make_fake_run_with_schema(calls)), \
             patch("af.agents.validator_agent.emit_trace", new=AsyncMock()):
            return await run_validator_agent_af(
                **_RUN_KW,
                stories=[],
                domain=None,
                ontology_ref=None,
                rag_hits=[],
                rag_manifest_hash=None,
            )

    asyncio.run(_run())
    assert calls.get("validator", 0) == 1, "run_with_schema not called by validator_agent wrapper"


# ---------------------------------------------------------------------------
# Gap Agent
# ---------------------------------------------------------------------------


def test_gap_agent_calls_run_with_schema_in_non_mock_mode():
    os.environ["AF_MOCK_MODE"] = "0"
    calls: dict[str, int] = {}

    async def _run():
        from af.agents.gap_agent import run_gap_agent_af

        with patch("af.agents.gap_agent.run_with_schema", _make_fake_run_with_schema(calls)), \
             patch("af.agents.gap_agent.emit_trace", new=AsyncMock()):
            return await run_gap_agent_af(
                **_RUN_KW,
                gap_report=None,
                quality_report=None,
                stories=[],
                domain_pack=None,
                max_patches=5,
                rag_hits=[],
                rag_manifest_hash=None,
            )

    asyncio.run(_run())
    assert calls.get("gap_agent", 0) == 1, "run_with_schema not called by gap_agent wrapper"


# ---------------------------------------------------------------------------
# System Analyst (raises RuntimeError when value=None — still proves the call)
# ---------------------------------------------------------------------------


def test_system_analyst_calls_run_with_schema_in_non_mock_mode():
    os.environ["AF_MOCK_MODE"] = "0"
    calls: dict[str, int] = {}

    async def _run():
        from af.agents.system_analyst import run_system_analyst_agent_af

        with patch("af.agents.system_analyst.run_with_schema", _make_fake_run_with_schema(calls)), \
             patch("af.agents.system_analyst.emit_trace", new=AsyncMock()):
            # system_analyst raises RuntimeError when result.value is None
            return await run_system_analyst_agent_af(
                **_RUN_KW,
                domain_pack=None,
                agent_kit=None,
                rag_hits=[],
                rag_manifest_hash=None,
            )

    with pytest.raises(RuntimeError):
        asyncio.run(_run())

    assert calls.get("system_analyst", 0) == 1, "run_with_schema not called by system_analyst wrapper"


# ---------------------------------------------------------------------------
# Sanity: AF_MOCK_MODE=1 must NOT call run_with_schema
# ---------------------------------------------------------------------------


def test_business_analyst_does_not_call_run_with_schema_in_mock_mode():
    os.environ["AF_MOCK_MODE"] = "1"
    calls: dict[str, int] = {}

    async def _run():
        from af.agents.business_analyst import run_business_analyst_agent_af

        with patch("orchestrator.trace.persist_trace_event", new=AsyncMock()), \
             patch("orchestrator.trace.push_trace_event", new=AsyncMock()), \
             patch("af.agents.business_analyst.run_with_schema", _make_fake_run_with_schema(calls)):
            return await run_business_analyst_agent_af(
                **_RUN_KW,
                context_pack=None,
                domain_pack=None,
                agent_kit=None,
                rag_hits=[],
                rag_manifest_hash=None,
            )

    asyncio.run(_run())
    assert calls.get("business_analyst", 0) == 0, (
        "run_with_schema must NOT be called when AF_MOCK_MODE=1 "
        "(forced-response / unit-test path)"
    )
