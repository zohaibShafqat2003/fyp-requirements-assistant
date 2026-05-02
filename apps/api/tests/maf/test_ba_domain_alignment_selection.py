import asyncio
from unittest.mock import patch

from maf.runner import (
    _ba_domain_contamination_report,
    _ba_should_prefer_af_for_domain_alignment,
    run_with_maf,
)
from maf.state.checkpoints import CheckpointRecord, compute_state_sha256


def test_finance_domain_contamination_detects_hospital_terms():
    stories = [
        {
            "id": "s1",
            "title": "Branch Teller Register Patient Admission",
            "persona": "Branch Teller",
            "story": "As a Branch Teller, I want to register patient admission.",
            "flow": ["Capture patient demographics.", "Create admission record."],
            "ac": ["Admission is blocked until demographics are validated."],
        }
    ]

    report = _ba_domain_contamination_report(stories, "finance")

    assert report["summary"]["issue_count"] == 1
    assert "patient admission" in report["issues"][0]["matched_phrases"]


def test_finance_domain_contamination_allows_clean_banking_story():
    stories = [
        {
            "id": "s1",
            "title": "Branch Teller Process Cash Deposit",
            "persona": "Branch Teller",
            "story": "As a Branch Teller, I want to process cash deposits so that customer account balances are updated.",
            "flow": ["Open deposit form.", "Validate account.", "Post deposit."],
            "ac": ["Deposit updates ledger with timestamp."],
        }
    ]

    report = _ba_domain_contamination_report(stories, "finance")

    assert report["summary"]["issue_count"] == 0


def test_domain_alignment_prefers_af_when_native_contaminated_and_af_valid():
    prefer, decision = _ba_should_prefer_af_for_domain_alignment(
        domain_id="finance",
        af_schema_valid=True,
        af_story_count=66,
        native_story_count=16,
        af_score=0.9193,
        native_score=0.9745,
        native_contamination_count=6,
        af_contamination_count=0,
        hard_errors=["ac_diversity_below_native", "story_specificity_below_native"],
    )

    assert prefer is True
    assert decision["override_applied"] is True
    assert decision["reason"] == "native_domain_contaminated_af_valid"


def test_domain_alignment_does_not_prefer_af_with_governance_failure():
    prefer, decision = _ba_should_prefer_af_for_domain_alignment(
        domain_id="finance",
        af_schema_valid=True,
        af_story_count=66,
        native_story_count=16,
        af_score=0.91,
        native_score=0.97,
        native_contamination_count=5,
        af_contamination_count=0,
        hard_errors=["governance_violation_detected"],
    )

    assert prefer is False
    assert str(decision["reason"]).startswith("af_blocking_errors")


def test_domain_alignment_still_prefers_af_when_only_coverage_blocker_present():
    prefer, decision = _ba_should_prefer_af_for_domain_alignment(
        domain_id="finance",
        af_schema_valid=True,
        af_story_count=61,
        native_story_count=16,
        af_score=0.9039,
        native_score=0.9745,
        native_contamination_count=5,
        af_contamination_count=1,
        hard_errors=["coverage_below_threshold", "coverage_below_native"],
    )

    assert prefer is True
    assert decision["override_applied"] is True
    assert decision["reason"] == "native_domain_contaminated_af_valid"


def test_domain_alignment_does_not_apply_to_hospital():
    prefer, decision = _ba_should_prefer_af_for_domain_alignment(
        domain_id="hospital",
        af_schema_valid=True,
        af_story_count=60,
        native_story_count=40,
        af_score=0.90,
        native_score=0.95,
        native_contamination_count=5,
        af_contamination_count=0,
        hard_errors=[],
    )

    assert prefer is False
    assert decision["reason"] == "domain_not_enabled"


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
        "domain_pack": {"domain": "Finance", "domain_id": "finance", "ontology_ref": "finance-v1"},
        "agent_kit": {
            "domain_pack": {"domain": "Finance"},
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
        "domain": "finance",
        "main_goals": ["Deliver banking requirements"],
        "key_personas": ["Branch Teller", "Credit Officer"],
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
            "id": "n-1",
            "journey": "core",
            "persona": "Branch Teller",
            "title": "Branch Teller Register Patient Admission",
            "story": "As a Branch Teller, I want to register patient admission so that intake is complete.",
            "objective": "Register admission",
            "flow": ["Capture patient demographics.", "Create patient admission record.", "Confirm registration."],
            "ac": ["Admission requires demographics.", "Admission status is stored.", "Audit record is created."],
            "tags": ["operations"],
            "links": {},
            "linked_nfr_ids": [],
        }
    ]


async def _fake_af_run_node(node_id: str, **kwargs):
    _ = node_id, kwargs
    return {
        "mode": "active",
        "ok": True,
        "output": {
            "stories": [
                {
                    "id": "af-1",
                    "journey": "core",
                    "persona": "Branch Teller",
                    "title": "Branch Teller Process Cash Deposit",
                    "story": "As a Branch Teller, I want to process a deposit so that account balances are updated.",
                    "objective": "Process deposit",
                    "flow": ["Open deposit form.", "Validate account.", "Post deposit."],
                    "ac": ["Ledger is updated.", "Transaction is timestamped.", "Receipt is generated."],
                    "tags": ["deposit", "ledger"],
                    "links": {},
                    "linked_nfr_ids": [],
                }
            ],
            "derived_nfrs": [],
            "af_status": {"quality_passed": True},
        },
        "parse_errors": [],
    }


async def _fake_af_run_node_with_role_blocker(node_id: str, **kwargs):
    _ = node_id, kwargs
    return {
        "mode": "active",
        "ok": True,
        "output": {
            "stories": [
                {
                    "id": "af-1",
                    "journey": "core",
                    "persona": "Auditor",
                    "title": "Auditor Process Cash Deposit",
                    "story": "As a Auditor, I want to process a deposit so that account balances are updated.",
                    "objective": "Process deposit",
                    "flow": ["Open deposit form.", "Validate account.", "Post deposit."],
                    "ac": ["Only users with the Loan Officer role can post deposit."],
                    "tags": ["deposit", "ledger"],
                    "links": {},
                    "linked_nfr_ids": [],
                }
            ],
            "derived_nfrs": [],
            "af_status": {"quality_passed": True},
        },
        "parse_errors": [],
    }


async def _fake_validator_agent(*, db, session_id: str, run_id: str, node_id: str, stories, domain, ontology_ref, rag_hits=None, rag_manifest_hash=None):
    _ = db, session_id, run_id, node_id, stories, domain, ontology_ref, rag_hits, rag_manifest_hash
    return (
        {
            "story_scores": [],
            "global_summary": {
                "avg_invest": 4.8,
                "avg_iso": 4.0,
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
        "tasks": [{"id": "task-1", "title": "Do thing", "category": "API"}],
        "non_functional_plan": [],
    }


async def _fake_compose_bundle(*, db, session_id: str, run_id: str, node_id: str, state: dict):
    _ = db, session_id, run_id, node_id, state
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


def test_runner_domain_alignment_override_sets_af_source_and_persists_reports():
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

    class _S:
        MAF_MIN_QUALITY_DELTA = 0.01

    with patch("maf.runner.SessionLocal", lambda: _FakeSession()), patch(
        "maf.runner.get_latest_checkpoint", store.get_latest
    ), patch("maf.runner.save_checkpoint", store.save), patch(
        "maf.runner.tool_dda_prepare", _fake_dda
    ), patch("maf.runner.tool_rag_search", _fake_rag), patch(
        "maf.runner.run_system_analyst_agent", _fake_system_agent
    ), patch("maf.runner.run_business_analyst_agent", _fake_business_agent), patch(
        "maf.runner._af_run_node", _fake_af_run_node
    ), patch("maf.runner._ba_select_winner_with_tolerance", lambda **kwargs: "native"), patch(
        "maf.runner.run_validator_agent", _fake_validator_agent
    ), patch("maf.runner.run_uiux_agent", _fake_uiux_agent), patch(
        "maf.runner.run_leaddev_agent", _fake_leaddev_agent
    ), patch("maf.runner.tool_compose_bundle", _fake_compose_bundle):
        result = asyncio.run(
            run_with_maf(
                run_id="run-domain-align",
                session_id="sess-domain-align",
                brief={"roles": ["Branch Teller", "Credit Officer"]},
                settings=_S(),
            )
        )

    assert result.ok is True
    fs = result.final_state or {}
    assert fs.get("ba_source") == "llm"
    assert fs.get("ba_selection_reason") == "af_selected_domain_alignment_override"
    assert isinstance(fs.get("ba_domain_alignment_decision"), dict)
    assert bool((fs.get("ba_domain_alignment_decision") or {}).get("override_applied")) is True
    assert isinstance(fs.get("ba_native_domain_contamination_report"), dict)
    assert isinstance(fs.get("ba_af_domain_contamination_report"), dict)
    assert isinstance(fs.get("ba_ecommerce_role_repair_summary"), dict)
    assert isinstance(fs.get("ba_ecommerce_journey_remap_summary"), dict)
    assert isinstance(fs.get("ba_persona_coverage_report"), dict)
    assert isinstance(fs.get("ba_actor_mismatch_report"), dict)


def test_runner_skips_domain_override_when_af_role_blockers_present():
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

    class _S:
        MAF_MIN_QUALITY_DELTA = 0.01

    with patch("maf.runner.SessionLocal", lambda: _FakeSession()), patch(
        "maf.runner.get_latest_checkpoint", store.get_latest
    ), patch("maf.runner.save_checkpoint", store.save), patch(
        "maf.runner.tool_dda_prepare", _fake_dda
    ), patch("maf.runner.tool_rag_search", _fake_rag), patch(
        "maf.runner.run_system_analyst_agent", _fake_system_agent
    ), patch("maf.runner.run_business_analyst_agent", _fake_business_agent), patch(
        "maf.runner._af_run_node", _fake_af_run_node_with_role_blocker
    ), patch("maf.runner.run_validator_agent", _fake_validator_agent), patch(
        "maf.runner.run_uiux_agent", _fake_uiux_agent
    ), patch("maf.runner.run_leaddev_agent", _fake_leaddev_agent), patch(
        "maf.runner.tool_compose_bundle", _fake_compose_bundle
    ):
        result = asyncio.run(
            run_with_maf(
                run_id="run-domain-align-af-role-blocked",
                session_id="sess-domain-align-af-role-blocked",
                brief={"roles": ["Branch Teller", "Credit Officer"]},
                settings=_S(),
            )
        )

    assert result.ok is True
    fs = result.final_state or {}
    assert fs.get("ba_source") == "native_fallback"
    assert fs.get("ba_selection_reason") == "af_rejected_role_governance_failed"
    assert fs.get("ba_fallback_reason") == "af_role_governance_failed"
    assert str((fs.get("ba_domain_alignment_decision") or {}).get("reason")) == "af_role_governance_blockers_present"
    assert int(((fs.get("ba_af_role_audit") or {}).get("summary") or {}).get("blocking_issue_count") or 0) > 0
    assert isinstance(fs.get("ba_persona_coverage_report"), dict)
