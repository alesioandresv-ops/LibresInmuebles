import logging

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.ratelimit import rate_allow
from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import RateLimitError
from app.core.migrations import get_migration_status

logger = logging.getLogger("libreinmuebles")

router = APIRouter(tags=["health"])


@router.get("/health", summary="Health check liviano para el healthcheck del proveedor de hosting")
def health() -> dict:
    """Liveness: solo confirma que el proceso HTTP está vivo (no toca la BD)."""
    return {"status": "ok"}


@router.get("/health/db", summary="Readiness y keep-alive: verifica Postgres con una query real")
@router.get("/ready", summary="Alias de /health/db", include_in_schema=False)
def health_db(
    request: Request,
    db: Session = Depends(get_db),
):
    """Toca Postgres de verdad (incluye una tabla de la app).

    - Mantiene activo el proyecto de Supabase Free (la pausa por inactividad se mide
      por actividad en Postgres, no por pings HTTP a /health).
    - Devuelve 200 si la BD responde y las migraciones no fallaron; 503 con
      `Retry-After` si la BD está caída/pausada, aún sin tablas o migraciones en error.
    """
    settings = get_settings()
    ip = request.client.host if request.client else "desconocido"
    if settings.rate_limit_enabled and not rate_allow(f"healthdb:{ip}", limit=120, window_seconds=60.0):
        raise RateLimitError()

    mig = get_migration_status()
    try:
        db.execute(text("SELECT id FROM properties LIMIT 1")).first()
    except Exception as exc:  # noqa: BLE001 - readiness nunca debe devolver 500 ni filtrar detalles
        db.rollback()
        logger.warning("Healthcheck /health/db falló contra la base: %s", type(exc).__name__)
        return JSONResponse(
            status_code=503,
            headers={"Retry-After": "15", "Cache-Control": "no-store"},
            content={
                "status": "degraded",
                "database": "error",
                "migrations": mig["status"],
            },
        )

    if mig["status"] == "error":
        return JSONResponse(
            status_code=503,
            headers={"Retry-After": "30", "Cache-Control": "no-store"},
            content={
                "status": "degraded",
                "database": "ok",
                "migrations": "error",
            },
        )

    return JSONResponse(
        status_code=200,
        headers={"Cache-Control": "no-store"},
        content={
            "status": "ok",
            "database": "ok",
            "migrations": mig["status"],
        },
    )
