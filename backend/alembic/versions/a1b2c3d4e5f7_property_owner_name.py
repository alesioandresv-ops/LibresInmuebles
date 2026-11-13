"""owner_name por publicación (nombre del dueño real que escribe el publisher).

Revision ID: a1b2c3d4e5f7
Revises: f6c2a8d4e1b7
Create Date: 2026-11-13
"""

from alembic import op
import sqlalchemy as sa

revision = "a1b2c3d4e5f7"
down_revision = "f6c2a8d4e1b7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("properties", sa.Column("owner_name", sa.String(120), nullable=True))


def downgrade() -> None:
    op.drop_column("properties", "owner_name")
