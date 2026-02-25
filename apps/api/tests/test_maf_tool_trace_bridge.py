import asyncio
from unittest.mock import AsyncMock, patch


def test_tool_trace_emits_started_and_completed_with_tool_calls_and_data():
    from maf.tools.trace_bridge import tool_trace

    emitted = []

    async def _fake_emit_trace(**kwargs):
        emitted.append(kwargs)

    async def _call():
        return {"ok": True, "value": 123}

    def _out_summary(res):
        return {"ok": res.get("ok"), "value": res.get("value")}

    with patch("maf.tools.trace_bridge.emit_trace", _fake_emit_trace):
        asyncio.run(
            tool_trace(
                db=object(),
                session_id="sess-1",
                run_id="run-1",
                node_id="DDA_Prepare",
                tool_name="tool_dda_prepare",
                tool_args={"brief": {"title": "t"}},
                input_summary={"brief_keys": ["title"]},
                call=_call,
                output_summary_fn=_out_summary,
            )
        )

    assert [e["type"] for e in emitted] == ["tool_started", "tool_completed"]

    started = emitted[0]
    assert started["agent"] == "maf"
    assert started["node_id"] == "DDA_Prepare"
    assert "tool_calls" in started
    assert started["tool_calls"][0]["status"] == "started"
    assert started["data"]["tool"] == "tool_dda_prepare"
    assert "args_sha256" in started["data"]

    completed = emitted[1]
    assert completed["latency_ms"] is not None
    assert completed["tool_calls"][0]["status"] == "completed"
    assert completed["data"]["tool"] == "tool_dda_prepare"
    assert "result_sha256" in completed["data"]
