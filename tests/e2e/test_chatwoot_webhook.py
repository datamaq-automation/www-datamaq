"""tests/e2e/test_chatwoot_webhook.py — Webhook del Agent Bot: apagado, firma y atención (issue #261)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import hashlib
import hmac
import json
import logging
import time
from typing import Any
from unittest.mock import AsyncMock

import pytest
from httpx import ASGITransport, AsyncClient

from src.adapters.chat.controllers.webhook_controller import ChatwootWebhookController
from src.infrastructure.composicion.chat import obtener_controlador_chat
from src.infrastructure.fastapi.app import app

SECRETO = "secreto-de-prueba"  # noqa: S105
RUTA = "/integraciones/chatwoot/webhook"
PAYLOAD: dict[str, Any] = {
    "event": "message_created",
    "id": 55,
    "message_type": "incoming",
    "content": "hola",
    "content_type": "text",
    "private": False,
    "sender": {"id": 3, "type": "contact"},
    "conversation": {"id": 12, "status": "pending", "custom_attributes": {}},
}


def _firmado(cuerpo: bytes, marca: int | None = None, secreto: str = SECRETO) -> dict[str, str]:
    marca_de_tiempo = str(int(time.time()) if marca is None else marca)
    firma = hmac.new(secreto.encode(), marca_de_tiempo.encode() + b"." + cuerpo, hashlib.sha256).hexdigest()
    return {
        "X-Chatwoot-Timestamp": marca_de_tiempo,
        "X-Chatwoot-Signature": f"sha256={firma}",
        "Content-Type": "application/json",
    }


@pytest.mark.asyncio  # type: ignore
async def _post(controlador: ChatwootWebhookController | None, cuerpo: bytes, cabeceras: dict[str, str]) -> int:
    app.dependency_overrides[obtener_controlador_chat] = lambda: controlador
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as cliente:
            return (await cliente.post(RUTA, content=cuerpo, headers=cabeceras)).status_code
    finally:
        app.dependency_overrides.clear()


def _controlador() -> tuple[ChatwootWebhookController, AsyncMock]:
    atender = AsyncMock()
    atender.ejecutar.return_value = "respondido"
    return ChatwootWebhookController(SECRETO, atender, AsyncMock(), logging.getLogger("test")), atender


@pytest.mark.asyncio  # type: ignore
async def test_apagado_responde_404() -> None:
    cuerpo = json.dumps(PAYLOAD).encode()
    assert await _post(None, cuerpo, _firmado(cuerpo)) == 404


@pytest.mark.asyncio  # type: ignore
async def test_sin_firma_o_con_firma_ajena_responde_401() -> None:
    controlador, atender = _controlador()
    cuerpo = json.dumps(PAYLOAD).encode()
    assert await _post(controlador, cuerpo, {"Content-Type": "application/json"}) == 401
    assert await _post(controlador, cuerpo, _firmado(cuerpo, secreto="otro")) == 401
    atender.ejecutar.assert_not_awaited()


@pytest.mark.asyncio  # type: ignore
async def test_una_firma_vieja_se_rechaza() -> None:
    controlador, _ = _controlador()
    cuerpo = json.dumps(PAYLOAD).encode()
    assert await _post(controlador, cuerpo, _firmado(cuerpo, marca=int(time.time()) - 3600)) == 401


@pytest.mark.asyncio  # type: ignore
async def test_un_cuerpo_alterado_no_pasa_la_firma() -> None:
    controlador, _ = _controlador()
    cuerpo = json.dumps(PAYLOAD).encode()
    assert await _post(controlador, cuerpo + b" ", _firmado(cuerpo)) == 401


@pytest.mark.asyncio  # type: ignore
async def test_firma_valida_responde_202_y_atiende_el_mensaje() -> None:
    controlador, atender = _controlador()
    cuerpo = json.dumps(PAYLOAD).encode()
    assert await _post(controlador, cuerpo, _firmado(cuerpo)) == 202
    atender.ejecutar.assert_awaited_once()
    entrada = atender.ejecutar.await_args.args[0]
    assert (entrada.conversacion_id, entrada.mensaje_id, entrada.texto) == (12, "55", "hola")


@pytest.mark.asyncio  # type: ignore
async def test_los_mensajes_del_propio_bot_responden_202_pero_no_se_atienden() -> None:
    controlador, atender = _controlador()
    propio = {**PAYLOAD, "message_type": "outgoing", "sender": {"id": 9, "type": "agent_bot"}}
    cuerpo = json.dumps(propio).encode()
    assert await _post(controlador, cuerpo, _firmado(cuerpo)) == 202
    atender.ejecutar.assert_not_awaited()


@pytest.mark.asyncio  # type: ignore
async def test_un_error_al_atender_no_rompe_la_respuesta_ni_filtra_datos(caplog: Any) -> None:
    controlador, atender = _controlador()
    atender.ejecutar.side_effect = RuntimeError("Ana Pérez 11 5555 1234")
    assert await controlador.procesar(json.dumps(PAYLOAD).encode()) == "error"
    assert "Ana" not in caplog.text


@pytest.mark.asyncio  # type: ignore
async def test_un_payload_ilegible_se_descarta() -> None:
    controlador, _ = _controlador()
    assert await controlador.procesar(b"no es json") == "payload_invalido"
