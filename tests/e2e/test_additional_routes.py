"""tests/e2e/test_additional_routes.py"""

from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from httpx import ASGITransport, AsyncClient  # type: ignore

from src.application.content.content_dto import ContenidoModel
from src.application.content.data_service import DataService
from src.domain.leads.ports import NotificationGateway
from src.domain.leads.repositories import LeadRepository
from src.infrastructure.fastapi.app import app
from src.infrastructure.fastapi.dependencies import get_contenido, get_lead_repository, get_notification_gateway
from src.infrastructure.plantillas.ctx_editorial import contexto_listado_casos
from src.infrastructure.plantillas.ctx_sitio import contexto_contacto
from src.infrastructure.plantillas.motor import renderizar, ruta_archivo_publico
from src.infrastructure.settings import config


# Mock data actualizado a la nueva estructura
# Mock data actualizado a la nueva estructura
async def override_get_contenido():
    return ContenidoModel.model_validate(
        {
            "brand": {
                "brandName": "Test",
                "brandAriaLabel": "Test",
                "baseOperativa": "Test",
                "contactEmail": "test@test.com",
                "whatsappUrl": "http://test.com",
                "technician": {"name": "Test", "role": "Test", "photo": {"src": "test.jpg", "alt": "Test"}},
                "footerDescription": "Test footer description",
            },
            "content": {
                "hero": {
                    "badge": "Test",
                    "title": "Test",
                    "subtitle": "Test",
                    "responseNote": "Test",
                    "primaryCta": {"label": "Test", "href": "http://test.com"},
                    "secondaryCta": {"label": "Test", "href": "http://test.com"},
                    "benefits": [],
                    "image": {"src": "test.jpg", "alt": "Test"},
                },
                "services": {"title": "Test", "cards": []},
                "navbar": {"links": []},
                "faq": {"questions": []},
                "about": {"title": "Test", "paragraphs": [], "image": {"src": "test.jpg", "alt": "Test"}},
                "profile": {"bullets": []},
                "legal": {"text": "Test"},
                "cookie_banner": {
                    "title": "Test",
                    "text": "Test",
                    "accept_label": "Aceptar",
                    "reject_label": "Rechazar",
                    "more_info_label": "Ver más",
                    "more_info_link": "/terminos-y-condiciones",
                },
                "contact": {
                    "title": "Solicitá asistencia técnica híbrida",
                    "subtitle": "Test",
                    "cta": "Test",
                    "alt_email": {"label": "Test", "title": "Test", "email": "test@test.com"},
                    "progress_text": "Test",
                    "privacy_note": "Test",
                    "error_message": "Test",
                    "optional_text": "Test",
                    "steps": [],
                },
                "assistance_modes": {
                    "on_site": {"label": "Campo", "description": "Test", "icon": "geo-alt-fill"},
                    "remote": {"label": "Remoto", "description": "Test", "icon": "wifi"},
                },
                "proof_strip": {"items": [{"label": "Test", "text": "Test proof text"}]},
                "process": {
                    "eyebrow": "Test",
                    "title": "Test process",
                    "steps": [{"title": "Step 1", "text": "Test step"}],
                },
                "courses": {
                    "badge": "Capacitaciones de cortesía",
                    "title": "Cursos y capacitaciones técnicas gratuitas",
                    "subtitle": "Test",
                    "assistance_cta_label": "Necesitás asistencia técnica",
                    "assistance_cta_href": "/contact",
                },
                "cases": {"badge": "Casos de aplicación", "title": "Casos técnicos", "subtitle": "Test"},
            },
            "seo": {
                "title": "Test",
                "description": "Test",
                "site_name": "Test",
                "canonical_url": "http://test.com",
                "og_image": "http://test.com/og.png",
            },
            "legal_pages": {
                "terms": {
                    "title": "Términos y condiciones",
                    "last_updated": "2026-06-19",
                    "introduction": "Test",
                    "sections": [{"title": "Test", "paragraphs": ["Test"]}],
                }
            },
            "footer": {
                "navigation_groups": [
                    {
                        "title": "Navegación",
                        "links": [
                            {"label": "Inicio", "href": "/"},
                            {"label": "Cursos", "href": "/cursos"},
                            {"label": "Contacto", "href": "/contact"},
                        ],
                    }
                ],
                "cta_title": "Test CTA Title",
                "cta_label": "Test CTA Label",
                "whatsapp_text": "Test WhatsApp text",
                "terms_label": "Test Terms Label",
                "terms_href": "/terminos-y-condiciones",
                "copyright_suffix": "Test copyright suffix",
            },
        }
    )


@pytest.fixture(autouse=True)
def setup_dependency_overrides():
    app.dependency_overrides[get_contenido] = override_get_contenido
    app.dependency_overrides[get_notification_gateway] = override_get_notification_gateway
    app.dependency_overrides[get_lead_repository] = override_get_lead_repository
    yield
    app.dependency_overrides.clear()


async def override_get_notification_gateway():
    mock = AsyncMock(spec=NotificationGateway)
    mock.notify_lead.return_value = {"status": "sent", "message": "Mocked"}
    return mock


async def override_get_lead_repository():
    mock = AsyncMock(spec=LeadRepository)
    mock.save.return_value = None
    return mock


@pytest.mark.asyncio  # type: ignore
async def test_sitemap_rendered():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/sitemap.xml")

    assert response.status_code == 200
    assert "application/xml" in response.headers["content-type"]


@pytest.mark.asyncio  # type: ignore
async def test_terms_page_rendered():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/terminos-y-condiciones")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Términos y condiciones" in response.text


@pytest.mark.asyncio  # type: ignore
async def test_contact_page_rendered(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    contenido = await override_get_contenido()
    plantilla, ctx = contexto_contacto(contenido)
    destino = ruta_archivo_publico("/contact", public_dir=tmp_path)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(renderizar(plantilla, ctx), encoding="utf-8")
    monkeypatch.setattr(config, "PUBLIC_DIR", str(tmp_path))

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/contact")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Solicitá asistencia técnica híbrida" in response.text


@pytest.mark.asyncio  # type: ignore
async def test_custom_404_page_rendered():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response_unknown = await ac.get("/pagina-que-no-existe")
        response_business = await ac.get("/industria/industria-que-no-existe")

    assert response_unknown.status_code == 404
    assert "text/html" in response_unknown.headers["content-type"]
    assert "Página no encontrada" in response_unknown.text

    assert response_business.status_code == 404
    assert "text/html" in response_business.headers["content-type"]
    assert "Página no encontrada" in response_business.text


@pytest.mark.asyncio  # type: ignore
async def test_sitemap_includes_contact():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/sitemap.xml")

    assert response.status_code == 200
    assert "https://datamaq.com.ar/contact" in response.text


@pytest.mark.asyncio  # type: ignore
async def test_localidad_page_rendered():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/buenos-aires/escobar/garin")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Garín" in response.text
    assert "Datos de producción" in response.text


@pytest.mark.asyncio  # type: ignore
async def test_industria_page_rendered():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/industria/grafica")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Electrónica industrial y automatización para plantas gráficas" in response.text
    assert "Offset" in response.text


@pytest.mark.asyncio  # type: ignore
async def test_localidad_tigre_page_rendered():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/buenos-aires/tigre/general-pacheco")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "General Pacheco" in response.text
    assert "Datos de producción" in response.text


@pytest.mark.asyncio  # type: ignore
async def test_industria_plastica_page_rendered():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/industria/plastica")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Industria Plástica" in response.text
    assert "Datos de producción" in response.text


@pytest.mark.asyncio  # type: ignore
async def test_casos_list_rendered(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    contenido = await override_get_contenido()
    plantilla, ctx = contexto_listado_casos(contenido, DataService(data_dir=config.DATA_DIR))
    destino = ruta_archivo_publico("/casos", public_dir=tmp_path)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(renderizar(plantilla, ctx), encoding="utf-8")
    monkeypatch.setattr(config, "PUBLIC_DIR", str(tmp_path))

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/casos")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Casos técnicos" in response.text


@pytest.mark.asyncio  # type: ignore
async def test_caso_detail_rendered():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/casos/cooperativa-empaques-eficiencia-vision-40")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Planta de Empaques" in response.text or "empaques" in response.text.lower()


@pytest.mark.asyncio  # type: ignore
@pytest.mark.asyncio  # type: ignore
async def test_submit_contact_returns_success():
    from src.infrastructure.fastapi.metrics import registry

    transport = ASGITransport(app=app)
    payload = {
        "name": "Test User",
        "comment": "Test comment",
        "email": "test@example.com",
        "pageLocation": "http://test/contact",
    }

    clicks_before = registry.cta_clicks_total.get()
    leads_before = registry.leads_created_total.get()

    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.post("/api/v1/contact", json=payload)

    clicks_after = registry.cta_clicks_total.get()
    leads_after = registry.leads_created_total.get()

    assert response.status_code == 201
    data = response.json()
    assert data["submitStatus"] == "success"
    assert "requestId" in data
    assert "submissionId" in data
    assert data["submissionId"].startswith("lead_")

    # Verificar que el formulario incrementa leads_created_total, NO cta_clicks_total
    assert leads_after == leads_before + 1
    assert clicks_after == clicks_before


@pytest.mark.asyncio  # type: ignore
async def test_submit_contact_returns_partial_success_when_notification_fails():
    transport = ASGITransport(app=app)
    payload = {
        "name": "Test User",
        "comment": "Test comment",
        "email": "test@example.com",
        "createdAt": "2026-06-20T00:00:00Z",
        "pageLocation": "http://test/contact",
    }

    # Override the notification gateway to raise an exception
    async def failing_notification_gateway():
        mock = AsyncMock(spec=NotificationGateway)
        mock.notify_lead.side_effect = Exception("Notification down")
        return mock

    app.dependency_overrides[get_notification_gateway] = failing_notification_gateway
    try:
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            response = await ac.post("/api/v1/contact", json=payload)
    finally:
        # Restore the default override
        app.dependency_overrides[get_notification_gateway] = override_get_notification_gateway

    assert response.status_code == 201
    data = response.json()
    assert data["submitStatus"] == "partial_success"
    assert "requestId" in data
    assert "submissionId" in data
    assert data["submissionId"].startswith("lead_")


@pytest.mark.asyncio  # type: ignore
async def test_track_whatsapp_click_success():
    from src.infrastructure.fastapi.metrics import registry

    transport = ASGITransport(app=app)
    payload = {
        "pageLocation": "http://test/cobertura/escobar",
        "trafficSource": "WhatsApp FAB Escobar",
        "element": "Botón Flotante (FAB)",
        "cookieConsent": "accepted",
        "utmSource": "google",
        "utmMedium": "cpc",
        "utmCampaign": "calidad-energia",
        "rawReferrer": "android-app://com.whatsapp/",
    }

    repository_mock = AsyncMock(spec=LeadRepository)
    repository_mock.save.return_value = None

    async def capturing_lead_repository():
        return repository_mock

    app.dependency_overrides[get_lead_repository] = capturing_lead_repository
    try:
        clicks_before = registry.cta_clicks_total.get()
        leads_before = registry.leads_created_total.get()

        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            response = await ac.post("/api/v1/events/whatsapp-click", json=payload)

        clicks_after = registry.cta_clicks_total.get()
        leads_after = registry.leads_created_total.get()
    finally:
        app.dependency_overrides[get_lead_repository] = override_get_lead_repository

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["tracked"] is True
    assert "leadId" in data
    assert data["leadId"].startswith("lead_")

    saved_lead = repository_mock.save.call_args.args[0]
    assert saved_lead.raw_referrer == "android-app://com.whatsapp/"

    # Verificar que el clic incrementa cta_clicks_total, NO leads_created_total
    assert clicks_after == clicks_before + 1
    assert leads_after == leads_before


@pytest.mark.asyncio  # type: ignore
async def test_track_direct_contact_success():
    from src.infrastructure.fastapi.metrics import registry

    transport = ASGITransport(app=app)
    payload = {
        "action": "email_click",
        "targetValue": "info@datamaq.com.ar",
        "pageLocation": "http://test/industria/energia",
        "trafficSource": "📱 Redes Sociales (LinkedIn)",
        "element": "Footer",
        "cookieConsent": "accepted",
        "utmSource": "linkedin",
        "utmMedium": "social",
        "utmCampaign": "retrofit-iot",
    }

    clicks_before = registry.cta_clicks_total.get()
    leads_before = registry.leads_created_total.get()

    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.post("/api/v1/events/direct-contact", json=payload)

    clicks_after = registry.cta_clicks_total.get()
    leads_after = registry.leads_created_total.get()

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["tracked"] is True
    assert "leadId" in data
    assert data["leadId"].startswith("lead_")

    # Verificar que el clic incrementa cta_clicks_total, NO leads_created_total
    assert clicks_after == clicks_before + 1
    assert leads_after == leads_before


@pytest.mark.asyncio  # type: ignore
async def test_track_whatsapp_click_dedup():
    """Verificar que clics duplicados dentro de 60s son descartados (dedupe)."""
    transport = ASGITransport(app=app)
    payload = {
        "pageLocation": "http://test/landing/telemetria-industrial",
        "trafficSource": "WhatsApp FAB",
        "element": "Hero",
        "cookieConsent": "accepted",
        "landingSlug": "telemetria-industrial",
        "ctaElement": "hero",
    }

    repository_mock = AsyncMock(spec=LeadRepository)
    repository_mock.save.return_value = None

    async def capturing_lead_repository():
        return repository_mock

    app.dependency_overrides[get_lead_repository] = capturing_lead_repository
    try:
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            # Primer clic: debe guardarse
            response1 = await ac.post("/api/v1/events/whatsapp-click", json=payload)
            # Segundo clic idéntico: debe ser duplicado
            response2 = await ac.post("/api/v1/events/whatsapp-click", json=payload)

        assert response1.status_code == 200
        assert response1.json()["status"] == "ok"
        assert response1.json().get("duplicate") is not True

        assert response2.status_code == 200
        assert response2.json()["status"] == "ok"
        assert response2.json().get("duplicate") is True

        # Verificar que solo se guardó una vez
        assert repository_mock.save.call_count == 1
    finally:
        app.dependency_overrides[get_lead_repository] = override_get_lead_repository


@pytest.mark.asyncio  # type: ignore
async def test_monitoreo_redirects_301():
    from src.infrastructure.settings import config

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/monitoreo")

    assert response.status_code == 301
    assert response.headers["location"] == config.APP_DATAMAQ_URL


@pytest.mark.asyncio  # type: ignore
async def test_sitemap_excludes_hidden_monitoreo():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/sitemap.xml")

    assert response.status_code == 200
    assert "https://datamaq.com.ar/monitoreo" not in response.text


def test_dedupe_clave_distingue_ip_con_mismo_user_agent():
    """Dos visitantes con el mismo user agent y el mismo botón no se descartan entre sí."""
    from src.infrastructure.fastapi.routers import contact_routes

    contact_routes._cta_click_dedup_cache.clear()
    assert contact_routes._is_cta_click_duplicate("http://t/x", "Hero", "UA", "1.1.1.1") is False
    assert contact_routes._is_cta_click_duplicate("http://t/x", "Hero", "UA", "2.2.2.2") is False
    assert contact_routes._is_cta_click_duplicate("http://t/x", "Hero", "UA", "1.1.1.1") is True
    contact_routes._cta_click_dedup_cache.clear()


def test_dedupe_expira_por_total_seconds_no_por_seconds():
    """Una entrada de más de un día de antigüedad debe expirar (timedelta.seconds la 'reseteaba')."""
    from datetime import datetime, timedelta

    from src.infrastructure.fastapi.routers import contact_routes

    contact_routes._cta_click_dedup_cache.clear()
    assert contact_routes._is_cta_click_duplicate("http://t/y", "FAB", "UA", "1.1.1.1") is False
    clave = next(iter(contact_routes._cta_click_dedup_cache))
    # Exactamente 1 día + 10 s atrás: .seconds == 10 (< 60) pero total_seconds() > 60.
    contact_routes._cta_click_dedup_cache[clave] = datetime.utcnow() - timedelta(days=1, seconds=10)
    assert contact_routes._is_cta_click_duplicate("http://t/y", "FAB", "UA", "1.1.1.1") is False
    contact_routes._cta_click_dedup_cache.clear()
