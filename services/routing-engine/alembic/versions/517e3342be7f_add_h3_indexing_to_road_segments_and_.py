"""add h3 indexing to road_segments and risk_cells table

Revision ID: 517e3342be7f
Revises: cfc0aa74b016
Create Date: 2026-06-18 00:24:41.308631

"""
from collections.abc import Sequence
from typing import Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '517e3342be7f'
down_revision: Union[str, Sequence[str], None] = 'cfc0aa74b016'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    op.add_column("road_segments", sa.Column("h3_res7", sa.String, nullable=True))
    op.add_column("road_segments", sa.Column("h3_res8", sa.String, nullable=True))
    op.create_index("idx_road_segments_h3_res7", "road_segments", ["h3_res7"])
    op.create_index("idx_road_segments_h3_res8", "road_segments", ["h3_res8"])

    op.create_table(
        "risk_cells",
        sa.Column("h3_index", sa.String, primary_key=True),
        sa.Column("resolution", sa.Integer, nullable=False),
        sa.Column("risk_score", sa.Float, nullable=False, server_default="0.0"),
        sa.Column("updated_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
    )


def downgrade():
    op.drop_table("risk_cells")
    op.drop_index("idx_road_segments_h3_res8", table_name="road_segments")
    op.drop_index("idx_road_segments_h3_res7", table_name="road_segments")
    op.drop_column("road_segments", "h3_res8")
    op.drop_column("road_segments", "h3_res7")
