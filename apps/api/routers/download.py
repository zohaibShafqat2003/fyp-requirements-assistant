from fastapi import APIRouter
from schemas import BundleLinks, OkEnvelope

router = APIRouter()


@router.get("/{session_id}", response_model=OkEnvelope)
async def get_bundle_links(session_id: str):
    base = f"/stub/{session_id}"

    links = BundleLinks(
        stories_url=f"{base}/stories.md",
        srs_url=f"{base}/srs.md",
        matrix_url=f"{base}/matrix.csv",
        quality_url=f"{base}/quality.json",
        trace_url=f"{base}/trace.jsonl",
        zip_url=f"{base}/bundle.zip",
    )

    return OkEnvelope(ok=True, data=links)
