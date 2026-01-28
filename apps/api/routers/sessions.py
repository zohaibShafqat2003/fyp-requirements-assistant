from __future__ import annotations

from typing import List, Optional
from uuid import uuid4
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Path, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session as DBSession

from schemas import Brief, Session, OkEnvelope, ErrorEnvelope, ErrorObj
from dda import BriefInput, AgentKit, prepare_agentkit
from db.session import get_db
from db import repo
from db.models import SessionDB

router = APIRouter()

# In-memory store for L0 (keep for backward compatibility during transition)
_SESSIONS: dict[str, Session] = {}


# ============================================================
# DDA Preview Models
# ============================================================


class PreviewDDARequest(BaseModel):
    """
    Request body for /sessions/{session_id}/preview-dda.

    For now we accept a brief directly. Later this can be optional
    once sessions persist `brief` in the database.
    """

    brief: BriefInput = Field(
        ...,
        description="Brief to use for DDA preview. "
        "In future, this can be omitted and loaded from session.",
    )


class AgentPreview(BaseModel):
    """
    Lightweight view of an agent for preview purposes.
    """

    id: str
    role: str
    persona: str
    kp_ids: List[str]
    tools: List[str]
    triggers: List[str]


class DDAPreviewResponse(BaseModel):
    """
    Compact DDA preview payload for a session.
    """

    session_id: str
    domain: str
    journey: Optional[str]
    ontology_ref: Optional[str]
    confidence: float
    rationale: str
    roles: List[str]
    agent_count: int
    agents: List[AgentPreview]


# ============================================================
# Helper functions
# ============================================================


def _success_response(data):
    """
    Simple success envelope for sessions endpoints, aligned with DDA.
    """
    return {
        "ok": True,
        "data": data,
        "error": None,
    }


def _error_response(message: str, code: str = "INTERNAL_ERROR", status_code: int = 500):
    """
    Helper to raise HTTP errors with a consistent JSON envelope.
    """
    raise HTTPException(
        status_code=status_code,
        detail={
            "ok": False,
            "data": None,
            "error": {
                "code": code,
                "message": message,
            },
        },
    )


@router.post("/", response_model=OkEnvelope)
async def create_session(brief: Brief, db: DBSession = Depends(get_db)):
    session_id = str(uuid4())
    
    # Persist to database
    db_session = repo.create_session(
        db,
        title=brief.title,
        brief=brief.scope,  # Store the full brief scope
        domain_hint=None,  # Can be added to Brief model later
    )
    
    # Also keep in memory for backward compatibility
    session = Session(
        session_id=db_session.id,
        status="idle",
        created_at=db_session.created_at,
    )
    _SESSIONS[session_id] = session
    
    return OkEnvelope(ok=True, data=session)


@router.get("/{session_id}", response_model=OkEnvelope)
async def get_session(session_id: str, db: DBSession = Depends(get_db)):
    # Try database first
    db_session = db.get(SessionDB, session_id)
    if db_session:
        session = Session(
            session_id=db_session.id,
            status="idle",  # Could be enhanced to track actual status
            created_at=db_session.created_at,
        )
        return OkEnvelope(ok=True, data=session)
    
    # Fallback to in-memory (for backward compatibility)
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


# ============================================================
# DDA Preview Endpoint
# ============================================================


@router.post(
    "/{session_id}/preview-dda",
    response_model=dict,
    summary="Preview L1 DDA configuration for a session",
)
def preview_dda_for_session(
    session_id: str = Path(..., description="Session identifier"),
    body: PreviewDDARequest = ...,
):
    """
    Preview the dynamic domain agents (DDAs) that L1 would use for this session.

    For now, we build the BriefInput directly from the request body.
    Later, you can load the brief from the session record if stored in DB.
    """
    brief = body.brief

    try:
        agent_kit: AgentKit = prepare_agentkit(brief)
    except Exception as exc:  # noqa: BLE001
        _error_response(
            message=f"DDA preview failed: {exc}",
            code="DDA_PREVIEW_FAILED",
            status_code=500,
        )

    dp = agent_kit.domain_pack
    roles = [agent.role for agent in agent_kit.agents]

    agents_preview: List[AgentPreview] = [
        AgentPreview(
            id=agent.id,
            role=agent.role,
            persona=agent.persona,
            kp_ids=agent.kp_ids,
            tools=agent.tools,
            triggers=agent.triggers,
        )
        for agent in agent_kit.agents
    ]

    preview = DDAPreviewResponse(
        session_id=session_id,
        domain=dp.domain,
        journey=dp.journey,
        ontology_ref=dp.ontology_ref,
        confidence=dp.confidence,
        rationale=dp.rationale,
        roles=roles,
        agent_count=len(agents_preview),
        agents=agents_preview,
    )

    return _success_response(preview.model_dump())


# ============================================================
# Session status helper (used by orchestrator)
# ============================================================


def set_session_status(session_id: str, status: str) -> None:
    """
    Update session status for orchestrator integration.
    Called from crew router when run completes/fails.
    """
    session = _SESSIONS.get(session_id)
    if session is None:
        return
    session.status = status  # type: ignore
