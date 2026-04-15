import asyncio
from unittest.mock import patch


def _mk_state():
    from maf.state.contracts import RunState

    return RunState(
        run_id="run-8",
        session_id="sess-8",
        brief={"title": "T", "scope": "S"},
        domain_pack={"domain": "Hospital", "ontology_ref": "hospital-v1"},
    )


async def _noop_trace(*_a, **_k):
    return None


def test_phase8_inject_rag_pins_and_stores_by_step():
    from maf.providers.rag_provider import inject_rag

    calls = []

    async def fake_rag_search(**kwargs):
        calls.append(kwargs)
        return {
            "hits": [
                {"id": "b", "score": 0.9, "source": "s", "journey": "opd_consultation", "persona": "Nurse"},
                {"id": "a", "score": 0.9, "source": "s", "journey": "opd_consultation", "persona": "Doctor"},
                {"id": "c", "score": 0.2, "source": "s"},
            ],
            "pins": {"rag_manifest_hash": "a" * 64},
        }

    settings = type(
        "S",
        (),
        {"MAF_RAG_MODE": "per_step", "MAF_RAG_K": 10, "MAF_RAG_MIN_SCORE": 0.0, "MAF_RAG_QUERY_CAP": 800},
    )()

    state = _mk_state()

    with patch("maf.providers.rag_provider.emit_trace", _noop_trace):
        out = asyncio.run(
            inject_rag(
                db=None,
                session_id=state.session_id,
                run_id=state.run_id,
                state=state,
                node_id="System_Analyze",
                domain_id="hospital",
                settings=settings,
                rag_search_fn=fake_rag_search,
            )
        )

    assert out.pins.rag_manifest_hash == "a" * 64
    assert out.rag_hits is not None
    assert [h.id for h in out.rag_hits.hits] == ["a", "b", "c"]  # stable ordering
    by_id = {h.id: h for h in out.rag_hits.hits}
    assert by_id["a"].journey == "opd_consultation"
    assert by_id["a"].persona == "Doctor"
    assert by_id["b"].journey == "opd_consultation"
    assert by_id["b"].persona == "Nurse"
    assert "System_Analyze" in out.rag_by_step
    assert out.rag_by_step["System_Analyze"].query == out.rag_hits.query
    assert len(calls) == 1


def test_phase8_inject_rag_reuses_existing_without_rerun():
    from maf.providers.rag_provider import inject_rag

    calls = []

    async def fake_rag_search(**kwargs):
        calls.append(kwargs)
        return {"hits": [{"id": "x", "score": 0.7, "source": "s"}], "pins": {"rag_manifest_hash": "a" * 64}}

    settings = type("S", (), {"MAF_RAG_MODE": "per_step", "MAF_RAG_K": 3, "MAF_RAG_MIN_SCORE": 0.0})()

    state = _mk_state()

    with patch("maf.providers.rag_provider.emit_trace", _noop_trace):
        out1 = asyncio.run(
            inject_rag(
                db=None,
                session_id=state.session_id,
                run_id=state.run_id,
                state=state,
                node_id="System_Analyze",
                domain_id="hospital",
                settings=settings,
                rag_search_fn=fake_rag_search,
            )
        )
        out2 = asyncio.run(
            inject_rag(
                db=None,
                session_id=state.session_id,
                run_id=state.run_id,
                state=out1,
                node_id="System_Analyze",
                domain_id="hospital",
                settings=settings,
                rag_search_fn=fake_rag_search,
            )
        )

    assert out2.rag_hits is not None
    assert [h.id for h in out2.rag_hits.hits] == ["x"]
    assert len(calls) == 1


def test_phase8_inject_rag_per_phase_shares_across_agents():
    from maf.providers.rag_provider import inject_rag

    calls = []

    async def fake_rag_search(**kwargs):
        calls.append(kwargs)
        return {"hits": [{"id": "x", "score": 0.7, "source": "s"}], "pins": {"rag_manifest_hash": "a" * 64}}

    settings = type("S", (), {"MAF_RAG_MODE": "per_phase", "MAF_RAG_K": 3, "MAF_RAG_MIN_SCORE": 0.0})()

    state = _mk_state()

    with patch("maf.providers.rag_provider.emit_trace", _noop_trace):
        out1 = asyncio.run(
            inject_rag(
                db=None,
                session_id=state.session_id,
                run_id=state.run_id,
                state=state,
                node_id="System_Analyze",
                domain_id="hospital",
                settings=settings,
                rag_search_fn=fake_rag_search,
            )
        )
        out2 = asyncio.run(
            inject_rag(
                db=None,
                session_id=state.session_id,
                run_id=state.run_id,
                state=out1,
                node_id="Business_Analyze",
                domain_id="hospital",
                settings=settings,
                rag_search_fn=fake_rag_search,
            )
        )

    assert "phase:core_agents" in out2.rag_by_step
    assert len(calls) == 1


def test_phase8_inject_rag_manifest_mismatch_raises():
    from maf.providers.rag_provider import inject_rag

    async def fake_rag_search(**kwargs):
        return {"hits": [], "pins": {"rag_manifest_hash": "a" * 64}}

    settings = type("S", (), {"MAF_RAG_MODE": "per_step", "MAF_RAG_K": 3, "MAF_RAG_MIN_SCORE": 0.0})()

    state = _mk_state()
    state = state.model_copy(update={"pins": state.pins.model_copy(update={"rag_manifest_hash": "b" * 64})})

    with patch("maf.providers.rag_provider.emit_trace", _noop_trace):
        try:
            asyncio.run(
                inject_rag(
                    db=None,
                    session_id=state.session_id,
                    run_id=state.run_id,
                    state=state,
                    node_id="System_Analyze",
                    domain_id="hospital",
                    settings=settings,
                    rag_search_fn=fake_rag_search,
                )
            )
            assert False, "Expected manifest mismatch to raise"
        except RuntimeError as e:
            assert "manifest hash mismatch" in str(e).lower()


def test_phase8_inject_rag_unsupported_domain_skips_and_warns():
    from maf.providers.rag_provider import inject_rag

    async def fake_rag_search(**_kwargs):
        raise RuntimeError("Unsupported domain 'school'. Canonical domains: ['ecommerce', 'finance', 'hospital']")

    settings = type("S", (), {"MAF_RAG_MODE": "per_step", "MAF_RAG_K": 3, "MAF_RAG_MIN_SCORE": 0.0})()

    state = _mk_state()

    with patch("maf.providers.rag_provider.emit_trace", _noop_trace):
        out = asyncio.run(
            inject_rag(
                db=None,
                session_id=state.session_id,
                run_id=state.run_id,
                state=state,
                node_id="System_Analyze",
                domain_id="school",
                settings=settings,
                rag_search_fn=fake_rag_search,
            )
        )

    assert out.rag_hits is not None
    assert out.rag_hits.hits == []
    assert "System_Analyze" in out.rag_by_step
    assert any("RAG skipped at node=System_Analyze" in w for w in out.run_warnings)


def test_phase8_inject_rag_domain_index_missing_skips_and_warns():
    from maf.providers.rag_provider import inject_rag

    async def fake_rag_search(**_kwargs):
        raise ValueError("RAG index for domain 'finance' is not available in loaded glossary domains ['hospital']")

    settings = type("S", (), {"MAF_RAG_MODE": "per_step", "MAF_RAG_K": 3, "MAF_RAG_MIN_SCORE": 0.0})()

    state = _mk_state()

    with patch("maf.providers.rag_provider.emit_trace", _noop_trace):
        out = asyncio.run(
            inject_rag(
                db=None,
                session_id=state.session_id,
                run_id=state.run_id,
                state=state,
                node_id="System_Analyze",
                domain_id="finance",
                settings=settings,
                rag_search_fn=fake_rag_search,
            )
        )

    assert out.rag_hits is not None
    assert out.rag_hits.hits == []
    assert "System_Analyze" in out.rag_by_step
    assert any("RAG skipped at node=System_Analyze" in w for w in out.run_warnings)


def test_phase8_runner_injects_rag_before_agent_steps():
    from maf.runner import run_with_maf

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

    rag_calls: list[str] = []

    async def _fake_dda(*, db, session_id: str, run_id: str, node_id: str, brief: dict, role_state=None):
        return {"domain_pack": {"domain": "Hospital", "ontology_ref": "hospital-v1"}, "agent_kit": {}}

    async def _fake_rag(*, db, session_id: str, run_id: str, node_id: str, domain: str, query: str, k: int, pinned_manifest_hash=None):
        rag_calls.append(str(node_id))
        return {"hits": [{"id": "chunk-1", "score": 0.9, "source": "s"}], "pins": {"rag_manifest_hash": "a" * 64}}

    async def _fake_system(**_k):
        return {"domain": "Hospital", "core_journeys": ["core"], "rag_hit_ids": ["chunk-1"], "version": 1}

    async def _fake_business(**_k):
        return []

    async def _fake_uiux(**_k):
        return {
            "information_architecture": {"sections": [], "navigation": []},
            "screens": [],
            "design_tokens": {"colors": [], "typography": [], "spacing": []},
            "ui_acceptance_criteria": {},
            "risks": [],
        }

    async def _fake_leaddev(**_k):
        return {"architecture_notes": [], "api_endpoints": [], "data_models": [], "tasks": [], "non_functional_plan": []}

    async def _fake_validator(**_k):
        return (
            {"story_scores": [], "global_summary": {"avg_invest": 6.0, "avg_iso": 5.0, "status": "pass", "thresholds_met": True, "total_stories": 0}, "ambiguity_findings": [], "recommendations": []},
            {"dedupe": {"merges": [], "clusters": []}, "coverage": {"summary": {}, "gaps": []}},
        )

    async def _fake_compose(**_k):
        return {"artifacts": []}

    async def _noop_async(*_a, **_k):
        return None

    settings = type("S", (), {"MAF_RAG_MODE": "per_step", "MAF_RAG_K": 1, "MAF_MAX_ITERS": 2, "MAF_MIN_QUALITY_DELTA": 0.05})()

    with patch("maf.runner.SessionLocal", lambda: _FakeSession()), patch(
        "maf.runner.get_latest_checkpoint", store.get_latest
    ), patch("maf.runner.save_checkpoint", store.save), patch(
        "maf.runner.tool_dda_prepare", _fake_dda
    ), patch("maf.runner.tool_rag_search", _fake_rag), patch(
        "maf.runner.emit_trace", _noop_async
    ), patch("maf.runner.emit_step_started", _noop_async), patch(
        "maf.runner.emit_step_completed", _noop_async
    ), patch("maf.runner.emit_run_event", _noop_async), patch(
        "maf.runner._emit_guard_decision", _noop_async
    ), patch("maf.runner._ensure_session_and_run_exist", lambda *_a, **_k: None), patch(
        "maf.runner.run_system_analyst_agent", _fake_system
    ), patch("maf.runner.run_business_analyst_agent", _fake_business), patch(
        "maf.runner.run_uiux_agent", _fake_uiux
    ), patch("maf.runner.run_leaddev_agent", _fake_leaddev), patch(
        "maf.runner.run_validator_agent", _fake_validator
    ), patch("maf.runner.tool_compose_bundle", _fake_compose):
        result = asyncio.run(run_with_maf(run_id="run-8", session_id="sess-8", brief={}, settings=settings))

    assert result.ok is True
    # RAG injection happens before these agent steps.
    assert rag_calls[:5] == [
        "System_Analyze",
        "Business_Analyze",
        "UIUX_Design",
        "LeadDev_Plan",
        "Validate",
    ]
