"""add historical_incidents table

Revision ID: a17b1d610bb9
Revises: 517e3342be7f
Create Date: 2026-06-18 08:06:39.593970

"""
from collections.abc import Sequence
from typing import Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'a17b1d610bb9'
down_revision: Union[str, Sequence[str], None] = '517e3342be7f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    op.create_table(
        "historical_incidents",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("lat", sa.Float, nullable=False),
        sa.Column("lon", sa.Float, nullable=False),
        sa.Column("occurred_at", sa.DateTime, nullable=False),
        sa.Column("category", sa.String, nullable=True),
        sa.Column("severity_weight", sa.Float, nullable=False, server_default="1.0"),
    )
    op.create_index("idx_historical_incidents_occurred_at", "historical_incidents", ["occurred_at"])


def downgrade():
    op.drop_index("idx_historical_incidents_occurred_at", table_name="historical_incidents")
    op.drop_table("historical_incidents")
