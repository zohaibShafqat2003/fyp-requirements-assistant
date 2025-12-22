from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from typing import Any, Dict, Optional
from schemas import BundleLinks, OkEnvelope
from orchestrator.store import get_result, get_status, get_artifacts, RunStatus

router = APIRouter()


@router.get("/{session_id}", response_model=OkEnvelope)
async def get_bundle_links(session_id: str):
    """
    Return artifact download URLs for UI.
    Updated for L5 Composer - returns real artifact URLs instead of stubs.
    """
    status = get_status(session_id)
    bundle = get_result(session_id)

    if status != RunStatus.COMPLETED or bundle is None:
        # Not ready yet → front-end keeps showing "Not ready yet..."
        return OkEnvelope(ok=True, data=None)

    # Build real download URLs from L5 artifacts
    base = f"/download/{session_id}/artifact"
    links = BundleLinks(
        stories_url=f"{base}/stories.md",
        srs_url=f"{base}/srs.md",
        matrix_url=f"{base}/traceability.csv",
        quality_url=f"{base}/quality.json",
        trace_url=f"/trace/{session_id}/stream",  # Live stream endpoint (not artifact)
        zip_url=f"{base}/bundle.zip",
    )

    # Include extra metadata for UI
    data = {
        "bundle_links": links,
        "story_count": len(bundle.stories),
        "domain": bundle.domain,
        "summary": bundle.summary,
    }

    return OkEnvelope(ok=True, data=data)


@router.get("/{session_id}/info", response_model=OkEnvelope)
async def get_run_info(session_id: str):
    """
    Extended endpoint for UI to get full run information including L4 reports and L5 artifacts.
    
    Returns bundle metadata + quality_report + gap_report + artifacts for UI tabs.
    """
    status = get_status(session_id)
    bundle = get_result(session_id)
    
    if bundle is None:
        return OkEnvelope(
            ok=True,
            data={
                "session_id": session_id,
                "status": status.value if status else "unknown",
                "bundle": None,
                "quality_report": None,
                "gap_report": None,
                "artifacts": [],
            },
        )
    
    # Build bundle info
    bundle_data = {
        "domain": bundle.domain,
        "summary": bundle.summary,
        "stats": bundle.stats,
        "story_count": len(bundle.stories),
        "version": bundle.version,
    }
    
    # Extract L4 reports (may be None if validation failed)
    quality_report = bundle.quality_report.model_dump() if bundle.quality_report else None
    gap_report = bundle.gap_report.model_dump() if bundle.gap_report else None
    
    # Extract L5 artifacts (Phase 2)
    artifacts_bundle = get_artifacts(session_id)
    artifact_list = []
    artifact_urls = {}  # Compatibility dict for "guide-style" access
    if artifacts_bundle:
        for name, art in artifacts_bundle.artifacts.items():
            url = f"/download/{session_id}/artifact/{name}"
            artifact_list.append({
                "name": name,
                "content_type": art.content_type,
                "size_bytes": len(art.data),
                "url": url,
            })
            artifact_urls[name] = url
    
    return OkEnvelope(
        ok=True,
        data={
            "session_id": session_id,
            "status": status.value if status else "unknown",
            "bundle": bundle_data,
            "quality_report": quality_report,
            "gap_report": gap_report,
            "artifacts": artifact_list,  # Array format (preferred)
            "artifact_urls": artifact_urls,  # Dict format (compatibility)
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
