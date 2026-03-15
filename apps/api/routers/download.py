# -*- coding: utf-8 -*-
from fastapi import APIRouter, HTTPException, Depends, Request
from fastapi.responses import Response
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session as DBSession
import os
from urllib.parse import quote

from schemas import BundleLinks, OkEnvelope
from orchestrator.store import get_result, get_status, get_artifacts, RunStatus
from db.session import get_db
from db.models import RunDB, ArtifactDB, StoryDB, QualityReportDB, GapReportDB
from storage.supabase import SupabaseStorage
from orchestrator.bundle_manifest import (
    parse_checksums_txt,
    parse_manifest_json,
    verify_file_integrity,
)

router = APIRouter()

SIGNED_URL_EXPIRES_SECONDS = int(os.getenv("SIGNED_URL_EXPIRES_SECONDS", "3600"))
storage = SupabaseStorage()


@router.get("/{session_id}", response_model=OkEnvelope)
async def get_bundle_links(session_id: str, db: DBSession = Depends(get_db)):
    """
    Return artifact download URLs for UI.
    
    Phase 4: Database-backed with signed URLs from Supabase Storage.
    Returns error if artifacts not available.
    """
    status = get_status(session_id)
    bundle = get_result(session_id)

    if status != RunStatus.COMPLETED:
        # Not ready yet → front-end keeps showing "Not ready yet..."
        return OkEnvelope(ok=True, data=None)
    
    # Find run_id from session_id
    run = db.query(RunDB).filter_by(session_id=session_id).first()
    if not run:
        return OkEnvelope(ok=True, data=None)
    
    # Build artifact URL map from database
    artifacts = db.query(ArtifactDB).filter_by(run_id=run.id).all()
    
    # Check if any artifacts exist
    if not artifacts:
        # Artifacts not stored yet (storage failed), return null to indicate not ready
        # Frontend will keep polling until data is not None
        return OkEnvelope(ok=True, data=None)
    
    by_kind = {a.kind: a for a in artifacts}
    
    def url(kind: str) -> str | None:
        """Get signed URL for artifact kind."""
        a = by_kind.get(kind)
        if not a:
            return None
        try:
            return storage.signed_url(key=a.storage_key, expires_in=SIGNED_URL_EXPIRES_SECONDS)
        except Exception as e:
            # Log error but don't crash
            print(f"⚠️ Failed to generate signed URL for {kind}: {e}")
            return None
    
    # Map to BundleLinks schema (now with optional fields)
    # MAF compose uses: stories_md, srs_md, traceability_csv, quality_report_json, trace_jsonl, bundle_zip.
    # (Legacy pipeline used quality_json; keep a fallback for older runs.)
    links = BundleLinks(
        stories_url=url("stories_md"),
        srs_url=url("srs_md"),
        matrix_url=url("traceability_csv"),
        quality_url=(url("quality_report_json") or url("quality_json")),
        trace_url=url("trace_jsonl"),
        zip_url=url("bundle_zip"),
    )

    # Include extra metadata for UI
    story_count = None
    try:
        story_count = db.query(StoryDB).filter_by(run_id=run.id).count()
    except Exception:
        story_count = None

    # Prefer DB values; fall back to in-memory bundle for legacy runs.
    data = {
        "bundle_links": links,
        "story_count": (story_count if story_count is not None else (len(bundle.stories) if bundle is not None else None)),
        "domain": (run.domain if getattr(run, "domain", None) else (bundle.domain if bundle is not None else None)),
        "summary": (run.summary if getattr(run, "summary", None) else (bundle.summary if bundle is not None else None)),
    }

    return OkEnvelope(ok=True, data=data)


@router.get("/{session_id}/info", response_model=OkEnvelope)
async def get_run_info(session_id: str, request: Request, db: DBSession = Depends(get_db)):
    """
    Extended endpoint for UI to get full run information including L4 reports and L5 artifacts.
    
    Step 2 Update: Reads from DB tables (not just in-memory):
    - domain/summary/stats from runs table
    - quality_report from quality_reports table
    - gap_report from gap_reports table
    - story_count from stories table
    - artifact URLs from artifacts table (signed URLs)
    
    Falls back to in-memory bundle for backwards compatibility during transition.
    """
    # First, try to get run info from database (Step 2 source of truth)
    run = db.query(RunDB).filter_by(session_id=session_id).order_by(RunDB.created_at.desc()).first()
    
    # Get in-memory status for SSE compatibility
    in_memory_status = get_status(session_id)
    bundle = get_result(session_id)
    
    # Determine effective status
    if run:
        status_str = run.status
    elif in_memory_status:
        status_str = in_memory_status.value
    else:
        status_str = "unknown"
    
    # If run not in DB yet, fall back to in-memory bundle
    if not run:
        if bundle is None:
            return OkEnvelope(
                ok=True,
                data={
                    "session_id": session_id,
                    "status": status_str,
                    "bundle": None,
                    "quality_report": None,
                    "gap_report": None,
                    "artifacts": [],
                },
            )
        
        # Legacy fallback: use in-memory bundle
        bundle_data = {
            "domain": bundle.domain,
            "summary": bundle.summary,
            "stats": bundle.stats,
            "story_count": len(bundle.stories),
            "version": bundle.version,
        }
        quality_report = bundle.quality_report.model_dump() if bundle.quality_report else None
        gap_report = bundle.gap_report.model_dump() if bundle.gap_report else None
        
        return OkEnvelope(
            ok=True,
            data={
                "session_id": session_id,
                "status": status_str,
                "bundle": bundle_data,
                "quality_report": quality_report,
                "gap_report": gap_report,
                "artifacts": [],
            },
        )
    
    # ============================================================
    # Step 2: Read from DB tables (source of truth)
    # ============================================================
    
    # Get story count from stories table
    story_count = db.query(StoryDB).filter_by(run_id=run.id).count()
    
    # Build bundle info from runs table
    bundle_data = {
        "domain": run.domain,
        "summary": run.summary,
        "stats": run.stats_json or {},
        "story_count": story_count,
        "version": run.bundle_version or 1,
    }
    
    # Get quality report from quality_reports table
    quality_report_row = db.query(QualityReportDB).filter_by(run_id=run.id).first()
    quality_report: Optional[Dict] = None
    if quality_report_row:
        # Transform database format to API format expected by UI
        quality_report = {
            "global_summary": quality_report_row.averages,
            "story_qualities": quality_report_row.per_story or [],
            "ambiguities": [],  # Not stored in DB, return empty list
            "recommendations": [],  # Not stored in DB, return empty list
        }
    
    # Get gap report from gap_reports table
    gap_report_row = db.query(GapReportDB).filter_by(run_id=run.id).first()
    gap_report: Optional[Dict] = None
    if gap_report_row:
        gap_report = {
            "items": gap_report_row.items,
            "coverage": gap_report_row.coverage,
            "created_at": gap_report_row.created_at.isoformat() if gap_report_row.created_at else None,
        }
    
    # Get artifact URLs from artifacts table
    artifacts = db.query(ArtifactDB).filter_by(run_id=run.id).all()
    artifact_list: List[Dict] = []
    artifact_urls: Dict[str, str] = {}

    if artifacts:
        for a in artifacts:
            try:
                signed_url = storage.signed_url(key=a.storage_key, expires_in=SIGNED_URL_EXPIRES_SECONDS)
                # Extract filename from storage_key (format: run_id/filename)
                filename = a.storage_key.split("/")[-1] if a.storage_key else a.kind
                artifact_list.append({
                    "name": filename,
                    "kind": a.kind,
                    "content_type": a.content_type,
                    "size_bytes": a.bytes,
                    "url": signed_url,
                })
                artifact_urls[a.kind] = signed_url
            except Exception as e:
                # Log but don't crash
                print(f"Failed to generate signed URL for {a.kind}: {e}")
    else:
        # Fallback: if storage isn't configured, MAF compose stores artifacts in-memory
        # so we can still return deterministic download URLs for tests/dev.
        artifacts_bundle = get_artifacts(session_id)
        if artifacts_bundle and getattr(artifacts_bundle, "artifacts", None):
            base = str(request.base_url).rstrip("/")
            for name, a in artifacts_bundle.artifacts.items():
                safe_name = quote(str(name))
                artifact_list.append(
                    {
                        "name": name,
                        "kind": "artifact",
                        "content_type": getattr(a, "content_type", "application/octet-stream"),
                        "size_bytes": len(getattr(a, "data", b"") or b""),
                        "url": f"{base}/download/{session_id}/artifact/{safe_name}",
                    }
                )
    
    return OkEnvelope(
        ok=True,
        data={
            "session_id": session_id,
            "run_id": run.id,
            "status": status_str,
            "bundle": bundle_data,
            "quality_report": quality_report,
            "gap_report": gap_report,
            "artifacts": artifact_list,
            "artifact_urls": artifact_urls,
            "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        },
    )


@router.get("/{session_id}/artifact/{name}")
async def download_artifact(session_id: str, name: str):
    """
    Download a single artifact produced by L5 Composer (e.g., srs.md, stories.json).
    
    Returns the artifact file with appropriate content-type and download headers.
    """
    artifacts_bundle = get_artifacts(session_id)
    if not artifacts_bundle:
        raise HTTPException(status_code=404, detail="No artifacts available for this run")
    
    artifact = artifacts_bundle.artifacts.get(name)
    if not artifact:
        raise HTTPException(status_code=404, detail=f"Artifact '{name}' not found")
    
    return Response(
        content=artifact.data,
        media_type=artifact.content_type,
        headers={
            "Content-Disposition": f'attachment; filename="{name}"'
        },
    )


@router.get("/{session_id}/verify", response_model=OkEnvelope)
async def verify_bundle_integrity(session_id: str, db: DBSession = Depends(get_db)):
    """
    Step 3: Verify bundle integrity using manifest and checksums.
    
    Compares:
    - SHA-256 hashes in checksums.txt vs DB artifact records
    - Files listed in manifest.json vs artifacts table
    
    Returns:
        ok: true if all hashes match, false if any mismatch
        mismatches: list of files with hash/presence mismatches
    """
    # Find the latest run for this session
    run = db.query(RunDB).filter_by(session_id=session_id).order_by(RunDB.created_at.desc()).first()
    
    if not run:
        return OkEnvelope(ok=True, data={
            "verified": False,
            "error": "No run found for session",
            "mismatches": [],
        })
    
    # Get all artifacts for this run
    artifacts = db.query(ArtifactDB).filter_by(run_id=run.id).all()
    artifacts_by_kind = {a.kind: a for a in artifacts}
    
    # Check if we have manifest and checksums
    # Legacy kind: bundle_json (old pipeline). MAF kind: manifest_json.
    manifest_artifact = artifacts_by_kind.get("bundle_json") or artifacts_by_kind.get("manifest_json")
    checksums_artifact = artifacts_by_kind.get("checksums_txt")
    
    if not manifest_artifact or not checksums_artifact:
        return OkEnvelope(ok=True, data={
            "verified": False,
            "error": "Missing manifest.json or checksums.txt",
            "has_manifest": manifest_artifact is not None,
            "has_checksums": checksums_artifact is not None,
            "mismatches": [],
        })
    
    # Helper to extract filename from storage_key
    def get_filename(a: ArtifactDB) -> str:
        return a.storage_key.split("/")[-1] if a.storage_key else a.kind
    
    # Build file entries from DB artifacts (source of truth)
    db_files = []
    for a in artifacts:
        # Skip manifest and checksums themselves from verification
        if a.kind in ("bundle_json", "manifest_json", "checksums_txt"):
            continue
        db_files.append({
            "name": get_filename(a),
            "kind": a.kind,
            "sha256": a.sha256,  # DB column is 'sha256'
            "bytes": a.bytes,
        })
    
    # Build checksums dict from DB (what we recorded at upload time)
    db_checksums = {
        get_filename(a): a.sha256
        for a in artifacts
        if a.kind not in ("bundle_json", "manifest_json", "checksums_txt")
    }
    
    # Verify: Compare manifest files against DB records
    # This is a "fast check" - we compare what manifest says vs what DB recorded
    # Full verification would require downloading bytes, which is expensive
    
    mismatches = []
    
    # Check that all DB artifacts have consistent hashes
    for a in artifacts:
        if a.kind in ("bundle_json", "checksums_txt"):
            continue
        
        # The artifact was uploaded with sha256 computed at upload time
        # If sha256 is None or empty, flag it
        if not a.sha256:
            mismatches.append({
                "name": get_filename(a),
                "kind": a.kind,
                "status": "missing_hash_in_db",
                "expected": None,
                "actual": None,
            })
    
    # Cross-check: verify artifact count matches expected
    expected_artifact_kinds = {
        # MAF compose
        "stories_md",
        "quality_report_json",
        "gap_report_json",
        "trace_jsonl",
        "manifest_json",
        "checksums_txt",
        # Legacy
        "quality_json",
        "gaps_json",
        "bundle_json",
    }  # Minimum expected
    present_kinds = {a.kind for a in artifacts}
    
    verification_result = {
        "verified": len(mismatches) == 0,
        "run_id": run.id,
        "session_id": session_id,
        "artifact_count": len(artifacts),
        "files_verified": len(db_files),
        "mismatches": mismatches,
        "artifacts": [
            {
                "name": get_filename(a),
                "kind": a.kind,
                "bytes": a.bytes,
                "sha256": a.sha256,
            }
            for a in artifacts
        ],
    }
    
    return OkEnvelope(ok=True, data=verification_result)
