"""tests/e2e/test_pricing_page.py — Pruebas de redirección permanente 301 de /pricing y /planes a / (Épico #31 Fase 2).

Verifica que las rutas huérfanas o heredadas de precios redirijan con HTTP 301 a la Home institucional,
evitando exponer páginas desalineadas y concentrando la conversión en el flujo de obras.
"""

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app
from src.infrastructure.settings.config import config


@pytest.mark.asyncio
async def test_pricing_redirects_301_to_home():
    """Verifica que /pricing redirija permanentemente (301) a la home institucional /."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/pricing")

    assert response.status_code == 301
    assert response.headers["location"] in ["/", "http://test/"]


@pytest.mark.asyncio
async def test_planes_alias_redirects_301_to_home():
    """Verifica que /planes redirija permanentemente (301) a la home institucional /."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/planes")

    assert response.status_code == 301
    assert response.headers["location"] in ["/", "http://test/"]


@pytest.mark.asyncio
async def test_sitemap_excludes_pricing():
    """Verifica que /pricing no forme parte del sitemap.xml por ser una redirección 301."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/sitemap.xml")

    assert response.status_code == 200
    assert "https://datamaq.com.ar/pricing" not in response.text
    assert "https://datamaq.com.ar/planes" not in response.text


def test_app_url_sin_invitado_anti_drift():
    """La URL de la App es la raíz, sin ?guest=true (decisions/2026-10-25_www-quitar-demo-en-vivo.md)."""
    assert config.APP_DATAMAQ_URL == "https://app.datamaq.com.ar/"
