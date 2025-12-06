from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
import asyncio
import json
from datetime import datetime, timezone

router = APIRouter()

@router.get("/{sid}/stream")
async def stream(sid: str, request: Request):
    async def eventgen():
        idx = 0
        # L0: send 12 events and then stop cleanly
        while idx < 12:
            if await request.is_disconnected():
                break

            payload = {
                "idx": idx,
                "ts": datetime.now(timezone.utc).isoformat(),
                "agent": "SystemAnalyst" if idx < 6 else "BusinessAnalyst",
                "type": "info",
                "data": {"msg": f"step {idx}"}
            }

            yield f"event: trace\ndata: {json.dumps(payload)}\n\n"
            idx += 1
            await asyncio.sleep(0.5)

        # L0: after sending a fixed number of events, naturally stop
        return

    return StreamingResponse(eventgen(), media_type="text/event-stream")
