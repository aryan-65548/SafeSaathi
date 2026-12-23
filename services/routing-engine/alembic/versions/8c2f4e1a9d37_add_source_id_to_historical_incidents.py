"""add source_id to historical_incidents

Revision ID: 8c2f4e1a9d37
Revises: 4135b389c52d
Create Date: 2026-12-23

"""
from collections.abc import Sequence
from typing import Union

import sqlalchemy as sa

from alembic import op

revision: str = '8c2f4e1a9d37'
down_revision: Union[str, Sequence[str], None] = '4135b389c52d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    # Redis stream ID of a live report; NULL for seeded incidents. The unique
    # constraint is what stops a redelivered message being counted twice.
    op.add_column("historical_incidents", sa.Column("source_id", sa.String, nullable=True))
    op.create_unique_constraint("uq_historical_incidents_source_id", "historical_incidents", ["source_id"])


def downgrade():
    op.drop_constraint("uq_historical_incidents_source_id", "historical_incidents", type_="unique")
    op.drop_column("historical_incidents", "source_id")
