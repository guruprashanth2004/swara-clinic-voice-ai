"""Add double booking constraint

Revision ID: 5e704d1dbe48
Revises: 5ba3193dcf16
Create Date: 2026-08-03 22:21:52.764013

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '5e704d1dbe48'
down_revision: Union[str, Sequence[str], None] = '5ba3193dcf16'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist;")
    op.execute("""
        ALTER TABLE appointments
        ADD CONSTRAINT no_double_booking
        EXCLUDE USING gist (
            practitioner_id WITH =,
            time_range WITH &&
        ) WHERE (status = 'confirmed');
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE appointments DROP CONSTRAINT no_double_booking;")
