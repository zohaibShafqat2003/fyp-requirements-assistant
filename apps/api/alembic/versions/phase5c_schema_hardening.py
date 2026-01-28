"""phase5c schema hardening

Revision ID: phase5c_hardening
Revises: phase5b_maf_ready
Create Date: 2026-01-27

Schema hardening fixes for MAF + CI + multi-run scaling:
1. Add FK for trace_events.session_id -> sessions.id
2. Add session_id column + FK to artifacts table
3. Add (session_id, ts) index on trace_events for session queries
4. Confirm story_id uniqueness within run (composite unique constraint)
5. Keep reports append-only (no deleted_at needed)
6. Verify composite indexes exist
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'phase5c_hardening'
down_revision: Union[str, Sequence[str], None] = 'phase5b_maf_ready'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Apply schema hardening fixes."""
    
    # -----------------------
    # 1) Add FK for trace_events.session_id -> sessions.id
    # -----------------------
    op.create_foreign_key(
        "fk_trace_events_session_id",
        "trace_events",
        "sessions",
        ["session_id"],
        ["id"],
        ondelete="RESTRICT"
    )
    
    # -----------------------
    # 2) Add session_id to artifacts table
    # -----------------------
    op.add_column("artifacts", sa.Column("session_id", sa.String(), nullable=True))
    
    # Populate session_id from runs table for existing rows
    op.execute("""
        UPDATE artifacts 
        SET session_id = runs.session_id 
        FROM runs 
        WHERE artifacts.run_id = runs.id
    """)
    
    # Now add the FK constraint
    op.create_foreign_key(
        "fk_artifacts_session_id",
        "artifacts",
        "sessions",
        ["session_id"],
        ["id"],
        ondelete="RESTRICT"
    )
    
    # Add index for session_id queries on artifacts
    op.create_index("ix_artifacts_session_id", "artifacts", ["session_id"], unique=False)
    
    # -----------------------
    # 3) Add composite index (session_id, ts) on trace_events
    # -----------------------
    op.create_index(
        "ix_trace_session_id_ts", 
        "trace_events", 
        ["session_id", "ts"], 
        unique=False
    )
    
    # -----------------------
    # 4) Add unique constraint for story_id within run
    # Story IDs like "story-001" are only unique within a run
    # -----------------------
    op.create_unique_constraint(
        "uq_stories_run_story_id",
        "stories",
        ["run_id", "story_id"]
    )
    
    # Same for NFRs (nfr_id like "nfr-perf-001" is unique within run)
    op.create_unique_constraint(
        "uq_nfrs_run_nfr_id",
        "nfrs",
        ["run_id", "nfr_id"]
    )


def downgrade() -> None:
    """Remove schema hardening fixes."""
    
    # Drop NFR unique constraint
    op.drop_constraint("uq_nfrs_run_nfr_id", "nfrs", type_="unique")
    
    # Drop story unique constraint
    op.drop_constraint("uq_stories_run_story_id", "stories", type_="unique")
    
    # Drop trace_events composite index
    op.drop_index("ix_trace_session_id_ts", table_name="trace_events")
    
    # Drop artifacts session_id
    op.drop_index("ix_artifacts_session_id", table_name="artifacts")
    op.drop_constraint("fk_artifacts_session_id", "artifacts", type_="foreignkey")
    op.drop_column("artifacts", "session_id")
    
    # Drop trace_events session_id FK
    op.drop_constraint("fk_trace_events_session_id", "trace_events", type_="foreignkey")

