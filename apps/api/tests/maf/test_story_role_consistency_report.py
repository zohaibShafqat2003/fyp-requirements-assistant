import asyncio
from unittest.mock import patch


from maf.runner import (
    _resolve_story_allowed_roles,
    build_story_role_consistency_report,
    run_with_maf,
)
from maf.state.checkpoints import CheckpointRecord, compute_state_sha256
from maf.state.contracts import RunState


def test_allowed_roles_resolution_precedence():
    state = RunState(
        run_id="r1",
        session_id="s1",
        brief={"roles": ["Brief Role"]},
        rich_roles=["Rich Role"],
        role_state={"requested_roles": [], "canonical_roles": ["Canonical Role"], "alias_map_used": {}, "source": "brief"},
    )
    assert _resolve_story_allowed_roles(state) == ["Canonical Role"]

    state2 = RunState(
        run_id="r2",
        session_id="s2",
        brief={"roles": ["Brief Role"]},
        rich_roles=["Rich Role"],
    )
    assert _resolve_story_allowed_roles(state2) == ["Rich Role"]

    state3 = RunState(
        run_id="r3",
        session_id="s3",
        brief={"roles": ["Brief Role"]},
    )
    assert _resolve_story_allowed_roles(state3) == ["Brief Role"]


def test_role_consistency_report_patient_actor_and_generic_terms():
    allowed = ["Patient", "Doctor", "Nurse", "Receptionist", "Hospital Admin"]
    stories = [
        {
            "id": "US-1",
            "persona": "Nurse",
            "title": "Nurse triages patient",
            "story": "As a Nurse, I want to triage patient cases so that care is prioritized.",
            "objective": "Triage",
            "flow": ["Patient logs into portal", "Nurse reviews chart"],
            "ac": ["Caregiver confirms triage result"],
            "tags": ["Admin panel"],
        },
        {
            "id": "US-2",
            "persona": "Doctor",
            "title": "Doctor reviews patient history",
            "story": "As a Doctor, I want patient context so that treatment is safer.",
            "objective": "Review",
            "flow": ["Doctor reviews patient history"],
            "ac": ["System shows patient timeline"],
            "tags": [],
        },
    ]
    report = build_story_role_consistency_report(stories, allowed)
    assert report["summary"]["status"] == "warn"
    assert report["summary"]["issue_count"] >= 1
    issue = report["issues"][0]
    assert issue["story_id"] == "US-1"
    assert "Patient" in issue["flow_actor_mismatches"]
    assert "Caregiver" in issue["non_canonical_role_mentions"]
    assert "Admin" not in issue["non_canonical_role_mentions"]  # from "Admin panel" when Hospital Admin exists


def test_role_consistency_report_flags_persona_outside_allowed():
    stories = [
        {
            "id": "US-3",
            "persona": "Clerk",
            "title": "Clerk creates visit",
            "story": "As a Clerk, I want to create a visit so that staff can proceed.",
            "objective": "Create visit",
            "flow": ["Clerk enters patient demographics"],
            "ac": ["Visit is created"],
            "tags": [],
        }
    ]
    report = build_story_role_consistency_report(stories, ["Receptionist", "Patient"])
    assert report["summary"]["status"] == "warn"
    assert report["issues"][0]["persona_not_in_allowed_roles"] is True


class _MemStore:
    def __init__(self):
        self.latest_by_run = {}
        self.saved = []

    def get_latest(self, _db, *, run_id: str):
        return self.latest_by_run.get(run_id)

    def save(self, _db, *, run_id: str, session_id: str, node_id: str, state):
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


async def _fake_dda(*, db, session_id: str, run_id: str, node_id: str, brief: dict, role_state=None):
    _ = db, session_id, run_id, node_id, brief, role_state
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
    _ = db, session_id, run_id, node_id, domain, query, k, pinned_manifest_hash
    return {"hits": [], "pins": {"rag_manifest_hash": "a" * 64}, "counts": {"hits": 0}}


async def _fake_system_agent(*, db, session_id: str, run_id: str, node_id: str, brief, domain_pack, agent_kit, rag_hits, rag_manifest_hash):
    _ = db, session_id, run_id, node_id, brief, domain_pack, agent_kit, rag_hits, rag_manifest_hash
    return {
        "domain": "Hospital Management",
        "main_goals": ["Deliver core requirements"],
        "key_personas": ["Nurse", "Doctor", "Patient"],
        "core_journeys": ["core"],
        "risks": [],
        "assumptions": [],
        "rag_hit_ids": [],
        "rag_hit_titles": [],
        "rag_manifest_hash": "a" * 64,
        "version": 1,
    }


async def _fake_business_agent(*, db, session_id: str, run_id: str, node_id: str, context_pack, agent_kit, rag_hits=None, rag_manifest_hash=None):
    _ = db, session_id, run_id, node_id, context_pack, agent_kit, rag_hits, rag_manifest_hash
    return [
        {
            "id": "US-1",
            "journey": "core",
            "persona": "Nurse",
            "title": "Nurse triage",
            "story": "As a Nurse, I want to triage patients so that care is prioritized.",
            "objective": "triage",
            "flow": ["Patient logs into portal", "Nurse reviews history", "Nurse confirms triage"],
            "ac": ["Caregiver confirms triage result", "System stores triage", "Nurse can continue"],
            "tags": [],
            "links": {},
            "linked_nfr_ids": [],
        }
    ]


async def _fake_validator_agent(*, db, session_id: str, run_id: str, node_id: str, stories, domain, ontology_ref, rag_hits=None, rag_manifest_hash=None):
    _ = db, session_id, run_id, node_id, domain, ontology_ref, rag_hits, rag_manifest_hash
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
        {"dedupe": {"merges": [], "clusters": []}, "coverage": {"summary": {}, "gaps": []}},
    )


async def _fake_uiux_agent(*, db, session_id: str, run_id: str, node_id: str, stories, context_pack, domain_pack, rag_hits=None, rag_manifest_hash=None):
    _ = db, session_id, run_id, node_id, stories, context_pack, domain_pack, rag_hits, rag_manifest_hash
    return {
        "information_architecture": {"sections": [{"name": "Home", "purpose": "Entry"}], "navigation": ["Home"]},
        "screens": [{"name": "Home", "purpose": "Entry", "components": ["Header"]}],
        "design_tokens": {"colors": ["neutral"], "typography": ["base"], "spacing": ["sm"]},
        "ui_acceptance_criteria": {},
        "risks": [],
    }


async def _fake_leaddev_agent(*, db, session_id: str, run_id: str, node_id: str, stories, uiux_pack, context_pack, domain_pack, rag_hits=None, rag_manifest_hash=None):
    _ = db, session_id, run_id, node_id, stories, uiux_pack, context_pack, domain_pack, rag_hits, rag_manifest_hash
    return {
        "architecture_notes": [],
        "api_endpoints": [{"resource": "core", "method": "GET", "path": "/core"}],
        "data_models": [{"name": "Core", "key_fields": ["id"]}],
        "tasks": [{"id": "task_deadbeef", "title": "Do thing", "category": "API"}],
        "non_functional_plan": [],
    }


async def _fake_compose_bundle(*, db, session_id: str, run_id: str, node_id: str, state: dict):
    _ = db, session_id, run_id, node_id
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


def test_runner_persists_story_role_report_and_warn_only_continues():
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

    brief = {
        "roles": [
            "Patient",
            "Doctor",
            "Nurse",
            "Receptionist",
            "Lab Technician",
            "Pharmacist",
            "Billing Officer",
            "Hospital Admin",
        ]
    }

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
                run_id="run-role-consistency",
                session_id="sess-role-consistency",
                brief=brief,
                settings=type("S", (), {})(),
            )
        )

    assert result.ok is True
    assert result.latest_checkpoint_node_id == "Compose"
    report = result.final_state.get("story_role_consistency_report") or {}
    assert (report.get("summary") or {}).get("status") == "warn"
    assert int((report.get("summary") or {}).get("issue_count") or 0) >= 1
    assert any(
        str(w).startswith("story_role_consistency_warn:")
        for w in list(result.final_state.get("run_warnings") or [])
    )
    assert any(r.node_id == "UIUX_Design" for r in store.saved)
