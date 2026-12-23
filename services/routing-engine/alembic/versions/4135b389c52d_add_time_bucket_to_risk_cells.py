"""add time_bucket to risk_cells

Revision ID: 4135b389c52d
Revises: a17b1d610bb9
Create Date: 2026-06-19 13:00:43.539324

"""
from collections.abc import Sequence
from typing import Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '4135b389c52d'
down_revision: Union[str, Sequence[str], None] = 'a17b1d610bb9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    op.drop_table("risk_cells")
    op.create_table(
        "risk_cells",
        sa.Column("h3_index", sa.String, primary_key=True),
        sa.Column("time_bucket", sa.String, primary_key=True, server_default="day"),
        sa.Column("resolution", sa.Integer, nullable=False),
        sa.Column("risk_score", sa.Float, nullable=False, server_default="0.0"),
        sa.Column("updated_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
    )
    op.create_index("idx_risk_cells_res_bucket", "risk_cells", ["resolution", "time_bucket"])


def downgrade():
    op.drop_table("risk_cells")
    op.create_table(
        "risk_cells",
        sa.Column("h3_index", sa.String, primary_key=True),
        sa.Column("resolution", sa.Integer, nullable=False),
        sa.Column("risk_score", sa.Float, nullable=False, server_default="0.0"),
        sa.Column("updated_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
    )