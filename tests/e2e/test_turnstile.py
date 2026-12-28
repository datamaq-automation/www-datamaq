"""tests/e2e/test_turnstile.py — Tests de integración y resiliencia para Cloudflare Turnstile."""

from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.external.turnstile_verifier import verificar_token
from src.infrastructure.fastapi.app import app
from src.infrastructure.settings.config import config


@pytest.mark.asyncio
async def test_turnstile_verifier_bypass_when_disabled() -> None:
    """Verifica que el verificador retorne True cuando Turnstile está deshabilitado."""
    with patch.object(config, "TURNSTILE_ENABLED", False):
        result = await verificar_token(None, "1.2.3.4")
        assert result is True

        result_with_token = await verificar_token("dummy_token", "1.2.3.4")
        assert result_with_token is True


@pytest.mark.asyncio
async def test_turnstile_verifier_rejects_empty_token_when_enabled() -> None:
    """Verifica que un token vacío sea rechazado si Turnstile está habilitado."""
    with (
        patch.object(config, "TURNSTILE_ENABLED", True),
        patch.object(config, "TURNSTILE_SECRET_KEY", "1x0000000000000000000000000000000AA"),
    ):
        assert await verificar_token(None, "1.2.3.4") is False
        assert await verificar_token("", "1.2.3.4") is False
        assert await verificar_token("   ", "1.2.3.4") is False


@pytest.mark.asyncio
async def test_turnstile_verifier_success() -> None:
    """Verifica que un token válido evaluado por Cloudflare retorne True."""
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"success": True}

    with (
        patch.object(config, "TURNSTILE_ENABLED", True),
        patch.object(config, "TURNSTILE_SECRET_KEY", "1x0000000000000000000000000000000AA"),
        patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post,
    ):
        mock_post.return_value = mock_response
        result = await verificar_token("cf_token_valido_123", "190.220.10.5")
        assert result is True
        mock_post.assert_awaited_once()


@pytest.mark.asyncio
async def test_turnstile_verifier_rejected_by_cloudflare() -> None:
    """Verifica que una respuesta con success=False retorne False."""
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "success": False,
        "error-codes": ["invalid-input-response"],
    }

    with (
        patch.object(config, "TURNSTILE_ENABLED", True),
        patch.object(config, "TURNSTILE_SECRET_KEY", "1x0000000000000000000000000000000AA"),
        patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post,
    ):
        mock_post.return_value = mock_response
        result = await verificar_token("token_invalido", "190.220.10.5")
        assert result is False


@pytest.mark.asyncio
async def test_turnstile_verifier_timeout_resilience() -> None:
    """Verifica que un timeout no dispare excepción y retorne False."""
    with (
        patch.object(config, "TURNSTILE_ENABLED", True),
        patch.object(config, "TURNSTILE_SECRET_KEY", "1x0000000000000000000000000000000AA"),
        patch(
            "httpx.AsyncClient.post",
            side_effect=httpx.TimeoutException("Timeout de conexión"),
        ),
    ):
        result = await verificar_token("token_test", "1.2.3.4")
        assert result is False


@pytest.mark.asyncio
async def test_turnstile_verifier_server_error_resilience() -> None:
    """Verifica que un error HTTP 500 de Cloudflare retorne False sin excepción."""
    mock_response = MagicMock()
    mock_response.status_code = 500

    with (
        patch.object(config, "TURNSTILE_ENABLED", True),
        patch.object(config, "TURNSTILE_SECRET_KEY", "1x0000000000000000000000000000000AA"),
        patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post,
    ):
        mock_post.return_value = mock_response
        result = await verificar_token("token_test", "1.2.3.4")
        assert result is False


@pytest.mark.asyncio
async def test_contact_route_turnstile_accepts_valid_token() -> None:
    """POST /api/v1/contact retorna HTTP 201 cuando Turnstile valida el token."""
    payload = {
        "name": "Ing. Carlos Medina",
        "email": "carlos@industria.com.ar",
        "phone": "+54 11 5555 4444",
        "comment": "Consulta técnica sobre analizadores",
        "captchaToken": "token_valido_123",
    }

    with patch(
        "src.infrastructure.fastapi.routers.contact_routes.verificar_token",
        new_callable=AsyncMock,
    ) as mock_verif:
        mock_verif.return_value = True
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.post("/api/v1/contact", json=payload)
            assert res.status_code == 201
            data = res.json()
            assert data["submitStatus"] in ("success", "partial_success")


@pytest.mark.asyncio
async def test_contact_route_turnstile_rejects_invalid_token() -> None:
    """POST /api/v1/contact retorna HTTP 400 cuando Turnstile rechaza el token."""
    payload = {
        "name": "Spam Bot",
        "email": "bot@spam.com",
        "phone": "+54 11 9999 8888",
        "comment": "Oferta no solicitada",
        "captchaToken": "token_falso_rechazado",
    }

    with patch(
        "src.infrastructure.fastapi.routers.contact_routes.verificar_token",
        new_callable=AsyncMock,
    ) as mock_verif:
        mock_verif.return_value = False
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.post("/api/v1/contact", json=payload)
            assert res.status_code == 400
            assert "Verificación anti-bot inválida o expirada" in res.json().get("detail", "")
