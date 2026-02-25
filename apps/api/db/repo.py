"""
L6 Phase-5 Repository Functions

CRUD operations for all database tables with determinism support.
"""
from typing import Optional, List, Dict, Any
from datetime import datetime

from sqlalchemy.orm import Session
from .models import (
    SessionDB, RunDB, TraceEventDB, ArtifactDB,
    StoryDB, NfrDB, ApiDB, QualityReportDB, GapReportDB
)


# ---------------------------
# Sessions
# ---------------------------
def create_session(
    db: Session,
    *,
    title: str,
    brief: str,
    domain_hint: str | None = None,
    seed: int | None = None,
    temp: float | None = None,
) -> SessionDB:
    """Create a new session with optional determinism knobs."""
    s = SessionDB(
        title=title,
        brief=brief,
        domain_hint=domain_hint,
        status="pending",
        seed=seed,
        temp=temp,
    )
    db.add(s)
    try:
        db.commit()
        db.refresh(s)
    except Exception:
        db.rollback()
        raise
    return s


def get_session(db: Session, session_id: str) -> SessionDB | None:
    """Get session by ID."""
    return db.get(SessionDB, session_id)


def update_session_status(db: Session, *, session_id: str, status: str) -> SessionDB | None:
    """Update session status."""
    s = db.get(SessionDB, session_id)
    if not s:
        return None
    s.status = status
    try:
        db.commit()
        db.refresh(s)
    except Exception:
        db.rollback()
        raise
    return s


def update_session_af_meta(
    db: Session,
    *,
    session_id: str,
    af_session_id: str | None,
    af_thread_id: str | None,
    af_version: str | None,
) -> SessionDB | None:
    """Persist AF session metadata on the session row (Phase E)."""
    s = db.get(SessionDB, session_id)
    if not s:
        return None
    s.af_session_id = af_session_id
    s.af_thread_id = af_thread_id
    s.af_version = af_version
    try:
        db.commit()
        db.refresh(s)
    except Exception:
        db.rollback()
        raise
    return s


def update_session_af_meta(
    db: Session,
    *,
    session_id: str,
    af_session_id: str | None = None,
    af_thread_id: str | None = None,
    af_version: str | None = None,
) -> SessionDB | None:
    """Persist AF session/thread metadata onto the session row (Phase E)."""
    s = db.get(SessionDB, session_id)
    if not s:
        return None
    if af_session_id is not None:
        s.af_session_id = af_session_id
    if af_thread_id is not None:
        s.af_thread_id = af_thread_id
    if af_version is not None:
        s.af_version = af_version
    try:
        db.commit()
        db.refresh(s)
    except Exception:
        db.rollback()
        raise
    return s


# ---------------------------
# Runs
# ---------------------------
def create_run(
    db: Session,
    *,
    session_id: str,
    status: str,
    config_json: dict,
    rules_version: str | None = None,
    glossary_version: str | None = None,
    index_version: str | None = None,
    prompts_hash: str | None = None,
    config_fingerprint: str | None = None,
    rag_manifest_hash: str | None = None,
) -> RunDB:
    """
    Create a new run with config fingerprinting.
    
    config_json should include:
    {
        "provider": "gemini",
        "model_id": "gemini-2.5-flash-lite",
        "temperature": 0.0,
        "seed": 42,
        "top_p": 0.3,
        "k_default": 10,
        "thresholds": {...}
    }
    
    config_fingerprint: SHA-256 of config_json for quick comparison
    rag_manifest_hash: SHA-256 of the RAG manifest.json used for this run
                       (enables exact replay using the same FAISS index)
    """
    r = RunDB(
        session_id=session_id,
        status=status,
        config_json=config_json,
        rules_version=rules_version,
        glossary_version=glossary_version,
        index_version=index_version,
        prompts_hash=prompts_hash,
        config_fingerprint=config_fingerprint,
        rag_manifest_hash=rag_manifest_hash,
    )
    db.add(r)
    try:
        db.commit()
        db.refresh(r)
    except Exception:
        db.rollback()
        raise
    return r


def get_run(db: Session, run_id: str) -> RunDB | None:
    """Get run by ID."""
    return db.get(RunDB, run_id)


def update_run_status(
    db: Session,
    *,
    run_id: str,
    status: str,
    **fields
) -> RunDB | None:
    """
    Update run status and optional fields.
    
    Common fields: domain, summary, stats_json, bundle_version, 
    bundle_checksum, completed_at, error_message
    """
    r = db.get(RunDB, run_id)
    if not r:
        return None
    r.status = status
    for k, v in fields.items():
        setattr(r, k, v)
    try:
        db.commit()
        db.refresh(r)
    except Exception:
        db.rollback()
        raise
    return r


def get_runs_for_session(db: Session, session_id: str) -> List[RunDB]:
    """Get all runs for a session, ordered by created_at desc."""
    return (
        db.query(RunDB)
        .filter(RunDB.session_id == session_id)
        .order_by(RunDB.created_at.desc())
        .all()
    )


def update_run_rag_manifest(
    db: Session,
    *,
    run_id: str,
    rag_manifest_hash: str,
) -> RunDB | None:
    """
    Pin a run to a specific RAG manifest hash.
    
    This should be called at run start after loading the RAG index,
    to ensure replay uses the exact same index version.
    """
    r = db.get(RunDB, run_id)
    if not r:
        return None
    r.rag_manifest_hash = rag_manifest_hash
    try:
        db.commit()
        db.refresh(r)
    except Exception:
        db.rollback()
        raise
    return r


def get_runs_by_rag_manifest(db: Session, rag_manifest_hash: str) -> List[RunDB]:
    """Get all runs that used a specific RAG manifest (for ops/debugging)."""
    return (
        db.query(RunDB)
        .filter(RunDB.rag_manifest_hash == rag_manifest_hash)
        .order_by(RunDB.created_at.desc())
        .all()
    )


# ---------------------------
# Trace Events (Replay-grade)
# ---------------------------
def insert_trace_event(
    db: Session,
    *,
    run_id: str,
    idx: int,
    agent: str,
    type: str,
    data_json: dict,
    session_id: str | None = None,
    turn: int | None = None,
    round_id: str | None = None,
    tool_calls: List[Dict] | None = None,
    deltas: List[Dict] | Dict | None = None,
    params: Dict | None = None,
    latency_ms: int | None = None,
    tokens_in_est: int | None = None,
    tokens_out_est: int | None = None,
    # MAF graph fields (Phase-5b)
    agent_instance_id: str | None = None,
    node_id: str | None = None,
    parent_node_id: str | None = None,
    edge_type: str | None = None,
) -> TraceEventDB:
    """
    Insert a replay-grade trace event.
    
    IMPORTANT: idx must be assigned centrally via next_trace_idx(run_id)
    to guarantee deterministic ordering.
    
    tool_calls format (recommended):
    [
        {
            "name": "rag.search",
            "args_sha256": "...",
            "result_sha256": "...",
            "latency_ms": 41,
            "status": "ok"
        }
    ]
    
    MAF graph fields (Phase-5b):
    - agent_instance_id: e.g., "doctor#2" for multiple agent instances
    - node_id: MAF graph node identifier
    - parent_node_id: Parent node in the graph
    - edge_type: Type of edge from parent
    """
    # Get session_id from run if not provided
    if session_id is None:
        run = db.get(RunDB, run_id)
        session_id = run.session_id if run else ""
    
    e = TraceEventDB(
        run_id=run_id,
        session_id=session_id,
        idx=idx,
        agent=agent,
        type=type,
        data_json=data_json,
        turn=turn,
        round_id=round_id,
        tool_calls=tool_calls,
        deltas=deltas,
        params=params,
        latency_ms=latency_ms,
        tokens_in_est=tokens_in_est,
        tokens_out_est=tokens_out_est,
        agent_instance_id=agent_instance_id,
        node_id=node_id,
        parent_node_id=parent_node_id,
        edge_type=edge_type,
    )
    db.add(e)
    try:
        db.commit()
        db.refresh(e)
    except Exception:
        db.rollback()
        raise
    return e


def get_trace_events(db: Session, run_id: str) -> List[TraceEventDB]:
    """Get all trace events for a run, ordered by idx."""
    return (
        db.query(TraceEventDB)
        .filter(TraceEventDB.run_id == run_id)
        .order_by(TraceEventDB.idx)
        .all()
    )


# ---------------------------
# Artifacts
# ---------------------------
def insert_artifact(
    db: Session,
    *,
    run_id: str,
    kind: str,
    storage_key: str,
    content_type: str,
    bytes_: int | None = None,
    sha256: str | None = None,
    session_id: str | None = None,
) -> ArtifactDB:
    """
    Insert artifact metadata.
    
    Phase-5c: Added session_id for direct session queries.
    If not provided, it will be derived from the run.
    """
    # Phase-10: make artifact insertion retry-idempotent.
    # If an artifact of the same (run_id, kind) already exists, update it.
    existing = (
        db.query(ArtifactDB)
        .filter(ArtifactDB.run_id == run_id)
        .filter(ArtifactDB.kind == kind)
        .first()
    )

    if existing is not None:
        if session_id is not None:
            existing.session_id = session_id
        elif existing.session_id is None:
            run = db.get(RunDB, run_id)
            existing.session_id = run.session_id if run else None

        existing.storage_key = storage_key
        existing.content_type = content_type
        existing.bytes = bytes_
        existing.sha256 = sha256
        try:
            db.commit()
            db.refresh(existing)
        except Exception:
            db.rollback()
            raise
        return existing

    # Derive session_id from run if not provided
    if session_id is None:
        run = db.get(RunDB, run_id)
        session_id = run.session_id if run else None

    a = ArtifactDB(
        run_id=run_id,
        session_id=session_id,
        kind=kind,
        storage_key=storage_key,
        content_type=content_type,
        bytes=bytes_,
        sha256=sha256,
    )
    db.add(a)
    try:
        db.commit()
        db.refresh(a)
    except Exception:
        db.rollback()
        raise
    return a


def get_artifacts_for_run(db: Session, run_id: str) -> List[ArtifactDB]:
    """Get all artifacts for a run."""
    return db.query(ArtifactDB).filter(ArtifactDB.run_id == run_id).all()


# ---------------------------
# Phase-5: Stories
# ---------------------------
def insert_story(
    db: Session,
    *,
    story_id: str,
    session_id: str,
    run_id: str,
    journey: str,
    persona: str,
    title: str,
    story: str | None = None,
    objective: str | None = None,
    flow: List[str] | None = None,
    ac: List[str] | None = None,
    tags: List[str] | None = None,
    api_ids: List[str] | None = None,
    nfr_ids: List[str] | None = None,
    source_hash: str | None = None,
) -> StoryDB:
    """Insert a normalized user story."""
    s = StoryDB(
        story_id=story_id,
        session_id=session_id,
        run_id=run_id,
        journey=journey,
        persona=persona,
        title=title,
        story=story,
        objective=objective,
        flow=flow,
        ac=ac,
        tags=tags,
        api_ids=api_ids,
        nfr_ids=nfr_ids,
        source_hash=source_hash,
    )
    db.add(s)
    try:
        db.commit()
        db.refresh(s)
    except Exception:
        db.rollback()
        raise
    return s


def bulk_insert_stories(db: Session, stories: List[Dict[str, Any]]) -> List[StoryDB]:
    """Bulk insert stories from dicts."""
    objs = [StoryDB(**s) for s in stories]
    db.add_all(objs)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    return objs


def get_stories_for_run(db: Session, run_id: str) -> List[StoryDB]:
    """Get all stories for a run, ordered by journey then title."""
    return (
        db.query(StoryDB)
        .filter(StoryDB.run_id == run_id)
        .filter(StoryDB.deleted_at.is_(None))
        .order_by(StoryDB.journey, StoryDB.title)
        .all()
    )


# ---------------------------
# Phase-5: NFRs
# ---------------------------
def insert_nfr(
    db: Session,
    *,
    nfr_id: str,
    session_id: str,
    run_id: str,
    nfr_class: str,
    text: str,
    sla: Dict | None = None,
) -> NfrDB:
    """Insert a normalized NFR."""
    n = NfrDB(
        nfr_id=nfr_id,
        session_id=session_id,
        run_id=run_id,
        nfr_class=nfr_class,
        text=text,
        sla=sla,
    )
    db.add(n)
    try:
        db.commit()
        db.refresh(n)
    except Exception:
        db.rollback()
        raise
    return n


def bulk_insert_nfrs(db: Session, nfrs: List[Dict[str, Any]]) -> List[NfrDB]:
    """Bulk insert NFRs from dicts."""
    objs = [NfrDB(**n) for n in nfrs]
    db.add_all(objs)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    return objs


def get_nfrs_for_run(db: Session, run_id: str) -> List[NfrDB]:
    """Get all NFRs for a run."""
    return (
        db.query(NfrDB)
        .filter(NfrDB.run_id == run_id)
        .filter(NfrDB.deleted_at.is_(None))
        .order_by(NfrDB.nfr_class, NfrDB.nfr_id)
        .all()
    )


# ---------------------------
# Phase-5: APIs
# ---------------------------
def insert_api(
    db: Session,
    *,
    api_id: str,
    session_id: str,
    run_id: str,
    method: str,
    path: str,
    io_schema: Dict | None = None,
) -> ApiDB:
    """Insert a normalized API contract."""
    a = ApiDB(
        api_id=api_id,
        session_id=session_id,
        run_id=run_id,
        method=method,
        path=path,
        io_schema=io_schema,
    )
    db.add(a)
    try:
        db.commit()
        db.refresh(a)
    except Exception:
        db.rollback()
        raise
    return a


def bulk_insert_apis(db: Session, apis: List[Dict[str, Any]]) -> List[ApiDB]:
    """Bulk insert APIs from dicts."""
    objs = [ApiDB(**a) for a in apis]
    db.add_all(objs)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    return objs


def get_apis_for_run(db: Session, run_id: str) -> List[ApiDB]:
    """Get all APIs for a run."""
    return (
        db.query(ApiDB)
        .filter(ApiDB.run_id == run_id)
        .filter(ApiDB.deleted_at.is_(None))
        .order_by(ApiDB.method, ApiDB.path)
        .all()
    )


# ---------------------------
# Phase-5: Quality Reports
# ---------------------------
def insert_quality_report(
    db: Session,
    *,
    session_id: str,
    run_id: str,
    averages: Dict,
    per_story: Dict | None = None,
    rules_version: str | None = None,
) -> QualityReportDB:
    """Insert a quality report for a run."""
    q = QualityReportDB(
        session_id=session_id,
        run_id=run_id,
        averages=averages,
        per_story=per_story,
        rules_version=rules_version,
    )
    db.add(q)
    try:
        db.commit()
        db.refresh(q)
    except Exception:
        db.rollback()
        raise
    return q


def get_quality_report(db: Session, run_id: str) -> QualityReportDB | None:
    """Get quality report for a run."""
    return (
        db.query(QualityReportDB)
        .filter(QualityReportDB.run_id == run_id)
        .first()
    )


# ---------------------------
# Phase-5: Gap Reports
# ---------------------------
def insert_gap_report(
    db: Session,
    *,
    session_id: str,
    run_id: str,
    items: Dict,
    coverage: Dict | None = None,
) -> GapReportDB:
    """Insert a gap report for a run."""
    g = GapReportDB(
        session_id=session_id,
        run_id=run_id,
        items=items,
        coverage=coverage,
    )
    db.add(g)
    try:
        db.commit()
        db.refresh(g)
    except Exception:
        db.rollback()
        raise
    return g


def get_gap_report(db: Session, run_id: str) -> GapReportDB | None:
    """Get gap report for a run."""
    return (
        db.query(GapReportDB)
        .filter(GapReportDB.run_id == run_id)
        .first()
    )
