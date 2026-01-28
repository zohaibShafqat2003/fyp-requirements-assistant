"""
Trace Sink - Single source of truth for trace persistence.

Phase-5 Enhanced:
- Supports replay-grade fields (turn, round_id, tool_calls, deltas, params)
- Supports observability fields (latency_ms, tokens_in_est, tokens_out_est)

Writes to:
1. Database (trace_events table) - queryable, ordered
2. JSONL file - append-only forensic log
3. SSE queue - live streaming (via store.py)
"""
import json
import os
import asyncio
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Any, Optional
from sqlalchemy.orm import Session

from db import repo


def _utc_iso() -> str:
    """Return current UTC timestamp in ISO format."""
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _jsonl_path(run_id: str) -> str:
    """Get path to trace JSONL file for a run."""
    # Resolve absolute path from workspace root
    workspace_root = Path(__file__).parent.parent.parent.parent
    base = os.getenv("TRACE_DIR", str(workspace_root / "data" / "traces"))
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, f"{run_id}.trace.jsonl")


async def append_jsonl(run_id: str, event: dict) -> None:
    """Append trace event to JSONL file asynchronously."""
    path = _jsonl_path(run_id)
    line = json.dumps(event, separators=(",", ":"), ensure_ascii=False)
    # File I/O in async: offload to thread
    await asyncio.to_thread(_append_line_sync, path, line)


def _append_line_sync(path: str, line: str) -> None:
    """Synchronous file append (called from thread pool)."""
    with open(path, "a", encoding="utf-8") as f:
        f.write(line + "\n")


async def persist_trace_event(
    *,
    db: Session,
    run_id: str,
    idx: int,
    agent: str,
    type: str,
    data: dict,
    # Phase-5 replay-grade fields
    session_id: Optional[str] = None,
    turn: Optional[int] = None,
    round_id: Optional[str] = None,
    tool_calls: Optional[List[Dict[str, Any]]] = None,
    deltas: Optional[List[Dict] | Dict] = None,
    params: Optional[Dict[str, Any]] = None,
    # Phase-5 observability fields
    latency_ms: Optional[int] = None,
    tokens_in_est: Optional[int] = None,
    tokens_out_est: Optional[int] = None,
    # Phase-5b MAF graph fields
    agent_instance_id: Optional[str] = None,
    node_id: Optional[str] = None,
    parent_node_id: Optional[str] = None,
    edge_type: Optional[str] = None,
) -> dict:
    """
    Persist trace event to DB and JSONL.
    
    Phase-5 Enhanced with:
    - Replay-grade fields: turn, round_id, tool_calls, deltas, params
    - Observability fields: latency_ms, tokens_in_est, tokens_out_est
    
    tool_calls format (recommended for MAF compatibility):
    [
        {
            "name": "rag.search",
            "args_sha256": "...",
            "result_sha256": "...",
            "latency_ms": 41,
            "status": "ok"
        }
    ]
    
    Returns the canonical event dict for SSE streaming.
    """
    ts = _utc_iso()
    
    # Build canonical event dict
    event = {
        "idx": idx,
        "ts": ts,
        "agent": agent,
        "type": type,
        "data": data,
    }
    
    # Add Phase-5 fields if provided
    if turn is not None:
        event["turn"] = turn
    if round_id is not None:
        event["round_id"] = round_id
    if tool_calls is not None:
        event["tool_calls"] = tool_calls
    if deltas is not None:
        event["deltas"] = deltas
    if params is not None:
        event["params"] = params
    if latency_ms is not None:
        event["latency_ms"] = latency_ms
    if tokens_in_est is not None:
        event["tokens_in_est"] = tokens_in_est
    if tokens_out_est is not None:
        event["tokens_out_est"] = tokens_out_est
    
    # Add Phase-5b MAF graph fields if provided
    if agent_instance_id is not None:
        event["agent_instance_id"] = agent_instance_id
    if node_id is not None:
        event["node_id"] = node_id
    if parent_node_id is not None:
        event["parent_node_id"] = parent_node_id
    if edge_type is not None:
        event["edge_type"] = edge_type

    # 1) DB insert (durable + queryable)
    repo.insert_trace_event(
        db,
        run_id=run_id,
        idx=idx,
        agent=agent,
        type=type,
        data_json=data,
        session_id=session_id,
        turn=turn,
        round_id=round_id,
        tool_calls=tool_calls,
        deltas=deltas,
        params=params,
        latency_ms=latency_ms,
        tokens_in_est=tokens_in_est,
        tokens_out_est=tokens_out_est,
        agent_instance_id=agent_instance_id,
        node_id=node_id,
        parent_node_id=parent_node_id,
        edge_type=edge_type,
    )

    # 2) JSONL append (append-only ground truth)
    await append_jsonl(run_id, event)

    return event
