from __future__ import annotations

import asyncio
import datetime as dt
from enum import Enum
from typing import Any, Dict, Optional, List

from orchestrator.state import SrsBundleLite


class RunStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


# In-memory stores (MVP, single-process only)
RUN_STATUS: Dict[str, RunStatus] = {}
RUN_RESULTS: Dict[str, SrsBundleLite] = {}
RUN_ERRORS: Dict[str, str] = {}

# Per-run trace streams
TRACE_QUEUES: Dict[str, asyncio.Queue] = {}
TRACE_IDX: Dict[str, int] = {}


def init_run(session_id: str) -> None:
    """
    Initialize a run for a given session_id.
    For MVP, we treat session_id as run_id.
    """
    if session_id not in RUN_STATUS:
        RUN_STATUS[session_id] = RunStatus.PENDING
    if session_id not in TRACE_QUEUES:
        TRACE_QUEUES[session_id] = asyncio.Queue()
    if session_id not in TRACE_IDX:
        TRACE_IDX[session_id] = 0


def set_status(session_id: str, status: RunStatus) -> None:
    RUN_STATUS[session_id] = status


def get_status(session_id: str) -> Optional[RunStatus]:
    return RUN_STATUS.get(session_id)


def store_result(session_id: str, bundle: SrsBundleLite) -> None:
    RUN_RESULTS[session_id] = bundle


def get_result(session_id: str) -> Optional[SrsBundleLite]:
    return RUN_RESULTS.get(session_id)


def store_error(session_id: str, message: str) -> None:
    RUN_ERRORS[session_id] = message


def get_error(session_id: str) -> Optional[str]:
    return RUN_ERRORS.get(session_id)


def get_trace_queue(session_id: str) -> asyncio.Queue:
    """
    Return (and create if needed) the asyncio.Queue for trace events.
    """
    if session_id not in TRACE_QUEUES:
        TRACE_QUEUES[session_id] = asyncio.Queue()
    if session_id not in TRACE_IDX:
        TRACE_IDX[session_id] = 0
    return TRACE_QUEUES[session_id]


async def emit_trace(
    session_id: str,
    *,
    agent: str,
    type: str,
    data: Dict[str, Any],
) -> None:
    """
    Push a trace event onto the per-run queue.

    Event shape matches your existing TraceEvent schema:
    {
      "idx": int,
      "ts": ISO-8601,
      "agent": str,
      "type": str,
      "data": object
    }
    """
    queue = get_trace_queue(session_id)
    idx = TRACE_IDX.get(session_id, 0)

    event = {
        "idx": idx,
        "ts": dt.datetime.utcnow().isoformat() + "Z",
        "agent": agent,
        "type": type,
        "data": data,
    }

    TRACE_IDX[session_id] = idx + 1
    await queue.put(event)


async def emit_run_event(
    session_id: str,
    *,
    type: str,
    data: Optional[Dict[str, Any]] = None,
) -> None:
    """
    Convenience helper for run-level events like run_started/run_completed/run_failed.
    """
    await emit_trace(
        session_id,
        agent="Orchestrator",
        type=type,
        data=data or {},
    )


def snapshot_trace_events(session_id: str) -> List[Dict[str, Any]]:
    """
    Optional helper if you want to snapshot trace events later.
    Currently unused for SSE, but you can extend later.
    """
    # NOTE: For MVP we are streaming from the queue only.
    # You can maintain a separate list if you want durable history.
    return []
