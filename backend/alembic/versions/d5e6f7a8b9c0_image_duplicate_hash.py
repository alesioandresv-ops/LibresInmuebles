"""Agrega sha256 a property_images para detectar fotos duplicadas.

Revision ID: d5e6f7a8b9c0
Revises: c4d5e6f7a8b9
Create Date: 2026-11-22
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "d5e6f7a8b9c0"
down_revision: str | None = "c4d5e6f7a8b9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("property_images", sa.Column("sha256", sa.String(64), nullable=True))
    op.create_index("ix_property_images_sha256", "property_images", ["sha256"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_property_images_sha256", table_name="property_images")
    op.drop_column("property_images", "sha256")
