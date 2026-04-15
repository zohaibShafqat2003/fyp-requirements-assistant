from __future__ import annotations

from maf.state.debug_models import make_node_debug_envelope


def test_make_node_debug_envelope_started_shape():
    env = make_node_debug_envelope(
        run_id="run-1",
        node_id="Business_Analyze",
        event_type="node_started",
        input_summary={"stories": 10},
        rag_refs={"count": 8},
    )

    assert env["run_id"] == "run-1"
    assert env["node_id"] == "Business_Analyze"
    assert env["event_type"] == "node_started"
    assert env["status"] == "running"
    assert env["input_summary"]["stories"] == 10
    assert isinstance(env["validation_status"], dict)


def test_make_node_debug_envelope_completed_and_failed():
    completed = make_node_debug_envelope(
        run_id="run-2",
        node_id="Validate",
        event_type="node_completed",
        checkpoint_idx=9,
        state_fields_changed=["quality_report", "routing"],
    )
    failed = make_node_debug_envelope(
        run_id="run-3",
        node_id="Gap_Apply",
        event_type="node_failed",
        error_code="RuntimeError",
        error_message="boom",
    )

    assert completed["status"] == "completed"
    assert completed["checkpoint_idx"] == 9
    assert completed["state_fields_changed"] == ["quality_report", "routing"]

    assert failed["status"] == "failed"
    assert failed["error_code"] == "RuntimeError"
    assert failed["error_message"] == "boom"
