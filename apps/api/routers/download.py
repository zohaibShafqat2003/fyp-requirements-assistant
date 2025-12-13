from fastapi import APIRouter
from typing import Any, Dict, Optional
from schemas import BundleLinks, OkEnvelope
from orchestrator.store import get_result, get_status, RunStatus

router = APIRouter()


@router.get("/{session_id}", response_model=OkEnvelope)
async def get_bundle_links(session_id: str):
    """
    For MVP, expose minimal artifact info derived from SrsBundleLite.

    UI expects an envelope with bundle_links. If run not completed,
    return None to show "Not ready yet..." in UI.
    """
    status = get_status(session_id)
    bundle = get_result(session_id)

    if status != RunStatus.COMPLETED or bundle is None:
        # Not ready yet → front-end keeps showing "Not ready yet..."
        return OkEnvelope(ok=True, data=None)

    # For now, we don't have real files, so return placeholder URLs.
    # Later L5 composer will write files to disk and we'll update these.
    base = f"/stub/{session_id}"
    links = BundleLinks(
        stories_url=f"{base}/stories.md",
        srs_url=f"{base}/srs.md",
        matrix_url=f"{base}/matrix.csv",
        quality_url=f"{base}/quality.json",
        trace_url=f"{base}/trace.jsonl",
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
