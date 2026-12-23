"""add trust columns to historical_incidents

Revision ID: 9d3e5b7a2c18
Revises: 8c2f4e1a9d37
Create Date: 2026-12-24

"""
from collections.abc import Sequence
from typing import Union

import sqlalchemy as sa

from alembic import op

revision: str = '9d3e5b7a2c18'
down_revision: Union[str, Sequence[str], None] = '8c2f4e1a9d37'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

COUNTS = ("prior_reports", "corroborations", "upvotes", "downvotes")


def upgrade():
    # Existing incidents keep their full weight
    op.add_column("historical_incidents", sa.Column("trust", sa.Float, nullable=False, server_default="1"))
    op.add_column("historical_incidents", sa.Column("reporter", sa.String, nullable=True))
    op.add_column("historical_incidents", sa.Column("established", sa.Boolean, nullable=False, server_default=sa.true()))
    op.add_column("historical_incidents", sa.Column("received_at", sa.DateTime, nullable=True))
    for name in COUNTS:
        op.add_column("historical_incidents", sa.Column(name, sa.Integer, nullable=False, server_default="0"))
    op.create_index("idx_historical_incidents_received_at", "historical_incidents", ["received_at"])


def downgrade():
    op.drop_index("idx_historical_incidents_received_at", "historical_incidents")
    for name in (*COUNTS, "received_at", "established", "reporter", "trust"):
        op.drop_column("historical_incidents", name)
