"""MAF test endpoints.

Phase 3: Hello World deterministic workflow (no LLM) with Postgres checkpoints.
Phase 7: Thread + checkpoint audit endpoints.

This router is intentionally minimal and intended for testing the MAF integration
path without running the full pipeline.
"""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Body, HTTPException
from pydantic import BaseModel

from config import settings
from maf.runner import run_with_maf
from maf.state.checkpoints import get_latest_checkpoint, load_state_from_checkpoint
from maf.tools.compose import tool_compose_bundle
from schemas import OkEnvelope


router = APIRouter()


class MafHelloRequest(BaseModel):
    run_id: str | None = None
    session_id: str | None = None
    brief: dict[str, Any] | None = None


@router.post("/hello")
async def maf_phase3_hello(req: MafHelloRequest | None = Body(default=None)) -> OkEnvelope:
    """Run (or resume) the Phase 3 deterministic NodeA->NodeB workflow."""
    if not settings.USE_MAF:
        raise HTTPException(status_code=404, detail="MAF disabled (USE_MAF=0)")

    req = req or MafHelloRequest()

    run_id = req.run_id or str(uuid.uuid4())
    session_id = req.session_id or str(uuid.uuid4())

    result = await run_with_maf(
        run_id=run_id,
        session_id=session_id,
        brief=req.brief or {},
        settings=settings,
    )

    if not result.ok:
        raise HTTPException(status_code=500, detail=result.note)

    final_notes = None
    if result.final_state and isinstance(result.final_state, dict):
        final_notes = result.final_state.get("notes")

    return OkEnvelope(
        data={
            "run_id": run_id,
            "session_id": session_id,
            "latest_checkpoint_node_id": result.latest_checkpoint_node_id,
            "final_notes": final_notes,
        }
    )


@router.post("/replay/{run_id}")
async def maf_replay_compose(run_id: str) -> OkEnvelope:
    """Soft replay: re-compose bundle from latest checkpoint without running any agent/model steps."""
    if not settings.USE_MAF:
        raise HTTPException(status_code=404, detail="MAF disabled (USE_MAF=0)")

    db = _get_db()
    try:
        latest = get_latest_checkpoint(db, run_id=run_id)
        if latest is None:
            raise HTTPException(status_code=404, detail="No checkpoints found for run")

        state = load_state_from_checkpoint(latest)
        session_id = str(latest.session_id)

        out = await tool_compose_bundle(
            db=db,
            session_id=session_id,
            run_id=run_id,
            node_id="Compose",
            state=state,
        )

        return OkEnvelope(
            data={
                "run_id": run_id,
                "session_id": session_id,
                "replay": True,
                "counts": out.get("counts") or {},
                "storage_errors": out.get("storage_errors") or [],
            }
        )
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Phase 7: Thread + checkpoint audit endpoints
# ---------------------------------------------------------------------------


def _get_db():
    """Lazily obtain a DB session."""
    try:
        from db.session import SessionLocal  # type: ignore
    except Exception as exc:
        raise HTTPException(status_code=503, detail="DB unavailable") from exc
    return SessionLocal()


@router.get("/threads/{run_id}")
async def list_threads(run_id: str) -> OkEnvelope:
    """List all agent names that have messages for a given run_id."""
    if not settings.USE_MAF:
        raise HTTPException(status_code=404, detail="MAF disabled (USE_MAF=0)")
    from maf.state.threads import list_agents_for_run
    db = _get_db()
    try:
        agents = list_agents_for_run(db, run_id=run_id)
        return OkEnvelope(data={"run_id": run_id, "agents": agents, "count": len(agents)})
    finally:
        db.close()


@router.get("/threads/{run_id}/{agent_name}")
async def get_thread(run_id: str, agent_name: str) -> OkEnvelope:
    """Return the full ordered thread (messages) for a run + agent."""
    if not settings.USE_MAF:
        raise HTTPException(status_code=404, detail="MAF disabled (USE_MAF=0)")
    from maf.state.threads import load_thread
    db = _get_db()
    try:
        messages = load_thread(db, run_id=run_id, agent_name=agent_name)
        return OkEnvelope(
            data={
                "run_id": run_id,
                "agent_name": agent_name,
                "messages": [
                    {
                        "idx": m.idx,
                        "role": m.role,
                        "content": m.content,
                        "content_json": m.content_json,
                        "tool_name": m.tool_name,
                        "tool_call_id": m.tool_call_id,
                    }
                    for m in messages
                ],
                "count": len(messages),
            }
        )
    finally:
        db.close()


@router.get("/checkpoints/{run_id}")
async def list_checkpoints(run_id: str) -> OkEnvelope:
    """Return all checkpoints for a run_id, ordered by idx ASC."""
    if not settings.USE_MAF:
        raise HTTPException(status_code=404, detail="MAF disabled (USE_MAF=0)")
    db = _get_db()
    try:
        from sqlalchemy import text as sa_text
        rows = db.execute(
            sa_text(
                """
                SELECT node_id, state_sha256, state_hash, idx, created_at
                FROM run_checkpoints
                WHERE run_id = :run_id
                ORDER BY idx ASC
                """
            ),
            {"run_id": run_id},
        ).mappings().all()
        return OkEnvelope(
            data={
                "run_id": run_id,
                "checkpoints": [
                    {
                        "idx": r.get("idx"),
                        "node_id": r.get("node_id"),
                        "state_sha256": r.get("state_sha256") or r.get("state_hash"),
                        "created_at": str(r.get("created_at")) if r.get("created_at") else None,
                    }
                    for r in rows
                ],
                "count": len(rows),
            }
        )
    finally:
        db.close()
