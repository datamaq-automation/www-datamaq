"""tests/integration/test_ip_recortada.py — El registro de un rechazo antispam lleva la red, no la IP completa."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

import logging
from unittest.mock import AsyncMock, Mock

import httpx
import pytest
from fastapi.testclient import TestClient

from src.infrastructure.fastapi.app import app
from src.infrastructure.fastapi.routers import contact_routes
from src.infrastructure.fastapi.utils.red import ip_recortada


@pytest.mark.parametrize(
    ("ip", "red"),
    [
        ("203.0.113.77", "203.0.113.0/24"),
        ("2001:db8:aaaa:bbbb::77", "2001:db8:aaaa::/48"),
        ("::ffff:203.0.113.77", "203.0.113.0/24"),
        ("texto que mandó alguien", "desconocida"),
        ("", "desconocida"),
    ],
)
def test_recorta_a_la_red(ip: str, red: str) -> None:
    assert ip_recortada(ip) == red


def test_un_rechazo_antispam_no_registra_la_ip_completa(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    verificar = AsyncMock(return_value=False)
    monkeypatch.setattr(contact_routes, "verificar_token", verificar)
    monkeypatch.setattr(contact_routes, "get_client_ip", Mock(return_value="203.0.113.77"))
    cuerpo = {"name": "Prueba", "email": "prueba@example.com", "comment": "Hola", "captchaToken": "x"}
    respuesta: httpx.Response = TestClient(app).post("/api/v1/contact", json=cuerpo)
    assert respuesta.status_code == 400
    verificar.assert_awaited_once_with("x", "203.0.113.77")  # Para verificar se usa entera.
    assert "Anti-bot inválido (red=203.0.113.0/24, request_id=" in caplog.text
    assert "203.0.113.77" not in caplog.text
