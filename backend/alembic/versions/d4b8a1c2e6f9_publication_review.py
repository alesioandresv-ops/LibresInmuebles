"""revisión de publicaciones: review_status + review_note

Revision ID: d4b8a1c2e6f9
Revises: c9d8e7f6a5b4
Create Date: 2026-10-29

Las filas existentes quedan aprobadas (server_default='aprobada') para no sacar
de circulación publicaciones ya visibles. Las nuevas usan el default de la app
('pendiente') y las aprueba el staff desde el panel de administración.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "d4b8a1c2e6f9"
down_revision: Union[str, None] = "c9d8e7f6a5b4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

REVIEW_ENUM = sa.Enum(
    "pendiente",
    "aprobada",
    "rechazada",
    name="publication_review_status",
    native_enum=False,
)


def upgrade() -> None:
    op.add_column(
        "properties",
        sa.Column("review_status", REVIEW_ENUM, nullable=False, server_default="aprobada"),
    )
    op.add_column("properties", sa.Column("review_note", sa.Text(), nullable=True))
    op.create_index("ix_properties_review_status", "properties", ["review_status"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_properties_review_status", table_name="properties")
    op.drop_column("properties", "review_note")
    op.drop_column("properties", "review_status")
