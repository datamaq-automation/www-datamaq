"""tests/unit/test_telefono.py — El enlace de WhatsApp de los avisos abre el chat de quien escribió, o no está."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from typing import Any
from unittest.mock import AsyncMock

import pytest

from src.adapters.leads.gateways.email_notification_gateway import EmailNotificationGateway
from src.adapters.leads.gateways.telegram_notification_gateway import TelegramNotificationGateway
from src.domain.leads.value_objects import para_whatsapp


@pytest.mark.parametrize(
    ("escrito", "enlace"),
    [
        ("11 5555 1234", "5491155551234"),
        ("(011) 5555-1234", "5491155551234"),
        ("9 11 5555 1234", "5491155551234"),
        ("0230 455-1234", "5492304551234"),
        ("11 55 55 12 34", "5491155551234"),
        ("+54 9 11 5555-1234", "5491155551234"),
        ("0054 9 11 5555 1234", "5491155551234"),
        ("+54 11 5555-1234", "541155551234"),
        ("+598 99 555 123", "59899555123"),
        # Dudas.
        ("5555-1234", ""),
        ("4255-1234 17", ""),
        ("2255-1234 17", ""),
        ("11 5555-1234 9", ""),
        ("11 5555-1234 17", ""),
        ("11 5555-1234 de 9 a 17", ""),
        ("11 5555 1234 o 11 4444 1234", ""),
        ("20-12345678-3", ""),
        ("mi DNI es 12.345.678", ""),
        ("", ""),
    ],
)
def test_el_enlace_solo_se_arma_sin_dudas(escrito: str, enlace: str) -> None:
    assert para_whatsapp(escrito) == enlace


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("telefono", "enlace"), [("11 5555 1234", "https://wa.me/5491155551234"), ("11 5555-1234 de 9 a 17", "")]
)
async def test_correo_y_telegram_muestran_lo_escrito_y_el_mismo_enlace(
    telefono: str, enlace: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    datos: dict[str, Any] = {"lead_id": "1", "name": "Ana", "phone": telefono, "comment": "Consulta"}
    textos: list[str] = []
    correo = EmailNotificationGateway("smtp.example.test", 587, "robot@example.test", "x", "equipo@example.test")
    monkeypatch.setattr(correo, "_send_email", lambda mensaje: textos.append(str(mensaje.get_content())))
    await correo.notify_lead(datos)
    telegram = TelegramNotificationGateway("token", "1")
    enviar = AsyncMock()
    monkeypatch.setattr(telegram, "_send_telegram_message", enviar)
    await telegram.notify_lead(datos)
    assert enviar.await_args is not None
    textos.append(enviar.await_args.args[0])
    for texto in textos:
        assert telefono in texto
        assert (enlace in texto) if enlace else ("wa.me" not in texto)
