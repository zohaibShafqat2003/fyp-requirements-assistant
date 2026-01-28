"""phase5d schema drift fixes

Revision ID: phase5d_drift_fixes
Revises: phase5c_hardening
Create Date: 2026-01-28

Locks in schema drift fixes for CI and fresh deployments:
- sessions.created_at: Add DEFAULT now()
- sessions.updated_at: Make nullable
- runs.created_at: Add DEFAULT now()
- runs.updated_at: Make nullable

These fixes ensure consistent behavior across all environments.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'phase5d_drift_fixes'
down_revision: str = 'phase5c_hardening'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ========================================
    # SESSIONS TABLE FIXES
    # ========================================
    
    # 1. sessions.created_at: Add DEFAULT now() if missing
    op.alter_column(
        'sessions',
        'created_at',
        existing_type=sa.DateTime(timezone=True),
        server_default=sa.text('now()'),
        existing_nullable=False,
    )
    
    # 2. sessions.updated_at: Make nullable (was NOT NULL in init migration)
    op.alter_column(
        'sessions',
        'updated_at',
        existing_type=sa.DateTime(timezone=True),
        nullable=True,
        existing_server_default=None,
    )
    
    # ========================================
    # RUNS TABLE FIXES
    # ========================================
    
    # 3. runs.created_at: Add DEFAULT now() if missing
    op.alter_column(
        'runs',
        'created_at',
        existing_type=sa.DateTime(timezone=True),
        server_default=sa.text('now()'),
        existing_nullable=False,
    )
    
    # 4. runs.updated_at: Make nullable (was NOT NULL in init migration)
    op.alter_column(
        'runs',
        'updated_at',
        existing_type=sa.DateTime(timezone=True),
        nullable=True,
        existing_server_default=None,
    )
    
    # Note: runs.started_at already has server_default=now() from phase5_normalize


def downgrade() -> None:
    # Revert to original state (NOT NULL, no default)
    # WARNING: This may fail if there are NULL values
    
    op.alter_column(
        'runs',
        'updated_at',
        existing_type=sa.DateTime(timezone=True),
        nullable=False,
    )
    
    op.alter_column(
        'runs',
        'created_at',
        existing_type=sa.DateTime(timezone=True),
        server_default=None,
    )
    
    op.alter_column(
        'sessions',
        'updated_at',
        existing_type=sa.DateTime(timezone=True),
        nullable=False,
    )
    
    op.alter_column(
        'sessions',
        'created_at',
        existing_type=sa.DateTime(timezone=True),
        server_default=None,
    )

