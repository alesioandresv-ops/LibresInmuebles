"""estados de cierre concretado: vendida / alquilada

Revision ID: f6c2a8d4e1b7
Revises: d4b8a1c2e6f9
Create Date: 2026-11-07

Agrega los valores `vendida` y `alquilada` al enum `property_status`.
En Postgres se extiende el tipo nativo con ALTER TYPE ... ADD VALUE
(desde Postgres 12 se permite dentro de una transacción; los valores
nuevos no se usan en esta migración). En SQLite la columna es VARCHAR y
no requiere cambios.

OJO: no llamar `bind.commit()` acá. Hacerlo rompía el contexto
transaccional de Alembic: el ALTER TYPE quedaba confirmado pero la fila
de `alembic_version` no, así que cada arranque reintentaba esta misma
migración y las posteriores se perdían al cerrarse la conexión. Fue la
causa de que `properties.owner_name` nunca existiera en producción.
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
    if bind.dialect.name != "postgresql":
        # SQLite y otros dialectos guardan el enum como VARCHAR: nada que hacer.
        return
    existing = {
        row[0]
        for row in bind.execute(
            sa.text(
                "SELECT e.enumlabel FROM pg_enum e "
                "JOIN pg_type t ON t.oid = e.enumtypid "
                "WHERE t.typname = 'property_status'"
            )
        )
    }
    for value in NEW_VALUES:
        if value not in existing:
            op.execute(f"ALTER TYPE property_status ADD VALUE IF NOT EXISTS '{value}'")


def downgrade() -> None:
    # En Postgres no se puede borrar un valor de un enum; downgrade no-op.
    pass
