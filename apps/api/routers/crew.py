from fastapi import APIRouter, BackgroundTasks
from datetime import datetime, timezone
import logging
from typing import Any, Dict

from dda.models import BriefInput
from orchestrator.runner import run_brief_pipeline
from orchestrator.store import (
    init_run,
    set_status,
    store_result,
    store_error,
    RunStatus,
    emit_run_event,
)
from schemas import OkEnvelope
from routers.sessions import set_session_status

router = APIRouter()
logger = logging.getLogger(__name__)


async def _background_run(session_id: str, brief: BriefInput) -> None:
    """
    Background task that runs the L3 pipeline and updates RunStore + trace.
    """
    try:
        await emit_run_event(session_id, type="run_started", data={"message": "L3 pipeline started"})
        bundle = await run_brief_pipeline(session_id=session_id, brief=brief)
        logger.info(f"Pipeline completed, storing bundle with quality_report={bundle.quality_report is not None}, gap_report={bundle.gap_report is not None}")
        store_result(session_id, bundle)
        logger.info(f"Bundle stored successfully for session {session_id}")
        set_status(session_id, RunStatus.COMPLETED)
        set_session_status(session_id, "completed")
        await emit_run_event(
            session_id,
            type="run_completed",
            data={
                "message": f"L3 pipeline completed with {len(bundle.stories)} stories",
                "session_id": session_id,
                "story_count": len(bundle.stories),
            },
        )
    except Exception as e:  # noqa: BLE001
        logger.error("Background L3 pipeline failed", exc_info=e)
        store_error(session_id, str(e))
        set_status(session_id, RunStatus.FAILED)
        set_session_status(session_id, "failed")
        await emit_run_event(
            session_id,
            type="run_failed",
            data={"message": "L3 pipeline failed", "session_id": session_id, "error": str(e)},
        )


@router.post("/run/{session_id}", response_model=OkEnvelope)
async def start_run(session_id: str, brief: BriefInput, background_tasks: BackgroundTasks):
    """
    Start a new L3 pipeline run for a given session.

    For MVP, we treat session_id as run_id.
    """
    init_run(session_id)
    set_status(session_id, RunStatus.RUNNING)
    set_session_status(session_id, "running")

    # Kick off the orchestrator in the background
    background_tasks.add_task(_background_run, session_id, brief)

    run = {
        "run_id": session_id,
        "session_id": session_id,
        "status": "running",
        "created_at": datetime.now(timezone.utc),
    }

    return OkEnvelope(ok=True, data=run)
