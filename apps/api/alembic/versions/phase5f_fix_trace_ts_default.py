"""phase5f fix trace_ts_default

Revision ID: phase5f_fix_ts
Revises: phase5e_artifacts
Create Date: 2026-01-28

Fix missing DEFAULT now() on trace_events.ts column.
This was causing NotNullViolation errors during trace event insertion.

Manual application via Supabase SQL:
ALTER TABLE trace_events ALTER COLUMN ts SET DEFAULT now();
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'phase5f_fix_ts'
down_revision: str = 'step4_rag_manifest'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add DEFAULT now() to trace_events.ts if missing."""
    
    # Fix trace_events.ts: Add DEFAULT now()
    op.alter_column(
        'trace_events',
        'ts',
        existing_type=sa.DateTime(timezone=True),
        server_default=sa.text('now()'),
        existing_nullable=False,
    )


def downgrade() -> None:
    """Remove DEFAULT from trace_events.ts."""
    
    op.alter_column(
        'trace_events',
        'ts',
        existing_type=sa.DateTime(timezone=True),
        server_default=None,
        existing_nullable=False,
    )
