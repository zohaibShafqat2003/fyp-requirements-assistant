# -*- coding: utf-8 -*-
import json
import asyncio
from unittest.mock import patch

import sqlalchemy as sa
from sqlalchemy.orm import sessionmaker


def _make_sqlite_session():
    engine = sa.create_engine("sqlite+pysqlite:///:memory:")
    Session = sessionmaker(bind=engine)
    return engine, Session()


def test_phase7_threads_append_and_load_ordered_by_idx():
    from maf.state.threads import append_message, load_thread

    engine, db = _make_sqlite_session()

    with engine.begin() as conn:
        conn.exec_driver_sql(
            """
            CREATE TABLE agent_messages (
                id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                agent_name TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NULL,
                content_json TEXT NULL,
                tool_name TEXT NULL,
                tool_call_id TEXT NULL,
                idx INTEGER NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """
        )

    run_id = "run-threads-1"
    agent = "SystemAnalystAgent"

    m0 = append_message(db, run_id=run_id, agent_name=agent, role="system", content="hi")
    m1 = append_message(db, run_id=run_id, agent_name=agent, role="user", content="brief")
    m2 = append_message(
        db,
        run_id=run_id,
        agent_name=agent,
        role="assistant",
        content_json={"ok": True, "n": 1},
    )

    assert m0.idx == 0
    assert m1.idx == 1
    assert m2.idx == 2

    thread = load_thread(db, run_id=run_id, agent_name=agent)
    assert [m.idx for m in thread] == [0, 1, 2]
    assert [m.role for m in thread] == ["system", "user", "assistant"]
    assert thread[0].content == "hi"
    assert thread[2].content_json == {"ok": True, "n": 1}


def test_phase7_checkpoints_idx_and_idempotency_and_latest():
    from maf.state.checkpoints import compute_state_sha256, get_latest_checkpoint, save_checkpoint

    engine, db = _make_sqlite_session()

    with engine.begin() as conn:
        conn.exec_driver_sql(
            """
            CREATE TABLE run_checkpoints (
                id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                session_id TEXT NOT NULL,
                node_id TEXT NOT NULL,
                state_hash TEXT NOT NULL,
                state_sha256 TEXT NOT NULL,
                idx INTEGER NOT NULL,
                state_json TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        conn.exec_driver_sql(
            "CREATE UNIQUE INDEX uq_run_checkpoints_run_idx ON run_checkpoints(run_id, idx);"
        )

    run_id = "run-ckpt-1"
    session_id = "sess-ckpt-1"

    state1 = {"run_id": run_id, "notes": ["hello"]}
    state2 = {"run_id": run_id, "notes": ["hello", "world"]}

    c1 = save_checkpoint(db, run_id=run_id, session_id=session_id, node_id="NodeA", state=state1)
    assert c1.idx == 0
    assert c1.state_hash == compute_state_sha256(state1)
    assert (c1.state_sha256 or c1.state_hash) == compute_state_sha256(state1)

    c2 = save_checkpoint(db, run_id=run_id, session_id=session_id, node_id="NodeB", state=state2)
    assert c2.idx == 1
    assert c2.state_hash == compute_state_sha256(state2)

    # Idempotency: exact same (node_id, state_hash) returns existing row (no new idx).
    c1_again = save_checkpoint(db, run_id=run_id, session_id=session_id, node_id="NodeA", state=state1)
    assert c1_again.idx == 0
    assert c1_again.state_hash == c1.state_hash

    # Table should still only have 2 rows.
    row_count = db.execute(sa.text("SELECT COUNT(*) AS c FROM run_checkpoints WHERE run_id = :r"), {"r": run_id}).mappings().first()["c"]
    assert int(row_count) == 2

    latest = get_latest_checkpoint(db, run_id=run_id)
    assert latest is not None
    assert latest.idx == 1
    assert latest.node_id == "NodeB"
    assert latest.state_json == state2


def _create_phase7_tables(engine: sa.Engine) -> None:
    with engine.begin() as conn:
        conn.exec_driver_sql(
            """
            CREATE TABLE agent_messages (
                id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                agent_name TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NULL,
                content_json TEXT NULL,
                tool_name TEXT NULL,
                tool_call_id TEXT NULL,
                idx INTEGER NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        conn.exec_driver_sql(
            "CREATE UNIQUE INDEX uq_agent_messages_run_agent_idx ON agent_messages(run_id, agent_name, idx);"
        )

        conn.exec_driver_sql(
            """
            CREATE TABLE run_checkpoints (
                id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                session_id TEXT NOT NULL,
                node_id TEXT NOT NULL,
                state_hash TEXT NOT NULL,
                state_sha256 TEXT NOT NULL,
                idx INTEGER NOT NULL,
                state_json TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        conn.exec_driver_sql(
            "CREATE UNIQUE INDEX uq_run_checkpoints_run_idx ON run_checkpoints(run_id, idx);"
        )


def test_phase7_crash_resume_continues_after_latest_checkpoint_and_audits_threads():
    """Simulate a crash after NodeB by seeding checkpoints, then resume via runner.

    Assertions:
    - runner resumes from NodeB -> DDA_Prepare (does not re-run NodeA/NodeB)
    - checkpoint idx continues (no duplicates)
    - runner writes a resumed_from_checkpoint thread message with threads_loaded
    """

    from maf.runner import run_with_maf
    from maf.workflow import new_state, node_a, node_b
    from maf.state.checkpoints import save_checkpoint
    from maf.state.threads import append_message, load_thread

    engine, db = _make_sqlite_session()
    _create_phase7_tables(engine)

    run_id = "run-phase7-resume-1"
    session_id = "sess-phase7-resume-1"
    brief = {"title": "t", "scope": "s"}

    # Seed checkpoints for NodeA and NodeB.
    st0 = new_state(run_id=run_id, session_id=session_id, brief=brief)
    st_a = node_a(st0)
    st_b = node_b(st_a)
    save_checkpoint(db, run_id=run_id, session_id=session_id, node_id="NodeA", state=st_a.model_dump())
    save_checkpoint(db, run_id=run_id, session_id=session_id, node_id="NodeB", state=st_b.model_dump())

    # Seed at least one prior message so resume thread loader has something to find.
    append_message(db, run_id=run_id, agent_name="NodeA", role="system", content="seed")

    async def _noop_async(*_a, **_k):
        return None

    async def _fake_dda_prepare(*, db, session_id, run_id, node_id, brief):
        return {"domain_pack": {"domain": "generic", "ontology_ref": "generic-v1"}, "agent_kit": {}}

    async def _fake_rag_search(*, db, session_id, run_id, node_id, domain, query, k, pinned_manifest_hash=None):
        return {
            "hits": [{"id": "chunk-1", "score": 0.5, "title": "t", "source": "s"}],
            "pins": {"rag_manifest_hash": "a" * 64},
        }

    async def _fake_system_agent(*, db, session_id, run_id, node_id, brief, domain_pack, agent_kit, rag_hits, rag_manifest_hash=None):
        return {"goals": [], "personas": [], "journeys": [], "assumptions": [], "risks": []}

    async def _fake_business_agent(*, db, session_id, run_id, node_id, context_pack, agent_kit, rag_hits=None, rag_manifest_hash=None):
        return [
            {
                "id": "story-001",
                "title": "One",
                "journey": "j",
                "persona": "p",
                "story": "As a p I want x so that y",
                "objective": "o",
                "flow": ["a"],
                "ac": ["b"],
                "tags": [],
            }
        ]

    async def _fake_uiux_agent(*, db, session_id, run_id, node_id, stories, context_pack, domain_pack, rag_hits=None, rag_manifest_hash=None):
        return {
            "information_architecture": {"sections": [], "navigation": []},
            "screens": [],
            "design_tokens": {"colors": [], "typography": [], "spacing": []},
            "ui_acceptance_criteria": {},
            "risks": [],
        }

    async def _fake_leaddev_agent(*, db, session_id, run_id, node_id, stories, uiux_pack, context_pack, domain_pack, rag_hits=None, rag_manifest_hash=None):
        return {
            "architecture_notes": [],
            "api_endpoints": [],
            "data_models": [],
            "tasks": [],
            "non_functional_plan": [],
        }

    async def _fake_validator(*, db, session_id, run_id, node_id, stories, domain, ontology_ref, rag_hits=None, rag_manifest_hash=None):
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

    async def _fake_compose(*, db, session_id, run_id, node_id, state):
        return {"artifacts": [{"kind": "bundle", "filename": "bundle.json", "sha256": "x"}]}

    settings = type("S", (), {"MAF_MAX_ITERS": 2, "MAF_MIN_QUALITY_DELTA": 0.05, "MAF_RAG_K": 1})()

    with patch("maf.runner._ensure_session_and_run_exist", lambda *_a, **_k: None), patch(
        "maf.runner.emit_step_started", _noop_async
    ), patch("maf.runner.emit_step_completed", _noop_async), patch(
        "maf.runner._emit_guard_decision", _noop_async
    ), patch("maf.runner.emit_run_event", _noop_async), patch(
        "maf.runner.emit_trace", _noop_async
    ), patch("maf.runner.tool_dda_prepare", _fake_dda_prepare), patch(
        "maf.runner.tool_rag_search", _fake_rag_search
    ), patch("maf.runner.run_system_analyst_agent", _fake_system_agent), patch(
        "maf.runner.run_business_analyst_agent", _fake_business_agent
    ), patch("maf.runner.run_uiux_agent", _fake_uiux_agent), patch(
        "maf.runner.run_leaddev_agent", _fake_leaddev_agent
    ), patch("maf.runner.run_validator_agent", _fake_validator), patch(
        "maf.runner.tool_compose_bundle", _fake_compose
    ):
        result = asyncio.run(
            run_with_maf(
                run_id=run_id,
                session_id=session_id,
                brief=brief,
                settings=settings,
                db=db,
            )
        )

    assert result.ok is True
    assert result.latest_checkpoint_node_id == "Compose"

    # Ensure NodeA/NodeB were not duplicated and idx progressed.
    rows = db.execute(
        sa.text(
            """
            SELECT node_id, idx FROM run_checkpoints
            WHERE run_id = :r
            ORDER BY idx ASC
            """
        ),
        {"r": run_id},
    ).mappings().all()

    node_ids = [r["node_id"] for r in rows]
    assert node_ids[:2] == ["NodeA", "NodeB"]
    assert node_ids.count("NodeA") == 1
    assert node_ids.count("NodeB") == 1
    assert [int(r["idx"]) for r in rows] == list(range(len(rows)))
    assert rows[-1]["node_id"] == "Compose"
    # Phase 8 default: RAG is injected as context (no standalone RAG_Search checkpoint).
    assert "RAG_Search" not in node_ids
    assert len(rows) == 9

    # Resume audit message should exist and include threads_loaded for NodeA.
    runner_thread = load_thread(db, run_id=run_id, agent_name="runner")
    resumed = [m for m in runner_thread if m.content == "resumed_from_checkpoint"]
    assert resumed, "Expected resumed_from_checkpoint message in runner thread"
    assert (resumed[-1].content_json or {}).get("threads_loaded", {}).get("NodeA") == 1


def test_phase7_thread_audit_end_to_end_threads_have_contiguous_idx():
    """Run end-to-end and assert DB threads are audit-friendly (ordered, contiguous idx)."""

    from maf.runner import run_with_maf
    from maf.state.threads import list_agents_for_run, load_thread

    engine, db = _make_sqlite_session()
    _create_phase7_tables(engine)

    run_id = "run-phase7-thread-audit-1"
    session_id = "sess-phase7-thread-audit-1"

    async def _noop_async(*_a, **_k):
        return None

    async def _fake_dda_prepare(*, db, session_id, run_id, node_id, brief):
        return {"domain_pack": {"domain": "generic", "ontology_ref": "generic-v1"}, "agent_kit": {}}

    async def _fake_rag_search(*, db, session_id, run_id, node_id, domain, query, k, pinned_manifest_hash=None):
        return {
            "hits": [{"id": "chunk-1", "score": 0.5, "title": "t", "source": "s"}],
            "pins": {"rag_manifest_hash": "a" * 64},
        }

    async def _fake_system_agent(*, db, session_id, run_id, node_id, brief, domain_pack, agent_kit, rag_hits, rag_manifest_hash=None):
        return {"goals": [], "personas": [], "journeys": [], "assumptions": [], "risks": []}

    async def _fake_business_agent(*, db, session_id, run_id, node_id, context_pack, agent_kit, rag_hits=None, rag_manifest_hash=None):
        return []

    async def _fake_uiux_agent(*, db, session_id, run_id, node_id, stories, context_pack, domain_pack, rag_hits=None, rag_manifest_hash=None):
        return {
            "information_architecture": {"sections": [], "navigation": []},
            "screens": [],
            "design_tokens": {"colors": [], "typography": [], "spacing": []},
            "ui_acceptance_criteria": {},
            "risks": [],
        }

    async def _fake_leaddev_agent(*, db, session_id, run_id, node_id, stories, uiux_pack, context_pack, domain_pack, rag_hits=None, rag_manifest_hash=None):
        return {
            "architecture_notes": [],
            "api_endpoints": [],
            "data_models": [],
            "tasks": [],
            "non_functional_plan": [],
        }

    async def _fake_validator(*, db, session_id, run_id, node_id, stories, domain, ontology_ref, rag_hits=None, rag_manifest_hash=None):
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

    async def _fake_compose(*, db, session_id, run_id, node_id, state):
        return {"artifacts": [{"kind": "bundle", "filename": "bundle.json", "sha256": "x"}]}

    settings = type("S", (), {"MAF_MAX_ITERS": 2, "MAF_MIN_QUALITY_DELTA": 0.05, "MAF_RAG_K": 1})()

    with patch("maf.runner._ensure_session_and_run_exist", lambda *_a, **_k: None), patch(
        "maf.runner.emit_step_started", _noop_async
    ), patch("maf.runner.emit_step_completed", _noop_async), patch(
        "maf.runner._emit_guard_decision", _noop_async
    ), patch("maf.runner.emit_run_event", _noop_async), patch(
        "maf.runner.emit_trace", _noop_async
    ), patch("maf.runner.tool_dda_prepare", _fake_dda_prepare), patch(
        "maf.runner.tool_rag_search", _fake_rag_search
    ), patch("maf.runner.run_system_analyst_agent", _fake_system_agent), patch(
        "maf.runner.run_business_analyst_agent", _fake_business_agent
    ), patch("maf.runner.run_uiux_agent", _fake_uiux_agent), patch(
        "maf.runner.run_leaddev_agent", _fake_leaddev_agent
    ), patch("maf.runner.run_validator_agent", _fake_validator), patch(
        "maf.runner.tool_compose_bundle", _fake_compose
    ):
        result = asyncio.run(
            run_with_maf(
                run_id=run_id,
                session_id=session_id,
                brief={"title": "t", "scope": "s"},
                settings=settings,
                db=db,
            )
        )

    assert result.ok is True

    agents = list_agents_for_run(db, run_id=run_id)
    assert "runner" in agents
    assert "NodeA" in agents
    assert "Compose" in agents

    for agent in agents:
        thread = load_thread(db, run_id=run_id, agent_name=agent)
        assert [m.idx for m in thread] == list(range(len(thread))), f"Non-contiguous idx for {agent}"


def test_phase7_crash_resume_continues_idx_and_preserves_threads():
    """Simulate a crash after NodeB and resume — checkpoints idx continues, threads survive."""
    from maf.state.checkpoints import compute_state_sha256, get_latest_checkpoint, save_checkpoint
    from maf.state.threads import append_message, load_thread

    engine, db = _make_sqlite_session()

    with engine.begin() as conn:
        conn.exec_driver_sql(
            """
            CREATE TABLE run_checkpoints (
                id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                session_id TEXT NOT NULL,
                node_id TEXT NOT NULL,
                state_hash TEXT NOT NULL,
                state_sha256 TEXT NOT NULL,
                idx INTEGER NOT NULL,
                state_json TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        conn.exec_driver_sql(
            "CREATE UNIQUE INDEX uq_run_checkpoints_run_idx ON run_checkpoints(run_id, idx);"
        )
        conn.exec_driver_sql(
            """
            CREATE TABLE agent_messages (
                id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                agent_name TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NULL,
                content_json TEXT NULL,
                tool_name TEXT NULL,
                tool_call_id TEXT NULL,
                idx INTEGER NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """
        )

    run_id = "run-crash-1"
    session_id = "sess-crash-1"

    # --- Phase 1: partial run (NodeA → NodeB), then "crash" ---
    state_a = {"run_id": run_id, "notes": ["a"]}
    state_b = {"run_id": run_id, "notes": ["a", "b"]}

    c_a = save_checkpoint(db, run_id=run_id, session_id=session_id, node_id="NodeA", state=state_a)
    assert c_a.idx == 0

    # Log a thread message during NodeA.
    m0 = append_message(db, run_id=run_id, agent_name="runner", role="system", content="run_started")
    assert m0.idx == 0

    c_b = save_checkpoint(db, run_id=run_id, session_id=session_id, node_id="NodeB", state=state_b)
    assert c_b.idx == 1

    # "Crash" happens here — no more work.

    # --- Phase 2: resume ---
    latest = get_latest_checkpoint(db, run_id=run_id)
    assert latest is not None
    assert latest.node_id == "NodeB"
    assert latest.idx == 1

    # Prior thread messages survive the "crash".
    thread_before = load_thread(db, run_id=run_id, agent_name="runner")
    assert len(thread_before) == 1
    assert thread_before[0].content == "run_started"

    # Simulate resumed execution: DDA_Prepare checkpoint gets idx=2, not 0.
    state_dda = {"run_id": run_id, "notes": ["a", "b", "dda"]}
    c_dda = save_checkpoint(db, run_id=run_id, session_id=session_id, node_id="DDA_Prepare", state=state_dda)
    assert c_dda.idx == 2

    # Append a resume thread message.
    m1 = append_message(
        db, run_id=run_id, agent_name="runner", role="system",
        content="resumed_from_checkpoint",
        content_json={"latest_node_id": "NodeB", "latest_idx": 1},
    )
    assert m1.idx == 1  # Continues from prior idx for same agent.

    # Latest checkpoint now points to DDA_Prepare.
    latest2 = get_latest_checkpoint(db, run_id=run_id)
    assert latest2 is not None
    assert latest2.node_id == "DDA_Prepare"
    assert latest2.idx == 2

    # Total checkpoints: 3 rows (no duplicates).
    row_count = db.execute(
        sa.text("SELECT COUNT(*) AS c FROM run_checkpoints WHERE run_id = :r"),
        {"r": run_id},
    ).mappings().first()["c"]
    assert int(row_count) == 3


def test_phase7_thread_audit_multi_agent():
    """Multiple agents each get an ordered thread; list_agents_for_run discovers all of them."""
    from maf.state.threads import append_message, load_thread, list_agents_for_run

    engine, db = _make_sqlite_session()

    with engine.begin() as conn:
        conn.exec_driver_sql(
            """
            CREATE TABLE agent_messages (
                id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                agent_name TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NULL,
                content_json TEXT NULL,
                tool_name TEXT NULL,
                tool_call_id TEXT NULL,
                idx INTEGER NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """
        )

    run_id = "run-audit-1"

    # --- Populate messages for 3 agents ---
    agents_data = {
        "SystemAnalystAgent": [
            ("system", "You are a system analyst."),
            ("user", "Analyze the brief."),
            ("assistant", "Here is my analysis."),
        ],
        "BusinessAnalystAgent": [
            ("system", "You are a business analyst."),
            ("user", "Write user stories."),
        ],
        "ValidatorAgent": [
            ("system", "You are a validator."),
            ("user", "Validate stories."),
            ("assistant", "Pass."),
            ("assistant", "Final score."),
        ],
    }

    for agent_name, messages in agents_data.items():
        for role, content in messages:
            append_message(db, run_id=run_id, agent_name=agent_name, role=role, content=content)

    # --- list_agents_for_run discovers all agents (alphabetically) ---
    agents = list_agents_for_run(db, run_id=run_id)
    assert agents == ["BusinessAnalystAgent", "SystemAnalystAgent", "ValidatorAgent"]

    # --- Each agent thread is ordered by idx and complete ---
    for agent_name, messages in agents_data.items():
        thread = load_thread(db, run_id=run_id, agent_name=agent_name)
        assert len(thread) == len(messages), f"{agent_name}: expected {len(messages)} messages, got {len(thread)}"
        assert [m.idx for m in thread] == list(range(len(messages))), f"{agent_name}: idx not monotonic"
        assert [m.role for m in thread] == [r for r, _ in messages], f"{agent_name}: roles mismatch"
        assert [m.content for m in thread] == [c for _, c in messages], f"{agent_name}: content mismatch"

    # --- Threads for different runs are isolated ---
    other = load_thread(db, run_id="run-other", agent_name="SystemAnalystAgent")
    assert other == []

    other_agents = list_agents_for_run(db, run_id="run-other")
    assert other_agents == []


def test_phase7_runner_emits_step_failed_and_preserves_last_checkpoint_on_exception():
    from maf.runner import run_with_maf
    from maf.state.checkpoints import get_latest_checkpoint

    engine, db = _make_sqlite_session()
    _create_phase7_tables(engine)

    run_id = "run-phase7-fail-1"
    session_id = "sess-phase7-fail-1"

    events: list[tuple[str, dict]] = []

    async def _capture_run_event(*, session_id: str, type: str, data: dict):
        events.append((type, dict(data)))
        return None

    async def _noop_async(*_a, **_k):
        return None

    def _boom(_state):
        raise RuntimeError("boom")

    settings = type("S", (), {"MAF_MAX_ITERS": 2, "MAF_MIN_QUALITY_DELTA": 0.05, "MAF_RAG_K": 1})()

    with patch("maf.runner._ensure_session_and_run_exist", lambda *_a, **_k: None), patch(
        "maf.runner.emit_run_event", _capture_run_event
    ), patch("maf.trace.emit.emit_run_event", _capture_run_event), patch(
        "maf.runner.emit_step_started", _noop_async
    ), patch("maf.runner.emit_step_completed", _noop_async), patch(
        "maf.runner._emit_guard_decision", _noop_async
    ), patch("maf.runner.emit_trace", _noop_async), patch("maf.runner.node_a", _boom):
        try:
            asyncio.run(
                run_with_maf(
                    run_id=run_id,
                    session_id=session_id,
                    brief={"title": "t", "scope": "s"},
                    settings=settings,
                    db=db,
                )
            )
            assert False, "Expected run_with_maf to raise"
        except RuntimeError as exc:
            assert str(exc) == "boom"

    # No checkpoint should be created when the first step fails.
    assert get_latest_checkpoint(db, run_id=run_id) is None

    event_types = [t for (t, _d) in events]
    assert "step_failed" in event_types
    assert "run_failed" in event_types
