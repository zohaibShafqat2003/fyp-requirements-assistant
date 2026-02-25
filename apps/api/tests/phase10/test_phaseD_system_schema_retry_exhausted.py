from __future__ import annotations

import asyncio
import os
import uuid
from unittest.mock import patch

import pytest


def test_phase10_phaseD_system_schema_retry_exhausted_traces_and_raises():
    from af.agents.system_analyst import run_system_analyst_agent_af

    captured_events: list[dict] = []

    async def _capture_persist_trace_event(*, db, run_id, idx, agent, type, data, session_id=None, **kwargs):
        event = {
            "run_id": run_id,
            "idx": idx,
            "agent": agent,
            "type": type,
            "data": data,
            "session_id": session_id,
        }
        captured_events.append(event)
        return event

    async def _noop_push_trace_event(*args, **kwargs):
        return None

    def _broken_context_pack(*args, **kwargs):
        # Missing required fields (e.g., domain) => Pydantic validation fails.
        return {}

    class _BadResp:
        """Fake AF response that returns JSON missing required 'domain' field."""
        text = '{"main_goals": [], "version": 1}'
        value = None
        output = None
        usage = None
        usage_details = None

    async def _bad_run_agent(agent, *, messages, context_items, **kwargs):
        return _BadResp()

    async def _run():
        rid = f"r-maf-{uuid.uuid4()}"
        sid = f"s-maf-{uuid.uuid4()}"
        os.environ["AF_MOCK_MODE"] = "0"  # Phase E: ensure non-mock path (retry/schema test)
        with (
            patch("orchestrator.trace.persist_trace_event", _capture_persist_trace_event),
            patch("orchestrator.trace.push_trace_event", _noop_push_trace_event),
            patch("af.agents.system_analyst.build_context_pack", _broken_context_pack),
            patch("af.runtime.run_agent", _bad_run_agent),
        ):
            await run_system_analyst_agent_af(
                db=object(),
                session_id=sid,
                run_id=rid,
                node_id="System_Analyze",
                brief={"title": "t", "scope": "s"},
                domain_pack={"domain": "Hospital Management"},
                agent_kit={"agents": [{"role": "Doctor"}]},
                rag_hits=[],
                rag_manifest_hash=None,
            )

    with pytest.raises(RuntimeError):
        asyncio.run(_run())

    invalids = [e for e in captured_events if e.get("type") == "af.schema_invalid" and (e.get("data") or {}).get("node_id") == "System_Analyze"]
    assert invalids

    exhausted = [e for e in captured_events if e.get("type") == "af.retry_exhausted" and (e.get("data") or {}).get("node_id") == "System_Analyze"]
    assert exhausted
