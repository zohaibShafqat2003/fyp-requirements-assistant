from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException

from rag.models import RagSearchRequest, RagSearchResponse
from rag.index import (
    search as rag_search,
    is_ready,
    get_index_identity,
    get_manifest_hash,
)
from rag.glossary import load_glossary, DomainGlossary

router = APIRouter(tags=["rag"])

# api/routers/rag.py  -> parent = api  -> /rag/data
DATA_DIR = Path(__file__).parents[1] / "rag" / "data"


def _manifest_response_fields(manifest: dict) -> tuple[str, str, dict]:
    """Return corpus/index fields compatible with both legacy and v2 manifests."""
    corpus_version = manifest.get("corpus_version")
    if not corpus_version:
        domain = manifest.get("domain", "unknown")
        index_version = manifest.get("index_version", "unknown")
        corpus_version = f"{domain}-{index_version}"

    index_type = manifest.get("faiss_type") or manifest.get("faiss", {}).get("index_type", "FlatIP")
    index_params = manifest.get("faiss_params") or manifest.get("faiss", {}).get("params", {})
    return corpus_version, index_type, index_params


@router.get("/ready")
def rag_ready():
    """
    Check RAG readiness and return loaded index identity.
    
    Response includes:
    - ready: bool
    - identity: loaded index metadata (domain, versions, manifest_hash)
    
    The manifest_hash can be used for run pinning (exact replay).
    """
    if not is_ready():
        raise HTTPException(status_code=503, detail="RAG index not ready")
    
    identity = get_index_identity()
    manifest_hash = get_manifest_hash()
    
    return {
        "ok": True,
        "data": {
            "ready": True,
            "rag_manifest_hash": manifest_hash,
            "identity": identity,
        },
    }


@router.post("/search")
def rag_search_endpoint(req: RagSearchRequest):
    if not req.filters.domain:
        raise HTTPException(status_code=400, detail="Domain is required")

    try:
        hits, manifest = rag_search(
            query=req.query,
            filters=req.filters,
            k=req.k,
        )
    except ValueError as e:
        # e.g. unknown domain from index/glossary
        raise HTTPException(status_code=404, detail=str(e))

    corpus_version, index_type, index_params = _manifest_response_fields(manifest)
    resp = RagSearchResponse(
        hits=hits,
        corpus_version=corpus_version,
        index_type=index_type,
        index_params=index_params,
    )
    return {"ok": True, "data": resp}


@router.get("/glossary/{domain}")
def rag_glossary(domain: str):
    # dynamic: look for data/<domain>/domain-glossary.yaml
    glossary_path = DATA_DIR / domain / "domain-glossary.yaml"
    if not glossary_path.exists():
        raise HTTPException(status_code=404, detail="Glossary not found for this domain")

    glossary: DomainGlossary = load_glossary(glossary_path)

    if domain not in glossary.list_domains():
        raise HTTPException(status_code=404, detail="Unknown domain in glossary")

    dom = glossary.get_domain(domain)
    return {
        "ok": True,
        "data": {
            "domain": domain,
            "glossary_version": glossary.glossary_version,
            "canonicals": dom.get("canonicals", {}),
            "verbs": dom.get("verbs", []),
            "entities": dom.get("entities", []),
            "stop_terms": dom.get("stop_terms", []),
        },
    }
