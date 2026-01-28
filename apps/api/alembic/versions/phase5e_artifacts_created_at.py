"""phase5e artifacts created_at default

Revision ID: phase5e_artifacts_fix
Revises: phase5d_drift_fixes
Create Date: 2026-01-28

Fix artifacts.created_at to have DEFAULT now().
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'phase5e_artifacts_fix'
down_revision: str = 'phase5d_drift_fixes'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add DEFAULT now() to artifacts.created_at
    op.alter_column(
        'artifacts',
        'created_at',
        existing_type=sa.DateTime(timezone=True),
        server_default=sa.text('now()'),
        existing_nullable=False,
    )


def downgrade() -> None:
    op.alter_column(
        'artifacts',
        'created_at',
        existing_type=sa.DateTime(timezone=True),
        server_default=None,
    )

