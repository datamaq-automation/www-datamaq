"""tests/unit/test_chat_whatsapp_tras_cierre.py — Con la conversación ya abierta, el robot solo da el WhatsApp."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import json
import logging
from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock

import httpx
import pytest

from src.adapters.chat.controllers.webhook_controller import ChatwootWebhookController
from src.adapters.chat.gateways.chatwoot_gateway import ChatwootGateway
from src.adapters.chat.gateways.responder_con_whatsapp import mensaje_con_whatsapp, pide_whatsapp
from src.application.chat.use_cases.dar_whatsapp_tras_cierre import DarWhatsappTrasCierre

pytestmark = pytest.mark.asyncio

AHORA = datetime(2026, 12, 28, 10, 0, tzinfo=UTC)
PEDIDO = "pasame el whatsapp"
DADO = "whatsapp_tras_cierre"


class Chatwoot:
    """Una conversación en memoria, detrás de la API."""

    def __init__(self, *, estado: str = "open", primera_respuesta: Any = 0, falla: str = "") -> None:
        self.conversacion: dict[str, Any] = {
            "id": 12,
            "inbox_id": 1,
            "status": estado,
            "custom_attributes": {"bot_paso": "listo"},
            "last_non_activity_message": None,
            "first_reply_created_at": primera_respuesta,
        }
        self.falla = falla
        self.pedidos: list[tuple[str, dict[str, Any]]] = []

    async def _atender(self, pedido: httpx.Request) -> httpx.Response:
        ruta = pedido.url.path.rsplit("/", 1)[-1]
        if ruta == self.falla:
            return httpx.Response(401, json={})
        if pedido.method == "GET":
            return httpx.Response(200, json=self.conversacion)
        cuerpo = json.loads(pedido.content)
        self.pedidos.append((ruta, cuerpo))
        if ruta == "custom_attributes":
            self.conversacion["custom_attributes"].update(cuerpo["custom_attributes"])
        return httpx.Response(200, json={})

    @property
    def rutas(self) -> list[str]:
        return [ruta for ruta, _ in self.pedidos]


class Robot:
    def __init__(self, chatwoot: Chatwoot) -> None:
        registro = logging.getLogger("prueba.chat")
        pasarela = ChatwootGateway(
            "https://chat.example.test",
            "1",
            "token",
            registro,
            esperar=AsyncMock(),
            transporte=httpx.MockTransport(chatwoot._atender),  # pyright: ignore[reportPrivateUsage]
        )
        self.atender, self.falla = AsyncMock(), AsyncMock()
        self.atender.ejecutar.return_value = "derivado"
        tras_cierre = DarWhatsappTrasCierre(pasarela, pide_whatsapp, mensaje_con_whatsapp("541156297160"))
        self._controlador = ChatwootWebhookController(
            "secreto", self.atender, self.falla, registro, lambda: AHORA, tras_cierre=tras_cierre
        )

    async def recibir(self, texto: str = PEDIDO, estado: str = "open", **cambios: Any) -> str:
        modificada = (AHORA - timedelta(seconds=1)).timestamp()
        evento: dict[str, Any] = {
            "event": "message_created",
            "id": 55,
            "message_type": "incoming",
            "content": texto,
            "sender": {"id": 3, "type": "contact"},
            "conversation": {"id": 12, "status": estado, "updated_at": modificada},
        }
        return await self._controlador.procesar(json.dumps({**evento, **cambios}).encode())


async def test_da_solo_el_numero() -> None:
    chatwoot = Chatwoot()
    robot = Robot(chatwoot)
    assert await robot.recibir() == DADO
    # Ni estado, ni etiquetas, ni prioridad.
    assert chatwoot.rutas == ["custom_attributes", "messages"]
    mensaje = chatwoot.pedidos[-1][1]
    assert "https://wa.me/541156297160" in mensaje["content"]
    assert mensaje["private"] is False
    assert chatwoot.conversacion["custom_attributes"]["bot_paso"] == "listo"
    robot.atender.ejecutar.assert_not_called()
    robot.falla.ejecutar.assert_not_called()


async def test_una_sola_vez_por_conversacion() -> None:
    chatwoot = Chatwoot()
    robot = Robot(chatwoot)
    assert [await robot.recibir(), await robot.recibir()] == [DADO, "ignorado:conversacion_no_pendiente"]
    assert chatwoot.rutas.count("messages") == 1


@pytest.mark.parametrize("primera_respuesta", [1766912400, None, "ilegible"])
async def test_se_calla_si_escribio_una_persona_o_no_se_sabe(primera_respuesta: Any) -> None:
    chatwoot = Chatwoot(primera_respuesta=primera_respuesta)
    assert await Robot(chatwoot).recibir() == "ignorado:conversacion_no_pendiente"
    assert chatwoot.pedidos == []


@pytest.mark.parametrize("falla", ["12", "custom_attributes"])
async def test_si_chatwoot_falla_se_calla_y_no_avisa(falla: str) -> None:
    chatwoot = Chatwoot(falla=falla)
    robot = Robot(chatwoot)
    assert await robot.recibir() == "ignorado:conversacion_no_pendiente"
    assert "messages" not in chatwoot.rutas
    robot.falla.ejecutar.assert_not_called()


@pytest.mark.parametrize(
    "cambios",
    [
        {"texto": "gracias"},
        {"texto": "mi WhatsApp es 11 5555-1234"},
        {"message_type": "outgoing"},
        {"sender": {"id": 9, "type": "user"}},
        {"private": True},
        {"event": "message_updated"},
        {"estado": "resolved"},
    ],
)
async def test_no_contesta_nada_mas(cambios: dict[str, Any]) -> None:
    chatwoot = Chatwoot()
    assert (await Robot(chatwoot).recibir(**cambios)).startswith("ignorado:")
    assert chatwoot.pedidos == []


async def test_el_pedido_que_llego_justo_al_cerrar_tambien_se_contesta() -> None:
    """El aviso trae `pending`, de antes de derivarla, pero la conversación ya está abierta."""
    chatwoot = Chatwoot()
    robot = Robot(chatwoot)
    assert await robot.recibir("No arranca la guillotina", "pending") == "derivado"
    assert await robot.recibir(PEDIDO, "pending") == DADO
    assert robot.atender.ejecutar.await_count == 1
