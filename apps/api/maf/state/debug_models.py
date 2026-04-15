# -*- coding: utf-8 -*-
"""Sprint 1 debug envelope contracts.

Provides a single, reusable node-level debug event shape so the runner can
emit consistent started/completed/failed payloads across all workflow nodes.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class NodeValidationStatus(BaseModel):
    """Validation/guard status snapshot attached to a node event."""

    schema_parse_ok: bool | None = None
    json_normalization_ok: bool | None = None
    retry_count: int = 0
    patched_output: bool | None = None
    guardrail_warning: bool | None = None


class NodeDebugEnvelope(BaseModel):
    """Standard node debug envelope for Sprint 1 observability."""

    run_id: str
    node_id: str
    event_type: Literal["node_started", "node_completed", "node_failed"]
    checkpoint_idx: int | None = None
    started_at: str | None = None
    ended_at: str | None = None
    status: Literal["running", "completed", "failed"]
    input_summary: dict[str, Any] = Field(default_factory=dict)
    input_refs: dict[str, Any] = Field(default_factory=dict)
    rag_refs: dict[str, Any] = Field(default_factory=dict)
    output_summary: dict[str, Any] = Field(default_factory=dict)
    output_refs: dict[str, Any] = Field(default_factory=dict)
    state_fields_changed: list[str] = Field(default_factory=list)
    validation_status: NodeValidationStatus = Field(default_factory=NodeValidationStatus)
    error_code: str | None = None
    error_message: str | None = None
    retry_count: int = 0


def make_node_debug_envelope(
    *,
    run_id: str,
    node_id: str,
    event_type: Literal["node_started", "node_completed", "node_failed"],
    checkpoint_idx: int | None = None,
    started_at: str | None = None,
    ended_at: str | None = None,
    input_summary: dict[str, Any] | None = None,
    input_refs: dict[str, Any] | None = None,
    rag_refs: dict[str, Any] | None = None,
    output_summary: dict[str, Any] | None = None,
    output_refs: dict[str, Any] | None = None,
    state_fields_changed: list[str] | None = None,
    validation_status: NodeValidationStatus | None = None,
    error_code: str | None = None,
    error_message: str | None = None,
    retry_count: int = 0,
) -> dict[str, Any]:
    """Create a standard node envelope as a plain dict for tracing/SSE."""

    if event_type == "node_started":
        status = "running"
        started_at = started_at or _utc_now_iso()
    elif event_type == "node_completed":
        status = "completed"
        ended_at = ended_at or _utc_now_iso()
    else:
        status = "failed"
        ended_at = ended_at or _utc_now_iso()

    env = NodeDebugEnvelope(
        run_id=run_id,
        node_id=node_id,
        event_type=event_type,
        checkpoint_idx=checkpoint_idx,
        started_at=started_at,
        ended_at=ended_at,
        status=status,
        input_summary=input_summary or {},
        input_refs=input_refs or {},
        rag_refs=rag_refs or {},
        output_summary=output_summary or {},
        output_refs=output_refs or {},
        state_fields_changed=state_fields_changed or [],
        validation_status=validation_status or NodeValidationStatus(retry_count=retry_count),
        error_code=error_code,
        error_message=error_message,
        retry_count=retry_count,
    )
    return env.model_dump()


__all__ = [
    "NodeValidationStatus",
    "NodeDebugEnvelope",
    "make_node_debug_envelope",
]
