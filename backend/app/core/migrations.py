"""Auto-migración segura en segundo plano al arrancar la API.

Diseño:
- Uvicorn abre `$PORT` de inmediato; las migraciones NO se corren antes del bind
  del socket (si la BD está dormida/pausada, antes eso impedía arrancar).
- Se ejecutan en un thread daemon con reintentos acotados (por si Supabase está
  reanudándose o hay un microcorte transitorio).
- En Postgres se serializa entre instancias/workers con `pg_try_advisory_lock`
  sobre una conexión guardiana aparte (sesión dedicada).
"""

from __future__ import annotations

import logging
import re
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.exc import InterfaceError, OperationalError
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.core.database import postgres_connect_args

logger = logging.getLogger("libreinmuebles")

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
# Clave 64-bit arbitraria pero fija compartida por todas las instancias del proyecto.
MIGRATION_ADVISORY_LOCK_KEY = 730194825631
ADVISORY_LOCK_WAIT_SECONDS = 120
RETRY_BACKOFF_SECONDS = (10, 20, 30, 60, 60, 60)

_state_lock = threading.Lock()
_state: dict = {
    "status": "pending",  # pending | running | ok | skipped | error
    "attempt": 0,
    "last_error": None,
    "updated_at": None,
}


class MigrationLockTimeout(RuntimeError):
    """Otra instancia retuvo el advisory lock más allá del máximo permitido."""


def _mask_secrets(message: str) -> str:
    return re.sub(r"(://[^:/@\s]+:)[^@\s]+(@)", r"\1***\2", message)


def get_migration_status() -> dict:
    with _state_lock:
        return dict(_state)


def _set_state(**kwargs) -> None:
    with _state_lock:
        _state.update(kwargs)
        _state["updated_at"] = datetime.now(timezone.utc).isoformat()


def _alembic_config() -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    return cfg


def run_migrations_once() -> None:
    """Corre `alembic upgrade head` de forma serializada (1 vez)."""
    settings = get_settings()
    url = settings.database_url_resolved
    cfg = _alembic_config()

    if url.startswith("sqlite"):
        command.upgrade(cfg, "head")
        return

    guard_engine = create_engine(
        url,
        poolclass=NullPool,
        connect_args=postgres_connect_args(settings, for_migration=True),
    )
    try:
        with guard_engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            deadline = time.monotonic() + ADVISORY_LOCK_WAIT_SECONDS
            acquired = False
            while time.monotonic() < deadline:
                acquired = bool(
                    conn.execute(
                        text("SELECT pg_try_advisory_lock(:key)"),
                        {"key": MIGRATION_ADVISORY_LOCK_KEY},
                    ).scalar()
                )
                if acquired:
                    break
                time.sleep(2)
            if not acquired:
                raise MigrationLockTimeout(
                    f"No se pudo adquirir pg_advisory_lock en {ADVISORY_LOCK_WAIT_SECONDS} s."
                )
            try:
                command.upgrade(cfg, "head")
            finally:
                try:
                    conn.execute(
                        text("SELECT pg_advisory_unlock(:key)"),
                        {"key": MIGRATION_ADVISORY_LOCK_KEY},
                    )
                except Exception:  # noqa: BLE001 - la conexión igual se cierra abajo
                    logger.warning("No se pudo liberar explícitamente el advisory lock (se libera al cerrar sesión).")
    finally:
        guard_engine.dispose()


def _run_with_retries() -> None:
    settings = get_settings()
    max_attempts = max(1, settings.db_migration_max_attempts)
    _set_state(status="running", attempt=0, last_error=None)

    for attempt in range(1, max_attempts + 1):
        _set_state(status="running", attempt=attempt)
        try:
            run_migrations_once()
        except (OperationalError, InterfaceError, MigrationLockTimeout) as exc:
            err = _mask_secrets(str(exc))[:400]
            logger.warning(
                "Migración intento %s/%s falló por conexión/lock: %s",
                attempt,
                max_attempts,
                err,
            )
            _set_state(status="running" if attempt < max_attempts else "error", last_error=err)
            if attempt < max_attempts:
                delay = RETRY_BACKOFF_SECONDS[min(attempt - 1, len(RETRY_BACKOFF_SECONDS) - 1)]
                time.sleep(delay)
                continue
            return
        except Exception as exc:  # noqa: BLE001 - error determinista de migración
            err = _mask_secrets(str(exc))[:400]
            logger.exception("Migración falló por error no recuperable con reintentos: %s", err)
            _set_state(status="error", last_error=err)
            return
        else:
            _set_state(status="ok", last_error=None)
            logger.info("Migraciones de base de datos al día (intento %s).", attempt)
            return


def start_background_migrations() -> threading.Thread | None:
    """Lanza las migraciones en un hilo daemon (no bloquea el arranque HTTP)."""
    settings = get_settings()
    if not settings.db_auto_migrate:
        _set_state(status="skipped")
        return None
    if get_migration_status()["status"] == "running":
        return None
    thread = threading.Thread(target=_run_with_retries, name="db-auto-migrate", daemon=True)
    thread.start()
    return thread
