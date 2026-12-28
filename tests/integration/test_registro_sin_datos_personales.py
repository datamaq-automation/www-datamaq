"""tests/integration/test_registro_sin_datos_personales.py — El registro de un envío no lleva datos de la persona."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from pathlib import Path
from unittest.mock import AsyncMock

import httpx
import pytest
import pytest_asyncio

from src.adapters.leads.gateways.datamaq_hub_gateway import DatamaqHubGateway
from src.infrastructure.fastapi.app import app
from src.infrastructure.fastapi.routers import contact_routes
from src.infrastructure.persistence.repositories.lead_repository_mysql import cerrar_engine
from src.infrastructure.settings.config import config

CANALES = (
    "SMTP_USERNAME",
    "SMTP_PASSWORD",
    "TELEGRAM_BOT_TOKEN",
    "TELEGRAM_CHAT_ID",
    "GA4_API_SECRET",
    "DATAMAQ_HUB_URL",
)
PERSONA = {
    "name": "Zulema Quispe",
    "email": "zulema@planta.com.ar",
    "phone": "11 5555-4321",
    "company": "Envases Quimera",
    "comment": "Se corta la extrusora",
}


@pytest_asyncio.fixture
async def sin_canales(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[None]:
    for canal in CANALES:
        monkeypatch.setattr(config, canal, "")
    monkeypatch.setattr(config, "DATABASE_URL", f"sqlite+aiosqlite:///{tmp_path / 'registro.db'}")
    monkeypatch.setattr(contact_routes, "verificar_token", AsyncMock(return_value=True))
    await cerrar_engine()
    yield
    await cerrar_engine()


@pytest.mark.asyncio
@pytest.mark.usefixtures("sin_canales")
async def test_un_envio_sin_canales_registra_el_numero_y_ningun_dato(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    caplog.set_level(logging.INFO, logger="aiosqlite")  # Solo existe en las pruebas: en DEBUG repite cada consulta.
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as cliente:
        respuesta = await cliente.post("/api/v1/contact", json={**PERSONA, "captchaToken": "x"})
    assert respuesta.status_code == 201, respuesta.text
    registro = caplog.text.lower()
    datos = [parte for valor in PERSONA.values() for parte in (valor, *valor.split()) if len(parte) > 3]
    assert [dato for dato in datos if dato.lower() in registro] == []
    lead_id = respuesta.json()["submissionId"].removeprefix("lead_")
    assert f"[ConsoleNotificationGateway] Consulta recibida en modo local: {lead_id}" in caplog.text


@pytest.mark.asyncio
async def test_un_nombre_que_el_hub_no_acepta_tampoco_se_registra(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    resultado = await DatamaqHubGateway("https://hub.prueba").notify_lead({"lead_id": "a1b2", "name": "Ñ"})
    assert resultado["reason"] == "nombre_invalido"
    assert "Ñ" not in caplog.text
    assert "a1b2" in caplog.text
