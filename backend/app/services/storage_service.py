import logging
import uuid
from io import BytesIO
from pathlib import Path

from fastapi import UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import get_settings
from app.core.exceptions import BadRequestError, ServiceUnavailableError
from app.services.supabase_storage import SupabaseStorageClient

logger = logging.getLogger("libreinmuebles")

ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}
# Guardamos siempre en WebP optimizado para ahorrar storage/ancho de banda (plan gratis).
TARGET_EXT = ".webp"
TARGET_MIME = "image/webp"
MAX_STORED_SIDE = 1600
WEBP_QUALITY = 82


class StorageService:
    """Guarda imágenes de propiedades.

    En producción con `SUPABASE_PROJECT_URL` + `SUPABASE_SERVICE_ROLE_KEY` configurados
    persiste en Supabase Storage (durable). Sin ellos cae al filesystem local efímero
    (modo dev), manteniendo el formato `/uploads/<id>/...`.
    """

    def __init__(self, base_dir: Path | None = None, supabase: SupabaseStorageClient | None = None):
        self.base_dir = base_dir or get_settings().upload_dir_resolved
        self.supabase = supabase

    def _is_supabase_enabled(self) -> bool:
        settings = get_settings()
        return bool(settings.supabase_project_url and settings.supabase_service_role_key)

    def _supabase_client(self) -> SupabaseStorageClient:
        if self.supabase is None:
            settings = get_settings()
            self.supabase = SupabaseStorageClient(
                settings.supabase_project_url, settings.supabase_service_role_key
            )
        return self.supabase

    def _property_dir(self, property_id: int) -> Path:
        directory = self.base_dir / str(property_id)
        directory.mkdir(parents=True, exist_ok=True)
        return directory

    def read_bounded(self, file: UploadFile) -> bytes:
        """Lee como máximo `max_upload_mb + 1` bytes en memoria (nunca todo un body gigante)."""
        max_bytes = get_settings().max_upload_mb * 1024 * 1024
        try:
            content = file.file.read(max_bytes + 1)
        finally:
            try:
                file.file.seek(0)
            except OSError:
                pass
        if len(content) > max_bytes:
            raise BadRequestError(
                f"La imagen supera el tamaño máximo de {get_settings().max_upload_mb} MB."
            )
        return content

    def save(self, file: UploadFile, property_id: int, content: bytes | None = None) -> str:
        settings = get_settings()
        content_type = file.content_type or ""
        if content_type not in ALLOWED_CONTENT_TYPES:
            raise BadRequestError("Formato de imagen no permitido. Usá JPG, PNG o WebP.")

        max_bytes = settings.max_upload_mb * 1024 * 1024
        if content is None:
            content = self.read_bounded(file)
        if len(content) > max_bytes:
            raise BadRequestError(f"La imagen supera el tamaño máximo de {settings.max_upload_mb} MB.")
        if not content:
            raise BadRequestError("El archivo está vacío.")

        self._inspect(content)  # valida que sea una imagen real (magic bytes)
        optimized = self._optimize(content)
        thumb = self._make_thumbnail(optimized)

        base_name = uuid.uuid4().hex
        stored_name = f"{base_name}{TARGET_EXT}"
        thumb_name = f"{base_name}_thumb{TARGET_EXT}"
        if self._is_supabase_enabled():
            path = f"{property_id}/{stored_name}"
            thumb_path = f"{property_id}/{thumb_name}"
            bucket = settings.supabase_storage_bucket
            # Si Supabase falla, lanza StorageApiError que el handler global traduce a 503.
            self._supabase_client().upload(bucket, path, optimized, TARGET_MIME)
            try:
                self._supabase_client().upload(bucket, thumb_path, thumb, TARGET_MIME)
            except Exception:
                # La miniatura es best-effort: la imagen principal ya quedó guardada.
                logger.warning("No se pudo subir miniatura %s (se usará la imagen principal)", thumb_path)
            return self._supabase_client().public_url(bucket, path)

        try:
            path = self._property_dir(property_id) / stored_name
            path.write_bytes(optimized)
            try:
                (self._property_dir(property_id) / thumb_name).write_bytes(thumb)
            except OSError:
                logger.warning("No se pudo escribir miniatura local para %s", stored_name)
        except OSError as exc:
            logger.warning("No se pudo escribir imagen local en disco: %s", exc)
            raise ServiceUnavailableError(
                "No se pudo guardar la imagen en el servidor. Intentá de nuevo en unos minutos."
            ) from exc
        return f"/uploads/{property_id}/{stored_name}"

    @staticmethod
    def _optimize(content: bytes) -> bytes:
        """Normaliza orientación, limita tamaño y comprime a WebP (ahorra storage gratis)."""
        try:
            with Image.open(BytesIO(content)) as image:
                image = ImageOps.exif_transpose(image)
                if image.mode not in ("RGB", "RGBA"):
                    image = image.convert("RGBA" if "A" in image.getbands() else "RGB")
                image.thumbnail((MAX_STORED_SIDE, MAX_STORED_SIDE), Image.LANCZOS)
                out = BytesIO()
                image.save(out, format="WEBP", quality=WEBP_QUALITY, method=4)
                optimized = out.getvalue()
                # Solo usar el optimizado si realmente reduce tamaño.
                return optimized if optimized and len(optimized) <= len(content) else content
        except (UnidentifiedImageError, OSError, ValueError, SyntaxError):
            # Si no se puede optimizar (raro: ya pasó _inspect), guardamos el original validado.
            return content

    @staticmethod
    def _make_thumbnail(content: bytes, max_side: int = 480) -> bytes:
        """Genera miniatura WebP para tarjetas/listados (carga rápida en mobile)."""
        try:
            with Image.open(BytesIO(content)) as image:
                image = ImageOps.exif_transpose(image)
                if image.mode not in ("RGB", "RGBA"):
                    image = image.convert("RGBA" if "A" in image.getbands() else "RGB")
                image.thumbnail((max_side, max_side), Image.LANCZOS)
                out = BytesIO()
                image.save(out, format="WEBP", quality=72, method=4)
                return out.getvalue() or content
        except (UnidentifiedImageError, OSError, ValueError, SyntaxError):
            return content

    @staticmethod
    def _inspect(content: bytes) -> tuple[str, int, int]:
        """Valida el contenido real (magic bytes + decodificación) y devuelve formato/dimensiones."""
        try:
            with Image.open(BytesIO(content)) as image:
                image.verify()
            with Image.open(BytesIO(content)) as image:
                return image.format or "", image.width, image.height
        except (UnidentifiedImageError, OSError, ValueError, SyntaxError):
            raise BadRequestError("El archivo no es una imagen válida (JPG, PNG o WebP).")

    @staticmethod
    def _thumb_path_for(path: str) -> str | None:
        # Convención: <name>.webp -> <name>_thumb.webp
        if path.lower().endswith(".webp") and not path.lower().endswith("_thumb.webp"):
            return path[: -len(".webp")] + "_thumb.webp"
        return None

    def delete(self, url: str) -> None:
        if not url:
            return
        if url.startswith("/uploads/"):
            rel = url.removeprefix("/uploads/")
            for name in (rel, self._thumb_path_for(rel)):
                if not name:
                    continue
                try:
                    (self.base_dir / name).unlink(missing_ok=True)
                except OSError as exc:  # limpieza best-effort
                    logger.warning("No se pudo eliminar archivo local %s: %s", name, exc)
            return
        if self._is_supabase_enabled():
            settings = get_settings()
            bucket = settings.supabase_storage_bucket
            path = self._supabase_client().parse_object_path(url, bucket)
            if path:
                for p in (path, self._thumb_path_for(path)):
                    if not p:
                        continue
                    try:
                        self._supabase_client().delete(bucket, p)
                    except Exception as exc:  # noqa: BLE001 - limpieza best-effort
                        logger.warning("No se pudo eliminar el objeto %s en Supabase: %s", p, exc)
            return
        logger.warning(
            "No se pudo eliminar la imagen remota %s (Supabase no configurado)", url
        )

    def delete_property_dir(self, property_id: int) -> None:
        directory = self.base_dir / str(property_id)
        try:
            if directory.is_dir():
                for child in directory.iterdir():
                    try:
                        child.unlink(missing_ok=True)
                    except OSError:
                        logger.warning("No se pudo borrar archivo residual %s", child)
                directory.rmdir()
        except OSError as exc:  # limpieza best-effort
            logger.warning("No se pudo limpiar el directorio %s: %s", directory, exc)
