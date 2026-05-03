# -*- coding: utf-8 -*-
"""MAF test endpoints.



Phase 3: Hello World deterministic workflow (no LLM) with Postgres checkpoints.

Phase 7: Thread + checkpoint audit endpoints.

Phase F: Replay guard + resume endpoint.



This router is intentionally minimal and intended for testing the MAF integration

path without running the full pipeline.

"""



from __future__ import annotations



import asyncio

import json

import logging

import os

from pathlib import Path

import uuid

from typing import Any



from fastapi import APIRouter, Body, HTTPException, Query, Request

from fastapi.responses import RedirectResponse, StreamingResponse

from pydantic import BaseModel



from config import settings



logger = logging.getLogger("maf.router")


_RAG_DATA_DIR = Path(__file__).parents[1] / "rag" / "data"
_DEBUG_STORY_INDEX_CACHE: dict[str, dict[str, dict[str, Any]]] = {}
_DEBUG_STORY_FIELDS = (
    "id",
    "domain",
    "journey",
    "persona",
    "title",
    "summary",
    "story_text",
    "business_objective",
    "business_object",
    "module",
    "capability_group",
    "process_flow",
    "acceptance_criteria",
    "tags",
    "keywords",
    "doc_kind",
    "source",
    "quality_tier",
    "source_quality",
)


def _load_debug_story_index(domain: str) -> dict[str, dict[str, Any]]:
    """Load a lightweight story lookup index for debug enrichment."""
    domain_norm = str(domain or "").strip().lower()
    if not domain_norm:
        return {}
    cached = _DEBUG_STORY_INDEX_CACHE.get(domain_norm)
    if cached is not None:
        return cached

    story_map: dict[str, dict[str, Any]] = {}
    candidates = [
        _RAG_DATA_DIR / domain_norm / "stories.jsonl",
        _RAG_DATA_DIR / domain_norm / "stories.gold.jsonl",
    ]

    for path in candidates:
        if not path.exists():
            continue
        try:
            with path.open("r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        row = json.loads(line)
                    except Exception:
                        continue
                    sid = str(row.get("id") or "").strip()
                    if not sid or sid in story_map:
                        continue
                    story_map[sid] = {k: row.get(k) for k in _DEBUG_STORY_FIELDS}
        except Exception:
            continue

    _DEBUG_STORY_INDEX_CACHE[domain_norm] = story_map
    return story_map


def _enrich_debug_hits(hits: list[Any], fallback_domain: str | None = None) -> list[dict[str, Any]]:
    """Attach source story details to each debug RAG hit when possible."""
    fallback = str(fallback_domain or "").strip().lower()
    out: list[dict[str, Any]] = []
    for hit in hits:
        if not isinstance(hit, dict):
            out.append({"value": hit})
            continue

        merged = dict(hit)
        sid = str(merged.get("id") or "").strip()
        domain = str(merged.get("domain") or fallback).strip().lower()
        if domain and not merged.get("domain"):
            merged["domain"] = domain

        if sid and domain:
            story = _load_debug_story_index(domain).get(sid)
            if story:
                merged["story_detail"] = story

        out.append(merged)
    return out



_HELLO_BRIEF: dict[str, Any] = {

    "title": "MAF Hello",

    "scope": "Hello-world run used to validate deterministic workflow execution.",

    "constraints": [],

    "domain_hint": None,

}

from maf.runner import run_with_maf

from maf.state.checkpoints import get_latest_checkpoint, load_state_from_checkpoint

from maf.state.state_diff import compute_state_diff_summary

from maf.tools.compose import tool_compose_bundle

from schemas import OkEnvelope





def _normalize_domain_hint(hint: str | None) -> str | None:
    """Map UI domain labels to canonical backend slugs before DDA."""
    if not hint:
        return hint
    _UI_TO_CANONICAL: dict[str, str] = {
        "healthcare": "hospital",
        "health":     "hospital",
        "e-commerce": "ecommerce",
        "e_commerce": "ecommerce",
        "shop":       "ecommerce",
        "education":  "school",
    }
    return _UI_TO_CANONICAL.get(hint.strip().lower(), hint.strip().lower())


# ── Role governance ────────────────────────────────────────────────────────────
# Maps legacy role labels to canonical brief-facing roles.
_ROLE_ALIAS_MAP_COMMON: dict[str, str] = {
    "compliance officer": "Auditor",
    "billing operator":   "Billing Operator",
    "billing staff":      "Billing Operator",
    "staff":              "Staff",
    "it admin":           "Admin",
    "it administrator":   "Admin",
}

_ROLE_ALIAS_MAP_HOSPITAL: dict[str, str] = {
    "admin":                  "Hospital Admin",
    "hospital admin":         "Hospital Admin",
    "hospital administrator": "Hospital Admin",
    "clerk":                  "Receptionist",
    "front desk":             "Receptionist",
    "front desk clerk":       "Receptionist",
    "registration clerk":     "Receptionist",
}


def _canonicalize_roles(raw_roles: list, domain_hint: str | None = None) -> dict:
    """Normalize, alias-map and deduplicate roles from the brief payload.

    Returns a dict matching CanonicalRoleState fields.
    """
    seen: set[str] = set()
    canonical: list[str] = []
    alias_used: dict[str, str] = {}
    domain = _normalize_domain_hint(domain_hint)
    alias_map = dict(_ROLE_ALIAS_MAP_COMMON)
    if domain == "hospital":
        alias_map.update(_ROLE_ALIAS_MAP_HOSPITAL)

    for raw in (raw_roles or []):
        role = " ".join(str(raw or "").strip().split())
        if not role:
            continue
        low = role.lower()
        mapped = alias_map.get(low, role)
        if mapped != role:
            alias_used[role] = mapped
        if mapped not in seen:
            seen.add(mapped)
            canonical.append(mapped)

    source = (
        "brief+alias" if alias_used
        else ("brief" if canonical else "ontology_fallback")
    )
    return {
        "requested_roles": list(raw_roles or []),
        "canonical_roles": canonical,
        "alias_map_used":  alias_used,
        "source":          source,
    }


router = APIRouter()





class MafHelloRequest(BaseModel):

    """Accept brief in three formats (newest first):



    V2 (preferred):

      {"rich_brief": {"schema_version": "v2", "title": "...", "domain": "...", ...}}



    V1 nested:

      {"brief": {"title": "...", "scope": "...", "constraints": [...]}}



    V1 flat (legacy auto-detect):

      {"title": "...", "scope": "...", "constraints": [...]}

    """

    model_config = {"extra": "allow"}        # so top-level title/scope don't get rejected



    run_id:     str | None = None

    session_id: str | None = None

    brief:      dict[str, Any] | None = None

    rich_brief: dict[str, Any] | None = None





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



    # ── Determine the brief ─────────────────────────────────────────

    # Priority: rich_brief (V2) > brief (V1 nested) > flat top-level > defaults



    rich_brief: dict[str, Any] | None = req.rich_brief

    brief = req.brief



    if rich_brief and rich_brief.get("schema_version") == "v2":

        # V2 path: derive backward-compat brief from rich_brief fields
        _v2_domain = _normalize_domain_hint(
            rich_brief.get("domain_hint") or rich_brief.get("domain")
        ) or "generic"

        # Enrich capability entities before brief is frozen — must run before RAG
        from maf.utils.capability_entities import enrich_capability_entities as _enrich_caps
        _enriched_caps = _enrich_caps(list(rich_brief.get("capabilities") or []), _v2_domain)

        brief = {

            "title":       rich_brief.get("title", "Untitled"),

            "scope":       rich_brief.get("scope") or rich_brief.get("primary_objective", ""),

            "constraints": rich_brief.get("constraints", []),

            "domain_hint": _v2_domain,

            # Brief-first: preserve actor roles and capabilities
            "roles":        list(rich_brief.get("roles") or []),

            "capabilities": _enriched_caps,

        }

        # Keep rich_brief in sync so runner.py sees enriched capabilities too
        rich_brief = dict(rich_brief)
        rich_brief["capabilities"] = _enriched_caps

        logger.info(

            "V2 RichBrief received: title=%s domain=%s roles=%d caps=%d",

            brief["title"],

            rich_brief.get("domain", ""),

            len(rich_brief.get("roles", [])),

            len(rich_brief.get("capabilities", [])),

        )

    else:

        # V1 auto-detect flat format: {"title": "...", "scope": "..."}

        if (not brief or not brief.get("title")) and hasattr(req, "model_extra") and req.model_extra:

            extra = req.model_extra

            if extra.get("title"):

                brief = {k: v for k, v in extra.items() if k not in ("run_id", "session_id", "rich_brief")}

                # Brief-first: ensure roles always survive the V1 flat path
                brief.setdefault("roles", list(extra.get("roles") or []))
                brief.setdefault("capabilities", list(extra.get("capabilities") or []))

                logger.info(

                    "Auto-detected flat brief format (no 'brief' wrapper). "

                    "Extracted title=%s roles=%d", brief["title"], len(brief.get("roles", [])),

                )



        if brief and brief.get("title"):

            logger.info("Using V1 caller-supplied brief: title=%s, constraints=%d",

                         brief["title"], len(brief.get("constraints", [])))

        else:

            logger.warning(

                "No brief (or no title) in request body — falling back to HELLO defaults."

            )

            brief = dict(_HELLO_BRIEF)

            rich_brief = None



    # ── Ensure DB row exists NOW so GET /runs/{run_id} works immediately ────

    # run_with_maf calls _ensure_session_and_run_exist internally, but since

    # we're detaching it to a background task we must do it here first.

    _pre_db = _get_db()

    try:

        from maf.runner import _ensure_session_and_run_exist

        _ensure_session_and_run_exist(

            _pre_db, run_id=run_id, session_id=session_id, brief=brief

        )

    except Exception:

        pass  # best-effort; runner will retry

    finally:

        _pre_db.close()



    # ── Launch pipeline as background task — return in < 200 ms ─────────────

    async def _run_bg() -> None:

        try:

            await run_with_maf(

                run_id=run_id,

                session_id=session_id,

                brief=brief,

                rich_brief=rich_brief,

                role_state=_canonicalize_roles(
                    brief.get("roles") if brief else [],
                    domain_hint=(brief.get("domain_hint") if brief else None),
                ),

                settings=settings,

            )

        except Exception as exc:

            logger.exception(

                "Background run_with_maf failed: run_id=%s err=%s", run_id, exc

            )



    asyncio.create_task(_run_bg())



    return OkEnvelope(data={"run_id": run_id, "session_id": session_id})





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


@router.get("/debug/diff/{run_id}/{node_id}")
async def debug_checkpoint_diff(run_id: str, node_id: str) -> OkEnvelope:
    """Return checkpoint state diff for this node vs previous checkpoint."""

    if not settings.USE_MAF:
        raise HTTPException(status_code=404, detail="MAF disabled (USE_MAF=0)")
    if not getattr(settings, "DEBUG", True):
        raise HTTPException(status_code=403, detail="Debug endpoints disabled (DEBUG=0)")

    db = _get_db()
    try:
        from sqlalchemy import text as sa_text

        current = db.execute(
            sa_text(
                """
                SELECT node_id, idx, state_json, created_at
                FROM run_checkpoints
                WHERE run_id = :run_id AND node_id = :node_id
                ORDER BY idx DESC
                LIMIT 1
                """
            ),
            {"run_id": run_id, "node_id": node_id},
        ).mappings().first()

        if not current:
            raise HTTPException(
                status_code=404,
                detail=f"No checkpoint found for run_id={run_id}, node_id={node_id}",
            )

        prev = db.execute(
            sa_text(
                """
                SELECT node_id, idx, state_json, created_at
                FROM run_checkpoints
                WHERE run_id = :run_id AND idx < :idx
                ORDER BY idx DESC
                LIMIT 1
                """
            ),
            {"run_id": run_id, "idx": int(current.get("idx") or 0)},
        ).mappings().first()

        def _decode_state(raw: Any) -> dict[str, Any]:
            if isinstance(raw, dict):
                return raw
            if isinstance(raw, str):
                try:
                    return json.loads(raw)
                except Exception:
                    return {}
            return {}

        current_state = _decode_state(current.get("state_json"))
        prev_state = _decode_state(prev.get("state_json") if prev else None)
        diff = compute_state_diff_summary(before_state=prev_state, after_state=current_state)

        return OkEnvelope(
            data={
                "run_id": run_id,
                "node_id": node_id,
                "idx": current.get("idx"),
                "previous": {
                    "node_id": prev.get("node_id") if prev else None,
                    "idx": prev.get("idx") if prev else None,
                    "created_at": str(prev.get("created_at")) if prev and prev.get("created_at") else None,
                },
                "current": {
                    "node_id": node_id,
                    "idx": current.get("idx"),
                    "created_at": str(current.get("created_at")) if current.get("created_at") else None,
                },
                "diff": diff,
            }
        )
    finally:
        db.close()


@router.get("/debug/rag/{run_id}/{node_id}")
async def debug_checkpoint_rag(run_id: str, node_id: str) -> OkEnvelope:
    """Return RAG evidence snapshot from the checkpoint state for this node."""

    if not settings.USE_MAF:
        raise HTTPException(status_code=404, detail="MAF disabled (USE_MAF=0)")
    if not getattr(settings, "DEBUG", True):
        raise HTTPException(status_code=403, detail="Debug endpoints disabled (DEBUG=0)")

    db = _get_db()
    try:
        from sqlalchemy import text as sa_text

        row = db.execute(
            sa_text(
                """
                SELECT node_id, idx, state_json, created_at
                FROM run_checkpoints
                WHERE run_id = :run_id AND node_id = :node_id
                ORDER BY idx DESC
                LIMIT 1
                """
            ),
            {"run_id": run_id, "node_id": node_id},
        ).mappings().first()

        if not row:
            raise HTTPException(
                status_code=404,
                detail=f"No checkpoint found for run_id={run_id}, node_id={node_id}",
            )

        state_json = row.get("state_json")
        if isinstance(state_json, str):
            state_json = json.loads(state_json)
        elif state_json is None:
            state_json = {}

        rag_hits = (state_json or {}).get("rag_hits") if isinstance(state_json, dict) else None
        rag_hits = rag_hits if isinstance(rag_hits, dict) else {}
        raw_hits = list(rag_hits.get("hits") or [])

        domain_pack = (state_json or {}).get("domain_pack") if isinstance(state_json, dict) else None
        fallback_domain = None
        if isinstance(domain_pack, dict):
            fallback_domain = domain_pack.get("domain")
        fallback_domain = str(fallback_domain or "").strip().lower() or None

        hits = _enrich_debug_hits(raw_hits, fallback_domain=fallback_domain)

        pins = (state_json or {}).get("pins") if isinstance(state_json, dict) else None
        pins = pins if isinstance(pins, dict) else {}

        return OkEnvelope(
            data={
                "run_id": run_id,
                "node_id": node_id,
                "idx": row.get("idx"),
                "created_at": str(row.get("created_at")) if row.get("created_at") else None,
                "rag": {
                    "query": rag_hits.get("query"),
                    "k": rag_hits.get("k"),
                    "hits_count": len(hits),
                    "hit_ids": [h.get("id") for h in hits if isinstance(h, dict) and h.get("id") is not None],
                    "hits": hits,
                    "rag_manifest_hash": pins.get("rag_manifest_hash"),
                },
            }
        )
    finally:
        db.close()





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


@router.get("/runs/{run_id}/bundle")
async def maf_download_bundle_legacy(run_id: str):
    """Legacy compatibility route for old frontend links.

    Redirects `/maf/runs/{run_id}/bundle` -> `/maf/bundle/{run_id}`.
    """
    return RedirectResponse(url=f"/maf/bundle/{run_id}", status_code=307)





@router.get("/debug/stream/{run_id}")

async def stream_debug_state(

    run_id: str,

    request: Request,

    agent: str | None = Query(default=None, description="Node/agent id to subscribe to. Omit for all agents."),

) -> StreamingResponse:

    """

    SSE endpoint for live agent debug state during an active pipeline run.



    Emits ``debug_state`` events as each node starts / completes.  Throttled

    to at most one event per 250 ms per agent to avoid SSE spam.



    URL examples:

      GET /maf/debug/stream/{run_id}              — all agents

      GET /maf/debug/stream/{run_id}?agent=UIUX_Design

      GET /maf/debug/stream/{run_id}?agent=Business_Analyze



    Event shape::



      event: debug_state

      data: {

        "run_id": str,

        "node_id": str,

        "status": "running" | "completed" | "failed",

        "progress": float,          # 0–1

        "inputs_summary": object | null,

        "rag_evidence": int,

        "working": {"current_task": str | null} | null,

        "latest_partial": object | null,

        "ts": str                   # ISO-8601

      }

    """

    if not settings.USE_MAF:

        raise HTTPException(status_code=404, detail="MAF disabled (USE_MAF=0)")



    from orchestrator.store import get_debug_state_queue



    queue = get_debug_state_queue(run_id, agent)



    async def eventgen():

        last_emit: float = 0.0

        try:

            while True:

                if await request.is_disconnected():

                    break



                try:

                    event = await asyncio.wait_for(queue.get(), timeout=30.0)

                except asyncio.TimeoutError:

                    # Send a keep-alive comment so the connection stays open

                    yield ": keepalive\n\n"

                    continue



                now = asyncio.get_event_loop().time()

                if now - last_emit < 0.25:  # 250 ms throttle

                    continue

                last_emit = now



                yield f"event: debug_state\ndata: {json.dumps(event)}\n\n"



                if event.get("status") in {"completed", "failed"} and agent:

                    # For a specific agent subscription, stop after terminal status

                    break

        except asyncio.CancelledError:

            pass



    return StreamingResponse(

        eventgen(),

        media_type="text/event-stream",

        headers={

            "Cache-Control": "no-cache",

            "X-Accel-Buffering": "no",

        },

    )





@router.get("/debug/state/{run_id}/{node_id}")

async def debug_checkpoint_state(run_id: str, node_id: str) -> OkEnvelope:

    """Debug endpoint: return full RunState JSON for a specific checkpoint.



    Usage:

        GET /maf/debug/state/{run_id}/System_Analyze

        GET /maf/debug/state/{run_id}/Business_Analyze

        GET /maf/debug/state/{run_id}/UIUX_Design

        GET /maf/debug/state/{run_id}/LeadDev_Plan

        GET /maf/debug/state/{run_id}/Validate

        GET /maf/debug/state/{run_id}/Gap_Apply

        GET /maf/debug/state/{run_id}/Compose



    Returns the full state snapshot captured after that node completed,

    including context_pack, stories, uiux_pack, dev_plan, quality_report, etc.

    """

    if not settings.USE_MAF:

        raise HTTPException(status_code=404, detail="MAF disabled (USE_MAF=0)")

    if not getattr(settings, "DEBUG", True):

        raise HTTPException(status_code=403, detail="Debug endpoints disabled (DEBUG=0)")



    db = _get_db()

    try:

        from sqlalchemy import text as sa_text



        row = db.execute(

            sa_text(

                """

                SELECT run_id, session_id, node_id, state_hash, state_sha256,

                       idx, state_json, created_at

                FROM run_checkpoints

                WHERE run_id = :run_id AND node_id = :node_id

                ORDER BY idx DESC

                LIMIT 1

                """

            ),

            {"run_id": run_id, "node_id": node_id},

        ).mappings().first()



        if not row:

            raise HTTPException(

                status_code=404,

                detail=f"No checkpoint found for run_id={run_id}, node_id={node_id}",

            )



        import json as _json



        state_json = row.get("state_json")

        if isinstance(state_json, str):

            state_json = _json.loads(state_json)

        elif state_json is None:

            state_json = {}



        return OkEnvelope(

            data={

                "run_id": run_id,

                "node_id": node_id,

                "idx": row.get("idx"),

                "state_sha256": row.get("state_sha256") or row.get("state_hash"),

                "created_at": str(row.get("created_at")) if row.get("created_at") else None,

                "state": state_json,

            }

        )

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

