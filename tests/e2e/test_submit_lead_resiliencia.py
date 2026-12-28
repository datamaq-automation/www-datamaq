"""tests/e2e/test_submit_lead_resiliencia.py — Un lead no se pierde porque falle la base.

Caso real (2026-10-09): `leads` no tenía `raw_referrer`, `landing_slug` ni `cta_element`. El INSERT
fallaba y, como `save` iba antes de `notify_lead`, el formulario devolvía error y nadie recibía el
lead. Estas pruebas fijan que la notificación sale igual cuando `save` lanza.
"""

import logging
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from src.application.leads.use_cases.submit_lead import SubmitLeadInput, SubmitLeadUseCase
from src.domain.leads.entities import Lead
from src.domain.leads.ports import LeadRepository, NotificationGateway
from src.infrastructure.fastapi.app import app
from src.infrastructure.fastapi.dependencies import get_lead_repository, get_notification_gateway

MENSAJE_SQL = "(1054, \"Unknown column 'raw_referrer' in 'field list'\") ana@example.com"


class RepositorioRoto(LeadRepository):
    """Simula el INSERT que falla por columna inexistente. Su mensaje lleva datos, como SQLAlchemy."""

    async def save(self, lead: Lead) -> None:
        raise RuntimeError(MENSAJE_SQL)

    async def save_with_outbox(
        self,
        lead: Lead,
        notification_payload: dict[str, Any],
        channel: str = "telegram",
        submission_key: str | None = None,
        *,
        abrir_conversacion: bool = False,
    ) -> int | None:
        raise RuntimeError(MENSAJE_SQL)


class RepositorioOk(LeadRepository):
    def __init__(self) -> None:
        self.guardados: list[Lead] = []

    async def save(self, lead: Lead) -> None:
        self.guardados.append(lead)

    async def save_with_outbox(
        self,
        lead: Lead,
        notification_payload: dict[str, Any],
        channel: str = "telegram",
        submission_key: str | None = None,
        *,
        abrir_conversacion: bool = False,
    ) -> int | None:
        self.guardados.append(lead)
        return None


class NotificadorEspia(NotificationGateway):
    def __init__(self) -> None:
        self.payloads: list[dict[str, Any]] = []

    async def notify_lead(self, lead_data: dict[str, Any]) -> dict[str, Any]:
        self.payloads.append(lead_data)
        return {"status": "sent", "channel": "telegram"}


def _entrada(request_id: str | None = "req-123") -> SubmitLeadInput:
    return SubmitLeadInput(
        name="Ana Prueba",
        comment="Quiero una consulta de factura",
        email="ana@example.com",
        phone="1155550000",
        lead_source="formulario_contacto",
        request_id=request_id,
    )


@pytest.mark.asyncio
async def test_save_que_falla_igual_notifica_al_equipo():
    notificador = NotificadorEspia()
    caso = SubmitLeadUseCase(repository=RepositorioRoto(), notification_gateway=notificador)

    resultado = await caso.execute(_entrada())

    assert len(notificador.payloads) == 1
    assert notificador.payloads[0]["name"] == "Ana Prueba"
    assert resultado.notifications == ["telegram"]
    # Sin persistencia el visitante debe reintentar: nunca "success".
    assert resultado.status == "retry_required"
    assert resultado.errors == ["persistencia_fallida"]


@pytest.mark.asyncio
async def test_save_que_falla_loguea_error_con_request_id_sin_datos_personales(caplog: pytest.LogCaptureFixture):
    caso = SubmitLeadUseCase(repository=RepositorioRoto(), notification_gateway=NotificadorEspia())

    with caplog.at_level(logging.ERROR):
        await caso.execute(_entrada(request_id="req-123"))

    registros = [r for r in caplog.records if r.levelno == logging.ERROR]
    assert len(registros) == 1
    texto = registros[0].getMessage()
    assert "req-123" in texto
    assert "RuntimeError" in texto
    # El mensaje de la excepción trae SQL y datos: no debe llegar a los logs.
    assert "ana@example.com" not in texto
    assert "Unknown column" not in texto


@pytest.mark.asyncio
async def test_save_ok_no_marca_error():
    repo = RepositorioOk()
    notificador = NotificadorEspia()
    caso = SubmitLeadUseCase(repository=repo, notification_gateway=notificador)

    resultado = await caso.execute(_entrada())

    assert len(repo.guardados) == 1
    assert len(notificador.payloads) == 1
    assert resultado.status == "success"
    assert resultado.errors == []


class NotificadorRoto(NotificationGateway):
    async def notify_lead(self, lead_data: dict[str, Any]) -> dict[str, Any]:
        raise ConnectionError("telegram caído")


@pytest.mark.asyncio
async def test_save_y_notify_fallando_no_levanta_excepcion():
    caso = SubmitLeadUseCase(repository=RepositorioRoto(), notification_gateway=NotificadorRoto())

    resultado = await caso.execute(_entrada())

    assert resultado.status == "retry_required"
    assert "persistencia_fallida" in resultado.errors
    assert "ConnectionError" in resultado.errors


@pytest.mark.asyncio
async def test_endpoint_devuelve_503_de_reintento_si_falla_la_base():
    """Si la base falla, el visitante recibe error de reintento (no 201) y el equipo igual recibe la notificación."""
    notificador = NotificadorEspia()
    app.dependency_overrides[get_lead_repository] = lambda: RepositorioRoto()
    app.dependency_overrides[get_notification_gateway] = lambda: notificador
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            response = await ac.post(
                "/api/v1/contact",
                json={
                    "name": "Ana Prueba",
                    "comment": "Quiero una consulta de factura",
                    "email": "ana@example.com",
                    "phone": "1155550000",
                    "leadSource": "formulario_contacto",
                    "captchaToken": "",
                },
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert response.headers["Retry-After"] == "60"
    assert response.json()["submitStatus"] == "retry_required"
    assert len(notificador.payloads) == 1
