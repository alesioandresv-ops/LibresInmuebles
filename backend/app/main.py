import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

# Permite ejecutar el proyecto desde cualquier directorio:
#   python backend/app/main.py   (o bien uvicorn app.main:app dentro de backend/)
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import admin, admin_panel, auth, communication, health, legal, moderation, payments, properties, seo
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.migrations import start_background_migrations


def _configure_logging() -> None:
    settings = get_settings()
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def create_app() -> FastAPI:
    settings = get_settings()
    _configure_logging()

    docs_kwargs = (
        {"docs_url": None, "redoc_url": None, "openapi_url": None}
        if settings.app_env == "prod"
        else {}
    )
    @asynccontextmanager
    async def lifespan(_: FastAPI):
        # Arranca migraciones en segundo plano (nunca bloquea el bind de $PORT).
        start_background_migrations()
        yield

    app = FastAPI(
        title="LibreInmuebles API",
        description="Marketplace P2P 'Dueño Directo' — Paso de los Libres, Corrientes.",
        version="0.10.0",
        lifespan=lifespan,
        **docs_kwargs,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    upload_dir = settings.upload_dir_resolved
    upload_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/uploads", StaticFiles(directory=upload_dir), name="uploads")

    app.include_router(auth.router)
    app.include_router(properties.router)
    app.include_router(admin.router)
    app.include_router(admin_panel.router)
    app.include_router(payments.router)
    app.include_router(communication.router)
    app.include_router(moderation.router)
    app.include_router(legal.router)
    app.include_router(seo.router)
    app.include_router(health.router)

    # Panel de administración (SPA servida desde backend/app/admin_dist).
    import os
    from fastapi.responses import FileResponse

    ADMIN_DIR = os.path.join(os.path.dirname(__file__), "admin_dist")
    if os.path.exists(ADMIN_DIR):
        assets_dir = os.path.join(ADMIN_DIR, "assets")
        if os.path.exists(assets_dir):
            app.mount("/admin/assets", StaticFiles(directory=assets_dir), name="admin-assets")
        @app.get("/admin/{full_path:path}")
        def serve_admin(full_path: str):
            # Assets inexistentes -> 404 (no index.html, evita el error de MIME
            # del módulo JS cuando el browser cachea un index.html viejo).
            candidate = os.path.normpath(os.path.join(ADMIN_DIR, full_path))
            if (
                full_path
                and candidate.startswith(os.path.abspath(ADMIN_DIR) + os.sep)
                and os.path.isfile(candidate)
            ):
                return FileResponse(candidate)
            return FileResponse(
                os.path.join(ADMIN_DIR, "index.html"),
                headers={"Cache-Control": "no-cache"},
            )

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)