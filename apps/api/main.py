from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
import asyncio, datetime as dt, json

app = FastAPI(title="FYP API", version="0.1.0")

# CORS so UI (http://localhost:3000) can call API (http://localhost:8000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/ready")
def ready():
    return {"ok": True, "service": "api"}

@app.post("/sessions")
def create_session():
    sid = dt.datetime.utcnow().strftime("S-%Y%m%d%H%M%S")
    return {
        "session_id": sid,
        "status": "running",
        "created_at": dt.datetime.utcnow().isoformat() + "Z",
    }

@app.get("/trace/{sid}/stream")
async def stream(sid: str, request: Request):
    async def eventgen():
        idx = 0
        while True:
            if await request.is_disconnected():
                break
            payload = {
                "idx": idx,
                "ts": dt.datetime.utcnow().isoformat() + "Z",
                "agent": "SystemAnalyst",
                "type": "info",
                "data": {"msg": f"step {idx}", "session": sid},
            }
            yield f"id: {idx}\nevent: trace\ndata: {json.dumps(payload)}\n\n"
            idx += 1
            await asyncio.sleep(0.75)
    return StreamingResponse(eventgen(), media_type="text/event-stream")

@app.get("/download/{sid}")
def download_links(sid: str):
    base = "http://localhost:8000"
    return {
        "stories_url": f"{base}/stub/{sid}/stories.md",
        "srs_url": f"{base}/stub/{sid}/SRS.docx",
        "matrix_url": f"{base}/stub/{sid}/traceability.csv",
        "quality_url": f"{base}/stub/{sid}/quality.json",
        "trace_url": f"{base}/stub/{sid}/trace.jsonl",
        "zip_url": f"{base}/stub/{sid}/bundle.zip",
    }
