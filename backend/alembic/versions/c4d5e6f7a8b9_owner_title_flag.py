"""Agrega has_title_or_authorization a users y habilita a los dueños actuales.

Revision ID: c4d5e6f7a8b9
Revises: b3c4d5e6f7a8
Create Date: 2026-11-22
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "c4d5e6f7a8b9"
down_revision: str | None = "b3c4d5e6f7a8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "has_title_or_authorization",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    # Las cuentas que ya declararon titularidad bajo el flujo anterior no deben
    # perder la posibilidad de publicar.
    # PostgreSQL no compara boolean con enteros (boolean = 1 falla con
    # "operator does not exist"). TRUE/FALSE funciona en Postgres y SQLite.
    op.execute(
        "UPDATE users SET has_title_or_authorization = TRUE "
        "WHERE role = 'propietario' OR declaration_titular = TRUE"
    )


def downgrade() -> None:
    op.drop_column("users", "has_title_or_authorization")
