# -*- coding: utf-8 -*-
from fastapi import APIRouter, BackgroundTasks, Depends
from datetime import datetime, timezone
import logging
import json
from pathlib import Path
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session as DBSession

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
from db.session import get_db, SessionLocal
from db import repo
from db.models import RunDB
from orchestrator.artifacts import store_artifact_bytes, store_artifact_file, ArtifactMeta
from orchestrator.persistence import (
    persist_run_outputs,
    update_run_storage_status,
    upload_artifact_with_retry,
    RunLifecycle,
)
from orchestrator.bundle_manifest import (
    build_manifest_json,
    build_checksums_txt,
    FileEntry,
    ManifestMeta,
    Fingerprints,
)
from config import settings
from maf.runner import run_with_maf

router = APIRouter()
logger = logging.getLogger(__name__)


async def _background_run(session_id: str, run_id: str, brief: BriefInput) -> None:
    """
    Background task that runs the L3 pipeline and updates RunStore + trace.
    
    Phase 1 MAF Integration:
    - If USE_MAF=1, calls MAF runner (empty skeleton in Phase 1)
    - If USE_MAF=0, uses existing pipeline
    
    Step 2 lifecycle:
    1. running → pipeline executes
    2. persisted_db → normalized rows inserted (must succeed)
    3. persisted_storage → all uploads succeeded
       OR completed_with_storage_errors → DB correct, some uploads failed
    
    Creates its own DB session for the background task context.
    """
    db = SessionLocal()
    try:
        # ================================================================
        # Phase 1: MAF Feature Flag Check
        # ================================================================
        if settings.USE_MAF:
            logger.info(f"[MAF] Using MAF runner for run {run_id} (USE_MAF=1)")
            
            # Call MAF runner (Phase 1: empty skeleton)
            result = await run_with_maf(
                run_id=run_id,
                session_id=session_id,
                brief=brief.model_dump(),
                settings=settings,
            )
            
            if result.ok:
                # Update in-memory state for SSE
                set_status(session_id, RunStatus.COMPLETED)
                set_session_status(session_id, "completed")
                
                # Update DB status
                repo.update_run_status(
                    db,
                    run_id=run_id,
                    status=RunLifecycle.COMPLETED,
                    summary="MAF skeleton completed (Phase 1: no workflow execution)",
                )
            else:
                raise RuntimeError(f"MAF runner failed: {result.note}")
            
            return  # Exit early - MAF path complete
        
        # ================================================================
        # Existing Pipeline Path (USE_MAF=0)
        # ================================================================
        await emit_run_event(session_id, type="run_started", data={"message": "L3 pipeline started"})
        
        # Phase 1: Run pipeline with DB session for trace persistence
        bundle = await run_brief_pipeline(
            session_id=session_id,
            run_id=run_id,
            brief=brief,
            db=db,
        )
        
        logger.info(f"Pipeline completed, storing bundle with quality_report={bundle.quality_report is not None}, gap_report={bundle.gap_report is not None}")
        store_result(session_id, bundle)
        logger.info(f"Bundle stored successfully for session {session_id}")
        
        # ============================================================
        # Phase 2: DB Write-through (Step 2) - MUST SUCCEED
        # ============================================================
        logger.info(f"[Step 2] Starting DB write-through for run {run_id}")
        
        persist_run_outputs(
            db,
            run_id=run_id,
            session_id=session_id,
            stories=bundle.stories,
            quality_report=bundle.quality_report,
            gap_report=bundle.gap_report,
            domain=bundle.domain if hasattr(bundle, 'domain') else None,
            summary=f"Generated {len(bundle.stories)} stories",
            stats=bundle.stats if hasattr(bundle, 'stats') else None,
            # nfrs and apis will be populated when agents produce them
            nfrs=None,  # TODO: extract from gap_report or L4 output
            apis=None,  # TODO: extract from LeadDev output
        )
        
        logger.info(f"[Step 2] DB write-through completed, status={RunLifecycle.PERSISTED_DB}")
        
        # ============================================================
        # Phase 3: Storage upload with retry + file tracking (Step 2 + Step 3)
        # ============================================================
        storage_errors: List[str] = []
        uploaded_files: List[FileEntry] = []  # Track for manifest generation
        
        logger.info(f"[Step 2/3] Starting storage uploads for run {run_id}")
        
        # Helper to upload and track
        def upload_and_track(
            kind: str,
            filename: str,
            data: bytes,
            content_type: str,
        ) -> bool:
            """Upload artifact with retry and track metadata for manifest."""
            artifact_meta: Optional[ArtifactMeta] = None
            
            def do_upload():
                nonlocal artifact_meta
                artifact_meta = store_artifact_bytes(
                    db=db, run_id=run_id, kind=kind, filename=filename,
                    data=data, content_type=content_type
                )
            
            success = upload_artifact_with_retry(do_upload, kind=kind)
            
            if success and artifact_meta:
                uploaded_files.append(FileEntry(
                    name=artifact_meta["name"],
                    kind=artifact_meta["kind"],
                    storage_key=artifact_meta["storage_key"],
                    content_type=artifact_meta["content_type"],
                    bytes=artifact_meta["bytes"],
                    sha256=artifact_meta["sha256"],
                ))
            return success
        
        # 1. Stories markdown
        if bundle.stories:
            stories_md = "\n\n".join([s.to_markdown() if hasattr(s, 'to_markdown') else str(s) for s in bundle.stories])
            if not upload_and_track("stories_md", "stories.md", stories_md.encode('utf-8'), "text/markdown"):
                storage_errors.append("stories_md")
        
        # 2. SRS markdown (if available)
        if hasattr(bundle, 'srs_md') and bundle.srs_md:
            if not upload_and_track("srs_md", "srs.md", bundle.srs_md.encode('utf-8'), "text/markdown"):
                storage_errors.append("srs_md")
        
        # 3. Quality report JSON
        if bundle.quality_report:
            quality_dict = bundle.quality_report.model_dump() if hasattr(bundle.quality_report, 'model_dump') else bundle.quality_report.dict()
            quality_json = json.dumps(quality_dict, ensure_ascii=False, indent=2).encode('utf-8')
            if not upload_and_track("quality_json", "quality.json", quality_json, "application/json"):
                storage_errors.append("quality_json")
        
        # 4. Gap report JSON
        if bundle.gap_report:
            gap_dict = bundle.gap_report.model_dump() if hasattr(bundle.gap_report, 'model_dump') else bundle.gap_report.dict()
            gap_json = json.dumps(gap_dict, ensure_ascii=False, indent=2).encode('utf-8')
            if not upload_and_track("gaps_json", "gaps.json", gap_json, "application/json"):
                storage_errors.append("gaps_json")
        
        # 5. Trace JSONL (from workspace data/traces)
        workspace_root = Path(__file__).parent.parent.parent.parent
        trace_path = workspace_root / "data" / "traces" / f"{run_id}.trace.jsonl"
        if trace_path.exists():
            with open(trace_path, "rb") as f:
                trace_data = f.read()
            if not upload_and_track("trace_jsonl", "trace.jsonl", trace_data, "application/jsonl"):
                storage_errors.append("trace_jsonl")
        
        # 6. Bundle zip (if available)
        if hasattr(bundle, 'zip_bytes') and bundle.zip_bytes:
            if not upload_and_track("bundle_zip", "bundle.zip", bundle.zip_bytes, "application/zip"):
                storage_errors.append("bundle_zip")
        
        # ============================================================
        # Step 3: Generate manifest.json + checksums.txt
        # ============================================================
        logger.info(f"[Step 3] Generating manifest and checksums for run {run_id}")
        
        # Get run metadata for fingerprints
        run_record = db.get(RunDB, run_id)
        fingerprints = Fingerprints(
            config_fingerprint=run_record.config_fingerprint if run_record else None,
            rules_version=run_record.rules_version if run_record else None,
            glossary_version=run_record.glossary_version if run_record else None,
            index_version=run_record.index_version if run_record else None,
            prompts_hash=run_record.prompts_hash if run_record else None,
        )
        
        manifest_meta = ManifestMeta(
            session_id=session_id,
            run_id=run_id,
            bundle_version=run_record.bundle_version if run_record else 1,
            domain=bundle.domain if hasattr(bundle, 'domain') else None,
            summary=f"Generated {len(bundle.stories)} stories",
            timezone="UTC",
            generated_at_utc=datetime.now(timezone.utc).isoformat(),
            fingerprints=fingerprints,
        )
        
        # Build checksums.txt
        checksums_bytes = build_checksums_txt(uploaded_files)
        if not upload_and_track("checksums_txt", "checksums.txt", checksums_bytes, "text/plain"):
            storage_errors.append("checksums_txt")
        
        # Build manifest.json (includes checksums file too)
        manifest_bytes = build_manifest_json(manifest_meta, uploaded_files)
        if not upload_and_track("bundle_json", "manifest.json", manifest_bytes, "application/json"):
            storage_errors.append("bundle_json")
        
        logger.info(f"[Step 3] Manifest and checksums generated ({len(uploaded_files)} files tracked)")
        
        # Update final storage status
        update_run_storage_status(db, run_id=run_id, storage_errors=storage_errors if storage_errors else None)
        
        if storage_errors:
            logger.warning(f"[Step 2/3] Storage completed with errors: {storage_errors}")
        else:
            logger.info(f"[Step 2/3] All storage uploads succeeded")
        
        # Update in-memory state for SSE
        set_status(session_id, RunStatus.COMPLETED)
        set_session_status(session_id, "completed")
        
        await emit_run_event(
            session_id,
            type="run_completed",
            data={
                "message": f"L3 pipeline completed with {len(bundle.stories)} stories",
                "session_id": session_id,
                "story_count": len(bundle.stories),
                "storage_errors": storage_errors if storage_errors else None,
            },
        )
    except Exception as e:  # noqa: BLE001
        logger.error("Background L3 pipeline failed", exc_info=e)
        store_error(session_id, str(e))
        
        # Update run status in DB
        repo.update_run_status(
            db,
            run_id=run_id,
            status=RunLifecycle.FAILED,
            summary=str(e),
        )
        
        set_status(session_id, RunStatus.FAILED)
        set_session_status(session_id, "failed")
        
        await emit_run_event(
            session_id,
            type="run_failed",
            data={"message": "L3 pipeline failed", "session_id": session_id, "error": str(e)},
        )
    finally:
        db.close()


@router.post("/run/{session_id}", response_model=OkEnvelope)
async def start_run(session_id: str, brief: BriefInput, background_tasks: BackgroundTasks, db: DBSession = Depends(get_db)):
    """
    Start a new L3 pipeline run for a given session.
    
    Creates a persistent Run record in the database.
    """
    # Create persistent run record
    run = repo.create_run(
        db,
        session_id=session_id,
        status="running",
        config_json={
            "provider": "gemini",
            "model_id": "gemini-2.0-flash",
            "temperature": 0.0,
            "seed": 42,
        },
    )
    
    # Initialize in-memory state (for SSE streaming) with run_id
    init_run(session_id, run_id=run.id)
    set_status(session_id, RunStatus.RUNNING)
    set_session_status(session_id, "running")

    # Kick off the orchestrator in the background
    background_tasks.add_task(_background_run, session_id, run.id, brief)

    return OkEnvelope(ok=True, data={
        "run_id": run.id,
        "session_id": session_id,
        "status": "running",
        "created_at": run.created_at.isoformat(),
    })
