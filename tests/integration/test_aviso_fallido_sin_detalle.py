"""tests/integration/test_aviso_fallido_sin_detalle.py — De un aviso que falla se guarda y se registra solo el tipo."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

import logging
from collections.abc import Iterator
from pathlib import Path
from typing import Any, cast
from unittest.mock import patch

import httpx
import pytest

from src.adapters.leads.gateways.ga4_measurement_gateway import GA4MeasurementGateway
from src.adapters.leads.gateways.telegram_notification_gateway import TelegramNotificationGateway
from src.application.leads.use_cases.outbox_processor import OutboxNotificationProcessor
from src.application.leads.use_cases.submit_lead import SubmitLeadInput, SubmitLeadUseCase
from src.infrastructure.fastapi.routers.contact_routes import _avisar_clic
from src.infrastructure.persistence.repositories import lead_repository_mysql
from src.infrastructure.persistence.repositories.lead_repository_mysql import LeadRepositorySQL
from src.infrastructure.settings.config import config

CLAVE = "clave-inventada-para-la-prueba"


@pytest.fixture(autouse=True)
def _aislar(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> Iterator[None]:
    monkeypatch.setattr(config, "DATABASE_URL", f"sqlite+aiosqlite:///{tmp_path}/avisos.db")
    monkeypatch.setattr(lead_repository_mysql, "_engine", None)
    caplog.set_level(logging.DEBUG)

    async def _rechazar(_cliente: httpx.AsyncClient, url: str, **_kwargs: object) -> httpx.Response:
        return httpx.Response(401, request=httpx.Request("POST", url))

    with patch.object(httpx.AsyncClient, "post", _rechazar):
        yield


def _telegram() -> TelegramNotificationGateway:
    return TelegramNotificationGateway(bot_token=CLAVE, chat_id="1")


async def _enviar(repo: LeadRepositorySQL) -> list[str]:
    entrada = SubmitLeadInput(name="Prueba", email="prueba@planta.com.ar", comment="Quiero medir una máquina.")
    return (await SubmitLeadUseCase(repo, _telegram()).execute(entrada)).errors


async def _fila(repo: LeadRepositorySQL) -> dict[str, Any]:
    (fila,) = await repo.get_pending_outbox()
    return cast(dict[str, Any], fila)


@pytest.mark.asyncio
async def test_la_consulta_guarda_solo_el_tipo_de_error(caplog: pytest.LogCaptureFixture) -> None:
    """Con Telegram como único canal."""
    repo = LeadRepositorySQL()
    assert await _enviar(repo) == ["HTTPStatusError"]
    fila = await _fila(repo)
    assert fila["error_message"] == "HTTPStatusError"
    assert "HTTPStatusError" in caplog.text
    assert CLAVE not in caplog.text


@pytest.mark.asyncio
async def test_el_reintento_guarda_solo_el_tipo_de_error(caplog: pytest.LogCaptureFixture) -> None:
    repo = LeadRepositorySQL()
    await _enviar(repo)
    caplog.clear()
    resultado = await OutboxNotificationProcessor(repo, _telegram()).process_pending()
    assert resultado["failed"] == 1
    fila = await _fila(repo)
    assert (fila["attempts"], fila["error_message"]) == (2, "HTTPStatusError")
    assert "[OutboxProcessor]" in caplog.text
    assert CLAVE not in caplog.text


@pytest.mark.asyncio
async def test_el_aviso_de_un_clic_registra_solo_el_tipo_de_error(caplog: pytest.LogCaptureFixture) -> None:
    await _avisar_clic(_telegram().notify_whatsapp_click, {"element": "boton"}, "whatsapp_click")
    assert "Error no bloqueante al notificar: HTTPStatusError" in caplog.text
    assert CLAVE not in caplog.text


@pytest.mark.asyncio
@pytest.mark.parametrize("metodo", ["notify_lead", "notify_whatsapp_click"])
async def test_la_medicion_registra_solo_el_tipo_de_error(caplog: pytest.LogCaptureFixture, metodo: str) -> None:
    medicion = GA4MeasurementGateway("G-PRUEBA", CLAVE)
    falla = httpx.ConnectError(f"no se pudo abrir {CLAVE}")
    with patch.object(httpx.AsyncClient, "post", side_effect=falla):
        resultado = await getattr(medicion, metodo)({"name": "Prueba", "cookie_consent": "accepted"})
    assert resultado["error"] == "ConnectError"
    assert CLAVE not in caplog.text
