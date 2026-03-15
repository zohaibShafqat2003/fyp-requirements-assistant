# -*- coding: utf-8 -*-
"""
Step 2: Write-through persistence for run outputs.

This module provides the core DB write-through function that:
1. Persists normalized outputs (stories, nfrs, apis) to Postgres
2. Persists quality_reports and gap_reports (1 per run)
3. Updates run metadata (domain, summary, stats)
4. Uses proper status transitions (running → persisted_db → persisted_storage)

Design principles:
- DB commit is fast + transactional (all-or-nothing)
- Storage is slow + flaky → retryable, non-fatal
- "At least DB truth" even if storage fails
"""
import hashlib
import json
import logging
import time
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from db import repo
from db.models import RunDB, StoryDB, NfrDB, ApiDB, QualityReportDB, GapReportDB
from schemas import Story
from validate.models import QualityReport, GapReport

logger = logging.getLogger(__name__)


# Status constants for run lifecycle
class RunLifecycle:
    """Run status values for Step 2 write-through persistence."""
    RUNNING = "running"
    PERSISTED_DB = "persisted_db"           # DB rows inserted successfully
    PERSISTED_STORAGE = "persisted_storage"  # All storage uploads succeeded
    COMPLETED_WITH_STORAGE_ERRORS = "completed_with_storage_errors"  # DB ok, some uploads failed
    FAILED = "failed"


def compute_config_fingerprint(config: Dict) -> str:
    """
    Compute SHA-256 fingerprint of config for quick comparison.
    
    Sorts keys to ensure deterministic hashing.
    """
    canonical = json.dumps(config, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()[:16]


def _story_to_db_dict(
    story: Story,
    session_id: str,
    run_id: str,
) -> Dict[str, Any]:
    """Convert Story schema to dict for DB insertion."""
    return {
        "story_id": story.id,
        "session_id": session_id,
        "run_id": run_id,
        "journey": story.journey,
        "persona": story.persona,
        "title": story.title,
        "story": story.story,
        "objective": story.objective,
        "flow": story.flow if story.flow else None,
        "ac": story.ac if story.ac else None,
        "tags": story.tags if story.tags else None,
        "nfr_ids": story.linked_nfr_ids if hasattr(story, 'linked_nfr_ids') else None,
    }


def persist_run_outputs(
    db: Session,
    *,
    run_id: str,
    session_id: str,
    stories: List[Story],
    quality_report: Optional[QualityReport] = None,
    gap_report: Optional[GapReport] = None,
    domain: Optional[str] = None,
    summary: Optional[str] = None,
    stats: Optional[Dict] = None,
    nfrs: Optional[List[Dict]] = None,
    apis: Optional[List[Dict]] = None,
    rules_version: Optional[str] = None,
) -> bool:
    """
    Persist all structured run outputs to Postgres.
    
    This is the "must succeed" step - if DB persistence fails, the run fails.
    
    Flow:
    1. Begin transaction (implicit)
    2. Insert/merge stories
    3. Insert/merge nfrs (if provided)
    4. Insert/merge apis (if provided)
    5. Insert quality report (1 per run)
    6. Insert gap report (1 per run)
    7. Update run: domain, summary, stats, status="persisted_db"
    8. Commit
    
    Args:
        db: Database session
        run_id: Run identifier
        session_id: Session identifier
        stories: List of Story objects from BusinessAnalyst
        quality_report: L4 quality report (optional)
        gap_report: L4 gap report (optional)
        domain: Detected domain
        summary: Run summary
        stats: Run statistics
        nfrs: List of NFR dicts (optional, may be derived from gap_report)
        apis: List of API dicts (optional, may be inferred from stories)
        rules_version: L4 rules version used
        
    Returns:
        True if all DB writes succeeded
        
    Raises:
        Exception if DB persistence fails (run should be marked failed)
    """
    logger.info(f"[Step 2] Persisting outputs for run {run_id}: {len(stories)} stories")
    
    try:
        # 1. Insert stories (use upsert-like behavior for idempotency)
        for story in stories:
            story_dict = _story_to_db_dict(story, session_id, run_id)
            
            # Check if exists (for idempotency on retry)
            existing = db.query(StoryDB).filter_by(
                run_id=run_id, 
                story_id=story.id
            ).first()
            
            if existing:
                # Update existing
                for k, v in story_dict.items():
                    if k not in ("story_id", "session_id", "run_id"):
                        setattr(existing, k, v)
                existing.version = (existing.version or 1) + 1
            else:
                # Insert new
                db.add(StoryDB(**story_dict))
        
        logger.info(f"  - Persisted {len(stories)} stories")
        
        # 2. Insert NFRs (if provided)
        if nfrs:
            for nfr in nfrs:
                existing = db.query(NfrDB).filter_by(
                    run_id=run_id,
                    nfr_id=nfr.get("nfr_id") or nfr.get("id")
                ).first()
                
                if not existing:
                    db.add(NfrDB(
                        nfr_id=nfr.get("nfr_id") or nfr.get("id"),
                        session_id=session_id,
                        run_id=run_id,
                        nfr_class=nfr.get("nfr_class") or nfr.get("category", "general"),
                        text=nfr.get("text", ""),
                        sla=nfr.get("sla") or nfr.get("metric"),
                    ))
            logger.info(f"  - Persisted {len(nfrs)} NFRs")
        
        # 3. Insert APIs (if provided)
        if apis:
            for api in apis:
                existing = db.query(ApiDB).filter_by(
                    run_id=run_id,
                    method=api.get("method"),
                    path=api.get("path")
                ).first()
                
                if not existing:
                    db.add(ApiDB(
                        api_id=api.get("api_id") or f"api-{api.get('method')}-{api.get('path', '').replace('/', '-')}",
                        session_id=session_id,
                        run_id=run_id,
                        method=api.get("method"),
                        path=api.get("path"),
                        io_schema=api.get("io_schema") or {
                            "req_schema": api.get("req_schema"),
                            "res_schema": api.get("res_schema"),
                        },
                    ))
            logger.info(f"  - Persisted {len(apis)} APIs")
        
        # 4. Insert quality report (1 per run, upsert)
        if quality_report:
            existing_qr = db.query(QualityReportDB).filter_by(run_id=run_id).first()
            
            qr_data = quality_report.model_dump() if hasattr(quality_report, 'model_dump') else quality_report.dict()
            
            if existing_qr:
                existing_qr.averages = qr_data.get("global_summary", qr_data.get("averages", {}))
                existing_qr.per_story = qr_data.get("story_qualities", qr_data.get("per_story", []))
                existing_qr.rules_version = rules_version
            else:
                db.add(QualityReportDB(
                    session_id=session_id,
                    run_id=run_id,
                    averages=qr_data.get("global_summary", qr_data.get("averages", {})),
                    per_story=qr_data.get("story_qualities", qr_data.get("per_story", [])),
                    rules_version=rules_version,
                ))
            logger.info("  - Persisted quality report")
        
        # 5. Insert gap report (1 per run, upsert)
        if gap_report:
            existing_gr = db.query(GapReportDB).filter_by(run_id=run_id).first()
            
            gr_data = gap_report.model_dump() if hasattr(gap_report, 'model_dump') else gap_report.dict()
            
            if existing_gr:
                existing_gr.items = gr_data.get("gap_items", gr_data.get("items", []))
                existing_gr.coverage = gr_data.get("coverage", {})
            else:
                db.add(GapReportDB(
                    session_id=session_id,
                    run_id=run_id,
                    items=gr_data.get("gap_items", gr_data.get("items", [])),
                    coverage=gr_data.get("coverage", {}),
                ))
            logger.info("  - Persisted gap report")
        
        # 6. Update run metadata and status
        run = db.get(RunDB, run_id)
        if run:
            run.domain = domain
            run.summary = summary or f"Generated {len(stories)} stories"
            run.stats_json = stats or {
                "story_count": len(stories),
                "nfr_count": len(nfrs) if nfrs else 0,
                "api_count": len(apis) if apis else 0,
            }
            run.status = RunLifecycle.PERSISTED_DB
            run.completed_at = datetime.now(timezone.utc)
            logger.info(f"  - Updated run status to {RunLifecycle.PERSISTED_DB}")
        
        # 7. Commit transaction
        try:
            db.commit()
            logger.info(f"[Step 2] DB write-through completed for run {run_id}")
        except Exception:
            db.rollback()
            raise
        
        return True
        
    except IntegrityError as e:
        db.rollback()
        logger.error(f"[Step 2] DB integrity error for run {run_id}: {e}")
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"[Step 2] DB persistence failed for run {run_id}: {e}")
        raise


def update_run_storage_status(
    db: Session,
    *,
    run_id: str,
    storage_errors: Optional[List[str]] = None,
) -> None:
    """
    Update run status after storage upload phase.
    
    If all uploads succeeded → persisted_storage
    If some failed → completed_with_storage_errors (with failed kinds in stats)
    
    Args:
        db: Database session
        run_id: Run identifier
        storage_errors: List of artifact kinds that failed to upload
    """
    from sqlalchemy.orm.attributes import flag_modified
    
    run = db.get(RunDB, run_id)
    if not run:
        logger.warning(f"Run {run_id} not found for storage status update")
        return
    
    if storage_errors:
        run.status = RunLifecycle.COMPLETED_WITH_STORAGE_ERRORS
        # Create new dict to ensure SQLAlchemy detects the change
        stats = dict(run.stats_json) if run.stats_json else {}
        stats["storage_errors"] = storage_errors
        run.stats_json = stats
        flag_modified(run, "stats_json")  # Explicitly mark as modified
        logger.info(f"Run {run_id} completed with storage errors: {storage_errors}")
    else:
        run.status = RunLifecycle.PERSISTED_STORAGE
        logger.info(f"Run {run_id} fully persisted (DB + storage)")
    
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise


def upload_artifact_with_retry(
    upload_fn,
    *,
    kind: str,
    max_retries: int = 3,
    base_delay: float = 0.5,
) -> bool:
    """
    Upload artifact with exponential backoff retry.
    
    Args:
        upload_fn: Callable that performs the upload (should raise on failure)
        kind: Artifact kind for logging
        max_retries: Maximum number of retry attempts
        base_delay: Base delay in seconds for exponential backoff
        
    Returns:
        True if upload succeeded, False if all retries failed
    """
    for attempt in range(max_retries):
        try:
            upload_fn()
            return True
        except Exception as e:
            if attempt < max_retries - 1:
                delay = base_delay * (2 ** attempt)
                logger.warning(f"Upload {kind} failed (attempt {attempt + 1}/{max_retries}), retrying in {delay}s: {e}")
                time.sleep(delay)
            else:
                logger.error(f"Upload {kind} failed after {max_retries} attempts: {e}")
                return False
    return False

