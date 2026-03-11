# -*- coding: utf-8 -*-
"""phase5g fix stories composite pk

Revision ID: phase5g_stories_pk
Revises: phase5f_fix_ts
Create Date: 2026-01-28

Fix stories table to use composite primary key (story_id, run_id)
instead of story_id alone. This allows story-001 to exist in multiple runs.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'phase5g_stories_pk'
down_revision: str = 'phase5f_fix_ts'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Change stories PK from story_id to (story_id, run_id)."""
    
    # Drop existing constraints/indexes that reference the old PK
    op.drop_constraint("uq_stories_run_story_id", "stories", type_="unique")
    op.drop_constraint("stories_pkey", "stories", type_="primary")
    
    # Create new composite primary key
    op.create_primary_key(
        "stories_pkey",
        "stories",
        ["story_id", "run_id"]
    )
    
    print("✅ Changed stories PK to composite (story_id, run_id)")


def downgrade() -> None:
    """Revert to story_id as sole primary key."""
    
    # Drop composite PK
    op.drop_constraint("stories_pkey", "stories", type_="primary")
    
    # Restore original PK
    op.create_primary_key(
        "stories_pkey",
        "stories",
        ["story_id"]
    )
    
    # Restore unique constraint
    op.create_unique_constraint(
        "uq_stories_run_story_id",
        "stories",
        ["run_id", "story_id"]
    )
