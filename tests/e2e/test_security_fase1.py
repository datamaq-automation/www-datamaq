"""tests/e2e/test_security_fase1.py — Tests de Hardening de Seguridad - Fase 1 (Issue #38).

Valida:
1. Cabeceras de seguridad HTTP: 'Permissions-Policy' restrictiva y eliminación de fingerprinting ('Server', 'X-Powered-By').
2. Rate limiting discriminando por IP real ('CF-Connecting-IP' y 'X-Forwarded-For') en endpoints POST de contacto.
3. Honeypot defensivo anti-spam ('empresa_verificacion') con descarte silencioso sin persistencia ni alertas.
"""

from unittest.mock import AsyncMock

import pytest
from httpx import ASGITransport, AsyncClient
from starlette.requests import Request
from starlette.responses import PlainTextResponse

from src.application.gateways.notification_gateway import NotificationGateway
from src.domain.leads.repositories import LeadRepository
from src.infrastructure.fastapi.app import app
from src.infrastructure.fastapi.dependencies import get_lead_repository, get_notification_gateway
from src.infrastructure.fastapi.middleware import (
    _rate_store,
    get_client_ip,
    security_headers_middleware,
)


@pytest.fixture(autouse=True)
def setup_security_fixtures():
    """Limpia el almacenamiento de rate limiting y configura mocks para cada test."""
    _rate_store.clear()
    mock_repo = AsyncMock(spec=LeadRepository)
    mock_repo.save_with_outbox.return_value = None
    mock_gateway = AsyncMock(spec=NotificationGateway)
    mock_gateway.notify_lead.return_value = {"status": "sent", "channel": "telegram"}

    app.dependency_overrides[get_lead_repository] = lambda: mock_repo
    app.dependency_overrides[get_notification_gateway] = lambda: mock_gateway
    try:
        yield mock_repo, mock_gateway
    finally:
        _rate_store.clear()
        app.dependency_overrides.pop(get_lead_repository, None)
        app.dependency_overrides.pop(get_notification_gateway, None)


# --- 1. Cabeceras de Seguridad y Fingerprinting ---


@pytest.mark.asyncio
async def test_permissions_policy_header_present_in_responses() -> None:
    """Verifica que Permissions-Policy esté configurada restrictivamente en las respuestas."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/healthz")
        assert resp.status_code == 200
        permissions_policy = resp.headers.get("Permissions-Policy")
        assert permissions_policy is not None
        assert "geolocation=()" in permissions_policy
        assert "camera=()" in permissions_policy
        assert "microphone=()" in permissions_policy
        assert "payment=()" in permissions_policy


@pytest.mark.asyncio
async def test_security_headers_removes_fingerprinting_headers() -> None:
    """Verifica que el middleware elimine activamente cabeceras de fingerprinting como Server y X-Powered-By."""
    scope = {
        "type": "http",
        "method": "GET",
        "path": "/dummy",
        "headers": [],
    }
    req = Request(scope)

    async def call_next(_: Request):
        res = PlainTextResponse("ok")
        res.headers["Server"] = "VulnerableServer/1.0"
        res.headers["X-Powered-By"] = "Framework/2.0"
        return res

    resp = await security_headers_middleware(req, call_next)
    assert "Server" not in resp.headers
    assert "X-Powered-By" not in resp.headers
    assert "server" not in resp.headers
    assert "x-powered-by" not in resp.headers
    assert resp.headers.get("Permissions-Policy") == "geolocation=(), camera=(), microphone=(), payment=()"


# --- 2. Detección de IP Real y Rate Limiting ---


def test_get_client_ip_precedence() -> None:
    """Valida la jerarquía de extracción de IP: CF-Connecting-IP > X-Forwarded-For > client.host."""
    # Caso 1: Solo CF-Connecting-IP
    scope_cf = {
        "type": "http",
        "method": "GET",
        "path": "/",
        "headers": [(b"cf-connecting-ip", b"198.51.100.1")],
        "client": ("127.0.0.1", 12345),
    }
    assert get_client_ip(Request(scope_cf)) == "198.51.100.1"

    # Caso 2: Ambos presentes, prioriza CF-Connecting-IP
    scope_both = {
        "type": "http",
        "method": "GET",
        "path": "/",
        "headers": [
            (b"cf-connecting-ip", b"198.51.100.1"),
            (b"x-forwarded-for", b"203.0.113.50, 70.41.3.18"),
        ],
        "client": ("127.0.0.1", 12345),
    }
    assert get_client_ip(Request(scope_both)) == "198.51.100.1"

    # Caso 3: Solo X-Forwarded-For (primer elemento)
    scope_xff = {
        "type": "http",
        "method": "GET",
        "path": "/",
        "headers": [(b"x-forwarded-for", b"203.0.113.50, 70.41.3.18")],
        "client": ("127.0.0.1", 12345),
    }
    assert get_client_ip(Request(scope_xff)) == "203.0.113.50"

    # Caso 4: Sin cabeceras de proxy, usa client.host
    scope_direct = {
        "type": "http",
        "method": "GET",
        "path": "/",
        "headers": [],
        "client": ("192.168.1.10", 12345),
    }
    assert get_client_ip(Request(scope_direct)) == "192.168.1.10"


@pytest.mark.asyncio
async def test_rate_limit_discriminates_by_cf_connecting_ip() -> None:
    """Valida que rate_limit_middleware discrimina por CF-Connecting-IP independiente por cliente."""
    transport = ASGITransport(app=app)
    payload = {
        "name": "Usuario Test",
        "email": "test@empresa.com.ar",
        "phone": "+54 11 1234 5678",
        "comment": "Consulta técnica sobre analizadores",
    }

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        headers_client_a = {"CF-Connecting-IP": "100.64.0.1"}
        headers_client_b = {"CF-Connecting-IP": "100.64.0.2"}

        # Cliente A agota su cuota de 3 solicitudes
        for _ in range(3):
            res = await client.post("/api/v1/contact", json=payload, headers=headers_client_a)
            assert res.status_code == 201

        # Cuarta solicitud de Cliente A recibe HTTP 429
        blocked_a = await client.post("/api/v1/contact", json=payload, headers=headers_client_a)
        assert blocked_a.status_code == 429
        assert "Demasiadas solicitudes" in blocked_a.json()["detail"]
        assert "Retry-After" in blocked_a.headers

        # Cliente B puede enviar peticiones con su propia cuota intacta
        ok_b = await client.post("/api/v1/contact", json=payload, headers=headers_client_b)
        assert ok_b.status_code == 201


@pytest.mark.asyncio
async def test_rate_limit_applies_to_all_contact_post_endpoints() -> None:
    """Valida que rate limiting aplique también a eventos de contacto directo y whatsapp."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        headers = {"CF-Connecting-IP": "100.64.0.99"}

        # Consumir cuota en endpoints de eventos de contacto
        await client.post("/api/v1/events/whatsapp-click", json={"element": "btn_wsp"}, headers=headers)
        await client.post("/api/v1/events/direct-contact", json={"action": "phone_call"}, headers=headers)
        await client.post("/api/v1/events/whatsapp-click", json={"element": "header_wsp"}, headers=headers)

        # La 4ta petición desde la misma IP debe ser 429
        blocked = await client.post("/api/v1/contact", json={"name": "A", "comment": "B"}, headers=headers)
        assert blocked.status_code == 429


# --- 3. Honeypot Anti-Spam Defensivo ---


@pytest.mark.asyncio
async def test_honeypot_empresa_verificacion_discards_silently(
    setup_security_fixtures: tuple[AsyncMock, AsyncMock],
) -> None:
    """Verifica que el campo señuelo 'empresa_verificacion' descarte silenciosamente la solicitud.

    No debe persistir en base de datos ni despachar notificaciones.
    """
    mock_repo, mock_gateway = setup_security_fixtures
    transport = ASGITransport(app=app)

    payload_bot = {
        "name": "Automated Spam Bot",
        "email": "bot@spammer-domain.ru",
        "phone": "+1 800 555 0199",
        "comment": "Oferta masiva de préstamos dudosos",
        "empresa_verificacion": "Compañía Ficticia Trampa",
    }

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/api/v1/contact", json=payload_bot)

    # Respuesta simulada 201 exitosa para no alertar al bot
    assert response.status_code == 201
    data = response.json()
    assert data["submissionId"] == "lead_hp_ignored"
    assert data["submitStatus"] == "success"

    # Verificación de que NO se persistió ni se notificó
    mock_repo.save_with_outbox.assert_not_called()
    mock_gateway.notify_lead.assert_not_called()


@pytest.mark.asyncio
async def test_legitimate_contact_without_honeypot_persists_and_notifies(
    setup_security_fixtures: tuple[AsyncMock, AsyncMock],
) -> None:
    """Verifica que un contacto legítimo (sin campo señuelo completado) se persista y notifique normalmente."""
    mock_repo, mock_gateway = setup_security_fixtures
    transport = ASGITransport(app=app)

    payload_legit = {
        "name": "Ingeniero Agustín",
        "email": "agustin@industria.com.ar",
        "phone": "+54 11 5629 7160",
        "company": "Industria GBA Norte",
        "comment": "Solicitud de peritaje en planta para analizador SmartPlus.",
        "empresa_verificacion": None,
    }

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/api/v1/contact", json=payload_legit)

    assert response.status_code == 201
    data = response.json()
    assert data["submissionId"].startswith("lead_")
    assert data["submissionId"] != "lead_hp_ignored"

    # Verificación de que SÍ se persistió y se notificó
    mock_repo.save_with_outbox.assert_called_once()
    mock_gateway.notify_lead.assert_called_once()
