"""step4 RAG manifest pinning

Revision ID: step4_rag_manifest
Revises: phase5e_artifacts_created_at
Create Date: 2026-01-28

This migration adds:
- runs.rag_manifest_hash: SHA256 hash of the RAG manifest.json used for the run
  Enables exact replay using the same FAISS index version.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'step4_rag_manifest'
down_revision: Union[str, Sequence[str], None] = 'phase5e_artifacts_fix'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add rag_manifest_hash to runs for index pinning."""
    op.add_column(
        "runs",
        sa.Column("rag_manifest_hash", sa.String(), nullable=True)
    )
    # Index for querying runs by manifest hash (e.g., "find all runs using this index")
    op.create_index(
        "ix_runs_rag_manifest_hash",
        "runs",
        ["rag_manifest_hash"],
        unique=False
    )


def downgrade() -> None:
    """Remove rag_manifest_hash from runs."""
    op.drop_index("ix_runs_rag_manifest_hash", table_name="runs")
    op.drop_column("runs", "rag_manifest_hash")
