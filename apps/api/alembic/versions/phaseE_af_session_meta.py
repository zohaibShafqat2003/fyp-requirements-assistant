# -*- coding: utf-8 -*-
"""Phase E: AF session meta columns on sessions table

Revision ID: phaseE_af_session_meta
Revises: phase7a_db_truth
Create Date: 2026-02-22

Adds AF session traceability columns to the sessions table:
  + af_session_id  TEXT NULL
  + af_thread_id   TEXT NULL
  + af_version     TEXT NULL

NOTE: This migration was applied to the database before the file was
committed.  The stub is here so Alembic can resolve the revision chain.
The upgrade is idempotent — it uses ADD COLUMN IF NOT EXISTS so it is
safe to re-run on databases that already have these columns.
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "phaseE_af_session_meta"
down_revision: Union[str, Sequence[str], None] = "phase7a_db_truth"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Use raw SQL with IF NOT EXISTS so this is safe to run on databases
    # that already have these columns (i.e. production / the original apply).
    op.execute("ALTER TABLE sessions ADD COLUMN IF NOT EXISTS af_session_id TEXT")
    op.execute("ALTER TABLE sessions ADD COLUMN IF NOT EXISTS af_thread_id  TEXT")
    op.execute("ALTER TABLE sessions ADD COLUMN IF NOT EXISTS af_version    TEXT")


def downgrade() -> None:
    op.drop_column("sessions", "af_version")
    op.drop_column("sessions", "af_thread_id")
    op.drop_column("sessions", "af_session_id")
