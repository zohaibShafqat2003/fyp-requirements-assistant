from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
import json
from typing import Any

from orchestrator.store import get_trace_queue

router = APIRouter()


@router.get("/{session_id}/stream")
async def stream_trace(session_id: str, request: Request) -> StreamingResponse:
    """
    SSE endpoint that streams trace events for a given session/run.

    For MVP, we assume:
    - session_id == run_id
    - events are pushed into an asyncio.Queue by the orchestrator.
    """

    queue = get_trace_queue(session_id)

    async def eventgen() -> Any:
        while True:
            if await request.is_disconnected():
                break

            event = await queue.get()

            # Standard SSE format
            yield f"event: trace\ndata: {json.dumps(event)}\n\n"

            # Optionally stop on run_completed / run_failed
            if event.get("type") in {"run_completed", "run_failed"}:
                break

    return StreamingResponse(eventgen(), media_type="text/event-stream")
