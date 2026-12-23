"""add report votes

Revision ID: c41d7e90a5b2
Revises: b5f1abe14280
Create Date: 2026-12-24

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c41d7e90a5b2'
down_revision: Union[str, Sequence[str], None] = 'b5f1abe14280'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # The primary key is what limits everyone to one vote per report
    op.create_table(
        "report_votes",
        sa.Column("report_id", sa.Integer,
                  sa.ForeignKey("incident_reports_service.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("user_id", sa.Integer, primary_key=True),
        sa.Column("value", sa.SmallInteger, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("value IN (-1, 1)", name="ck_report_votes_value"),
    )


def downgrade() -> None:
    op.drop_table("report_votes")
