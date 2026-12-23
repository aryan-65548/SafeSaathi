"""count established votes

Revision ID: f74a01c3d8e5
Revises: e63f90b2c7d4
Create Date: 2026-12-24

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f74a01c3d8e5'
down_revision: Union[str, Sequence[str], None] = 'e63f90b2c7d4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Votes from brand-new accounts are shown but don't affect the risk map
    op.add_column("report_votes", sa.Column("established", sa.Boolean, nullable=False, server_default=sa.true()))


def downgrade() -> None:
    op.drop_column("report_votes", "established")
