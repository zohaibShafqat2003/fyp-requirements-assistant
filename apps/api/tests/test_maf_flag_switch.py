"""
Smoke Tests for MAF Feature Flag Toggle

Tests that USE_MAF flag correctly switches between old and new pipelines.

Phase 1: Tests trace events only (no workflow execution)
"""

import pytest
from unittest.mock import patch, AsyncMock, MagicMock
from datetime import datetime, timezone


def test_use_maf_flag_disabled_uses_old_pipeline():
    """
    Test: When USE_MAF=0, old pipeline should be used.
    
    Expected: Trace events contain old agent names (DomainDetector, SystemAnalyst)
    """
    # This is a placeholder test structure
    # Actual implementation requires mocking the full pipeline
    
    with patch("config.settings.USE_MAF", False):
        # Mock call to /crew/run endpoint
        # Verify old pipeline path is taken
        # Check trace events for old agent names
        pass


def test_use_maf_flag_enabled_uses_maf_runner():
    """
    Test: When USE_MAF=1, MAF runner should be called.
    
    Expected:
    - Trace contains "runner_selected" with mode="maf"
    - Trace contains "MAF" agent in run_started
    - Trace contains "run_completed" with phase1_empty_runner note
    """
    # This is a placeholder test structure
    
    with patch("config.settings.USE_MAF", True):
        # Mock call to /crew/run endpoint
        # Verify MAF runner path is taken
        # Check trace events for MAF agent
        # Verify run_started, runner_selected, run_completed events
        pass


def test_maf_runner_emits_correct_trace_events():
    """
    Test: MAF runner emits expected trace events in correct order.
    
    Expected (minimum):
    - runner_selected (mode=maf)
    - run_started (use_maf=True, includes MAF settings)
    - step_started/step_completed for workflow nodes
    - run_completed (status=completed)
    """
    from maf.runner import run_with_maf
    
    # Mock settings
    mock_settings = MagicMock()
    mock_settings.MAF_STRICT_JSON = True
    mock_settings.MAF_MAX_ITERS = 2
    mock_settings.MAF_RAG_K = 8
    mock_settings.MAF_MIN_QUALITY_DELTA = 0.05
    
    # Track emitted events
    emitted_events = []
    
    async def mock_emit_event(session_id, type, data):
        emitted_events.append({"type": type, "data": data})

    # Avoid real DB writes during this trace-focused test
    class _FakeSession:
        def get(self, _model, _pk):
            return None

        def add(self, _obj):
            return None

        def commit(self):
            return None

        def refresh(self, _obj):
            return None

        def rollback(self):
            return None

        def close(self):
            return None

    def _no_latest(_db, *, run_id: str):
        return None

    def _noop_save(_db, *, run_id: str, session_id: str, node_id: str, state):
        from maf.state.checkpoints import CheckpointRecord, compute_state_sha256

        return CheckpointRecord(
            run_id=run_id,
            session_id=session_id,
            node_id=node_id,
            state_hash=compute_state_sha256(state),
            state_json=dict(state),
            created_at=None,
        )

    async def _fake_dda(*, db, session_id: str, run_id: str, node_id: str, brief: dict):
        return {
            "domain_pack": {"domain": "Hospital Management", "ontology_ref": "hospital-v1"},
            "agent_kit": {
                "domain_pack": {"domain": "Hospital Management"},
                "agents": [],
                "policies": [],
                "routing_hints": {},
                "version": 1,
            },
            "counts": {"agents": 0},
        }

    async def _fake_rag(*, db, session_id: str, run_id: str, node_id: str, domain: str, query: str, k: int, pinned_manifest_hash=None):
        return {
            "hits": [{"id": "story-001", "score": 0.99, "source": "test", "title": "T"}],
            "pins": {"rag_manifest_hash": "a" * 64},
            "counts": {"hits": 1},
        }

    async def _noop_async(*_a, **_k):
        return None

    async def _fake_system_agent(*, db, session_id: str, run_id: str, node_id: str, brief, domain_pack, agent_kit, rag_hits, rag_manifest_hash=None):
        return {"goals": [], "personas": [], "journeys": [], "assumptions": [], "risks": []}

    async def _fake_business_agent(*, db, session_id: str, run_id: str, node_id: str, context_pack, agent_kit, rag_hits=None, rag_manifest_hash=None):
        return []

    async def _fake_uiux_agent(*, db, session_id: str, run_id: str, node_id: str, stories, context_pack, domain_pack, rag_hits=None, rag_manifest_hash=None):
        return {
            "information_architecture": {"sections": [], "navigation": []},
            "screens": [],
            "design_tokens": {"colors": [], "typography": [], "spacing": []},
            "ui_acceptance_criteria": {},
            "risks": [],
        }

    async def _fake_leaddev_agent(*, db, session_id: str, run_id: str, node_id: str, stories, uiux_pack, context_pack, domain_pack, rag_hits=None, rag_manifest_hash=None):
        return {
            "architecture_notes": [],
            "api_endpoints": [],
            "data_models": [],
            "tasks": [],
            "non_functional_plan": [],
        }

    async def _fake_validator(*, db, session_id: str, run_id: str, node_id: str, stories, domain, ontology_ref, rag_hits=None, rag_manifest_hash=None):
        return (
            {
                "story_scores": [],
                "global_summary": {
                    "avg_invest": 6.0,
                    "avg_iso": 5.0,
                    "status": "pass",
                    "thresholds_met": True,
                    "total_stories": len(stories),
                },
                "ambiguity_findings": [],
                "recommendations": [],
            },
            {"dedupe": {"merges": [], "clusters": []}, "coverage": {"summary": {}, "gaps": []}},
        )

    async def _fake_compose(*, db, session_id: str, run_id: str, node_id: str, state):
        return {"artifacts": [{"kind": "bundle", "filename": "bundle.json", "sha256": "x"}]}
    
    # Run MAF runner with mocked run-event emitter and stubbed agents/tools
    with patch("maf.runner.emit_run_event", mock_emit_event), patch(
        "maf.trace.emit.emit_run_event", mock_emit_event
    ), patch(
        "maf.runner.SessionLocal", lambda: _FakeSession()
    ), patch("maf.runner.get_latest_checkpoint", _no_latest), patch(
        "maf.runner.save_checkpoint", _noop_save
    ), patch("maf.runner.tool_dda_prepare", _fake_dda), patch(
        "maf.runner.tool_rag_search", _fake_rag
    ), patch("maf.runner.emit_trace", _noop_async), patch(
        "maf.runner._emit_guard_decision", _noop_async
    ), patch("maf.runner.run_system_analyst_agent", _fake_system_agent), patch(
        "maf.runner.run_business_analyst_agent", _fake_business_agent
    ), patch("maf.runner.run_uiux_agent", _fake_uiux_agent), patch(
        "maf.runner.run_leaddev_agent", _fake_leaddev_agent
    ), patch("maf.runner.run_validator_agent", _fake_validator), patch(
        "maf.runner.tool_compose_bundle", _fake_compose
    ):
        import asyncio
        result = asyncio.run(run_with_maf(
            run_id="test-run-123",
            session_id="test-session-456",
            brief={"title": "Test Brief"},
            settings=mock_settings,
        ))
    
    # Verify result
    assert result.ok is True
    assert result.ok is True
    assert result.run_id == "test-run-123"
    
    # Verify trace events (run-event channel)
    # runner_selected + run_started + step events + run_completed
    assert len(emitted_events) >= 6
    
    # Event 1: runner_selected
    assert emitted_events[0]["type"] == "runner_selected"
    assert emitted_events[0]["data"]["mode"] == "maf"
    assert emitted_events[0]["data"]["phase"] == "phase5_core_agents_mvp"
    
    # Event 2: run_started
    assert emitted_events[1]["type"] == "run_started"
    assert emitted_events[1]["data"]["use_maf"] is True
    assert emitted_events[1]["data"]["strict_json"] is True
    assert emitted_events[1]["data"]["max_iters"] == 2
    
    # Events 3+: steps
    assert emitted_events[2]["type"] == "step_started"
    assert emitted_events[2]["data"]["step_name"] == "NodeA"
    assert emitted_events[3]["type"] == "step_completed"
    assert emitted_events[3]["data"]["step_name"] == "NodeA"
    assert isinstance(emitted_events[3]["data"]["state_sha256"], str)

    assert emitted_events[4]["type"] == "step_started"
    assert emitted_events[4]["data"]["step_name"] == "NodeB"
    assert emitted_events[5]["type"] == "step_completed"
    assert emitted_events[5]["data"]["step_name"] == "NodeB"
    assert isinstance(emitted_events[5]["data"]["state_sha256"], str)

    assert emitted_events[6]["type"] == "step_started"
    assert emitted_events[6]["data"]["step_name"] == "DDA_Prepare"
    assert emitted_events[7]["type"] == "step_completed"
    assert emitted_events[7]["data"]["step_name"] == "DDA_Prepare"
    assert isinstance(emitted_events[7]["data"]["state_sha256"], str)

    # Terminal: run_completed
    assert emitted_events[-1]["type"] == "run_completed"
    assert emitted_events[-1]["data"]["status"] == "completed"


def test_maf_settings_loaded_correctly():
    """
    Test: MAF settings are loaded correctly from environment.
    """
    from config import settings
    
    # These should have defaults even if not in .env
    assert isinstance(settings.USE_MAF, bool)
    assert isinstance(settings.MAF_STRICT_JSON, bool)
    assert isinstance(settings.MAF_MAX_ITERS, int)
    assert isinstance(settings.MAF_MIN_QUALITY_DELTA, float)
    assert isinstance(settings.MAF_RAG_K, int)
    
    # Verify defaults
    assert settings.MAF_MAX_ITERS >= 1
    assert settings.MAF_MIN_QUALITY_DELTA > 0
    assert settings.MAF_RAG_K >= 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
