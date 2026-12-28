"""tests/unit/test_chat_vuelve_despues.py — Quien escribe después del cierre no queda sin respuesta (#353)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import json
import logging
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock

import pytest

from src.adapters.chat.controllers.webhook_controller import ChatwootWebhookController
from src.adapters.chat.gateways.responder_por_reglas import ResponderPorReglas
from src.application.chat.use_cases.atender_falla import AtenderFalla
from src.application.chat.use_cases.atender_mensaje import AtenderMensaje
from src.domain.chat.entities import Paso

pytestmark = pytest.mark.asyncio

AHORA = datetime(2026, 12, 27, 10, 0, tzinfo=UTC)


def _mensaje(texto: str, numero: int, segundos: float, **atributos: str) -> bytes:
    """`segundos`: cuándo cambió la conversación por última vez, contado desde AHORA."""
    conversacion: dict[str, Any] = {
        "id": 12,
        "status": "pending",
        "updated_at": AHORA.timestamp() + segundos,
        "custom_attributes": atributos,
    }
    return json.dumps(
        {
            "event": "message_created",
            "id": numero,
            "message_type": "incoming",
            "content": texto,
            "sender": {"id": 3, "type": "contact"},
            "conversation": conversacion,
        }
    ).encode()


def _robot() -> tuple[ChatwootWebhookController, AsyncMock]:
    chat = AsyncMock()
    atender = AtenderMensaje(ResponderPorReglas(), chat, AsyncMock(), lambda: AHORA, cuenta="1")
    falla = AtenderFalla(chat, AsyncMock(), lambda: AHORA)
    return ChatwootWebhookController("x", atender, falla, logging.getLogger("prueba.chat"), lambda: AHORA), chat


async def test_si_vuelve_a_escribir_en_una_conversacion_terminada_la_ve_una_persona() -> None:
    """Resuelta, Chatwoot la devuelve al robot (`reopen_resolved_conversation`), que ya no tiene nada que preguntar."""
    robot, chat = _robot()
    aviso = _mensaje("Sigue sin enfriar", 90, 1, bot_paso=Paso.LISTO.value, bot_contacto="11 5555 1234")
    assert await robot.procesar(aviso) == "derivado"
    chat.derivar.assert_awaited_once()
    chat.enviar.assert_awaited_once()


async def test_un_mensaje_atrasado_no_repite_el_cierre() -> None:
    """Dos mensajes seguidos: el primero termina la consulta y el segundo llega con el estado de antes."""
    robot, chat = _robot()
    datos = {"bot_paso": Paso.DESCRIPCION.value, "bot_nombre": "Ana"}
    assert await robot.procesar(_mensaje("No enfría la cámara", 91, -2, **datos)) == "derivado"
    assert await robot.procesar(_mensaje("Es urgente", 92, -1, **datos)) == "ignorado:conversacion_derivada"
    chat.derivar.assert_awaited_once()
    chat.enviar.assert_awaited_once()
