"""Borra TODOS los usuarios y publicaciones (y datos derivados) de la base configurada.

Uso:
    python -m app.scripts.wipe_data --yes            # borra todo
    python -m app.scripts.wipe_data --yes --keep-staff  # conserva cuentas staff

IMPORTANTE: opera sobre la DATABASE_URL del entorno actual (backend/.env).
En producción ejecutar con las credenciales de Supabase (session pooler) y
PYTHONUTF8=1. Borra también los archivos de imagen (local y Supabase Storage).
"""

import argparse
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select  # noqa: E402

from app.core.database import SessionLocal, engine  # noqa: E402
from app.models import (  # noqa: E402
    Inquiry,
    InquiryReply,
    Payment,
    Property,
    PropertyImage,
    Report,
    User,
)
from app.services.storage_service import StorageService  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Borra todos los usuarios y publicaciones.")
    parser.add_argument("--yes", action="store_true", help="Confirmación obligatoria.")
    parser.add_argument(
        "--keep-staff",
        action="store_true",
        help="Conserva las cuentas con is_staff=True (sus publicaciones se borran igual).",
    )
    args = parser.parse_args()

    if not args.yes:
        print("Falta --yes para confirmar el borrado destructivo.")
        sys.exit(1)

    storage = StorageService()
    with SessionLocal() as session:
        # Imágenes: recolectar y borrar archivos antes de tocar la BD.
        images = list(session.scalars(select(PropertyImage)).all())
        for image in images:
            try:
                storage.delete(image.url)
            except Exception as exc:  # noqa: BLE001 - limpieza best-effort
                print(f"  [warn] no se pudo borrar imagen {image.url}: {exc}")
        for prop in session.scalars(select(Property)).all():
            try:
                storage.delete_property_dir(prop.id)
            except OSError as exc:
                print(f"  [warn] no se pudo limpiar dir {prop.id}: {exc}")

        # Borrado en orden seguro (respetando FK).
        n_replies = session.query(InquiryReply).delete(synchronize_session=False)
        n_inquiries = session.query(Inquiry).delete(synchronize_session=False)
        n_reports = session.query(Report).delete(synchronize_session=False)
        n_payments = session.query(Payment).delete(synchronize_session=False)
        n_images = session.query(PropertyImage).delete(synchronize_session=False)
        n_props = session.query(Property).delete(synchronize_session=False)

        if args.keep_staff:
            n_users = session.query(User).filter(User.is_staff.is_(False)).delete(synchronize_session=False)
        else:
            n_users = session.query(User).delete(synchronize_session=False)

        session.commit()

    print("Borrado completado:")
    print(f"  respuestas: {n_replies}")
    print(f"  consultas: {n_inquiries}")
    print(f"  reportes: {n_reports}")
    print(f"  pagos: {n_payments}")
    print(f"  imágenes: {n_images}")
    print(f"  publicaciones: {n_props}")
    print(f"  usuarios: {n_users}")


if __name__ == "__main__":
    main()
