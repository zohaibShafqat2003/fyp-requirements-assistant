from __future__ import annotations

import asyncio

from tests.sprint5c.test_ba_af_source_observability import _run_ba_scenario, _stories


def test_sprint5e_ba_af_grounding_and_trace_summaries_persisted():
    af_stories = _stories("af-s5e")
    for story in af_stories:
        story["evidence_ids"] = ["US-C2-3127", "US-C2-3063"]
        story["links"] = {"rag_hit_ids": ["US-C2-3127", "US-C2-3063"]}
        story["trace_hints"] = {
            "api_hints": ["/sample-api"],
            "entity_hints": ["AuditLog", "User"],
            "screen_hints": ["Sample Screen"],
            "nfr_hint_ids": [],
        }

    af_contract = {"stories": af_stories, "derived_nfrs": []}
    state = asyncio.run(_run_ba_scenario(af_mode="active", af_output=af_contract, af_ok=True))

    grounding = dict(state.get("ba_af_grounding_summary") or {})
    trace = dict(state.get("ba_af_trace_summary") or {})

    assert grounding
    assert trace
    assert int(grounding.get("stories_with_evidence") or 0) > 0
    assert float(grounding.get("avg_evidence_per_story") or 0.0) > 0.0
    assert int(trace.get("stories_with_api_hints") or 0) > 0
    assert int(trace.get("stories_with_entity_hints") or 0) > 0
    assert int(trace.get("stories_with_screen_hints") or 0) > 0


def test_sprint5e_runner_propagates_extended_af_summaries():
    af_stories = _stories("af-s5e-ext")
    af_contract = {
        "stories": af_stories,
        "derived_nfrs": [],
        "af_status": {
            "grounding_summary": {"stories_with_evidence": 2},
            "trace_summary": {"stories_with_api_hints": 2},
            "genericity_summary": {"total_stories": 2},
            "flow_coverage_summary": {"coverage_ratio": 1.0, "standalone_coverage_ratio": 1.0},
            "story_grammar_summary": {"grammar_repairs": 3},
            "story_semantic_repair_summary": {"actor_language_repairs": 2},
            "story_polish_summary": {"titles_repaired": 1},
            "ba_af_duplicate_summary": {"duplicates_found": 1, "duplicates_collapsed": 1, "duplicate_groups": []},
            "ba_af_flow_stability_summary": {"critical_required": [], "critical_missing": [], "critical_standalone": [], "normal_merged": []},
            "ba_af_semantic_repair_summary": {
                "story_repairs": 1,
                "objective_repairs": 1,
                "ac_repairs": 1,
                "business_value_repairs": 1,
                "grammar_repairs": 1,
            },
        },
    }
    state = asyncio.run(_run_ba_scenario(af_mode="active", af_output=af_contract, af_ok=True))
    af_status = dict(state.get("ba_af_status") or {})
    assert isinstance(af_status.get("flow_coverage_summary"), dict)
    assert isinstance(af_status.get("story_grammar_summary"), dict)
    assert isinstance(af_status.get("story_semantic_repair_summary"), dict)
    assert isinstance(af_status.get("story_polish_summary"), dict)
    assert isinstance(af_status.get("ba_af_duplicate_summary"), dict)
    assert isinstance(af_status.get("ba_af_flow_stability_summary"), dict)
    assert isinstance(af_status.get("ba_af_semantic_repair_summary"), dict)
    assert isinstance(state.get("ba_af_flow_coverage_summary"), dict)
    assert isinstance(state.get("ba_af_story_grammar_summary"), dict)
    assert isinstance(state.get("ba_af_story_semantic_repair_summary"), dict)
    assert isinstance(state.get("ba_af_story_polish_summary"), dict)
    assert isinstance(state.get("ba_af_duplicate_summary"), dict)
    assert isinstance(state.get("ba_af_flow_stability_summary"), dict)
    assert isinstance(state.get("ba_af_semantic_repair_summary"), dict)
