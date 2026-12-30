from decimal import Decimal
from functools import lru_cache
import logging
from pathlib import Path
from typing import Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent

DEFAULT_SECRET = "change-me"

logger = logging.getLogger("libreinmuebles")


def _normalize_postgres_url(url: str) -> str:
    """Fuerza el driver sincronico psycopg y TLS para Postgres/Supabase."""
    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    # psycopg/libpq esperan 'sslmode'; algunos proveedores entregan 'ssl'.
    if "ssl" in query and "sslmode" not in query:
        query["sslmode"] = query.pop("ssl")
    # Parametro de otros drivers que libpq rechaza.
    query.pop("pgbouncer", None)
    host = (parts.hostname or "").lower()
    if host.endswith(".supabase.co") or host.endswith(".supabase.com"):
        query.setdefault("sslmode", "require")
    return urlunsplit(
        ("postgresql+psycopg", parts.netloc, parts.path, urlencode(query), parts.fragment)
    )


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
    )

    app_env: Literal["dev", "prod"] = "dev"
    app_name: str = "LibreInmuebles"

    database_url: str = "sqlite:///./libreinmuebles.db"

    # Conexiones y timeouts de Postgres (SQLite los ignora). Evitan que una base
    # lenta/pausada o un lock dejado abierto cuelgue workers indefinidamente.
    db_connect_timeout: int = 10
    db_statement_timeout_ms: int = 30000
    db_lock_timeout_ms: int = 10000
    db_idle_in_transaction_timeout_ms: int = 60000
    db_pool_size: int = 5
    db_max_overflow: int = 5
    db_pool_timeout: int = 20
    db_pool_recycle: int = 300
    # Auto-migración en hilo de fondo al arrancar (nunca bloquea el bind de $PORT).
    db_auto_migrate: bool = True
    db_migration_max_attempts: int = 6

    secret_key: str = DEFAULT_SECRET
    jwt_algorithm: Literal["HS256"] = "HS256"
    access_token_expire_minutes: int = 720

    cors_origins: str = "http://localhost:5173"

    upload_dir: str = "uploads"
    max_upload_mb: int = 8
    max_image_pixels_side: int = 8000
    max_images_per_property: int = 12

    supabase_project_url: str = ""
    supabase_service_role_key: str = ""
    supabase_storage_bucket: str = "properties"

    staff_emails: str = ""
    # Cuenta institucional que publica en nombre de duenos que no se registran.
    # Solo esta cuenta puede escribir el nombre del dueno real y su email nunca
    # se muestra en las publicaciones.
    institutional_email: str = "alesioandresv@gmail.com"
    frontend_url: str = "http://localhost:5173"

    # Brevo HTTP API: funciona en Render Free (los puertos SMTP están bloqueados).
    # Si no se configura, se mantiene el fallback SMTP para desarrollo local.
    brevo_api_key: str = ""

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_tls: bool = True

    # Activo por defecto (también en producción); los tests lo desactivan en conftest.py.
    rate_limit_enabled: bool = True
    rate_limit_login_per_minute: int = 10
    rate_limit_register_per_minute: int = 5
    rate_limit_admin_login_per_minute: int = 8

    # Monetización (valores en ARS). Publicar es GRATIS para dueños directos;
    # solo el destacado se abona por mes. `payments_required` queda como flag
    # legacy para no romper despliegues existentes, pero ya no gobierna la
    # creación de publicaciones.
    payments_required: bool = False
    publication_review_required: bool = True  # false publica sin aprobación previa del staff
    payment_publication_price: Decimal = Decimal("30000")  # histórico, no se cobra
    payment_featured_price_monthly: Decimal = Decimal("50000")

    # Política "Dueño Directo": hasta 3 publicaciones vigentes por cuenta y
    # bloqueo de números conocidos de inmobiliarias locales.
    max_active_properties: int = 3
    blocked_phone_numbers: str = (
        "3772440937,3772563783,3772424090,3772529232,3772693232,"
        "3772408181,3772430980,3772430983,3772440396,3772622231,3772504022"
    )
    # Para agregar números sin reemplazar los anteriores (separados por coma).
    blocked_phone_extra_numbers: str = ""
    # Datos de la cuenta donde transferir (se muestran en la pantalla de pago).
    payment_alias: str = "libre.inmueble"
    payment_cbu: str = "4530000800012387560141"
    payment_holder_name: str = "Alan Gabriel Sanchez"
    payment_holder_cuil: str = ""
    # WhatsApp para enviar el comprobante (formato internacional, solo dígitos).
    payment_whatsapp: str = "5493772468309"

    log_level: str = "INFO"

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def staff_emails_list(self) -> list[str]:
        return [email.strip().lower() for email in self.staff_emails.split(",") if email.strip()]

    @property
    def institutional_email_normalized(self) -> str:
        return self.institutional_email.strip().lower()

    @property
    def blocked_phone_numbers_set(self) -> set[str]:
        from app.core.phones import normalize_phone

        raw = f"{self.blocked_phone_numbers},{self.blocked_phone_extra_numbers}"
        return {n for item in raw.split(",") if (n := normalize_phone(item))}

    @property
    def database_url_resolved(self) -> str:
        """SQLite relativo -> absoluto respecto de backend/; Postgres -> psycopg."""
        url = self.database_url.strip()
        if url.startswith("sqlite:///"):
            relative = url.removeprefix("sqlite:///")
            if not Path(relative).is_absolute():
                return f"sqlite:///{(BACKEND_DIR / relative).as_posix()}"
            return url
        if url.startswith(("postgres://", "postgresql://", "postgresql+")):
            scheme = url.split("://", 1)[0]
            if scheme not in ("postgresql", "postgresql+psycopg"):
                logger.warning(
                    "DATABASE_URL usaba el driver '%s'; se normalizo a psycopg. "
                    "En Render conviene usar postgresql://... o postgresql+psycopg://...",
                    scheme,
                )
            normalized = _normalize_postgres_url(url)
            host = (urlsplit(normalized).hostname or "").lower()
            if host.startswith("db.") and host.endswith(".supabase.co"):
                logger.warning(
                    "DATABASE_URL apunta al host DIRECTO de Supabase (%s), que es IPv6-only "
                    "y NO es alcanzable desde Render. Usa el session pooler "
                    "(aws-0-<region>.pooler.supabase.com).",
                    host,
                )
            return normalized
        return url

    @property
    def upload_dir_resolved(self) -> Path:
        path = Path(self.upload_dir)
        return path if path.is_absolute() else BACKEND_DIR / path

    @model_validator(mode="after")
    def _validate_production_security(self) -> "Settings":
        if self.app_env == "prod":
            if not self.secret_key or self.secret_key == DEFAULT_SECRET or len(self.secret_key) < 32:
                raise ValueError(
                    "SECRET_KEY no es segura. En producción usá una clave de al menos 32 caracteres "
                    "(generala con: python -c \"import secrets; print(secrets.token_urlsafe(64))\")."
                )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()