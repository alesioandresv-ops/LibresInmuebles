from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import Settings, get_settings


class Base(DeclarativeBase):
    pass


def postgres_connect_args(settings: Settings, *, for_migration: bool = False) -> dict:
    """Opciones libpq/psycopg con timeouts acotados.

    - `connect_timeout` evita esperas TCP infinitas cuando Supabase está caído.
    - `lock_timeout` hace fallar rápido si otra sesión retiene un lock de tabla.
    - `statement_timeout` acota queries normales (más holgado en migraciones DDL).
    - `idle_in_transaction_session_timeout` cierra transacciones olvidadas abiertas
      que bloquean migraciones y VACUUM (muy importante en Render Free con pocos workers).
    """
    if for_migration:
        statement_ms = max(settings.db_statement_timeout_ms, 120000)
        lock_ms = max(settings.db_lock_timeout_ms, 15000)
        idle_ms = 0
    else:
        statement_ms = settings.db_statement_timeout_ms
        lock_ms = settings.db_lock_timeout_ms
        idle_ms = settings.db_idle_in_transaction_timeout_ms
    return {
        "connect_timeout": settings.db_connect_timeout,
        "options": (
            f"-c statement_timeout={statement_ms} "
            f"-c lock_timeout={lock_ms} "
            f"-c idle_in_transaction_session_timeout={idle_ms}"
        ),
    }


def build_engine(database_url: str | None = None, *, settings: Settings | None = None):
    settings = settings or get_settings()
    url = database_url or settings.database_url_resolved

    if url.startswith("sqlite"):
        engine = create_engine(
            url,
            connect_args={"check_same_thread": False},
            pool_pre_ping=True,
        )

        @event.listens_for(engine, "connect")
        def _enable_sqlite_fks(dbapi_connection, connection_record):  # noqa: ANN001
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        return engine

    return create_engine(
        url,
        connect_args=postgres_connect_args(settings),
        pool_pre_ping=True,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_timeout=settings.db_pool_timeout,
        pool_recycle=settings.db_pool_recycle,
    )


engine = build_engine()

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
