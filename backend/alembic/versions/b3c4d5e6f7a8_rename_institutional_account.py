"""Renombra el perfil de la cuenta institucional a "Libre Inmuebles".

Solo cambia first_name/last_name; el email de login y el rol de admin
quedan intactos. Si la cuenta no existe todavia, no hace nada.

Revision ID: b3c4d5e6f7a8
Revises: a1b2c3d4e5f7
Create Date: 2026-11-13
"""

from alembic import op
import sqlalchemy as sa

from app.core.config import get_settings

revision = "b3c4d5e6f7a8"
down_revision = "a1b2c3d4e5f7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    email = get_settings().institutional_email_normalized
    op.execute(
        sa.text(
            "UPDATE users SET first_name = 'Libre', last_name = 'Inmuebles' "
            "WHERE lower(email) = :email"
        ).bindparams(email=email)
    )


def downgrade() -> None:
    # No revertimos: no conocemos el nombre anterior del perfil.
    pass
