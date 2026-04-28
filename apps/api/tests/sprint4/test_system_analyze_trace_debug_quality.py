from __future__ import annotations

import asyncio

from .test_system_analyze_runner_step13_merge import _run_step13_scenario


def test_sprint4_step15_system_analyze_trace_debug_envelope_is_diagnostic():
    sparse_af_context = {
        "domain": "hospital",
        "key_personas": ["Doctor"],
        "core_journeys": ["appointment_management"],
        "version": 1,
    }

    final_state, captured_events, captured_ba_context = asyncio.run(
        _run_step13_scenario(af_system_output=sparse_af_context)
    )

    system_started = [
        event
        for event in captured_events
        if event.get("type") == "maf.node_started"
        and (event.get("data") or {}).get("node_id") == "System_Analyze"
    ]
    assert system_started

    system_completed = [
        event
        for event in captured_events
        if event.get("type") == "maf.node_completed"
        and (event.get("data") or {}).get("node_id") == "System_Analyze"
    ]
    assert system_completed

    started_data = dict(system_started[-1].get("data") or {})
    completed_data = dict(system_completed[-1].get("data") or {})
    output_summary = dict(completed_data.get("output_summary") or {})

    # Debug should reveal what node input looked like at start.
    input_summary = dict(started_data.get("input_summary") or {})
    assert str(input_summary.get("domain") or "").strip()

    # Debug should reveal produced context shape and changed fields.
    assert output_summary.get("context_pack_domain") == "hospital"
    assert output_summary.get("main_goals_count", 0) >= 1
    assert output_summary.get("key_personas_count", 0) >= 2
    assert output_summary.get("core_journeys_count", 0) >= 1

    changed = set(completed_data.get("state_fields_changed") or [])
    assert "context_pack" in changed

    # Downstream BA should receive the repaired context, proving useful continuation quality.
    ba_context = dict(captured_ba_context.get("value") or {})
    assert len(ba_context.get("main_goals") or []) >= 1
    assert len(ba_context.get("risks") or []) >= 1
    assert len(ba_context.get("assumptions") or []) >= 1
    assert (final_state.get("stories") or []), "Expected downstream BA stories in final state"
