"""add occurred at

Revision ID: d52e8fa1b6c3
Revises: c41d7e90a5b2
Create Date: 2026-12-24

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd52e8fa1b6c3'
down_revision: Union[str, Sequence[str], None] = 'c41d7e90a5b2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("incident_reports_service", sa.Column("occurred_at", sa.DateTime, nullable=True))
    # Until now, reports were treated as happening when they were sent
    op.execute("UPDATE incident_reports_service SET occurred_at = created_at")


def downgrade() -> None:
    op.drop_column("incident_reports_service", "occurred_at")
