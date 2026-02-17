from __future__ import annotations

import hashlib
import json
from time import perf_counter
from typing import Any, Awaitable, Callable

from orchestrator.trace import emit_trace


def _sha256_json(obj: Any) -> str:
    raw = json.dumps(
        obj,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        default=str,
    ).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


async def tool_trace(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    tool_name: str,
    tool_args: dict[str, Any],
    input_summary: dict[str, Any],
    call: Callable[[], Awaitable[Any]],
    output_summary_fn: Callable[[Any], dict[str, Any]],
) -> Any:
    """Trace a tool call to DB + JSONL.

    We mirror essential fields into `data` because the current trace endpoint
    returns only `data_json`.
    """

    args_hash = _sha256_json(tool_args)

    await emit_trace(
        db=db,
        session_id=session_id,
        run_id=run_id,
        agent="maf",
        type="tool_started",
        data={
            "node_id": node_id,
            "tool": tool_name,
            "args_sha256": args_hash,
            "input_summary": input_summary,
        },
        tool_calls=[
            {
                "name": tool_name,
                "status": "started",
                "args_sha256": args_hash,
                "node_id": node_id,
            }
        ],
        node_id=node_id,
    )

    t0 = perf_counter()
    try:
        result = await call()
        latency_ms = int((perf_counter() - t0) * 1000)
        result_hash = _sha256_json(result)
        out_summary = output_summary_fn(result)

        await emit_trace(
            db=db,
            session_id=session_id,
            run_id=run_id,
            agent="maf",
            type="tool_completed",
            data={
                "node_id": node_id,
                "tool": tool_name,
                "latency_ms": latency_ms,
                "result_sha256": result_hash,
                "output_summary": out_summary,
            },
            tool_calls=[
                {
                    "name": tool_name,
                    "status": "completed",
                    "args_sha256": args_hash,
                    "result_sha256": result_hash,
                    "latency_ms": latency_ms,
                    "node_id": node_id,
                }
            ],
            latency_ms=latency_ms,
            node_id=node_id,
        )

        return result
    except Exception as e:
        latency_ms = int((perf_counter() - t0) * 1000)
        await emit_trace(
            db=db,
            session_id=session_id,
            run_id=run_id,
            agent="maf",
            type="tool_failed",
            data={
                "node_id": node_id,
                "tool": tool_name,
                "latency_ms": latency_ms,
                "error": str(e),
            },
            tool_calls=[
                {
                    "name": tool_name,
                    "status": "failed",
                    "args_sha256": args_hash,
                    "latency_ms": latency_ms,
                    "error": str(e),
                    "node_id": node_id,
                }
            ],
            latency_ms=latency_ms,
            node_id=node_id,
        )
        raise
