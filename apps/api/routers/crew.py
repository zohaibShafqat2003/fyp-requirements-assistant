from fastapi import APIRouter
from pydantic import BaseModel
from datetime import datetime, timezone

from schemas import Brief, OkEnvelope

router = APIRouter()


class Run(BaseModel):
    run_id: str
    session_id: str
    status: str
    created_at: datetime


_RUNS: dict[str, Run] = {}


@router.post("/run/{session_id}", response_model=OkEnvelope)
async def start_run(session_id: str, brief: Brief):
    run_id = f"run-{session_id}"
    run = Run(
        run_id=run_id,
        session_id=session_id,
        status="running",
        created_at=datetime.now(timezone.utc),
    )
    _RUNS[run_id] = run

    # L0: no real orchestrator yet, just pretend it's started
    return OkEnvelope(ok=True, data=run)
