"""Display appearance lives in settings: add display_flip, drop device.orientation.

Revision ID: 0002_display_flip
Revises: 0001_initial
Create Date: 2026-10-13
"""

import sqlalchemy as sa
from alembic import op

revision = "0002_display_flip"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("application_settings") as batch:
        batch.add_column(sa.Column("display_flip", sa.Boolean(), nullable=False, server_default=sa.false()))
    with op.batch_alter_table("device") as batch:
        batch.drop_column("orientation")


def downgrade() -> None:
    with op.batch_alter_table("device") as batch:
        batch.add_column(sa.Column("orientation", sa.String(10), nullable=False, server_default="landscape"))
    with op.batch_alter_table("application_settings") as batch:
        batch.drop_column("display_flip")
