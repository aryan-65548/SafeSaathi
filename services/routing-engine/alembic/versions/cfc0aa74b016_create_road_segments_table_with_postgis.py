"""create road_segments table with postgis

Revision ID: cfc0aa74b016
Revises: 
Create Date: 2026-06-17 23:58:34.571395

"""
from collections.abc import Sequence
from typing import Union

import sqlalchemy as sa
from geoalchemy2 import Geometry

from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'cfc0aa74b016'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    op.create_table(
        "road_segments",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("osm_id", sa.String, nullable=False),
        sa.Column("geom", Geometry(geometry_type="LINESTRING", srid=4326), nullable=False),
        sa.Column("length_m", sa.Float, nullable=False),
        sa.Column("highway_type", sa.String, nullable=True),
        sa.Column("base_risk", sa.Float, nullable=False, server_default="0.0"),
    )
    op.create_index("idx_road_segments_osm_id", "road_segments", ["osm_id"])

def downgrade():
    op.drop_index("idx_road_segments_osm_id", table_name="road_segments")
    op.drop_table("road_segments")



