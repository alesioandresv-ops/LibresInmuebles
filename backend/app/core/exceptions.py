import logging

from fastapi import Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

from app.services.supabase_storage import StorageApiError

logger = logging.getLogger("libreinmuebles")


class AppError(Exception):
    status_code = 500
    default_message = "Error interno del servidor."

    def __init__(self, message: str | None = None):
        self.message = message or self.default_message
        super().__init__(self.message)


class ResourceNotFoundError(AppError):
    status_code = 404
    default_message = "Recurso no encontrado."


class ConflictError(AppError):
    status_code = 409
    default_message = "Conflicto con el estado actual del recurso."


class BadRequestError(AppError):
    status_code = 400
    default_message = "Solicitud inválida."


class PermissionDeniedError(AppError):
    status_code = 401
    default_message = "No autenticado."


class ForbiddenError(AppError):
    status_code = 403
    default_message = "No tenés permisos para realizar esta acción."


class RateLimitError(AppError):
    status_code = 429
    default_message = "Demasiados intentos. Esperá un minuto y volvé a intentar."


class PaymentRequiredError(AppError):
    status_code = 402
    default_message = "Pago requerido para esta acción."


class ServiceUnavailableError(AppError):
    status_code = 503
    default_message = "Servicio temporalmente no disponible. Intentá de nuevo en unos minutos."


def register_exception_handlers(app) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(_: Request, exc: AppError):
        headers = None
        if exc.status_code == 503:
            headers = {"Retry-After": "15"}
        elif exc.status_code == 429:
            headers = {"Retry-After": "60"}
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message}, headers=headers)

    @app.exception_handler(StorageApiError)
    async def handle_storage_api_error(request: Request, exc: StorageApiError):
        logger.warning("Error de Supabase Storage en %s %s: %s (status=%s)", request.method, request.url.path, exc, exc.status)
        return JSONResponse(
            status_code=503,
            content={"detail": "No se pudo guardar o acceder al archivo en el almacenamiento de imágenes. Intentá de nuevo en unos minutos."},
            headers={"Retry-After": "15"},
        )

    @app.exception_handler(IntegrityError)
    async def handle_integrity_error(request: Request, exc: IntegrityError):
        # La sesión se revierte al cerrarse en `get_db`. No filtramos SQL ni nombres de constraints.
        logger.warning("IntegrityError en %s %s: %s", request.method, request.url.path, type(exc.orig).__name__ if exc.orig else "db")
        return JSONResponse(
            status_code=409,
            content={"detail": "La operación entra en conflicto con datos existentes. Revisá los datos e intentá de nuevo."},
        )

    @app.exception_handler(Exception)
    async def handle_unexpected(request: Request, exc: Exception):
        logger.exception("Excepción no controlada en %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={"detail": "Error interno del servidor."},
        )