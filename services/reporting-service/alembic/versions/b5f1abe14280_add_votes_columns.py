"""add_votes_columns

Revision ID: b5f1abe14280
Revises: 661fec782c9e
Create Date: 2026-06-27 13:08:12.668086

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'b5f1abe14280'
down_revision: Union[str, Sequence[str], None] = '661fec782c9e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add columns to 'incident_reports_service'
    op.add_column('incident_reports_service', sa.Column('upvotes', sa.Integer(), server_default='0', nullable=False))
    op.add_column('incident_reports_service', sa.Column('downvotes', sa.Integer(), server_default='0', nullable=False))


def downgrade() -> None:
    # Remove columns from 'incident_reports_service'
    op.drop_column('incident_reports_service', 'downvotes')
    op.drop_column('incident_reports_service', 'upvotes')
