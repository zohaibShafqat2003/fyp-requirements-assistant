# -*- coding: utf-8 -*-
"""Phase F: AF checkpoint refs on run_checkpoints

Revision ID: phasef_af_checkpoint_refs
Revises: phaseE_af_session_meta
Create Date: 2026-02-22

Phase F goal: Persist AF checkpoint reference IDs on run_checkpoints rows
so that replay/audit can trace every node back to its AF invocation.

NOTE: sessions AF columns (af_session_id, af_thread_id, af_version) were
already added by phaseE_af_session_meta.  This migration only touches
run_checkpoints.

Changes:
  run_checkpoints:
    + af_checkpoint_id   TEXT NULL  (deterministic "afcp:{run_id}:{node_id}:{idx}")
    + af_state_sha256    TEXT NULL  (copy of state_sha256 at AF boundary)
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "phasef_af_checkpoint_refs"
down_revision: Union[str, Sequence[str], None] = "phaseE_af_session_meta"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── run_checkpoints: AF checkpoint refs ────────────────────────────────
    # af_checkpoint_id: deterministic key "afcp:{run_id}:{node_id}:{idx}"
    op.add_column("run_checkpoints", sa.Column("af_checkpoint_id", sa.Text(), nullable=True))
    # af_state_sha256: SHA-256 of the canonical state JSON at the AF boundary
    op.add_column("run_checkpoints", sa.Column("af_state_sha256", sa.Text(), nullable=True))

    # Backfill af_state_sha256 from existing state_sha256 (best-effort).
    op.execute(
        """
        UPDATE run_checkpoints
        SET af_state_sha256 = state_sha256
        WHERE af_state_sha256 IS NULL AND state_sha256 IS NOT NULL
        """
    )

    # Index for fast lookup by af_checkpoint_id (audit / replay debug path).
    op.create_index(
        "ix_run_checkpoints_af_checkpoint_id",
        "run_checkpoints",
        ["af_checkpoint_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_run_checkpoints_af_checkpoint_id", table_name="run_checkpoints")
    op.drop_column("run_checkpoints", "af_state_sha256")
    op.drop_column("run_checkpoints", "af_checkpoint_id")
