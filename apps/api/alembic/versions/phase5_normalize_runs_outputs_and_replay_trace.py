"""phase5 normalize runs outputs and replay trace

Revision ID: phase5_normalize
Revises: 09fbe9e74b34
Create Date: 2026-01-27

This migration adds:
- Extended sessions table with status, seed, temp, version, deleted_at
- Extended runs table with determinism fingerprints (rules_version, glossary_version, etc.)
- Replay-grade trace_events with idx ordering, MAF fields, observability
- Phase-5 normalized tables: stories, nfrs, apis, quality_reports, gap_reports
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'phase5_normalize'
down_revision: Union[str, Sequence[str], None] = '09fbe9e74b34'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema to Phase-5."""
    
    # -----------------------
    # 1) Extend sessions table
    # -----------------------
    op.add_column("sessions", sa.Column("status", sa.String(), nullable=True))
    op.add_column("sessions", sa.Column("seed", sa.Integer(), nullable=True))
    op.add_column("sessions", sa.Column("temp", sa.Float(), nullable=True))
    op.add_column("sessions", sa.Column("version", sa.Integer(), nullable=True))
    op.add_column("sessions", sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True))
    
    # Set default values for existing rows
    op.execute("UPDATE sessions SET status = 'pending' WHERE status IS NULL")
    op.execute("UPDATE sessions SET version = 1 WHERE version IS NULL")
    
    # Now make status NOT NULL
    op.alter_column("sessions", "status", nullable=False, server_default="pending")
    op.alter_column("sessions", "version", nullable=False, server_default="1")
    
    # Make timestamps timezone-aware
    op.alter_column("sessions", "created_at", type_=sa.DateTime(timezone=True))
    op.alter_column("sessions", "updated_at", type_=sa.DateTime(timezone=True))

    # -----------------------
    # 2) Extend runs table
    # -----------------------
    # Add new columns for determinism fingerprinting
    op.add_column("runs", sa.Column("rules_version", sa.String(), nullable=True))
    op.add_column("runs", sa.Column("glossary_version", sa.String(), nullable=True))
    op.add_column("runs", sa.Column("index_version", sa.String(), nullable=True))
    op.add_column("runs", sa.Column("prompts_hash", sa.String(), nullable=True))
    
    # Add timing columns
    op.add_column("runs", sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.text("now()")))
    op.add_column("runs", sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("runs", sa.Column("error_message", sa.Text(), nullable=True))
    
    # Convert config_json and stats_json to JSONB for better Postgres performance
    op.alter_column("runs", "config_json", type_=postgresql.JSONB(astext_type=sa.Text()), nullable=True)
    op.alter_column("runs", "stats_json", type_=postgresql.JSONB(astext_type=sa.Text()), nullable=True)
    
    # Make timestamps timezone-aware
    op.alter_column("runs", "created_at", type_=sa.DateTime(timezone=True))
    op.alter_column("runs", "updated_at", type_=sa.DateTime(timezone=True))
    
    # Add indexes for runs
    op.create_index("ix_runs_session_id_created_at", "runs", ["session_id", "created_at"], unique=False)
    op.create_index("ix_runs_status", "runs", ["status"], unique=False)

    # -----------------------
    # 3) Upgrade trace_events to replay-grade
    # -----------------------
    # Add session_id column (denormalized for query performance)
    op.add_column("trace_events", sa.Column("session_id", sa.String(), nullable=True))
    
    # Populate session_id from runs table
    op.execute("""
        UPDATE trace_events 
        SET session_id = runs.session_id 
        FROM runs 
        WHERE trace_events.run_id = runs.id
    """)
    
    # Now make session_id NOT NULL
    op.alter_column("trace_events", "session_id", nullable=False)
    
    # Add MAF-ready fields
    op.add_column("trace_events", sa.Column("turn", sa.Integer(), nullable=True))
    op.add_column("trace_events", sa.Column("round_id", sa.String(), nullable=True))
    
    # Add tool_calls, deltas, params as JSONB
    op.add_column("trace_events", sa.Column("tool_calls", postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.add_column("trace_events", sa.Column("deltas", postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.add_column("trace_events", sa.Column("params", postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    
    # Add observability fields
    op.add_column("trace_events", sa.Column("latency_ms", sa.Integer(), nullable=True))
    op.add_column("trace_events", sa.Column("tokens_in_est", sa.Integer(), nullable=True))
    op.add_column("trace_events", sa.Column("tokens_out_est", sa.Integer(), nullable=True))
    
    # Convert data_json to JSONB
    op.alter_column("trace_events", "data_json", type_=postgresql.JSONB(astext_type=sa.Text()), nullable=True)
    
    # Make ts timezone-aware
    op.alter_column("trace_events", "ts", type_=sa.DateTime(timezone=True))
    
    # Add indexes for trace_events
    op.create_index("ix_trace_run_id_idx", "trace_events", ["run_id", "idx"], unique=False)
    op.create_index("ix_trace_session_id", "trace_events", ["session_id"], unique=False)
    op.create_index("ix_trace_type", "trace_events", ["type"], unique=False)
    
    # Add indexes for artifacts
    op.create_index("ix_artifacts_run_id", "artifacts", ["run_id"], unique=False)
    op.create_index("ix_artifacts_kind", "artifacts", ["kind"], unique=False)

    # -----------------------
    # 4) Create Phase-5 tables
    # -----------------------
    
    # Stories table
    op.create_table(
        "stories",
        sa.Column("story_id", sa.String(), primary_key=True),
        sa.Column("session_id", sa.String(), nullable=False),
        sa.Column("run_id", sa.String(), nullable=False),
        
        sa.Column("journey", sa.String(), nullable=False),
        sa.Column("persona", sa.String(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("story", sa.Text(), nullable=True),
        sa.Column("objective", sa.Text(), nullable=True),
        
        sa.Column("flow", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("ac", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        
        sa.Column("tags", postgresql.ARRAY(sa.String()), nullable=True),
        sa.Column("api_ids", postgresql.ARRAY(sa.String()), nullable=True),
        sa.Column("nfr_ids", postgresql.ARRAY(sa.String()), nullable=True),
        
        sa.Column("source_hash", sa.String(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        
        sa.ForeignKeyConstraint(["session_id"], ["sessions.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["run_id"], ["runs.id"], ondelete="RESTRICT"),
    )
    op.create_index("ix_stories_session_id", "stories", ["session_id"], unique=False)
    op.create_index("ix_stories_run_id", "stories", ["run_id"], unique=False)
    op.create_index("ix_stories_journey", "stories", ["journey"], unique=False)
    op.create_index("ix_stories_persona", "stories", ["persona"], unique=False)

    # NFRs table
    op.create_table(
        "nfrs",
        sa.Column("nfr_id", sa.String(), primary_key=True),
        sa.Column("session_id", sa.String(), nullable=False),
        sa.Column("run_id", sa.String(), nullable=False),
        
        sa.Column("nfr_class", sa.String(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("sla", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        
        sa.ForeignKeyConstraint(["session_id"], ["sessions.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["run_id"], ["runs.id"], ondelete="RESTRICT"),
    )
    op.create_index("ix_nfrs_session_id", "nfrs", ["session_id"], unique=False)
    op.create_index("ix_nfrs_run_id", "nfrs", ["run_id"], unique=False)
    op.create_index("ix_nfrs_class", "nfrs", ["nfr_class"], unique=False)

    # APIs table
    op.create_table(
        "apis",
        sa.Column("api_id", sa.String(), primary_key=True),
        sa.Column("session_id", sa.String(), nullable=False),
        sa.Column("run_id", sa.String(), nullable=False),
        
        sa.Column("method", sa.String(), nullable=False),
        sa.Column("path", sa.String(), nullable=False),
        sa.Column("io_schema", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        
        sa.ForeignKeyConstraint(["session_id"], ["sessions.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["run_id"], ["runs.id"], ondelete="RESTRICT"),
    )
    op.create_index("ix_apis_session_id", "apis", ["session_id"], unique=False)
    op.create_index("ix_apis_run_id", "apis", ["run_id"], unique=False)
    op.create_index("ix_apis_method_path", "apis", ["method", "path"], unique=False)

    # Quality reports table
    op.create_table(
        "quality_reports",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("session_id", sa.String(), nullable=False),
        sa.Column("run_id", sa.String(), nullable=False),
        
        sa.Column("averages", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("per_story", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("rules_version", sa.String(), nullable=True),
        
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        
        sa.ForeignKeyConstraint(["session_id"], ["sessions.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["run_id"], ["runs.id"], ondelete="RESTRICT"),
    )
    op.create_index("ix_quality_session_id", "quality_reports", ["session_id"], unique=False)
    op.create_index("ix_quality_run_id", "quality_reports", ["run_id"], unique=False)

    # Gap reports table
    op.create_table(
        "gap_reports",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("session_id", sa.String(), nullable=False),
        sa.Column("run_id", sa.String(), nullable=False),
        
        sa.Column("items", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("coverage", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        
        sa.ForeignKeyConstraint(["session_id"], ["sessions.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["run_id"], ["runs.id"], ondelete="RESTRICT"),
    )
    op.create_index("ix_gaps_session_id", "gap_reports", ["session_id"], unique=False)
    op.create_index("ix_gaps_run_id", "gap_reports", ["run_id"], unique=False)


def downgrade() -> None:
    """Downgrade schema from Phase-5."""
    
    # Drop Phase-5 tables
    op.drop_index("ix_gaps_run_id", table_name="gap_reports")
    op.drop_index("ix_gaps_session_id", table_name="gap_reports")
    op.drop_table("gap_reports")

    op.drop_index("ix_quality_run_id", table_name="quality_reports")
    op.drop_index("ix_quality_session_id", table_name="quality_reports")
    op.drop_table("quality_reports")

    op.drop_index("ix_apis_method_path", table_name="apis")
    op.drop_index("ix_apis_run_id", table_name="apis")
    op.drop_index("ix_apis_session_id", table_name="apis")
    op.drop_table("apis")

    op.drop_index("ix_nfrs_class", table_name="nfrs")
    op.drop_index("ix_nfrs_run_id", table_name="nfrs")
    op.drop_index("ix_nfrs_session_id", table_name="nfrs")
    op.drop_table("nfrs")

    op.drop_index("ix_stories_persona", table_name="stories")
    op.drop_index("ix_stories_journey", table_name="stories")
    op.drop_index("ix_stories_run_id", table_name="stories")
    op.drop_index("ix_stories_session_id", table_name="stories")
    op.drop_table("stories")
    
    # Drop artifact indexes
    op.drop_index("ix_artifacts_kind", table_name="artifacts")
    op.drop_index("ix_artifacts_run_id", table_name="artifacts")

    # Revert trace_events
    op.drop_index("ix_trace_type", table_name="trace_events")
    op.drop_index("ix_trace_session_id", table_name="trace_events")
    op.drop_index("ix_trace_run_id_idx", table_name="trace_events")

    op.drop_column("trace_events", "tokens_out_est")
    op.drop_column("trace_events", "tokens_in_est")
    op.drop_column("trace_events", "latency_ms")
    op.drop_column("trace_events", "params")
    op.drop_column("trace_events", "deltas")
    op.drop_column("trace_events", "tool_calls")
    op.drop_column("trace_events", "round_id")
    op.drop_column("trace_events", "turn")
    op.drop_column("trace_events", "session_id")
    
    # Revert trace_events data_json and ts to non-timezone aware
    op.alter_column("trace_events", "data_json", type_=sa.JSON(), nullable=False)
    op.alter_column("trace_events", "ts", type_=sa.DateTime())

    # Revert runs
    op.drop_index("ix_runs_status", table_name="runs")
    op.drop_index("ix_runs_session_id_created_at", table_name="runs")

    op.drop_column("runs", "error_message")
    op.drop_column("runs", "completed_at")
    op.drop_column("runs", "started_at")
    op.drop_column("runs", "prompts_hash")
    op.drop_column("runs", "index_version")
    op.drop_column("runs", "glossary_version")
    op.drop_column("runs", "rules_version")
    
    # Revert runs JSON columns and timestamps
    op.alter_column("runs", "config_json", type_=sa.JSON(), nullable=False)
    op.alter_column("runs", "stats_json", type_=sa.JSON())
    op.alter_column("runs", "created_at", type_=sa.DateTime())
    op.alter_column("runs", "updated_at", type_=sa.DateTime())

    # Revert sessions
    op.drop_column("sessions", "deleted_at")
    op.drop_column("sessions", "version")
    op.drop_column("sessions", "temp")
    op.drop_column("sessions", "seed")
    op.drop_column("sessions", "status")
    
    op.alter_column("sessions", "created_at", type_=sa.DateTime())
    op.alter_column("sessions", "updated_at", type_=sa.DateTime())

