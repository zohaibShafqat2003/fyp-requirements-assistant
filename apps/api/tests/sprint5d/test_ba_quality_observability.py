from __future__ import annotations

import asyncio

from tests.sprint5c.test_ba_af_source_observability import _run_ba_scenario


def _weak_af_stories() -> list[dict]:
    return [
        {
            "id": "af_weak_1",
            "title": "Doctor Records Clinical Notes",
            "story": "As a Doctor, I want to record notes, so that records exist.",
            "objective": "Basic objective",
            "journey": "clinical_recording",
            "persona": "Doctor",
            "ac": [
                "Data is displayed",
                "Data is displayed",
                "Data is displayed",
            ],
            "flow": ["Open encounter", "Save note"],
            "tags": ["clinical"],
        },
        {
            "id": "af_weak_2",
            "title": "Nurse Confirms Appointment Queue",
            "story": "As a Nurse, I want to confirm queue, so that queue works.",
            "objective": "Basic objective",
            "journey": "appointment_management",
            "persona": "Nurse",
            "ac": [
                "Data is displayed",
                "Data is displayed",
                "Data is displayed",
            ],
            "flow": ["Open queue", "Save queue"],
            "tags": ["appointment"],
        },
    ]


def _run_quality_failure_state() -> dict:
    af_contract = {"stories": _weak_af_stories(), "derived_nfrs": []}
    return asyncio.run(_run_ba_scenario(af_mode="active", af_output=af_contract, af_ok=True))


def test_sprint5d_ba_quality_compare_persisted():
    state = _run_quality_failure_state()

    compare = dict(state.get("ba_quality_compare") or {})
    breakdown = dict(state.get("ba_quality_breakdown") or {})
    errors = list(state.get("ba_af_quality_errors") or [])

    assert compare
    assert "native_score" in compare
    assert "af_score" in compare
    assert "delta" in compare
    assert "winner" in compare
    assert "threshold" in compare

    assert "native" in breakdown
    assert "af" in breakdown
    assert errors


def test_sprint5d_ba_quality_failure_reason_specific():
    state = _run_quality_failure_state()

    assert state.get("ba_source") == "af_fallback_to_native"
    assert state.get("ba_fallback_reason") == "af_quality_failed"
    assert len(list(state.get("ba_af_quality_errors") or [])) > 0


def test_sprint5d_ba_raw_preview_persisted():
    state = _run_quality_failure_state()

    af_preview = dict(state.get("ba_af_raw_preview") or {})
    native_preview = dict(state.get("ba_native_preview") or {})
    samples = list(state.get("ba_story_quality_samples") or [])

    assert "titles" in af_preview
    assert "first_story" in af_preview
    assert "titles" in native_preview
    assert "first_story" in native_preview
    assert samples


def test_sprint5d_ba_quality_log_output(caplog):
    with caplog.at_level("WARNING", logger="maf.runner"):
        _ = _run_quality_failure_state()

    logs = "\n".join(record.getMessage() for record in caplog.records)
    assert "[BA][MODE=ACTIVE][SOURCE=AF_FALLBACK_TO_NATIVE][REASON=AF_QUALITY_FAILED]" in logs
    assert "af_score=" in logs
    assert "native_score=" in logs
    assert "failed_checks=" in logs
    assert "hard_gate_errors=" in logs
    assert "critical_missing_flows=" in logs
    assert "malformed_story_rate=" in logs
    assert "nfr_leak_count=" in logs
    assert "flow_coherence_repaired=" in logs
    assert "flow_coherence_dropped=" in logs
    assert "diagnostic_checks=" in logs
    assert "failed_checks=ac_diversity_below_native" not in logs
