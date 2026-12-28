"""tests/integration/test_aviso_fallido_sin_detalle.py — De un aviso que falla se guarda y se registra solo el tipo."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

import logging
import smtplib
from collections.abc import Iterator
from pathlib import Path
from typing import Any, cast
from unittest.mock import patch

import httpx
import pytest
from sqlalchemy import text

from src.adapters.leads.gateways.datamaq_hub_gateway import DatamaqHubGateway
from src.adapters.leads.gateways.email_notification_gateway import EmailNotificationGateway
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


async def _paso_un_minuto(repo: LeadRepositorySQL) -> None:
    async with repo._engine.begin() as conn:  # type: ignore[reportPrivateUsage]
        await conn.execute(text("UPDATE lead_notifications_outbox SET last_attempt_at = datetime('now', '-1 minutes')"))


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
    await _paso_un_minuto(repo)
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


@pytest.mark.asyncio
async def test_si_tambien_falla_la_base_el_traceback_no_arrastra_la_del_aviso(caplog: pytest.LogCaptureFixture) -> None:
    repo = LeadRepositorySQL()
    await _enviar(repo)
    await _paso_un_minuto(repo)
    base_caida = patch.object(repo, "mark_outbox_failed", side_effect=RuntimeError("base caída"))
    with base_caida, pytest.raises(RuntimeError) as falla:
        await OutboxNotificationProcessor(repo, _telegram()).process_pending()
    logging.getLogger("prueba").error("falla", exc_info=falla.value)
    assert "base caída" in caplog.text
    assert CLAVE not in caplog.text


@pytest.mark.asyncio
async def test_si_tambien_falla_la_base_el_visitante_no_ve_un_error(caplog: pytest.LogCaptureFixture) -> None:
    repo = LeadRepositorySQL()
    with patch.object(repo, "mark_outbox_failed", side_effect=RuntimeError("base caída")):
        await _enviar(repo)
    assert "No se pudo anotar el aviso pendiente" in caplog.text
    assert "base caída" not in caplog.text
    assert CLAVE not in caplog.text


@pytest.mark.asyncio
async def test_el_correo_registra_solo_el_tipo_de_error(caplog: pytest.LogCaptureFixture) -> None:
    correo = EmailNotificationGateway("smtp.prueba", 465, "u", "c", "equipo@planta.com.ar")
    falla = smtplib.SMTPAuthenticationError(535, CLAVE.encode())
    with patch.object(correo, "_send_email", side_effect=falla), pytest.raises(smtplib.SMTPAuthenticationError):
        await correo.notify_lead({"name": "Prueba"})
    assert "Error al enviar email: SMTPAuthenticationError" in caplog.text
    assert CLAVE not in caplog.text


@pytest.mark.asyncio
async def test_un_rechazo_del_hub_no_registra_la_respuesta(caplog: pytest.LogCaptureFixture) -> None:
    rechazo = httpx.Response(422, text=f"entrada: {CLAVE}")
    with patch.object(httpx.AsyncClient, "post", return_value=rechazo):
        resultado = await DatamaqHubGateway("https://hub.prueba").notify_lead({"name": "Prueba"})
    assert resultado["status"] == "failed"
    assert "status=422" in caplog.text
    assert CLAVE not in caplog.text
