"""tests/integration/test_captcha_no_se_guarda.py — El valor del control antispam se verifica, pero no se guarda."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from pathlib import Path
from unittest.mock import AsyncMock

import httpx
import pytest
from sqlalchemy import text

from src.adapters.leads.gateways.email_notification_gateway import ConsoleNotificationGateway
from src.infrastructure.fastapi.app import app
from src.infrastructure.fastapi.dependencies import get_notification_gateway
from src.infrastructure.fastapi.routers import contact_routes
from src.infrastructure.persistence.repositories.lead_repository_mysql import cerrar_engine, engine_compartido
from src.infrastructure.settings.config import config


@pytest.mark.asyncio
async def test_un_valor_mas_largo_que_la_columna_se_verifica_entero_y_no_se_guarda(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    valor = "x" * 700  # Los de Turnstile pasan los 255 caracteres de la columna.
    verificar = AsyncMock(return_value=True)
    avisos = ConsoleNotificationGateway()
    monkeypatch.setattr(contact_routes, "verificar_token", verificar)
    monkeypatch.setitem(app.dependency_overrides, get_notification_gateway, lambda: avisos)
    monkeypatch.setattr(config, "DATABASE_URL", f"sqlite+aiosqlite:///{tmp_path / 'captcha.db'}")
    await cerrar_engine()
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as cliente:
            cuerpo = {"name": "Ana", "email": "ana@planta.com.ar", "comment": "Hola", "captchaToken": valor}
            respuesta = await cliente.post("/api/v1/contact", json=cuerpo)
        assert respuesta.status_code == 201, respuesta.text
        async with engine_compartido().connect() as conexion:
            guardados = (await conexion.execute(text("SELECT captcha_token FROM leads"))).scalars().all()
    finally:
        await cerrar_engine()

    assert verificar.await_args is not None
    assert verificar.await_args.args[0] == valor
    assert guardados == [None]
    assert "no entraban completos" not in caplog.text
