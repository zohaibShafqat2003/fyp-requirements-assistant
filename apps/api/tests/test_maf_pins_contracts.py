"""Regression tests for MAF pinned-version contracts.

Goal: allow workflow RunState to start with empty pins, while keeping exported
manifests strict.
"""

import pytest


def test_runstate_allows_empty_pins():
    from maf.state.contracts import RunState

    state = RunState(run_id="run-123", session_id="sess-abc")
    assert state.pins.rag_manifest_hash is None
    assert state.pins.workflow_version is None
    assert state.pins.prompts_version is None
    assert state.pins.rules_version is None


def test_pins_frozen_requires_all_fields():
    from maf.state.contracts import PinnedVersionsFrozen

    with pytest.raises(Exception):
        PinnedVersionsFrozen()  # missing required fields

    pins = PinnedVersionsFrozen(
        rag_manifest_hash="a" * 64,
        workflow_version="b" * 64,
        prompts_version="c" * 64,
        rules_version="d" * 64,
    )
    assert pins.workflow_version == "b" * 64
