"""
Enhanced trace emission with DB + JSONL persistence.

Phase-5 Enhanced:
- Supports replay-grade fields (turn, round_id, tool_calls, deltas, params)
- Supports observability fields (latency_ms, tokens_in_est, tokens_out_est)

This module provides the emit_trace that persists to:
1. Database (trace_events table)
2. JSONL file
3. SSE queue (via store.push_trace_event)
"""
from typing import Dict, List, Any, Optional
from sqlalchemy.orm import Session

from orchestrator.store import next_trace_idx, push_trace_event
from orchestrator.trace_sink import persist_trace_event


async def emit_trace(
    *,
    db: Session,
    session_id: str,
    run_id: str,
    agent: str,
    type: str,
    data: Dict[str, Any],
    # Phase-5 replay-grade fields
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
) -> None:
    """
    Emit a trace event with full persistence.
    
    Phase-5 Enhanced with:
    - Replay-grade fields for MAF compatibility
    - Observability fields for metrics/debugging
    - MAF graph fields for multi-agent replay (Phase-5b)
    
    This writes to:
    - Database (queryable, ordered)
    - JSONL file (append-only forensic log)
    - SSE queue (live streaming)
    
    Args:
        db: Database session
        session_id: Session identifier (for SSE streaming)
        run_id: Persistent run identifier
        agent: Agent name
        type: Event type
        data: Event data
        turn: MAF turn number (optional)
        round_id: Round identifier e.g. "round-a" (optional)
        tool_calls: List of tool calls with hashes (optional)
        deltas: Patch/diff summaries (optional)
        params: Model params used for this step (optional)
        latency_ms: Step latency in milliseconds (optional)
        tokens_in_est: Estimated input tokens (optional)
        tokens_out_est: Estimated output tokens (optional)
        agent_instance_id: Agent instance e.g. "doctor#2" (optional)
        node_id: MAF graph node identifier (optional)
        parent_node_id: Parent node in the graph (optional)
        edge_type: Type of edge from parent (optional)
    """
    # Get next idx for deterministic ordering
    idx = next_trace_idx(run_id)

    # Persist to DB + JSONL (returns canonical event dict)
    event = await persist_trace_event(
        db=db,
        run_id=run_id,
        idx=idx,
        agent=agent,
        type=type,
        data=data,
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

    # Stream to SSE (existing behavior)
    await push_trace_event(session_id=session_id, event=event)
