"""profile columns, token rotation time, drop reset code table

Revision ID: 3f7a1c9e2b64
Revises: ccd0bb54a2c2
Create Date: 2026-12-24 00:30:00

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = '3f7a1c9e2b64'
down_revision: Union[str, Sequence[str], None] = 'ccd0bb54a2c2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    # The app used to add these at startup, so they may already exist
    for column in ("name", "angel_name", "angel_phone"):
        op.execute(f"ALTER TABLE users ADD COLUMN IF NOT EXISTS {column} VARCHAR(255)")
    op.execute("CREATE INDEX idx_users_email_lower ON users (lower(email))")
    op.execute("ALTER TABLE refresh_tokens ADD COLUMN rotated_at TIMESTAMP")
    # Reset codes now live in Redis. Old ones expired after 10 minutes anyway.
    op.execute("DROP TABLE IF EXISTS password_reset_otps")


def downgrade():
    # Profile columns stay: they hold user data, and the older app expects them
    op.execute("""
        CREATE TABLE password_reset_otps (
            id SERIAL PRIMARY KEY,
            email VARCHAR(255) NOT NULL,
            otp_code VARCHAR(10) NOT NULL,
            created_at TIMESTAMP NOT NULL DEFAULT NOW(),
            expires_at TIMESTAMP NOT NULL
        )
    """)
    op.execute("ALTER TABLE refresh_tokens DROP COLUMN rotated_at")
    op.execute("DROP INDEX idx_users_email_lower")
