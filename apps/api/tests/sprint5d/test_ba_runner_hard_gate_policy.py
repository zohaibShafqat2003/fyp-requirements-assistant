from __future__ import annotations

import asyncio

import pytest

from maf.runner import (
    BA_FALLBACK_AF_QUALITY_GATE_FAILED,
    BA_SOURCE_LLM,
    BA_SOURCE_NATIVE_FALLBACK,
)
from tests.sprint5c.test_ba_af_source_observability import _run_ba_scenario, _stories


@pytest.fixture(autouse=True)
def _relax_leaddev_for_ba_gate_scenarios(monkeypatch: pytest.MonkeyPatch) -> None:
    """Full MAF runs in these tests use mocked LeadDev; strict gates would abort before BA asserts."""
    monkeypatch.setenv("MAF_STRICT_LEADDEV_GATES", "0")


def test_sprint5d_ac_diversity_is_soft_penalty_only():
    af_stories = _stories("af-soft-ac")
    repeated_ac = [
        "Action is recorded with actor ID, UTC timestamp, and correlation ID in audit log.",
        "Action is recorded with actor ID, UTC timestamp, and correlation ID in audit log.",
        "Action is recorded with actor ID, UTC timestamp, and correlation ID in audit log.",
    ]
    for story in af_stories:
        story["ac"] = list(repeated_ac)
        story["entities"] = ["AuditLog", "User", "ClinicalRecording"]
        story["trace_hints"] = {
            "api_hints": ["/clinical-recording"],
            "entity_hints": ["AuditLog", "User", "ClinicalRecording"],
            "screen_hints": ["Clinical Recording Screen"],
            "nfr_hint_ids": [],
        }
        story["links"] = {"rag_hit_ids": ["US-C2-3127", "US-C2-3391", "US-C3-4895"]}
        story["evidence_ids"] = ["US-C2-3127", "US-C2-3391", "US-C3-4895"]

    af_contract = {"stories": af_stories, "derived_nfrs": []}
    state = asyncio.run(_run_ba_scenario(af_mode="active", af_output=af_contract, af_ok=True))

    assert state.get("ba_source") == BA_SOURCE_LLM
    errors = list(state.get("ba_af_quality_errors") or [])
    assert "ac_diversity_below_threshold" in errors


def test_sprint5d_malformed_story_rate_is_soft_without_critical_gap():
    af_contract = {
        "stories": _stories("af-malformed-gate"),
        "derived_nfrs": [],
        "af_status": {
            "story_polish_summary": {
                "malformed_story_dropped_count": 1,
            }
        },
    }
    state = asyncio.run(_run_ba_scenario(af_mode="active", af_output=af_contract, af_ok=True))

    assert state.get("ba_source") == BA_SOURCE_LLM
    assert "malformed_story_rate_exceeded" not in list(state.get("ba_af_quality_errors") or [])


def test_sprint5d_malformed_story_rate_is_hard_gate_with_critical_gap():
    af_contract = {
        "stories": _stories("af-malformed-gate-critical-gap"),
        "derived_nfrs": [],
        "af_status": {
            "story_polish_summary": {
                "malformed_story_dropped_count": 2,
            },
            "ba_af_flow_stability_summary": {
                "critical_required": ["walk-in patient handling"],
                "critical_missing": ["walk-in patient handling"],
                "critical_standalone": [],
                "normal_merged": [],
            },
        },
    }
    state = asyncio.run(_run_ba_scenario(af_mode="active", af_output=af_contract, af_ok=True))

    assert state.get("ba_source") == BA_SOURCE_NATIVE_FALLBACK
    assert state.get("ba_fallback_reason") == BA_FALLBACK_AF_QUALITY_GATE_FAILED
    assert "malformed_story_rate_exceeded" in list(state.get("ba_af_quality_errors") or [])


def test_sprint5d_critical_flow_missing_is_hard_gate():
    af_contract = {
        "stories": _stories("af-critical-missing-gate"),
        "derived_nfrs": [],
        "af_status": {
            "ba_af_flow_stability_summary": {
                "critical_required": ["walk-in patient handling"],
                "critical_missing": ["walk-in patient handling"],
                "critical_standalone": [],
                "normal_merged": [],
            }
        },
    }
    state = asyncio.run(_run_ba_scenario(af_mode="active", af_output=af_contract, af_ok=True))

    assert state.get("ba_source") == BA_SOURCE_NATIVE_FALLBACK
    assert state.get("ba_fallback_reason") == BA_FALLBACK_AF_QUALITY_GATE_FAILED
    assert "critical_flow_missing" in list(state.get("ba_af_quality_errors") or [])


def test_sprint5d_nfr_leakage_is_hard_gate():
    af_contract = {
        "stories": _stories("af-nfr-leak-gate"),
        "derived_nfrs": [],
        "af_status": {
            "quality_signals": {
                "nfr_leak": 1,
            }
        },
    }
    state = asyncio.run(_run_ba_scenario(af_mode="active", af_output=af_contract, af_ok=True))

    assert state.get("ba_source") == BA_SOURCE_NATIVE_FALLBACK
    assert state.get("ba_fallback_reason") == BA_FALLBACK_AF_QUALITY_GATE_FAILED
    assert "nfr_leakage_detected" in list(state.get("ba_af_quality_errors") or [])
