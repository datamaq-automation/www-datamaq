"""tests/integration/mysql/conftest.py — Un MySQL de verdad, con el esquema que crean las migraciones (issue #340)."""
# SPDX-License-Identifier: AGPL-3.0-or-later
# SQLite no controla el largo de las columnas ni el juego de caracteres: ahí un registro que MySQL rechaza pasa.

import asyncio
import os
from collections.abc import AsyncGenerator, Awaitable, Callable, Generator
from pathlib import Path
from typing import Any

import httpx
import pytest
import pytest_asyncio
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from alembic import command
from src.adapters.leads.gateways.email_notification_gateway import ConsoleNotificationGateway
from src.infrastructure.composicion import chat as composicion_chat
from src.infrastructure.composicion.leads import get_notification_gateway
from src.infrastructure.fastapi import middleware
from src.infrastructure.fastapi.app import app
from src.infrastructure.persistence.repositories.lead_repository_mysql import cerrar_engine
from src.infrastructure.settings.config import config

SERVIDOR = os.getenv("MYSQL_DE_PRUEBA_URL", "")
"""Con permiso para crear bases: `mysql+aiomysql://root:clave@127.0.0.1:3306`. Nunca el de producción."""

# Se fija por conexión: el modo global del servidor no se toca y las pruebas pueden correr en paralelo.
MODO_DE_PRODUCCION = "NO_ENGINE_SUBSTITUTION"
"""Leído por DevOps el 2026-12-26. Sin modo estricto, MySQL recorta en silencio lo que no entra."""
MODO_ESTRICTO = (
    "ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,"
    "ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION"
)
Consultar = Callable[[str], Awaitable[list[dict[str, Any]]]]


async def _ejecutar(url: str, *sentencias: str) -> list[dict[str, Any]]:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        filas: list[dict[str, Any]] = []
        async with engine.begin() as conexion:
            for sentencia in sentencias:
                resultado = await conexion.execute(text(sentencia))
                filas = [dict(f) for f in resultado.mappings()] if resultado.returns_rows else []
        return filas
    finally:
        await engine.dispose()


@pytest.fixture(scope="session")
def url_mysql() -> Generator[str, None, None]:
    """Una base por proceso de pytest-xdist, creada con las migraciones y borrada al terminar."""
    if not SERVIDOR:
        # Los despliegues corren las mismas pruebas sin MySQL; en el CI del PR, omitirlas se vería verde.
        assert os.getenv("GITHUB_WORKFLOW") != "CI PR", "Falta MYSQL_DE_PRUEBA_URL en el CI"
        pytest.skip("Sin MySQL de prueba (definí MYSQL_DE_PRUEBA_URL)")
    servidor = make_url(SERVIDOR)
    assert servidor.host in {"127.0.0.1", "localhost"}, "Estas pruebas crean y borran bases: solo en local"
    base = f"prueba_leads_{os.getenv('PYTEST_XDIST_WORKER', 'unico')}"
    administracion = servidor.render_as_string(hide_password=False)
    url = servidor.set(database=base).render_as_string(hide_password=False)
    asyncio.run(
        _ejecutar(
            administracion,
            f"DROP DATABASE IF EXISTS {base}",
            f"CREATE DATABASE {base} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci",
        )
    )
    alembic = Config()
    alembic.set_main_option("script_location", str(Path(__file__).resolve().parents[3] / "alembic"))
    try:
        # Solo mientras migra: la fixture dura toda la sesión, y las demás pruebas se conectarían a esta base.
        with pytest.MonkeyPatch.context() as parche:
            parche.setattr(config, "DATABASE_URL", url)
            command.upgrade(alembic, "head")
        yield url
    finally:
        asyncio.run(_ejecutar(administracion, f"DROP DATABASE IF EXISTS {base}"))


@pytest.fixture(params=[MODO_DE_PRODUCCION, MODO_ESTRICTO], ids=["modo_produccion", "modo_estricto"])
def modo(request: pytest.FixtureRequest) -> str:
    return str(request.param)


@pytest_asyncio.fixture
async def consultar(url_mysql: str, modo: str, monkeypatch: pytest.MonkeyPatch) -> AsyncGenerator[Consultar, None]:
    """La base vacía, con la aplicación conectada a ella en cada modo."""
    # Con comillas: aiomysql arma `SET sql_mode=` con el valor tal cual.
    url = make_url(url_mysql).update_query_dict({"sql_mode": f"'{modo}'"}).render_as_string(hide_password=False)
    monkeypatch.setattr(config, "DATABASE_URL", url)
    await cerrar_engine()
    await _ejecutar(
        url_mysql, "DELETE FROM lead_submissions", "DELETE FROM lead_notifications_outbox", "DELETE FROM leads"
    )
    yield lambda sentencia: _ejecutar(url, sentencia)
    await cerrar_engine()


@pytest_asyncio.fixture
async def cliente(consultar: Consultar, monkeypatch: pytest.MonkeyPatch) -> AsyncGenerator[httpx.AsyncClient, None]:
    """El sitio como en producción, con el CRM caído. Los avisos solo se registran: no salen a ningún lado."""
    avisos = ConsoleNotificationGateway(logger=composicion_chat.logger)
    monkeypatch.setattr(composicion_chat, "get_notification_gateway", lambda: avisos)
    monkeypatch.setitem(app.dependency_overrides, get_notification_gateway, lambda: avisos)
    monkeypatch.setattr(config, "ES_WHATSAPP", False)
    monkeypatch.setattr(config, "CHATWOOT_API_URL", "http://127.0.0.1:9")  # Puerto cerrado.
    monkeypatch.setattr(config, "CHATWOOT_INBOX_IDENTIFIER", "bandeja")
    middleware._rate_store.clear()  # pyright: ignore[reportPrivateUsage]
    transporte = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transporte, base_url="https://datamaq.com.ar") as cliente_http:
        yield cliente_http
    await composicion_chat.segundo_plano.esperar()
    middleware._rate_store.clear()  # pyright: ignore[reportPrivateUsage]
