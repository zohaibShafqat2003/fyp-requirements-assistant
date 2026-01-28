"""phase5 add gin indexes

Revision ID: phase5_gin_indexes
Revises: phase5_normalize
Create Date: 2026-01-27

Optional GIN indexes for JSONB fields.
Only needed if you filter/query on these fields.
"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'phase5_gin_indexes'
down_revision: Union[str, Sequence[str], None] = 'phase5_normalize'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add GIN indexes for JSONB fields."""
    
    # GIN indexes for efficient JSONB queries
    # Only add these if you actually filter on these fields
    
    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_runs_config_json_gin 
        ON runs USING GIN (config_json);
    """)
    
    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_trace_tool_calls_gin 
        ON trace_events USING GIN (tool_calls);
    """)
    
    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_trace_params_gin 
        ON trace_events USING GIN (params);
    """)
    
    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_quality_averages_gin 
        ON quality_reports USING GIN (averages);
    """)
    
    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_gaps_items_gin 
        ON gap_reports USING GIN (items);
    """)


def downgrade() -> None:
    """Drop GIN indexes."""
    
    op.execute("DROP INDEX IF EXISTS ix_gaps_items_gin;")
    op.execute("DROP INDEX IF EXISTS ix_quality_averages_gin;")
    op.execute("DROP INDEX IF EXISTS ix_trace_params_gin;")
    op.execute("DROP INDEX IF EXISTS ix_trace_tool_calls_gin;")
    op.execute("DROP INDEX IF EXISTS ix_runs_config_json_gin;")

