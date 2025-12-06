from fastapi import APIRouter
from uuid import uuid4
from datetime import datetime, timezone

from schemas import Brief, Session, OkEnvelope, ErrorEnvelope, ErrorObj
from fastapi.responses import JSONResponse

router = APIRouter()

# In-memory store for L0
_SESSIONS: dict[str, Session] = {}


@router.post("/", response_model=OkEnvelope)
async def create_session(brief: Brief):
    session_id = str(uuid4())
    session = Session(
        session_id=session_id,
        status="idle",
        created_at=datetime.now(timezone.utc),
    )
    _SESSIONS[session_id] = session
    return OkEnvelope(ok=True, data=session)


@router.get("/{session_id}", response_model=OkEnvelope)
async def get_session(session_id: str):
    session = _SESSIONS.get(session_id)
    if not session:
        envelope = ErrorEnvelope(
            error=ErrorObj(
                code="SESSION_NOT_FOUND",
                message=f"Session '{session_id}' not found.",
                details={},
            )
        )
        return JSONResponse(status_code=404, content=envelope.model_dump())

    return OkEnvelope(ok=True, data=session)
