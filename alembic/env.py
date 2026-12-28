import asyncio
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.ext.asyncio import create_async_engine

from alembic import context
from src.infrastructure.persistence.models.chat import ChatEsperaModel
from src.infrastructure.persistence.models.leads import Base
from src.infrastructure.persistence.models.precios import PrecioVentaModel
from src.infrastructure.settings.config import config as app_config

# Objeto de configuración de Alembic
config = context.config

if config.config_file_name is not None:
    # disable_existing_loggers=False: el logging de alembic no debe silenciar los loggers de la app.
    fileConfig(config.config_file_name, disable_existing_loggers=False)

# Nombrar el modelo registra su tabla en Base.metadata.
MODELOS = (PrecioVentaModel, ChatEsperaModel)
target_metadata = Base.metadata


def get_db_url() -> str:
    """Falla si DATABASE_URL no está definida: alembic no debe migrar un SQLite local por error."""
    return app_config.require_database_url()


def run_migrations_offline() -> None:
    """Ejecuta migraciones en modo offline."""
    url = get_db_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


from sqlalchemy.engine import Connection


def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Conecta con AsyncEngine y ejecuta las migraciones."""
    url = get_db_url()
    connectable = create_async_engine(
        url,
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Ejecuta migraciones en modo online."""
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
