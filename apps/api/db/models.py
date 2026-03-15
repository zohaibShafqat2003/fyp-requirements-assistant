# -*- coding: utf-8 -*-
# apps/api/db/models.py
"""
L6 Phase-5 Database Models

Tables:
- sessions: Project sessions with determinism knobs
- runs: Pipeline runs with config fingerprinting + version tracking
- trace_events: Replay-grade trace with idx ordering + MAF fields
- artifacts: Stored artifact metadata
- stories: Normalized user stories (Phase-5)
- nfrs: Normalized NFRs (Phase-5)
- apis: Normalized inferred APIs (Phase-5)
- quality_reports: Per-run quality results (Phase-5)
- gap_reports: Per-run gap/coverage results (Phase-5)
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    String, Text, Integer, Float, DateTime, ForeignKey, 
    UniqueConstraint, Index
)
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.sql import func


class Base(DeclarativeBase):
    pass


def generate_uuid() -> str:
    return str(uuid.uuid4())


# ---------------------------
# Sessions
# ---------------------------
class SessionDB(Base):
    """
    Project session - entry point for requirements generation.
    Stores brief input and determinism knobs at session level.
    """
    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=generate_uuid)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    brief: Mapped[str] = mapped_column(Text, nullable=False)
    domain_hint: Mapped[str | None] = mapped_column(String, nullable=True)
    
    # Session status
    status: Mapped[str] = mapped_column(String, nullable=False, default="pending")
    
    # Determinism knobs at session level (optional overrides)
    seed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    temp: Mapped[float | None] = mapped_column(Float, nullable=True)
    
    # Versioning + soft delete
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Phase F — AF session traceability
    af_session_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    af_thread_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    af_version: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    runs: Mapped[list["RunDB"]] = relationship("RunDB", back_populates="session", cascade="all, delete-orphan")


# ---------------------------
# Runs (extended for Phase-5)
# ---------------------------
class RunDB(Base):
    """
    Pipeline run - single execution of the L1→L5 pipeline.
    Extended with config fingerprinting for determinism + replay.
    """
    __tablename__ = "runs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=generate_uuid)
    session_id: Mapped[str] = mapped_column(
        String, 
        ForeignKey("sessions.id", ondelete="RESTRICT"), 
        nullable=False
    )
    status: Mapped[str] = mapped_column(String, nullable=False, default="pending")

    # ✅ Config snapshot for reproducibility
    config_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    
    # ✅ Run outputs metadata
    domain: Mapped[str | None] = mapped_column(String, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    stats_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    # ✅ Bundle versioning
    bundle_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bundle_checksum: Mapped[str | None] = mapped_column(String, nullable=True)

    # ✅ Determinism fingerprints (Phase-5)
    rules_version: Mapped[str | None] = mapped_column(String, nullable=True)
    glossary_version: Mapped[str | None] = mapped_column(String, nullable=True)
    index_version: Mapped[str | None] = mapped_column(String, nullable=True)
    prompts_hash: Mapped[str | None] = mapped_column(String, nullable=True)
    
    # ✅ Config fingerprint for quick compare (Phase-5b MAF-ready)
    config_fingerprint: Mapped[str | None] = mapped_column(String, nullable=True)
    
    # ✅ RAG index pinning (Step 4: FAISS packaging)
    # This is the SHA256 hash of the RAG manifest.json used for this run
    # Enables exact replay using the same index version
    rag_manifest_hash: Mapped[str | None] = mapped_column(String, nullable=True)

    # ✅ Timing
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    session: Mapped["SessionDB"] = relationship("SessionDB", back_populates="runs")
    trace_events: Mapped[list["TraceEventDB"]] = relationship("TraceEventDB", back_populates="run", cascade="all, delete-orphan")
    artifacts: Mapped[list["ArtifactDB"]] = relationship("ArtifactDB", back_populates="run", cascade="all, delete-orphan")
    
    # Phase-5 normalized outputs
    stories: Mapped[list["StoryDB"]] = relationship("StoryDB", back_populates="run", cascade="all, delete-orphan")
    nfrs: Mapped[list["NfrDB"]] = relationship("NfrDB", back_populates="run", cascade="all, delete-orphan")
    apis: Mapped[list["ApiDB"]] = relationship("ApiDB", back_populates="run", cascade="all, delete-orphan")
    quality_reports: Mapped[list["QualityReportDB"]] = relationship("QualityReportDB", back_populates="run", cascade="all, delete-orphan")
    gap_reports: Mapped[list["GapReportDB"]] = relationship("GapReportDB", back_populates="run", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_runs_session_id_created_at", "session_id", "created_at"),
        Index("ix_runs_status", "status"),
    )


# ---------------------------
# Trace Events (replay-grade)
# ---------------------------
class TraceEventDB(Base):
    """
    Replay-grade trace event for deterministic auditing.
    
    Key guarantees:
    - idx is unique per run (UNIQUE constraint)
    - idx is assigned sequentially and never reordered
    - tool_calls captures all tool invocations with hashes
    
    Phase-5c: session_id now has FK to sessions for integrity.
    """
    __tablename__ = "trace_events"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=generate_uuid)
    run_id: Mapped[str] = mapped_column(
        String, 
        ForeignKey("runs.id", ondelete="RESTRICT"), 
        nullable=False
    )
    # Phase-5c: Added FK constraint for session_id
    session_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("sessions.id", ondelete="RESTRICT"),
        nullable=False
    )

    # ✅ Core event fields
    agent: Mapped[str] = mapped_column(String, nullable=False)
    type: Mapped[str] = mapped_column(String, nullable=False)
    
    # ✅ Replay-grade ordering (Phase-5)
    idx: Mapped[int] = mapped_column(Integer, nullable=False)  # canonical event index
    turn: Mapped[int | None] = mapped_column(Integer, nullable=True)  # MAF turn concept
    round_id: Mapped[str | None] = mapped_column(String, nullable=True)  # e.g., round-a, round-b

    # ✅ MAF-ready fields (Phase-5)
    tool_calls: Mapped[list | dict | None] = mapped_column(JSONB, nullable=True)
    deltas: Mapped[list | dict | None] = mapped_column(JSONB, nullable=True)
    params: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    # ✅ Observability (Phase-5)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tokens_in_est: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tokens_out_est: Mapped[int | None] = mapped_column(Integer, nullable=True)
    
    # ✅ MAF graph fields (Phase-5b MAF-ready)
    agent_instance_id: Mapped[str | None] = mapped_column(String, nullable=True)  # e.g., doctor#2
    node_id: Mapped[str | None] = mapped_column(String, nullable=True)  # MAF graph node
    parent_node_id: Mapped[str | None] = mapped_column(String, nullable=True)
    edge_type: Mapped[str | None] = mapped_column(String, nullable=True)

    # ✅ Existing payload (keep for backward compatibility)
    data_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    run: Mapped["RunDB"] = relationship("RunDB", back_populates="trace_events")

    __table_args__ = (
        UniqueConstraint("run_id", "idx", name="uq_trace_run_idx"),
        Index("ix_trace_run_id_idx", "run_id", "idx"),
        Index("ix_trace_session_id", "session_id"),
        Index("ix_trace_session_id_ts", "session_id", "ts"),  # Phase-5c: composite index for session queries
        Index("ix_trace_type", "type"),
        Index("ix_trace_node_id", "node_id"),
        Index("ix_trace_agent_instance_id", "agent_instance_id"),
    )


# ---------------------------
# Artifacts
# ---------------------------
class ArtifactDB(Base):
    """
    Stored artifact metadata.
    Points to object storage (Supabase) via storage_key.
    
    Phase-5c: Added session_id for direct session queries.
    """
    __tablename__ = "artifacts"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=generate_uuid)
    run_id: Mapped[str] = mapped_column(
        String, 
        ForeignKey("runs.id", ondelete="RESTRICT"), 
        nullable=False
    )
    # Phase-5c: Added session_id for direct session queries
    session_id: Mapped[str | None] = mapped_column(
        String,
        ForeignKey("sessions.id", ondelete="RESTRICT"),
        nullable=True  # Nullable for backward compatibility, should always be set
    )

    kind: Mapped[str] = mapped_column(String, nullable=False)  # srs_md|bundle_zip|trace_jsonl|quality_json|...
    storage_key: Mapped[str] = mapped_column(Text, nullable=False)  # supabase object key
    content_type: Mapped[str] = mapped_column(String, nullable=False)

    bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sha256: Mapped[str | None] = mapped_column(String, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    run: Mapped["RunDB"] = relationship("RunDB", back_populates="artifacts")

    __table_args__ = (
        Index("ix_artifacts_run_id", "run_id"),
        Index("ix_artifacts_session_id", "session_id"),
        Index("ix_artifacts_kind", "kind"),
    )


# ---------------------------
# Phase-5: Stories
# ---------------------------
class StoryDB(Base):
    """
    Normalized user story with acceptance criteria.
    Tied to run_id + session_id for MAF replay and cross-run comparison.
    """
    __tablename__ = "stories"

    story_id: Mapped[str] = mapped_column(String, primary_key=True)  # stable story id (e.g., story-001)
    run_id: Mapped[str] = mapped_column(
        String, 
        ForeignKey("runs.id", ondelete="RESTRICT"), 
        primary_key=True
    )
    session_id: Mapped[str] = mapped_column(
        String, 
        ForeignKey("sessions.id", ondelete="RESTRICT"), 
        nullable=False
    )

    # Core story fields
    journey: Mapped[str] = mapped_column(String, nullable=False)
    persona: Mapped[str] = mapped_column(String, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)

    story: Mapped[str | None] = mapped_column(Text, nullable=True)  # "As a X, I want Y..."
    objective: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Structured data
    flow: Mapped[list | None] = mapped_column(JSONB, nullable=True)  # step-by-step flow
    ac: Mapped[list | None] = mapped_column(JSONB, nullable=True)    # acceptance criteria list (≤6)
    tags: Mapped[list | None] = mapped_column(ARRAY(String), nullable=True)

    # Cross-references
    api_ids: Mapped[list | None] = mapped_column(ARRAY(String), nullable=True)
    nfr_ids: Mapped[list | None] = mapped_column(ARRAY(String), nullable=True)

    # Determinism
    source_hash: Mapped[str | None] = mapped_column(String, nullable=True)  # hash of input that generated this
    
    # Versioning + soft delete
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    run: Mapped["RunDB"] = relationship("RunDB", back_populates="stories")

    __table_args__ = (
        # Composite PK (story_id, run_id) ensures story-001 is unique per run
        Index("ix_stories_session_id", "session_id"),
        Index("ix_stories_run_id", "run_id"),
        Index("ix_stories_journey", "journey"),
        Index("ix_stories_persona", "persona"),
    )


# ---------------------------
# Phase-5: NFRs
# ---------------------------
class NfrDB(Base):
    """
    Normalized non-functional requirement.
    Includes category/class, text, and measurable SLA.
    """
    __tablename__ = "nfrs"

    nfr_id: Mapped[str] = mapped_column(String, primary_key=True)  # e.g., nfr-perf-001
    session_id: Mapped[str] = mapped_column(
        String, 
        ForeignKey("sessions.id", ondelete="RESTRICT"), 
        nullable=False
    )
    run_id: Mapped[str] = mapped_column(
        String, 
        ForeignKey("runs.id", ondelete="RESTRICT"), 
        nullable=False
    )

    nfr_class: Mapped[str] = mapped_column(String, nullable=False)  # performance|security|usability|...
    text: Mapped[str] = mapped_column(Text, nullable=False)
    sla: Mapped[dict | None] = mapped_column(JSONB, nullable=True)  # measurable SLA

    # Versioning + soft delete
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    run: Mapped["RunDB"] = relationship("RunDB", back_populates="nfrs")

    __table_args__ = (
        # Phase-5c: nfr_id like "nfr-perf-001" is unique within a run
        UniqueConstraint("run_id", "nfr_id", name="uq_nfrs_run_nfr_id"),
        Index("ix_nfrs_session_id", "session_id"),
        Index("ix_nfrs_run_id", "run_id"),
        Index("ix_nfrs_class", "nfr_class"),
    )


# ---------------------------
# Phase-5: APIs
# ---------------------------
class ApiDB(Base):
    """
    Normalized inferred API contract.
    Generated by LeadDeveloper agent from user stories.
    """
    __tablename__ = "apis"

    api_id: Mapped[str] = mapped_column(String, primary_key=True)  # e.g., api-appointments-001
    session_id: Mapped[str] = mapped_column(
        String, 
        ForeignKey("sessions.id", ondelete="RESTRICT"), 
        nullable=False
    )
    run_id: Mapped[str] = mapped_column(
        String, 
        ForeignKey("runs.id", ondelete="RESTRICT"), 
        nullable=False
    )

    method: Mapped[str] = mapped_column(String, nullable=False)  # GET|POST|PUT|PATCH|DELETE
    path: Mapped[str] = mapped_column(String, nullable=False)    # /api/v1/appointments/{id}
    io_schema: Mapped[dict | None] = mapped_column(JSONB, nullable=True)  # req_schema + res_schema

    # Versioning + soft delete
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    run: Mapped["RunDB"] = relationship("RunDB", back_populates="apis")

    __table_args__ = (
        UniqueConstraint("run_id", "method", "path", name="uq_apis_run_method_path"),
        Index("ix_apis_session_id", "session_id"),
        Index("ix_apis_run_id", "run_id"),
        Index("ix_apis_method_path", "method", "path"),
    )


# ---------------------------
# Phase-5: Quality Reports
# ---------------------------
class QualityReportDB(Base):
    """
    Per-run quality validation results.
    Contains INVEST + ISO scores, per-story breakdown.
    """
    __tablename__ = "quality_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(
        String, 
        ForeignKey("sessions.id", ondelete="RESTRICT"), 
        nullable=False
    )
    run_id: Mapped[str] = mapped_column(
        String, 
        ForeignKey("runs.id", ondelete="RESTRICT"), 
        nullable=False
    )

    averages: Mapped[dict] = mapped_column(JSONB, nullable=False)  # avg INVEST/ISO scores
    per_story: Mapped[dict | None] = mapped_column(JSONB, nullable=True)  # per-story breakdown
    rules_version: Mapped[str | None] = mapped_column(String, nullable=True)  # L4 rules version used

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    run: Mapped["RunDB"] = relationship("RunDB", back_populates="quality_reports")

    __table_args__ = (
        Index("ix_quality_session_id", "session_id"),
        Index("ix_quality_run_id", "run_id"),
    )


# ---------------------------
# Phase-5: Gap Reports
# ---------------------------
class GapReportDB(Base):
    """
    Per-run gap/coverage analysis results.
    Contains coverage metrics and identified gaps.
    """
    __tablename__ = "gap_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(
        String, 
        ForeignKey("sessions.id", ondelete="RESTRICT"), 
        nullable=False
    )
    run_id: Mapped[str] = mapped_column(
        String, 
        ForeignKey("runs.id", ondelete="RESTRICT"), 
        nullable=False
    )

    items: Mapped[dict] = mapped_column(JSONB, nullable=False)  # gap items list
    coverage: Mapped[dict | None] = mapped_column(JSONB, nullable=True)  # coverage metrics

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    run: Mapped["RunDB"] = relationship("RunDB", back_populates="gap_reports")

    __table_args__ = (
        Index("ix_gaps_session_id", "session_id"),
        Index("ix_gaps_run_id", "run_id"),
    )
