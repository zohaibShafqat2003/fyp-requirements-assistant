"""phase7a db truth: threads + checkpoints

Revision ID: phase7a_db_truth
Revises: 494c9713a428
Create Date: 2026-02-10

Phase 7 goal: Make DB the source of truth for audit + resume.

- Add `agent_messages` table for per-agent threaded message history.
- Extend `run_checkpoints` with:
  - `idx` monotonic per run_id (deterministic latest checkpoint)
  - `state_sha256` (explicit name for state hash; backfilled from `state_hash`)
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "phase7a_db_truth"
down_revision: Union[str, Sequence[str], None] = "494c9713a428"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ------------------------
    # 1) agent_messages table
    # ------------------------
    op.create_table(
        "agent_messages",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("run_id", sa.String(), nullable=False),
        sa.Column("agent_name", sa.Text(), nullable=False),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("content", sa.Text(), nullable=True),
        sa.Column("content_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("tool_name", sa.Text(), nullable=True),
        sa.Column("tool_call_id", sa.Text(), nullable=True),
        sa.Column("idx", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["run_id"], ["runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        "ix_agent_messages_run_created",
        "agent_messages",
        ["run_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_agent_messages_run_agent",
        "agent_messages",
        ["run_id", "agent_name"],
        unique=False,
    )
    op.create_unique_constraint(
        "uq_agent_messages_run_agent_idx",
        "agent_messages",
        ["run_id", "agent_name", "idx"],
    )

    # --------------------------------------
    # 2) run_checkpoints: idx + state_sha256
    # --------------------------------------
    op.add_column("run_checkpoints", sa.Column("idx", sa.Integer(), nullable=True))
    op.add_column("run_checkpoints", sa.Column("state_sha256", sa.String(), nullable=True))

    # Backfill explicit sha column from existing state_hash.
    op.execute(
        """
        UPDATE run_checkpoints
        SET state_sha256 = state_hash
        WHERE state_sha256 IS NULL
        """
    )

    # Backfill idx deterministically per run: oldest checkpoint gets idx=0.
    op.execute(
        """
        WITH ranked AS (
          SELECT
            id,
            run_id,
            (ROW_NUMBER() OVER (PARTITION BY run_id ORDER BY created_at ASC, id ASC) - 1) AS rn
          FROM run_checkpoints
        )
        UPDATE run_checkpoints rc
        SET idx = ranked.rn
        FROM ranked
        WHERE rc.id = ranked.id
        """
    )

    # Enforce non-null and uniqueness after backfill.
    op.alter_column("run_checkpoints", "idx", existing_type=sa.Integer(), nullable=False)
    op.alter_column("run_checkpoints", "state_sha256", existing_type=sa.String(), nullable=False)

    op.create_unique_constraint(
        "uq_run_checkpoints_run_idx",
        "run_checkpoints",
        ["run_id", "idx"],
    )
    op.create_index(
        "ix_run_checkpoints_run_created",
        "run_checkpoints",
        ["run_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_run_checkpoints_run_created", table_name="run_checkpoints")
    op.drop_constraint("uq_run_checkpoints_run_idx", "run_checkpoints", type_="unique")
    op.drop_column("run_checkpoints", "state_sha256")
    op.drop_column("run_checkpoints", "idx")

    op.drop_constraint("uq_agent_messages_run_agent_idx", "agent_messages", type_="unique")
    op.drop_index("ix_agent_messages_run_agent", table_name="agent_messages")
    op.drop_index("ix_agent_messages_run_created", table_name="agent_messages")
    op.drop_table("agent_messages")
