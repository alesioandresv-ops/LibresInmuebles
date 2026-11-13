"""Renombra el perfil de la cuenta institucional de publicaciones.

Uso (desde backend/, contra la BASE_URL que esté en .env):
    .\\.venv\\Scripts\\python -m app.scripts.rename_publisher_account "Libre Inmuebles"

En producción (Render shell / con DATABASE_URL de prod):
    python -m app.scripts.rename_publisher_account "Libre Inmuebles"
"""

import sys

from app.core.database import SessionLocal
from app.models.user import User

TARGET_EMAIL = "alesioandresv@gmail.com"


def main() -> None:
    new_name = sys.argv[1] if len(sys.argv) > 1 else "Libre Inmuebles"
    parts = new_name.split(" ", 1)
    first = parts[0]
    last = parts[1] if len(parts) > 1 else ""

    with SessionLocal() as db:
        user = db.query(User).filter(User.email == TARGET_EMAIL).first()
        if user is None:
            print(f"No se encontró el usuario {TARGET_EMAIL}.")
            raise SystemExit(1)
        user.first_name = first
        user.last_name = last
        db.commit()
        print(f"Perfil de {TARGET_EMAIL} actualizado a: '{first} {last}'. "
              "El email de login y el rol no cambiaron.")


if __name__ == "__main__":
    main()
