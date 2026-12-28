"""src/infrastructure/cli/preparar_base_local.py — Crea las tablas de la base SQLite de desarrollo."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from sqlalchemy import inspect
from sqlalchemy.engine import Connection, make_url
from sqlalchemy.ext.asyncio import create_async_engine

from src.infrastructure.persistence.models.chat import ChatEsperaModel
from src.infrastructure.persistence.models.leads import Base
from src.infrastructure.persistence.models.precios import PrecioVentaModel
from src.infrastructure.settings.config import config
from src.infrastructure.settings.logger import setup_logger

# Solo para la máquina de quien desarrolla: en staging y producción el esquema lo maneja Alembic.
logger = setup_logger(config.LOGGER_NAME, debug=config.DEBUG)

# Nombrar el modelo registra su tabla en Base.metadata.
MODELOS = (PrecioVentaModel, ChatEsperaModel)


class BaseNoLocalError(ValueError):
    """La URL no es un archivo SQLite de esta máquina."""


def _archivo_sqlite(url: str) -> Path:
    """Ruta del archivo, o error. El mensaje no incluye la URL: puede llevar la contraseña."""
    datos = make_url(url)
    if datos.get_backend_name() != "sqlite" or datos.host or not datos.database or datos.database == ":memory:":
        raise BaseNoLocalError(
            "DATABASE_URL no apunta a un archivo SQLite local. Este comando no toca otras bases: usá Alembic."
        )
    return Path(datos.database)


def _crear_tablas(conexion: Connection) -> list[str]:
    """Crea las tablas que falten y devuelve las columnas que una base vieja no tiene."""
    Base.metadata.create_all(conexion)
    inspector = inspect(conexion)
    return [
        f"{tabla.name}.{columna.name}"
        for tabla in Base.metadata.sorted_tables
        for columna in tabla.columns
        if columna.name not in {existente["name"] for existente in inspector.get_columns(tabla.name)}
    ]


async def preparar(url: str) -> list[str]:
    """Deja la base lista para usar. Correrlo de nuevo no borra ni cambia datos."""
    _archivo_sqlite(url).parent.mkdir(parents=True, exist_ok=True)
    motor = create_async_engine(url)
    try:
        async with motor.begin() as conexion:
            return await conexion.run_sync(_crear_tablas)
    finally:
        await motor.dispose()


def main() -> int:
    """Prepara la base de DATABASE_URL e informa el resultado."""
    try:
        faltantes = asyncio.run(preparar(config.require_database_url()))
    except BaseNoLocalError as exc:
        logger.error("%s", exc)  # noqa: TRY400 — es un aviso para la persona, no una falla
        return 1
    if faltantes:
        logger.error(
            "La base local es de una versión anterior y le faltan columnas: %s. Mové el archivo a otro lado "
            "(guardalo si tiene datos que te sirvan) y volvé a correr este comando.",
            ", ".join(faltantes),
        )
        return 1
    logger.info("Base local lista.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
