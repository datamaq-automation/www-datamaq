"""tests/integration/test_registro_de_httpx.py — El registro no lleva la dirección de los pedidos, que puede traer claves."""

import logging

import httpx
import pytest

from src.adapters.leads.gateways.telegram_notification_gateway import TelegramNotificationGateway
from src.infrastructure.settings.logger import setup_logger

CLAVE = "123456:clave-inventada"


@pytest.mark.asyncio
async def test_un_envio_a_telegram_no_registra_la_clave(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    async def responder(self: httpx.AsyncHTTPTransport, pedido: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"ok": True}, request=pedido)

    # Se simula el transporte y no `post`: el registro lo escribe el cliente de httpx.
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", responder)
    setup_logger("prueba", debug=True)
    caplog.set_level(logging.DEBUG)  # el nivel general más detallado que alguien podría configurar
    resultado = await TelegramNotificationGateway(bot_token=CLAVE, chat_id="1").notify_lead({"name": "Prueba"})
    assert resultado["status"] == "sent"
    assert CLAVE not in caplog.text


@pytest.mark.parametrize("cliente", ["httpx", "httpcore"])
def test_los_clientes_http_registran_desde_warning(cliente: str) -> None:
    assert logging.getLogger(cliente).level == logging.WARNING
