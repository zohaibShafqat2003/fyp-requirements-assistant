import asyncio
import pytest
from unittest.mock import patch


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


async def _fake_rag(
    *,
    db,
    session_id: str,
    run_id: str,
    node_id: str,
    domain: str,
    query: str,
    k: int,
    pinned_manifest_hash=None,
):
    return {
        "hits": [{"id": "story-001", "score": 0.99, "source": "test", "title": "T"}],
        "pins": {"rag_manifest_hash": "a" * 64},
        "counts": {"hits": 1},
    }


async def _fake_system_agent(
    *,
    db,
    session_id: str,
    run_id: str,
    node_id: str,
    brief,
    domain_pack,
    agent_kit,
    rag_hits,
    rag_manifest_hash,
):
    return {
        "domain": "Hospital Management",
        "main_goals": ["Deliver core requirements"],
        "key_personas": [],
        "core_journeys": ["core"],
        "risks": [],
        "assumptions": [],
        "rag_hit_ids": ["story-001"],
        "rag_hit_titles": ["T"],
        "rag_manifest_hash": rag_manifest_hash,
        "version": 1,
    }


async def _fake_business_agent(
    *,
    db,
    session_id: str,
    run_id: str,
    node_id: str,
    context_pack,
    agent_kit,
    rag_hits=None,
    rag_manifest_hash=None,
):
    return [
        {
            "id": "story_deadbeef",
            "journey": "core",
            "persona": "User",
            "title": "Core: User workflow",
            "story": "As a User, I want a core workflow so that I can do things.",
            "objective": "Provide core functionality",
            "flow": ["Open", "Do", "Confirm"],
            "ac": [
                "System displays required fields and validations.",
                "User can complete the primary action without errors.",
            ],
            "tags": [],
            "links": {"rag_hit_ids": ["story-001"]},
            "linked_nfr_ids": [],
        }
    ]


async def _fake_validator_agent(
    *,
    db,
    session_id: str,
    run_id: str,
    node_id: str,
    stories,
    domain,
    ontology_ref,
    rag_hits=None,
    rag_manifest_hash=None,
):
    return (
        {
            "story_scores": [],
            "global_summary": {
                "avg_invest": 4.8,
                "avg_iso": 3.9,
                "status": "pass",
                "thresholds_met": True,
                "total_stories": len(stories),
            },
            "ambiguity_findings": [],
            "recommendations": [],
        },
        {
            "dedupe": {"merges": [], "clusters": []},
            "coverage": {"summary": {}, "gaps": []},
        },
    )


async def _fake_uiux_agent(
    *,
    db,
    session_id: str,
    run_id: str,
    node_id: str,
    stories,
    context_pack,
    domain_pack,
    rag_hits=None,
    rag_manifest_hash=None,
):
    return {
        "information_architecture": {"sections": [{"name": "Home", "purpose": "Entry"}], "navigation": ["Home"]},
        "screens": [{"name": "Home", "purpose": "Entry", "components": ["Header"]}],
        "design_tokens": {"colors": ["neutral"], "typography": ["base"], "spacing": ["sm"]},
        "ui_acceptance_criteria": {},
        "risks": [],
    }


async def _fake_leaddev_agent(
    *,
    db,
    session_id: str,
    run_id: str,
    node_id: str,
    stories,
    uiux_pack,
    context_pack,
    domain_pack,
    rag_hits=None,
    rag_manifest_hash=None,
):
    return {
        "architecture_notes": [],
        "api_endpoints": [{"resource": "core", "method": "GET", "path": "/core"}],
        "data_models": [{"name": "Core", "key_fields": ["id"]}],
        "tasks": [{"id": "task_deadbeef", "title": "Do thing", "category": "API"}],
        "non_functional_plan": [],
    }


async def _fake_gap_agent(
    *,
    db,
    session_id: str,
    run_id: str,
    node_id: str,
    gap_report,
    quality_report,
    stories,
    domain_pack,
    max_patches: int = 5,
    rag_hits=None,
    rag_manifest_hash=None,
):
    # Deterministically add one story.
    out = list(stories)
    out.append(
        {
            "id": "story_gapadd01",
            "journey": "core",
            "persona": "User",
            "title": "Coverage: address gap",
            "story": "As a User, I want the gap closed so that coverage is complete.",
            "objective": "Close gap",
            "flow": ["Open", "Do", "Confirm"],
            "ac": ["Gap is addressed"],
            "tags": ["coverage"],
            "links": {},
            "linked_nfr_ids": [],
        }
    )
    return out, {"patches": [{"action": "add_story", "story": out[-1]}], "rationale": [], "expected_impact": {}}


async def _fake_compose_bundle(*, db, session_id: str, run_id: str, node_id: str, state: dict):
    return {
        "artifacts": [
            {
                "kind": "manifest_json",
                "filename": "manifest.json",
                "storage_key": "runs/run-1/manifest.json",
                "sha256": "b" * 64,
                "content_type": "application/json",
                "size_bytes": 123,
            }
        ]
    }


class _MemStore:
    def __init__(self):
        self.latest_by_run = {}
        self.saved = []

    def get_latest(self, _db, *, run_id: str):
        return self.latest_by_run.get(run_id)

    def save(self, _db, *, run_id: str, session_id: str, node_id: str, state):
        from maf.state.checkpoints import compute_state_sha256, CheckpointRecord

        record = CheckpointRecord(
            run_id=run_id,
            session_id=session_id,
            node_id=node_id,
            state_hash=compute_state_sha256(state),
            state_json=dict(state),
            created_at=None,
        )
        self.latest_by_run[run_id] = record
        self.saved.append(record)
        return record


def test_phase3_fresh_run_executes_node_a_then_b():
    from maf.runner import run_with_maf

    store = _MemStore()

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

    with patch("maf.runner.SessionLocal", lambda: _FakeSession()), patch(
        "maf.runner.get_latest_checkpoint", store.get_latest
    ), patch("maf.runner.save_checkpoint", store.save), patch(
        "maf.runner.tool_dda_prepare", _fake_dda
    ), patch("maf.runner.tool_rag_search", _fake_rag), patch(
        "maf.runner.run_system_analyst_agent", _fake_system_agent
    ), patch("maf.runner.run_business_analyst_agent", _fake_business_agent), patch(
        "maf.runner.run_validator_agent", _fake_validator_agent
    ), patch("maf.runner.run_uiux_agent", _fake_uiux_agent), patch(
        "maf.runner.run_leaddev_agent", _fake_leaddev_agent
    ), patch("maf.runner.tool_compose_bundle", _fake_compose_bundle):
        result = asyncio.run(
            run_with_maf(
                run_id="run-1",
                session_id="sess-1",
                brief={},
                settings=type("S", (), {})(),
            )
        )

    assert result.ok is True
    assert result.latest_checkpoint_node_id == "Compose"
    assert result.final_state["notes"] == ["hello", "hello world"]
    assert [r.node_id for r in store.saved] == [
        "NodeA",
        "NodeB",
        "DDA_Prepare",
        "System_Analyze",
        "Business_Analyze",
        "UIUX_Design",
        "LeadDev_Plan",
        "Validate",
        "Compose",
    ]


def test_phase3_resume_from_node_a_runs_only_node_b():
    from maf.runner import run_with_maf
    from maf.state.checkpoints import CheckpointRecord, compute_state_sha256

    store = _MemStore()

    # Seed with a NodeA checkpoint.
    state_after_a = {"run_id": "run-2", "notes": ["hello"]}
    store.latest_by_run["run-2"] = CheckpointRecord(
        run_id="run-2",
        session_id="sess-2",
        node_id="NodeA",
        state_hash=compute_state_sha256(state_after_a),
        state_json=state_after_a,
        created_at=None,
    )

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

    with patch("maf.runner.SessionLocal", lambda: _FakeSession()), patch(
        "maf.runner.get_latest_checkpoint", store.get_latest
    ), patch("maf.runner.save_checkpoint", store.save), patch(
        "maf.runner.tool_dda_prepare", _fake_dda
    ), patch("maf.runner.tool_rag_search", _fake_rag), patch(
        "maf.runner.run_system_analyst_agent", _fake_system_agent
    ), patch("maf.runner.run_business_analyst_agent", _fake_business_agent), patch(
        "maf.runner.run_validator_agent", _fake_validator_agent
    ), patch("maf.runner.run_uiux_agent", _fake_uiux_agent), patch(
        "maf.runner.run_leaddev_agent", _fake_leaddev_agent
    ), patch("maf.runner.tool_compose_bundle", _fake_compose_bundle):
        result = asyncio.run(
            run_with_maf(
                run_id="run-2",
                session_id="sess-2",
                brief={},
                settings=type("S", (), {})(),
            )
        )

    assert result.ok is True
    assert result.latest_checkpoint_node_id == "Compose"
    assert result.final_state["notes"] == ["hello", "hello world"]
    assert [r.node_id for r in store.saved][-1] == "Compose"


def test_phase6_routes_to_gap_then_compose_when_improves():
    from maf.runner import run_with_maf

    store = _MemStore()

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

    calls = {"n": 0}

    async def _validator_two_step(*, db, session_id, run_id, node_id, stories, domain, ontology_ref, rag_hits=None, rag_manifest_hash=None):
        calls["n"] += 1
        if calls["n"] == 1:
            return (
                {
                    "story_scores": [],
                    "global_summary": {
                        "avg_invest": 4.0,
                        "avg_iso": 3.0,
                        "status": "warn",
                        "thresholds_met": False,
                        "total_stories": len(stories),
                    },
                    "ambiguity_findings": [],
                    "recommendations": [],
                },
                {"dedupe": {"merges": [], "clusters": []}, "coverage": {"summary": {}, "gaps": [{"id": "x", "type": "journey", "severity": "high"}]}} ,
            )
        return (
            {
                "story_scores": [],
                "global_summary": {
                    "avg_invest": 4.6,
                    "avg_iso": 3.8,
                    "status": "pass",
                    "thresholds_met": True,
                    "total_stories": len(stories),
                },
                "ambiguity_findings": [],
                "recommendations": [],
            },
            {"dedupe": {"merges": [], "clusters": []}, "coverage": {"summary": {}, "gaps": []}},
        )

    with patch("maf.runner.SessionLocal", lambda: _FakeSession()), patch(
        "maf.runner.get_latest_checkpoint", store.get_latest
    ), patch("maf.runner.save_checkpoint", store.save), patch(
        "maf.runner.tool_dda_prepare", _fake_dda
    ), patch("maf.runner.tool_rag_search", _fake_rag), patch(
        "maf.runner.run_system_analyst_agent", _fake_system_agent
    ), patch("maf.runner.run_business_analyst_agent", _fake_business_agent), patch(
        "maf.runner.run_uiux_agent", _fake_uiux_agent
    ), patch("maf.runner.run_leaddev_agent", _fake_leaddev_agent), patch(
        "maf.runner.run_validator_agent", _validator_two_step
    ), patch("maf.runner.run_gap_agent", _fake_gap_agent), patch(
        "maf.runner.tool_compose_bundle", _fake_compose_bundle
    ):
        result = asyncio.run(
            run_with_maf(
                run_id="run-loop-1",
                session_id="sess-loop-1",
                brief={},
                settings=type("S", (), {"MAF_MAX_ITERS": 2, "MAF_MIN_QUALITY_DELTA": 0.05})(),
            )
        )

    assert result.ok is True
    nodes = [r.node_id for r in store.saved]
    assert nodes.count("Validate") == 2
    assert "Gap_Apply" in nodes
    assert nodes[-1] == "Compose"
    assert result.final_state["iter_no"] == 1


def test_phase6_poison_pill_stops_and_best_effort():
    from maf.runner import run_with_maf

    store = _MemStore()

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

    calls = {"n": 0}

    async def _validator_stagnant(*, db, session_id, run_id, node_id, stories, domain, ontology_ref, rag_hits=None, rag_manifest_hash=None):
        calls["n"] += 1
        if calls["n"] == 1:
            return (
                {
                    "story_scores": [],
                    "global_summary": {
                        "avg_invest": 4.0,
                        "avg_iso": 3.0,
                        "status": "warn",
                        "thresholds_met": False,
                        "total_stories": len(stories),
                    },
                    "ambiguity_findings": [],
                    "recommendations": [],
                },
                {"dedupe": {"merges": [], "clusters": []}, "coverage": {"summary": {}, "gaps": [{"id": "x", "type": "journey", "severity": "high"}]}} ,
            )
        # Delta = 0.01 < 0.05
        return (
            {
                "story_scores": [],
                "global_summary": {
                    "avg_invest": 4.01,
                    "avg_iso": 3.0,
                    "status": "warn",
                    "thresholds_met": False,
                    "total_stories": len(stories),
                },
                "ambiguity_findings": [],
                "recommendations": [],
            },
            {"dedupe": {"merges": [], "clusters": []}, "coverage": {"summary": {}, "gaps": [{"id": "x", "type": "journey", "severity": "high"}]}} ,
        )

    with patch("maf.runner.SessionLocal", lambda: _FakeSession()), patch(
        "maf.runner.get_latest_checkpoint", store.get_latest
    ), patch("maf.runner.save_checkpoint", store.save), patch(
        "maf.runner.tool_dda_prepare", _fake_dda
    ), patch("maf.runner.tool_rag_search", _fake_rag), patch(
        "maf.runner.run_system_analyst_agent", _fake_system_agent
    ), patch("maf.runner.run_business_analyst_agent", _fake_business_agent), patch(
        "maf.runner.run_uiux_agent", _fake_uiux_agent
    ), patch("maf.runner.run_leaddev_agent", _fake_leaddev_agent), patch(
        "maf.runner.run_validator_agent", _validator_stagnant
    ), patch("maf.runner.run_gap_agent", _fake_gap_agent), patch(
        "maf.runner.tool_compose_bundle", _fake_compose_bundle
    ):
        result = asyncio.run(
            run_with_maf(
                run_id="run-loop-2",
                session_id="sess-loop-2",
                brief={},
                settings=type("S", (), {"MAF_MAX_ITERS": 2, "MAF_MIN_QUALITY_DELTA": 0.05})(),
            )
        )

    assert result.ok is True
    assert result.final_state["best_effort"] is True
    assert any("best_effort_stop:poison_pill" in w for w in result.final_state["run_warnings"])


def test_phase6_max_iters_stops_after_one_patch():
    from maf.runner import run_with_maf

    store = _MemStore()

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

    calls = {"n": 0}

    async def _validator_always_gap(*, db, session_id, run_id, node_id, stories, domain, ontology_ref, rag_hits=None, rag_manifest_hash=None):
        calls["n"] += 1
        base = 4.0 + (0.2 * (calls["n"] - 1))
        return (
            {
                "story_scores": [],
                "global_summary": {
                    "avg_invest": base,
                    "avg_iso": 3.0,
                    "status": "warn",
                    "thresholds_met": False,
                    "total_stories": len(stories),
                },
                "ambiguity_findings": [],
                "recommendations": [],
            },
            {"dedupe": {"merges": [], "clusters": []}, "coverage": {"summary": {}, "gaps": [{"id": "x", "type": "journey", "severity": "high"}]}} ,
        )

    with patch("maf.runner.SessionLocal", lambda: _FakeSession()), patch(
        "maf.runner.get_latest_checkpoint", store.get_latest
    ), patch("maf.runner.save_checkpoint", store.save), patch(
        "maf.runner.tool_dda_prepare", _fake_dda
    ), patch("maf.runner.tool_rag_search", _fake_rag), patch(
        "maf.runner.run_system_analyst_agent", _fake_system_agent
    ), patch("maf.runner.run_business_analyst_agent", _fake_business_agent), patch(
        "maf.runner.run_uiux_agent", _fake_uiux_agent
    ), patch("maf.runner.run_leaddev_agent", _fake_leaddev_agent), patch(
        "maf.runner.run_validator_agent", _validator_always_gap
    ), patch("maf.runner.run_gap_agent", _fake_gap_agent), patch(
        "maf.runner.tool_compose_bundle", _fake_compose_bundle
    ):
        result = asyncio.run(
            run_with_maf(
                run_id="run-loop-3",
                session_id="sess-loop-3",
                brief={},
                settings=type("S", (), {"MAF_MAX_ITERS": 1, "MAF_MIN_QUALITY_DELTA": 0.05})(),
            )
        )

    assert result.ok is True
    nodes = [r.node_id for r in store.saved]
    assert nodes.count("Gap_Apply") == 1
    assert result.final_state["iter_no"] == 1
    assert result.final_state["best_effort"] is True


def test_phase6_resume_from_validate_routes_to_gap_apply():
    from maf.runner import run_with_maf
    from maf.state.checkpoints import CheckpointRecord, compute_state_sha256

    store = _MemStore()

    # Seed with a Validate checkpoint that already decided to gap_apply.
    state_after_validate = {
        "run_id": "run-resume-1",
        "session_id": "sess-resume-1",
        "brief": {"title": "T", "scope": "S", "constraints": [], "domain_hint": None},
        "notes": ["hello", "hello world"],
        "stories": [],
        "quality_report": {"global_summary": {"avg_invest": 4.0, "avg_iso": 3.0, "status": "warn", "thresholds_met": False}},
        "gap_report": {"coverage": {"gaps": [{"id": "x", "type": "journey", "severity": "high"}]}, "dedupe": {"merges": [], "clusters": []}},
        "quality_score": 7.0 / 11.0,
        "quality_score_prev": None,
        "iter_no": 0,
        "loop_history": [],
        "run_warnings": [],
        "best_effort": False,
        "routing": {"max_iters": 2, "min_quality_delta": 0.05, "last_decision": "gap_apply", "last_guard": None, "stop_reason": None},
        "artifacts": [],
        "pins": {},
    }

    store.latest_by_run["run-resume-1"] = CheckpointRecord(
        run_id="run-resume-1",
        session_id="sess-resume-1",
        node_id="Validate",
        state_hash=compute_state_sha256(state_after_validate),
        state_json=state_after_validate,
        created_at=None,
    )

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

    with patch("maf.runner.SessionLocal", lambda: _FakeSession()), patch(
        "maf.runner.get_latest_checkpoint", store.get_latest
    ), patch("maf.runner.save_checkpoint", store.save), patch(
        "maf.runner.run_gap_agent", _fake_gap_agent
    ), patch("maf.runner.run_validator_agent", _fake_validator_agent
    ), patch("maf.runner.tool_compose_bundle", _fake_compose_bundle):
        result = asyncio.run(
            run_with_maf(
                run_id="run-resume-1",
                session_id="sess-resume-1",
                brief={},
                settings=type("S", (), {"MAF_MAX_ITERS": 2, "MAF_MIN_QUALITY_DELTA": 0.05, "MAF_RAG_MODE": "disabled"})(),
            )
        )

    assert result.ok is True
    nodes = [r.node_id for r in store.saved]
    assert nodes[0] == "Gap_Apply"
    assert "Compose" in nodes


def test_phase4_resume_from_node_b_runs_only_dda_and_rag():
    from maf.runner import run_with_maf
    from maf.state.checkpoints import CheckpointRecord, compute_state_sha256

    store = _MemStore()

    # Seed with a NodeB checkpoint.
    state_after_b = {"run_id": "run-4", "notes": ["hello", "hello world"]}
    store.latest_by_run["run-4"] = CheckpointRecord(
        run_id="run-4",
        session_id="sess-4",
        node_id="NodeB",
        state_hash=compute_state_sha256(state_after_b),
        state_json=state_after_b,
        created_at=None,
    )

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

    with patch("maf.runner.SessionLocal", lambda: _FakeSession()), patch(
        "maf.runner.get_latest_checkpoint", store.get_latest
    ), patch("maf.runner.save_checkpoint", store.save), patch(
        "maf.runner.tool_dda_prepare", _fake_dda
    ), patch("maf.runner.tool_rag_search", _fake_rag), patch(
        "maf.runner.run_system_analyst_agent", _fake_system_agent
    ), patch("maf.runner.run_business_analyst_agent", _fake_business_agent), patch(
        "maf.runner.run_uiux_agent", _fake_uiux_agent
    ), patch("maf.runner.run_leaddev_agent", _fake_leaddev_agent), patch(
        "maf.runner.run_validator_agent", _fake_validator_agent
    ), patch("maf.runner.tool_compose_bundle", _fake_compose_bundle):
        result = asyncio.run(
            run_with_maf(
                run_id="run-4",
                session_id="sess-4",
                brief={},
                settings=type("S", (), {})(),
            )
        )

    assert result.ok is True
    assert result.latest_checkpoint_node_id == "Compose"
    assert result.final_state["notes"] == ["hello", "hello world"]
    assert [r.node_id for r in store.saved] == [
        "DDA_Prepare",
        "System_Analyze",
        "Business_Analyze",
        "UIUX_Design",
        "LeadDev_Plan",
        "Validate",
        "Compose",
    ]


def test_phase5_resume_from_business_analyze_runs_only_validate_and_compose():
    from maf.runner import run_with_maf
    from maf.state.checkpoints import CheckpointRecord, compute_state_sha256

    store = _MemStore()

    state_after_business = {
        "run_id": "run-5",
        "notes": ["hello", "hello world"],
        "domain_pack": {"domain": "Hospital Management", "ontology_ref": "hospital-v1"},
        "context_pack": {"domain": "Hospital Management", "core_journeys": ["core"], "version": 1},
        "stories": [
            {
                "id": "story_deadbeef",
                "journey": "core",
                "persona": "User",
                "title": "Core: User workflow",
                "story": "As a User, I want a core workflow so that I can do things.",
                "objective": "Provide core functionality",
                "flow": ["Open", "Do", "Confirm"],
                "ac": ["AC1"],
                "tags": [],
                "links": {},
                "linked_nfr_ids": [],
            }
        ],
    }

    store.latest_by_run["run-5"] = CheckpointRecord(
        run_id="run-5",
        session_id="sess-5",
        node_id="Business_Analyze",
        state_hash=compute_state_sha256(state_after_business),
        state_json=state_after_business,
        created_at=None,
    )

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

    with patch("maf.runner.SessionLocal", lambda: _FakeSession()), patch(
        "maf.runner.get_latest_checkpoint", store.get_latest
    ), patch("maf.runner.save_checkpoint", store.save), patch(
        "maf.runner.tool_dda_prepare", _fake_dda
    ), patch("maf.runner.tool_rag_search", _fake_rag), patch(
        "maf.runner.run_system_analyst_agent", _fake_system_agent
    ), patch("maf.runner.run_business_analyst_agent", _fake_business_agent), patch(
        "maf.runner.run_uiux_agent", _fake_uiux_agent
    ), patch("maf.runner.run_leaddev_agent", _fake_leaddev_agent), patch(
        "maf.runner.run_validator_agent", _fake_validator_agent
    ), patch("maf.runner.tool_compose_bundle", _fake_compose_bundle):
        result = asyncio.run(
            run_with_maf(
                run_id="run-5",
                session_id="sess-5",
                brief={},
                settings=type("S", (), {})(),
            )
        )

    assert result.ok is True
    assert result.latest_checkpoint_node_id == "Compose"
    assert [r.node_id for r in store.saved] == ["UIUX_Design", "LeadDev_Plan", "Validate", "Compose"]


def test_phase3_deterministic_state_hash_for_final_checkpoint():
    from maf.runner import run_with_maf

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

    store1 = _MemStore()
    with patch("maf.runner.SessionLocal", lambda: _FakeSession()), patch(
        "maf.runner.get_latest_checkpoint", store1.get_latest
    ), patch("maf.runner.save_checkpoint", store1.save), patch(
        "maf.runner.tool_dda_prepare", _fake_dda
    ), patch("maf.runner.tool_rag_search", _fake_rag), patch(
        "maf.runner.run_system_analyst_agent", _fake_system_agent
    ), patch("maf.runner.run_business_analyst_agent", _fake_business_agent), patch(
        "maf.runner.run_uiux_agent", _fake_uiux_agent
    ), patch("maf.runner.run_leaddev_agent", _fake_leaddev_agent), patch(
        "maf.runner.run_validator_agent", _fake_validator_agent
    ), patch("maf.runner.tool_compose_bundle", _fake_compose_bundle):
        asyncio.run(
            run_with_maf(
                run_id="run-3",
                session_id="sess-3",
                brief={},
                settings=type("S", (), {})(),
            )
        )

    store2 = _MemStore()
    with patch("maf.runner.SessionLocal", lambda: _FakeSession()), patch(
        "maf.runner.get_latest_checkpoint", store2.get_latest
    ), patch("maf.runner.save_checkpoint", store2.save), patch(
        "maf.runner.tool_dda_prepare", _fake_dda
    ), patch("maf.runner.tool_rag_search", _fake_rag), patch(
        "maf.runner.run_system_analyst_agent", _fake_system_agent
    ), patch("maf.runner.run_business_analyst_agent", _fake_business_agent), patch(
        "maf.runner.run_uiux_agent", _fake_uiux_agent
    ), patch("maf.runner.run_leaddev_agent", _fake_leaddev_agent), patch(
        "maf.runner.run_validator_agent", _fake_validator_agent
    ), patch("maf.runner.tool_compose_bundle", _fake_compose_bundle):
        asyncio.run(
            run_with_maf(
                run_id="run-3",
                session_id="sess-3",
                brief={},
                settings=type("S", (), {})(),
            )
        )

    # Compare Compose hashes across two independent executions.
    r1 = [r for r in store1.saved if r.node_id == "Compose"][0]
    r2 = [r for r in store2.saved if r.node_id == "Compose"][0]
    assert r1.state_hash == r2.state_hash


def test_schema_guard_clamps_acceptance_criteria_to_max_6():
    from maf.agents._schema_guard import canonicalize_stories

    stories = [
        {
            "journey": "core",
            "persona": "User",
            "title": "T",
            "story": "S",
            "objective": "O",
            "flow": [],
            "ac": ["a1", "a2", "a3", "a4", "a5", "a6", "a7", "a8"],
            "tags": [],
            "links": {},
            "linked_nfr_ids": [],
        }
    ]

    out = canonicalize_stories(stories, max_ac=6)
    assert len(out) == 1
    assert len(out[0]["ac"]) == 6
