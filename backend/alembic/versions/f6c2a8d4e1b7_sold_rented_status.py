"""estados de cierre concretado: vendida / alquilada

Revision ID: f6c2a8d4e1b7
Revises: d4b8a1c2e6f9
Create Date: 2026-11-07

Agrega los valores `vendida` y `alquilada` al enum `property_status`.
En Postgres se extiende el tipo nativo con ALTER TYPE ... ADD VALUE
(los nuevos valores no pueden usarse en la misma transacción, por eso
se commitea explícitamente). En SQLite la columna es VARCHAR y no
requiere cambios.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "f6c2a8d4e1b7"
down_revision: Union[str, None] = "d4b8a1c2e6f9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NEW_VALUES = ("vendida", "alquilada")


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for value in NEW_VALUES:
            op.execute(f"ALTER TYPE property_status ADD VALUE IF NOT EXISTS '{value}'")
            bind.commit()
    # SQLite y otros dialectos guardan el enum como VARCHAR: nada que hacer.


def downgrade() -> None:
    # En Postgres no se puede borrar un valor de un enum; downgrade no-op.
    pass
