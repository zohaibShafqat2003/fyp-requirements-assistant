from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session as DBSession
from sqlalchemy import select
import os

from db.session import get_db
from db.models import RunDB, TraceEventDB, ArtifactDB
from storage.supabase import SupabaseStorage

router = APIRouter()

SIGNED_URL_EXPIRES_SECONDS = int(os.getenv("SIGNED_URL_EXPIRES_SECONDS", "3600"))
storage = SupabaseStorage()


@router.get("/{run_id}")
def get_run(run_id: str, db: DBSession = Depends(get_db)):
    """
    Get run metadata and status by run_id.
    
    This is the foundation for run history and replay features.
    """
    r = db.get(RunDB, run_id)
    if not r:
        return {
            "ok": False,
            "error": {
                "code": "RUN_NOT_FOUND",
                "message": "Run not found",
                "details": {},
            },
        }

    return {
        "ok": True,
        "data": {
            "run_id": r.id,
            "session_id": r.session_id,
            "status": r.status,
            "domain": r.domain,
            "summary": r.summary,
            "config": r.config_json,
            "stats": r.stats_json,
            "bundle_version": r.bundle_version,
            "bundle_checksum": r.bundle_checksum,
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "updated_at": r.updated_at.isoformat() if r.updated_at else None,
        },
    }


@router.get("/{run_id}/artifacts")
def get_run_artifacts(run_id: str, db: DBSession = Depends(get_db)):
    """
    Get all artifacts for a run with downloadable signed URLs.
    
    Phase 4: Returns temporary signed URLs (expires in 1 hour by default).
    """
    r = db.get(RunDB, run_id)
    if not r:
        return {
            "ok": False,
            "error": {
                "code": "RUN_NOT_FOUND",
                "message": "Run not found",
                "details": {},
            },
        }
    
    # Query artifacts and generate signed URLs
    rows = (
        db.query(ArtifactDB)
        .filter(ArtifactDB.run_id == run_id)
        .order_by(ArtifactDB.created_at.asc())
        .all()
    )
    
    artifacts_data = []
    for a in rows:
        url = storage.signed_url(key=a.storage_key, expires_in=SIGNED_URL_EXPIRES_SECONDS)
        artifacts_data.append({
            "kind": a.kind,
            "storage_key": a.storage_key,
            "content_type": a.content_type,
            "bytes": a.bytes,
            "sha256": a.sha256,
            "url": url,
            "created_at": a.created_at.isoformat(),
        })

    return {
        "ok": True,
        "data": {
            "run_id": run_id,
            "artifact_count": len(artifacts_data),
            "artifacts": artifacts_data,
        },
    }


@router.get("/{run_id}/trace")
def get_trace(run_id: str, db: DBSession = Depends(get_db)):
    """
    Get full trace replay for a run.
    
    Returns all trace events in deterministic order (by idx).
    Useful for debugging, audit, and UI trace history.
    """
    # Check if run exists
    r = db.get(RunDB, run_id)
    if not r:
        return {
            "ok": False,
            "error": {
                "code": "RUN_NOT_FOUND",
                "message": "Run not found",
                "details": {},
            },
        }
    
    # Fetch all trace events ordered by idx
    rows = db.execute(
        select(TraceEventDB)
        .where(TraceEventDB.run_id == run_id)
        .order_by(TraceEventDB.idx.asc())
    ).scalars().all()

    events = []
    for row in rows:
        events.append({
            "idx": row.idx,
            "ts": row.ts.isoformat() + "Z",
            "agent": row.agent,
            "type": row.type,
            "data": row.data_json,
        })

    return {
        "ok": True,
        "data": {
            "run_id": run_id,
            "event_count": len(events),
            "events": events,
        },
    }
