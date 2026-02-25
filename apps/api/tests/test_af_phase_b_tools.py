import pytest
from unittest.mock import patch
import asyncio


def test_af_tool_parity_dda(monkeypatch):
    """AF DDA wrapper returns same shape as MAF tool (given same core impl)."""

    async def _fake_impl(*, brief):
        return {
            "domain_pack": {"domain": "X", "ontology_ref": "x-v1"},
            "agent_kit": {"agents": [], "version": 1},
            "counts": {"agents": 0},
        }

    async def _noop_emit_trace(**_kwargs):
        return None

    with patch("maf.tools.dda._dda_prepare_impl", _fake_impl), patch(
        "maf.tools.trace_bridge.emit_trace", _noop_emit_trace
    ), patch("af.tools._trace.emit_trace", _noop_emit_trace):
        from maf.tools.dda import tool_dda_prepare as maf_tool
        from af.tools.dda_tools import tool_dda_prepare as af_tool

        maf_out = asyncio.run(
            maf_tool(
                db=None,
                session_id="s",
                run_id="r",
                node_id="DDA_Prepare",
                brief={"title": "t"},
            )
        )
        af_out = asyncio.run(
            af_tool(
                db=None,
                session_id="s",
                run_id="r",
                node_id="DDA_Prepare",
                brief={"title": "t"},
            )
        )

        assert maf_out == af_out
        assert "domain_pack" in af_out
        assert "agent_kit" in af_out
        assert (af_out.get("counts") or {}).get("agents") == 0


def test_af_tool_parity_rag(monkeypatch):
    """AF RAG wrapper returns same payload as MAF tool (given same core impl)."""

    async def _fake_impl(*, domain, query, k, pinned_manifest_hash=None):
        return {
            "hits": [{"id": "h1", "score": 0.5, "source": "test", "title": "T"}],
            "pins": {"rag_manifest_hash": "a" * 64},
            "counts": {"hits": 1},
        }

    async def _noop_emit_trace(**_kwargs):
        return None

    with patch("maf.tools.rag._rag_search_impl", _fake_impl), patch(
        "maf.tools.trace_bridge.emit_trace", _noop_emit_trace
    ), patch("af.tools._trace.emit_trace", _noop_emit_trace):
        from maf.tools.rag import tool_rag_search as maf_tool
        from af.tools.rag_tools import tool_rag_search as af_tool

        maf_out = asyncio.run(
            maf_tool(
                db=None,
                session_id="s",
                run_id="r",
                node_id="RAG_Search",
                domain="d",
                query="q",
                k=1,
                pinned_manifest_hash=None,
            )
        )
        af_out = asyncio.run(
            af_tool(
                db=None,
                session_id="s",
                run_id="r",
                node_id="RAG_Search",
                domain="d",
                query="q",
                k=1,
                pinned_manifest_hash=None,
            )
        )

        assert maf_out == af_out
        assert (af_out.get("pins") or {}).get("rag_manifest_hash") == "a" * 64


def test_af_tool_parity_compose(monkeypatch):
    """AF Compose wrapper delegates to the same core impl as MAF tool."""

    async def _fake_impl(*, db, session_id, run_id, node_id, state):
        return {"artifacts": [{"kind": "x", "filename": "y"}], "counts": {"artifacts": 1, "stories": 0}}

    async def _noop_emit_trace(**_kwargs):
        return None

    with patch("maf.tools.compose._compose_bundle_impl", _fake_impl), patch(
        "maf.tools.trace_bridge.emit_trace", _noop_emit_trace
    ), patch("af.tools._trace.emit_trace", _noop_emit_trace):
        from maf.tools.compose import tool_compose_bundle as maf_tool
        from af.tools.compose_tools import tool_compose_bundle as af_tool

        state = {"stories": [], "context_pack": {}, "quality_report": {}, "gap_report": {}}
        maf_out = asyncio.run(
            maf_tool(
                db=None,
                session_id="s",
                run_id="r",
                node_id="Compose",
                state=state,
            )
        )
        af_out = asyncio.run(
            af_tool(
                db=None,
                session_id="s",
                run_id="r",
                node_id="Compose",
                state=state,
            )
        )

        assert maf_out == af_out
        assert (af_out.get("counts") or {}).get("artifacts") == 1


def test_af_tool_allowlist_enforced():
    from af.tools._registry import register_tool

    async def _dummy(**_kwargs):
        return {}

    # known allowlisted tool
    register_tool(name="tool_rag_search", fn=_dummy)

    # unknown tool should be rejected
    with pytest.raises(Exception):
        register_tool(name="tool_not_allowed", fn=_dummy)


def test_af_tool_trace_hashes_present():
    """AF wrapper emits af.* trace events with args/result hashes."""

    events = []

    async def _fake_emit_trace(**kwargs):
        events.append(kwargs)

    async def _fake_impl(*, brief):
        return {
            "domain_pack": {"domain": "X"},
            "agent_kit": {"agents": [], "version": 1},
            "counts": {"agents": 0},
        }

    with patch("af.tools._trace.emit_trace", _fake_emit_trace), patch(
        "maf.tools.dda._dda_prepare_impl", _fake_impl
    ):
        from af.tools.dda_tools import tool_dda_prepare
        from af.tools import _trace

        out = asyncio.run(
            tool_dda_prepare(
                db=None,
                session_id="s",
                run_id="r",
                node_id="DDA_Prepare",
                brief={"title": "t"},
            )
        )
        assert out["counts"]["agents"] == 0

        assert len(events) == 2
        assert events[0]["agent"] == "af"
        assert events[0]["type"] == "af.tool_started"
        assert "args_sha256" in events[0]["data"]

        expected_args_hash = _trace._sha256_json({"brief": {"title": "t"}})
        assert events[0]["data"]["args_sha256"] == expected_args_hash

        assert events[1]["agent"] == "af"
        assert events[1]["type"] == "af.tool_completed"
        assert "result_sha256" in events[1]["data"]
        expected_result_hash = _trace._sha256_json(out)
        assert events[1]["data"]["result_sha256"] == expected_result_hash

        tool_calls = events[1].get("tool_calls") or []
        assert tool_calls and tool_calls[0].get("args_sha256") == expected_args_hash
        assert tool_calls[0].get("result_sha256") == expected_result_hash
