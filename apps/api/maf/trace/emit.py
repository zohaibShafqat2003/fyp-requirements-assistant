"""MAF Phase 3 - Minimal trace events.

Phase 3 requires minimal deterministic events:
- step_started
- step_completed

We emit via the existing SSE trace mechanism (`orchestrator.store.emit_run_event`).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Mapping

from orchestrator.store import emit_run_event


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


async def emit_step_started(
    *,
    session_id: str,
    run_id: str,
    step_name: str,
) -> None:
    await emit_run_event(
        session_id=session_id,
        type="step_started",
        data={
            "ts": _now_iso(),
            "run_id": run_id,
            "step_name": step_name,
        },
    )


async def emit_step_completed(
    *,
    session_id: str,
    run_id: str,
    step_name: str,
    state_sha256: str,
    extra: Mapping[str, Any] | None = None,
) -> None:
    data: dict[str, Any] = {
        "ts": _now_iso(),
        "run_id": run_id,
        "step_name": step_name,
        "state_sha256": state_sha256,
    }
    if extra:
        data.update(dict(extra))

    await emit_run_event(
        session_id=session_id,
        type="step_completed",
        data=data,
    )


async def emit_step_failed(
    *,
    session_id: str,
    run_id: str,
    step_name: str,
    error_type: str,
    error_message: str,
    extra: Mapping[str, Any] | None = None,
) -> None:
    data: dict[str, Any] = {
        "ts": _now_iso(),
        "run_id": run_id,
        "step_name": step_name,
        "error_type": error_type,
        "error_message": error_message,
    }
    if extra:
        data.update(dict(extra))

    await emit_run_event(
        session_id=session_id,
        type="step_failed",
        data=data,
    )


__all__ = ["emit_step_started", "emit_step_completed", "emit_step_failed"]
