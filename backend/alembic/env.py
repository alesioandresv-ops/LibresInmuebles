from logging.config import fileConfig

from sqlalchemy import engine_from_config
from sqlalchemy import pool

from alembic import context

from app import models  # noqa: F401  (registra todas las tablas en Base.metadata)
from app.core.config import get_settings
from app.core.database import Base, postgres_connect_args

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

settings = get_settings()

# La URL de BD proviene de app.core.config (variables de entorno / .env)
# ConfigParser interpreta '%' como interpolación: hay que escaparlo como '%%'
# para passwords URL-encoded (p. ej. '%40' por '@').
config.set_main_option("sqlalchemy.url", settings.database_url_resolved.replace("%", "%%"))

# Interpret the config file for Python logging.
# disable_existing_loggers=False es clave cuando Alembic corre dentro del proceso
# de la API (auto-migración en segundo plano): si no, apaga loggers de uvicorn/app.
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata

# other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode.

    In this scenario we need to create an Engine
    and associate a connection with the context.

    """
    url = settings.database_url_resolved
    extra_kwargs = {}
    if not url.startswith("sqlite"):
        extra_kwargs["connect_args"] = postgres_connect_args(settings, for_migration=True)

    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        **extra_kwargs,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection, target_metadata=target_metadata
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
