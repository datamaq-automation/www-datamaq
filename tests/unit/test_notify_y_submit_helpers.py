"""tests/unit/test_notify_y_submit_helpers.py — Pruebas de helpers extraídos de EmailNotificationGateway y SubmitLeadUseCase."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from src.adapters.leads.gateways.email_notification_gateway import (
    _asunto_lead,
    _construir_mensaje_lead,
    _cuerpo_lead,
    _valor_informado,
)
from src.application.leads.use_cases.submit_lead import (
    SubmitLeadInput,
    SubmitLeadUseCase,
    _construir_payload_notificacion,
    _crear_entidad_lead,
)


def test_valor_informado_filtra_placeholders() -> None:
    assert _valor_informado(None) is None
    assert _valor_informado("   ") is None
    assert _valor_informado("No especificado") is None
    assert _valor_informado("Sin nombre", frozenset({"Sin nombre"})) is None
    assert _valor_informado("  ACME  ") == "ACME"


def test_asunto_y_cuerpo_lead_con_id_y_empresa() -> None:
    datos = {
        "lead_id": "12345678-aaaa-bbbb-cccc-1234567890ab",
        "name": "Ana",
        "company": "Gráfica Norte",
        "servicio_interes": "Factor de potencia",
        "email": "ana@grafica.com",
        "phone": "+54 11 5555-1234",
        "comment": "Consulta urgente",
    }
    asunto, x_id = _asunto_lead(datos)
    assert asunto == "[Lead #12345678] Gráfica Norte - Factor de potencia"
    assert x_id == "12345678-aaaa-bbbb-cccc-1234567890ab"

    cuerpo = _cuerpo_lead(datos, "https://datamaq.com.ar")
    assert "Nuevo lead B2B recibido desde datamaq.com.ar" in cuerpo
    assert "WhatsApp directo: https://wa.me/541155551234" in cuerpo
    assert "Consulta urgente" in cuerpo

    msg = _construir_mensaje_lead(datos, "bot@datamaq.com.ar", "ventas@datamaq.com.ar", "https://datamaq.com.ar")
    assert msg["Reply-To"] == "ana@grafica.com"
    assert msg["X-Lead-ID"] == "12345678-aaaa-bbbb-cccc-1234567890ab"


def test_crear_entidad_y_payload_notificacion() -> None:
    entrada = SubmitLeadInput(
        name="Carlos",
        comment="Necesito cotización",
        email="carlos@planta.com",
        cookie_consent="accepted",
    )
    lead = _crear_entidad_lead(entrada)
    payload = _construir_payload_notificacion(lead, entrada.cookie_consent)
    assert lead.status == "nuevo"
    assert payload["lead_id"] == str(lead.id)
    assert payload["cookie_consent"] == "accepted"


@pytest.mark.asyncio
async def test_notificar_y_actualizar_outbox_marca_sent() -> None:
    repo = AsyncMock()
    gateway = AsyncMock()
    gateway.notify_lead.return_value = {"status": "sent", "channel": "telegram"}
    uc = SubmitLeadUseCase(repository=repo, notification_gateway=gateway)

    notifications, errors = await uc._notificar_y_actualizar_outbox({"lead_id": "1"}, outbox_id=99)
    assert notifications == ["telegram"]
    assert errors == []
    repo.mark_outbox_sent.assert_awaited_once_with(99)
