"""tests/e2e/test_contact_routes.py — Pruebas unitarias de rutas de contacto y requisitos de leads."""

from typing import Any
from unittest.mock import AsyncMock

import pytest
from httpx import ASGITransport, AsyncClient

from src.application.gateways.notification_gateway import NotificationGateway
from src.domain.leads.repositories import LeadRepository
from src.infrastructure.fastapi.app import app
from src.infrastructure.fastapi.dependencies import get_lead_repository, get_notification_gateway
from src.infrastructure.fastapi.middleware import _rate_store


@pytest.fixture(autouse=True)
def setup_test_dependencies():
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


@pytest.mark.asyncio
async def test_get_contact_page_renders_html() -> None:
    """GET /contact responde 200 y renderiza el formulario de contacto."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/contact")

    assert response.status_code == 200
    assert "text/html" in response.headers.get("content-type", "")
    assert "contacto" in response.text.lower()


@pytest.mark.asyncio
async def test_submit_contact_with_full_technical_fields_and_utms(
    setup_test_dependencies: tuple[AsyncMock, AsyncMock],
) -> None:
    """POST /api/v1/contact con requisitos técnicos y marketing estructurados."""
    mock_repo, mock_gateway = setup_test_dependencies
    transport = ASGITransport(app=app)

    payload: dict[str, Any] = {
        "name": "Ing. Carlos Mendoza",
        "email": "cmendoza@planta-industrial.com.ar",
        "phone": "+54 11 4455-6677",
        "company": "Industrias Metalúrgicas GBA",
        "comment": "Necesitamos adecuación de banco de capacitores y medición de armónicos.",
        "distribuidora": "Edenor",
        "potenciaKw": "180",
        "servicioInteres": "Bancos de Capacitores",
        "utmSource": "google_ads",
        "utmMedium": "cpc",
        "utmCampaign": "bancos-capacitores-enre-628",
        "utmTerm": "multas cos fi edenor",
        "utmContent": "anuncio_cta_principal",
        "leadSource": "formulario_contacto_landing",
        "pageLocation": "https://datamaq.com.ar/landing/bancos-capacitores",
    }

    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.post("/api/v1/contact", json=payload)

    assert response.status_code == 201
    data = response.json()
    assert data["submitStatus"] == "success"
    assert data["submissionId"].startswith("lead_")

    # Verificar que el repositorio fue llamado con la entidad Lead enriquecida
    assert mock_repo.save_with_outbox.called
    saved_lead = mock_repo.save_with_outbox.call_args[0][0]
    assert saved_lead.distribuidora == "Edenor"
    assert saved_lead.potencia_kw == "180"
    assert saved_lead.servicio_interes == "Bancos de Capacitores"
    assert saved_lead.utm_term == "multas cos fi edenor"
    assert saved_lead.utm_content == "anuncio_cta_principal"
    assert "Distribuidora: Edenor" in saved_lead.comment
    assert "Potencia: 180 kW" in saved_lead.comment

    # Verificar payload enviado al notification gateway
    assert mock_gateway.notify_lead.called
    notif_payload = mock_gateway.notify_lead.call_args[0][0]
    assert notif_payload["distribuidora"] == "Edenor"
    assert notif_payload["potencia_kw"] == "180"
    assert notif_payload["utm_term"] == "multas cos fi edenor"
    assert notif_payload["utm_content"] == "anuncio_cta_principal"


@pytest.mark.asyncio
async def test_submit_contact_with_snake_case_fields(
    setup_test_dependencies: tuple[AsyncMock, AsyncMock],
) -> None:
    """POST /api/v1/contact admite campos opcionales en snake_case."""
    mock_repo, _ = setup_test_dependencies
    transport = ASGITransport(app=app)

    payload: dict[str, Any] = {
        "name": "Valeria Rossi",
        "email": "vrossi@plasticos.com.ar",
        "phone": "+54 11 3344-5566",
        "company": "Plásticos Norte",
        "comment": "Relevamiento de tableros seccionales.",
        "distribuidora": "Edesur",
        "potencia_kw": "350",
        "servicio_interes": "Obras de Montaje",
        "utm_term": "tableros tgbt pilar",
        "utm_content": "variante_b",
    }

    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.post("/api/v1/contact", json=payload)

    assert response.status_code == 201
    assert mock_repo.save_with_outbox.called
    saved_lead = mock_repo.save_with_outbox.call_args[0][0]
    assert saved_lead.distribuidora == "Edesur"
    assert saved_lead.potencia_kw == "350"
    assert saved_lead.servicio_interes == "Obras de Montaje"
    assert saved_lead.utm_term == "tableros tgbt pilar"
    assert saved_lead.utm_content == "variante_b"


@pytest.mark.asyncio
async def test_submit_contact_legacy_payload_retrocompatibility(
    setup_test_dependencies: tuple[AsyncMock, AsyncMock],
) -> None:
    """POST /api/v1/contact procesa exitosamente payloads legacy sin campos técnicos ni UTMs opcionales."""
    mock_repo, mock_gateway = setup_test_dependencies
    transport = ASGITransport(app=app)

    legacy_payload: dict[str, Any] = {
        "name": "Juan Pérez",
        "email": "juan.perez@empresa.com",
        "phone": "+54 9 11 1122-3344",
        "comment": "Consulta general sobre servicios en Garín.",
    }

    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.post("/api/v1/contact", json=legacy_payload)

    assert response.status_code == 201
    data = response.json()
    assert data["submitStatus"] == "success"

    assert mock_repo.save_with_outbox.called
    saved_lead = mock_repo.save_with_outbox.call_args[0][0]
    assert saved_lead.contact.name == "Juan Pérez"
    assert saved_lead.distribuidora is None
    assert saved_lead.potencia_kw is None
    assert saved_lead.servicio_interes is None
    assert saved_lead.utm_term is None
    assert saved_lead.utm_content is None
