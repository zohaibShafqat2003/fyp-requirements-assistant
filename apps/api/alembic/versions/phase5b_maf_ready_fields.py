"""phase5b maf ready fields

Revision ID: phase5b_maf_ready
Revises: phase5_gin_indexes
Create Date: 2026-01-27

Adds MAF-ready fields for multi-agent replay and graph traversal:
- runs.config_fingerprint (sha256 for quick compare)
- trace_events.agent_instance_id (e.g., doctor#2)
- trace_events.node_id (MAF graph node)
- trace_events.parent_node_id (optional)
- trace_events.edge_type (optional)
- apis unique constraint on (run_id, method, path)
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'phase5b_maf_ready'
down_revision: Union[str, Sequence[str], None] = 'phase5_gin_indexes'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add MAF-ready fields."""
    
    # -----------------------
    # 1) Add config_fingerprint to runs
    # -----------------------
    op.add_column("runs", sa.Column("config_fingerprint", sa.String(), nullable=True))
    
    # -----------------------
    # 2) Add MAF graph fields to trace_events
    # -----------------------
    op.add_column("trace_events", sa.Column("agent_instance_id", sa.String(), nullable=True))
    op.add_column("trace_events", sa.Column("node_id", sa.String(), nullable=True))
    op.add_column("trace_events", sa.Column("parent_node_id", sa.String(), nullable=True))
    op.add_column("trace_events", sa.Column("edge_type", sa.String(), nullable=True))
    
    # Index for graph traversal queries
    op.create_index("ix_trace_node_id", "trace_events", ["node_id"], unique=False)
    op.create_index("ix_trace_agent_instance_id", "trace_events", ["agent_instance_id"], unique=False)
    
    # -----------------------
    # 3) Add unique constraint for APIs
    # -----------------------
    op.create_unique_constraint(
        "uq_apis_run_method_path", 
        "apis", 
        ["run_id", "method", "path"]
    )


def downgrade() -> None:
    """Remove MAF-ready fields."""
    
    # Drop APIs unique constraint
    op.drop_constraint("uq_apis_run_method_path", "apis", type_="unique")
    
    # Drop trace_events indexes and columns
    op.drop_index("ix_trace_agent_instance_id", table_name="trace_events")
    op.drop_index("ix_trace_node_id", table_name="trace_events")
    
    op.drop_column("trace_events", "edge_type")
    op.drop_column("trace_events", "parent_node_id")
    op.drop_column("trace_events", "node_id")
    op.drop_column("trace_events", "agent_instance_id")
    
    # Drop runs column
    op.drop_column("runs", "config_fingerprint")

