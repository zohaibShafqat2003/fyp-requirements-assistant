"""MAF test endpoints.

Phase 3: Hello World deterministic workflow (no LLM) with Postgres checkpoints.
Phase 7: Thread + checkpoint audit endpoints.
Phase F: Replay guard + resume endpoint.

This router is intentionally minimal and intended for testing the MAF integration
path without running the full pipeline.
"""

from __future__ import annotations

import os
import uuid
from typing import Any

from fastapi import APIRouter, Body, HTTPException
from fastapi.responses import RedirectResponse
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
async def maf_phase3_hello(req: MafHelloRequest | None = Body(default=None)):
    """Run (or resume) the Phase 3 deterministic NodeA->NodeB workflow.

    On a simulated crash (CRASH_AFTER_NODE) we still return HTTP 500 but
    include run_id in the body so the caller can pass it to /maf/resume.
    """
    if not settings.USE_MAF:
        raise HTTPException(status_code=404, detail="MAF disabled (USE_MAF=0)")

    from fastapi.responses import JSONResponse

    req = req or MafHelloRequest()

    run_id = req.run_id or str(uuid.uuid4())
    session_id = req.session_id or str(uuid.uuid4())

    try:
        result = await run_with_maf(
            run_id=run_id,
            session_id=session_id,
            brief=req.brief or {},
            settings=settings,
        )
    except RuntimeError as exc:
        # Simulated crash (CRASH_AFTER_NODE) or any runner error.
        # Return run_id even in the error so the caller can resume.
        return JSONResponse(
            status_code=500,
            content={
                "ok": False,
                "run_id": run_id,
                "session_id": session_id,
                "error": str(exc),
            },
        )

    if not result.ok:
        return JSONResponse(
            status_code=500,
            content={
                "ok": False,
                "run_id": run_id,
                "session_id": session_id,
                "error": result.note or "run_with_maf returned not-ok",
                "latest_checkpoint_node_id": result.latest_checkpoint_node_id,
            },
        )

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
    """Phase F soft replay: re-compose bundle from latest checkpoint.

    No AF agent calls, no LLM calls.  REPLAY_MODE=1 is set automatically
    for the duration of this handler so that any accidental call to
    af.runner.run_node() will raise instead of silently reaching a model.
    """
    if not settings.USE_MAF:
        raise HTTPException(status_code=404, detail="MAF disabled (USE_MAF=0)")

    # Phase F: hard lock — block any accidental AF calls during replay.
    original_replay = os.environ.get("REPLAY_MODE", "")
    os.environ["REPLAY_MODE"] = "1"

    db = _get_db()
    try:
        latest = get_latest_checkpoint(db, run_id=run_id)
        if latest is None:
            raise HTTPException(status_code=404, detail="No checkpoints found for run")

        state = load_state_from_checkpoint(latest)
        session_id = str(latest.session_id)

        # ── Fix: seed in-memory trace idx from DB so replay trace events
        # don't collide with the original run's already-persisted events
        # (uq_trace_run_idx constraint on (run_id, idx)).
        # The in-memory counter resets to 0 on every server restart;
        # without this, the first replay emit would try to insert idx=0
        # again and hit a UniqueViolation.
        from orchestrator.store import seed_trace_idx_from_db
        seed_trace_idx_from_db(run_id, db)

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
                "checkpoint_node_id": latest.node_id,
                "checkpoint_idx": latest.idx,
                "af_checkpoint_id": latest.af_checkpoint_id,
                "replay": True,
                "counts": out.get("counts") or {},
                "storage_errors": out.get("storage_errors") or [],
            }
        )
    finally:
        db.close()
        # Restore REPLAY_MODE to its original value.
        if original_replay:
            os.environ["REPLAY_MODE"] = original_replay
        else:
            os.environ.pop("REPLAY_MODE", None)


@router.post("/resume/{run_id}")
async def maf_resume_run(run_id: str) -> OkEnvelope:
    """Phase F crash recovery: resume a run from its latest checkpoint.

    Loads the last saved checkpoint and continues the workflow from the
    next node.  Idempotent: if the run is already complete, returns the
    final state without re-running anything.
    """
    if not settings.USE_MAF:
        raise HTTPException(status_code=404, detail="MAF disabled (USE_MAF=0)")

    db = _get_db()
    try:
        latest = get_latest_checkpoint(db, run_id=run_id)
        if latest is None:
            raise HTTPException(status_code=404, detail="No checkpoints found — run has not started")

        session_id = str(latest.session_id)

        # ── Fix: seed in-memory trace idx from DB so resumed trace events
        # don't collide with events already persisted from the original run.
        # (Same fix as the replay endpoint — TRACE_IDX resets on server restart.)
        from orchestrator.store import seed_trace_idx_from_db
        seed_trace_idx_from_db(run_id, db)

        result = await run_with_maf(
            run_id=run_id,
            session_id=session_id,
            brief={},          # brief is already stored inside the checkpoint state
            settings=settings,
            db=db,
        )

        if not result.ok:
            raise HTTPException(status_code=500, detail=result.note)

        return OkEnvelope(
            data={
                "run_id": run_id,
                "session_id": session_id,
                "resumed_from": latest.node_id,
                "latest_checkpoint_node_id": result.latest_checkpoint_node_id,
                "ok": result.ok,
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


@router.get("/download/{run_id}")
async def maf_download_metadata(run_id: str) -> OkEnvelope:
    """Return all artifact signed URLs for a completed run."""
    if not settings.USE_MAF:
        raise HTTPException(status_code=404, detail="MAF disabled")

    from db.models import RunDB, ArtifactDB
    from storage.supabase import SupabaseStorage

    storage = SupabaseStorage()
    expires = int(os.getenv("SIGNED_URL_EXPIRES_SECONDS", "3600"))

    db = _get_db()
    try:
        run = db.query(RunDB).filter(RunDB.id == run_id).first()
        if not run:
            run = db.query(RunDB).filter_by(session_id=run_id).order_by(RunDB.created_at.desc()).first()
        if not run:
            raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")

        artifacts = db.query(ArtifactDB).filter_by(run_id=run.id).all()
        if not artifacts:
            raise HTTPException(status_code=404, detail="No artifacts found — did the run complete?")

        files = []
        for a in artifacts:
            filename = a.storage_key.split("/")[-1] if a.storage_key else a.kind
            try:
                url = storage.signed_url(key=a.storage_key, expires_in=expires)
            except Exception:
                url = None
            files.append({
                "name": filename,
                "kind": a.kind,
                "content_type": a.content_type,
                "size_bytes": a.bytes,
                "sha256": a.sha256,
                "url": url,
            })

        return OkEnvelope(data={
            "run_id": run.id,
            "session_id": run.session_id,
            "status": run.status,
            "file_count": len(files),
            "files": files,
        })
    finally:
        db.close()


@router.get("/artifacts/{run_id}/{filename}")
async def maf_download_artifact(run_id: str, filename: str):
    """Redirect to a signed URL for a single artifact (e.g. manifest.json, checksums.txt)."""
    if not settings.USE_MAF:
        raise HTTPException(status_code=404, detail="MAF disabled")

    from db.models import RunDB, ArtifactDB
    from storage.supabase import SupabaseStorage

    storage = SupabaseStorage()
    expires = int(os.getenv("SIGNED_URL_EXPIRES_SECONDS", "3600"))

    db = _get_db()
    try:
        run = db.query(RunDB).filter(RunDB.id == run_id).first()
        if not run:
            run = db.query(RunDB).filter_by(session_id=run_id).order_by(RunDB.created_at.desc()).first()
        if not run:
            raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")

        artifacts = db.query(ArtifactDB).filter_by(run_id=run.id).all()
        match = next(
            (a for a in artifacts if (a.storage_key or "").split("/")[-1] == filename),
            None,
        )
        if not match:
            raise HTTPException(status_code=404, detail=f"Artifact '{filename}' not found")

        signed = storage.signed_url(key=match.storage_key, expires_in=expires)
        return RedirectResponse(url=signed, status_code=302)
    finally:
        db.close()


@router.get("/bundle/{run_id}")
async def maf_download_bundle(run_id: str):
    """Redirect to signed URL for bundle.zip."""
    if not settings.USE_MAF:
        raise HTTPException(status_code=404, detail="MAF disabled")

    from db.models import RunDB, ArtifactDB
    from storage.supabase import SupabaseStorage

    storage = SupabaseStorage()
    expires = int(os.getenv("SIGNED_URL_EXPIRES_SECONDS", "3600"))

    db = _get_db()
    try:
        run = db.query(RunDB).filter(RunDB.id == run_id).first()
        if not run:
            run = db.query(RunDB).filter_by(session_id=run_id).order_by(RunDB.created_at.desc()).first()
        if not run:
            raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")

        artifacts = db.query(ArtifactDB).filter_by(run_id=run.id).all()
        bundle = next(
            (a for a in artifacts if a.kind == "bundle_zip"
             or (a.storage_key or "").endswith("bundle.zip")),
            None,
        )
        if not bundle:
            raise HTTPException(status_code=404, detail="bundle.zip not found for this run")

        signed = storage.signed_url(key=bundle.storage_key, expires_in=expires)
        return RedirectResponse(url=signed, status_code=302)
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
