"""tests/e2e/test_staging_noindex.py

Modo staging (www-dev, config.NOINDEX_ALL):
- robots.txt bloquea todo el sitio.
- Todas las respuestas llevan X-Robots-Tag: noindex, nofollow.
- El HTML lleva <meta name="robots" content="noindex, nofollow">, también en páginas con robots propio.
- Sin IDs de GA4, Clarity ni Google Ads, el HTML no carga ninguna etiqueta.

Decisión: decisions/2026-10-21_www-develop-y-staging-www-dev.md
"""

from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from src.adapters.leads.gateways.ga4_measurement_gateway import GA4MeasurementGateway
from src.infrastructure.fastapi.app import app
from src.infrastructure.fastapi.dependencies import get_notification_gateway
from src.infrastructure.plantillas.generador import generar_sitio_publico
from src.infrastructure.settings.config import config

ANALYTICS_SCRIPT_MARKERS = (
    "googletagmanager.com/gtag/js",
    "googletagmanager.com/gtm.js",
    "www.clarity.ms/tag",
    "scripts.clarity.ms",
    "googleads.g.doubleclick.net/pagead",
    "www.googleadservices.com/pagead",
)


@pytest.fixture
def staging(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Configuración de staging: noindex activo y sin IDs de analítica."""
    monkeypatch.setattr(config, "NOINDEX_ALL", True)
    monkeypatch.setattr(config, "GOOGLE_ADS_ID", None)
    monkeypatch.setattr(config, "GOOGLE_ADS_CONVERSION_ID", None)
    monkeypatch.setattr(config, "GOOGLE_ADS_WHATSAPP_CONVERSION_ID", None)
    monkeypatch.setattr(config, "CLARITY_ID", None)
    monkeypatch.setattr(config, "GA4_MEASUREMENT_ID", None)
    monkeypatch.setattr(config, "GOOGLE_ANALYTICS_ID", None, raising=False)
    monkeypatch.setattr(config, "PUBLIC_DIR", str(tmp_path))
    generar_sitio_publico(public_dir=tmp_path)


@pytest.mark.asyncio  # type: ignore
async def test_staging_robots_txt_disallows_all(staging: None) -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/robots.txt")
    assert response.status_code == 200
    assert "Disallow: /" in response.text
    assert "Allow:" not in response.text


@pytest.mark.asyncio  # type: ignore
async def test_staging_sets_x_robots_tag_on_every_response(staging: None) -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        for path in ("/", "/robots.txt", "/ruta-que-no-existe-staging"):
            response = await client.get(path)
            assert response.headers.get("X-Robots-Tag") == "noindex, nofollow", path


@pytest.mark.asyncio  # type: ignore
async def test_staging_html_loads_no_analytics_tags(staging: None) -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/")
    assert response.status_code == 200
    html = response.text
    for marker in ANALYTICS_SCRIPT_MARKERS:
        assert marker not in html, marker
    assert "gtag('config'" not in html
    assert 'gtag("config"' not in html


@pytest.mark.asyncio  # type: ignore
async def test_staging_app_config_has_no_analytics_ids(staging: None) -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/")
    html = response.text
    assert "gaId: ''" in html
    assert "googleAdsId: ''" in html
    assert "clarityId: ''" in html
    assert "'None'" not in html


@pytest.mark.asyncio  # type: ignore
async def test_non_staging_robots_txt_is_unchanged(monkeypatch: pytest.MonkeyPatch) -> None:
    """Control: fuera de staging, robots.txt sigue siendo el archivo del repo y no hay X-Robots-Tag global."""
    monkeypatch.setattr(config, "NOINDEX_ALL", False)
    monkeypatch.setattr(config, "IS_STAGING", False)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        robots = await client.get("/robots.txt")
        home = await client.get("/")
    assert robots.status_code == 200
    assert "Disallow: /\n" not in robots.text
    assert home.headers.get("X-Robots-Tag") != "noindex, nofollow"


@pytest.mark.asyncio  # type: ignore
async def test_staging_html_meta_robots_noindex(staging: None) -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/")
    assert response.status_code == 200
    assert "<meta name='robots' content='noindex, nofollow'>" in response.text


@pytest.mark.asyncio  # type: ignore
async def test_staging_active_via_is_staging_flag(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Verifica que config.IS_STAGING activa noindex global aunque NOINDEX_ALL sea False."""
    monkeypatch.setattr(config, "IS_STAGING", True)
    monkeypatch.setattr(config, "NOINDEX_ALL", False)
    monkeypatch.setattr(config, "PUBLIC_DIR", str(tmp_path))
    generar_sitio_publico(public_dir=tmp_path)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        robots = await client.get("/robots.txt")
        home = await client.get("/")
    assert robots.status_code == 200
    assert "Disallow: /" in robots.text
    assert home.headers.get("X-Robots-Tag") == "noindex, nofollow"
    assert "<meta name='robots' content='noindex, nofollow'>" in home.text


@pytest.mark.asyncio  # type: ignore
async def test_staging_suppresses_analytics_ids_even_if_configured(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Verifica que en staging se supriman los IDs y preconnects de analítica aunque estén seteados."""
    monkeypatch.setattr(config, "IS_STAGING", True)
    monkeypatch.setattr(config, "NOINDEX_ALL", True)
    monkeypatch.setattr(config, "GOOGLE_ANALYTICS_ID", "G-TEST12345", raising=False)
    monkeypatch.setattr(config, "GOOGLE_ADS_ID", "AW-TEST99999", raising=False)
    monkeypatch.setattr(config, "GOOGLE_ADS_CONVERSION_ID", "AW-TEST99999/conv", raising=False)
    monkeypatch.setattr(config, "GOOGLE_ADS_WHATSAPP_CONVERSION_ID", "AW-TEST99999/wa", raising=False)
    monkeypatch.setattr(config, "CLARITY_ID", "claritytest123", raising=False)
    monkeypatch.setattr(config, "DEBUG", False)
    monkeypatch.setattr(config, "PUBLIC_DIR", str(tmp_path))
    generar_sitio_publico(public_dir=tmp_path)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/")

    assert response.status_code == 200
    html = response.text
    # IDs vacíos en window.APP_CONFIG y flag isStaging activo
    assert "gaId: ''" in html
    assert "googleAdsId: ''" in html
    assert "googleAdsConversionId: ''" in html
    assert "googleAdsWhatsappConversionId: ''" in html
    assert "clarityId: ''" in html
    assert "isStaging: true" in html
    # Preconnect y dns-prefetch de analítica no se renderizan
    assert "preconnect' href='https://www.googletagmanager.com'" not in html
    assert "dns-prefetch' href='https://www.googletagmanager.com'" not in html
    assert "preconnect' href='https://www.clarity.ms'" not in html
    assert "preconnect' href='https://googleads.g.doubleclick.net'" not in html


def test_staging_disables_ga4_server_side_gateway(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verifica que en staging no se registre GA4MeasurementGateway en dependencias."""
    monkeypatch.setattr(config, "IS_STAGING", True)
    monkeypatch.setattr(config, "NOINDEX_ALL", True)
    monkeypatch.setattr(config, "GA4_MEASUREMENT_ID", "G-TEST12345")
    monkeypatch.setattr(config, "GA4_API_SECRET", "secret_test_key")
    monkeypatch.setattr(config, "SMTP_USERNAME", "")
    monkeypatch.setattr(config, "TELEGRAM_BOT_TOKEN", "")
    monkeypatch.setattr(config, "DATAMAQ_HUB_URL", None)

    gateway = get_notification_gateway()
    assert not isinstance(gateway, GA4MeasurementGateway)
