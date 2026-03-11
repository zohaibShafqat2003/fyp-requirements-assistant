# -*- coding: utf-8 -*-
from __future__ import annotations

import asyncio
import datetime as dt
from enum import Enum
from typing import Any, Dict, Optional, List

from orchestrator.state import SrsBundleLite
from composer.models import BundleArtifacts


class RunStatus(str, Enum):
    """
    Run status enum for in-memory SSE streaming.
    
    Note: DB status (runs.status) uses more granular values:
    - running, persisted_db, persisted_storage, completed_with_storage_errors, failed
    
    This enum is kept simple for frontend SSE compatibility.
    """
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"  # SSE: signals frontend that results are available
    FAILED = "failed"
    
    # Step 2: Extended statuses (for observability, maps to DB status)
    PERSISTED_DB = "persisted_db"
    PERSISTED_STORAGE = "persisted_storage"
    COMPLETED_WITH_STORAGE_ERRORS = "completed_with_storage_errors"


# In-memory stores (MVP, single-process only)
RUN_STATUS: Dict[str, RunStatus] = {}
RUN_RESULTS: Dict[str, SrsBundleLite] = {}
RUN_ERRORS: Dict[str, str] = {}
RUN_ARTIFACTS: Dict[str, BundleArtifacts] = {}

# Per-run trace streams
TRACE_QUEUES: Dict[str, asyncio.Queue] = {}
TRACE_IDX: Dict[str, int] = {}
RUN_TRACES: Dict[str, List[Dict[str, Any]]] = {}  # Mirrored trace events for L5

# Map session_id -> run_id (for Phase 3 transition)
SESSION_TO_RUN: Dict[str, str] = {}


def init_run(session_id: str, run_id: str | None = None) -> None:
    """
    Initialize a run for a given session_id.
    
    Args:
        session_id: Session identifier (for SSE streaming compatibility)
        run_id: Optional persistent run identifier (Phase 3+)
    """
    if run_id:
        SESSION_TO_RUN[session_id] = run_id
        # Use run_id for trace idx tracking
        if run_id not in TRACE_IDX:
            TRACE_IDX[run_id] = 0
    
    if session_id not in RUN_STATUS:
        RUN_STATUS[session_id] = RunStatus.PENDING
    if session_id not in TRACE_QUEUES:
        TRACE_QUEUES[session_id] = asyncio.Queue()
    if session_id not in TRACE_IDX:
        TRACE_IDX[session_id] = 0


def next_trace_idx(run_id: str) -> int:
    """
    Get next trace index for a run and increment counter.
    
    This guarantees deterministic ordering of trace events.
    """
    idx = TRACE_IDX.get(run_id, 0)
    TRACE_IDX[run_id] = idx + 1
    return idx


def reset_trace_idx(run_id: str) -> None:
    """
    Reset trace index counter for a run.
    
    Useful for testing deterministic trace ordering.
    """
    TRACE_IDX[run_id] = 0


def seed_trace_idx_from_db(run_id: str, db: Any) -> int:
    """
    Seed the in-memory TRACE_IDX counter from the database.

    After a server restart the in-memory counter resets to 0.
    If trace events already exist for this run_id (e.g. from a previous
    normal run), emitting new events starting at idx=0 would violate the
    unique constraint ``uq_trace_run_idx``.

    Call this once before emitting *any* new trace events for an existing
    run_id (e.g. replay endpoint, resume endpoint).

    Returns the next available idx that was set.
    """
    try:
        from sqlalchemy import text as _sa_text
        row = db.execute(
            _sa_text(
                "SELECT COALESCE(MAX(idx), -1) AS max_idx "
                "FROM trace_events WHERE run_id = :run_id"
            ),
            {"run_id": run_id},
        ).mappings().first()
        max_idx: int = int(row["max_idx"]) if row else -1
    except Exception:
        # If the query fails for any reason, leave the counter alone.
        max_idx = TRACE_IDX.get(run_id, -1)

    next_idx = max_idx + 1
    TRACE_IDX[run_id] = next_idx
    return next_idx


def get_run_id_for_session(session_id: str) -> str | None:
    """Get the run_id for a session (if set)."""
    return SESSION_TO_RUN.get(session_id)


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
    
    NOTE: This is the legacy function that doesn't persist to DB.
    For Phase 3+, use emit_trace_persistent() instead.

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
    
    # 1) Live SSE (existing behavior)
    await queue.put(event)
    
    # 2) Mirror to RUN_TRACES for L5 trace.jsonl artifact
    if session_id not in RUN_TRACES:
        RUN_TRACES[session_id] = []
    RUN_TRACES[session_id].append(event)


async def push_trace_event(session_id: str, event: Dict[str, Any]) -> None:
    """
    Push a pre-constructed trace event to SSE queue.
    
    Used by trace_sink after persistence.
    """
    queue = get_trace_queue(session_id)
    await queue.put(event)
    
    # Also mirror to RUN_TRACES
    if session_id not in RUN_TRACES:
        RUN_TRACES[session_id] = []
    RUN_TRACES[session_id].append(event)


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


def store_artifacts(run_id: str, artifacts: BundleArtifacts) -> None:
    """
    Save all L5 artifacts for a run in memory.
    Called from run_brief_pipeline after composer finishes.
    """
    RUN_ARTIFACTS[run_id] = artifacts


def get_artifacts(run_id: str) -> Optional[BundleArtifacts]:
    """
    Retrieve artifacts for a run, or None if not available.
    """
    return RUN_ARTIFACTS.get(run_id)


def get_trace_records(run_id: str) -> Optional[List[Dict[str, Any]]]:
    """
    Get all trace records for a run, or None if none stored.
    Used by L5 Composer to generate trace.jsonl.
    """
    return RUN_TRACES.get(run_id)


# ── Debug State SSE queues ────────────────────────────────────────────────────
# Separate from the trace queue so the UI can subscribe to fine-grained
# agent-level state without getting every pipeline-level trace event.
#
# Key format:
#   f"{run_id}:{node_id}"  — per-agent stream
#   f"{run_id}:"           — run-level catch-all (receives all agent events)
DEBUG_STATE_QUEUES: Dict[str, asyncio.Queue] = {}


def get_debug_state_queue(run_id: str, node_id: str | None = None) -> asyncio.Queue:
    """Return (and lazily create) the asyncio.Queue for debug state events.

    - When ``node_id`` is provided the queue only receives events for that agent.
    - When ``node_id`` is None a run-level catch-all queue is returned that
      receives every debug-state event regardless of agent.
    """
    key = f"{run_id}:{node_id or ''}"
    if key not in DEBUG_STATE_QUEUES:
        DEBUG_STATE_QUEUES[key] = asyncio.Queue()
    return DEBUG_STATE_QUEUES[key]


async def emit_debug_state_event(
    run_id: str,
    node_id: str,
    event: Dict[str, Any],
) -> None:
    """Push a debug-state event to the per-agent **and** run-level queues.

    Both consumers (specific agent SSE + run-level SSE) will receive the event.
    No-op if no subscriber has called ``get_debug_state_queue`` yet (avoids
    unbounded memory growth when nobody is listening).
    """
    agent_key = f"{run_id}:{node_id}"
    if agent_key in DEBUG_STATE_QUEUES:
        await DEBUG_STATE_QUEUES[agent_key].put(event)

    run_key = f"{run_id}:"
    if run_key in DEBUG_STATE_QUEUES:
        await DEBUG_STATE_QUEUES[run_key].put(event)
