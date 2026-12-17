"""tests/e2e/test_head_methods.py — Tests para verificar el soporte del método HTTP HEAD en rutas públicas."""

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app


@pytest.mark.asyncio
async def test_head_root_responde_200_con_cabeceras_y_sin_cuerpo() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar") as client:
        response = await client.head("/")
        assert response.status_code == 200
        assert len(response.content) == 0
        assert "text/html" in response.headers.get("content-type", "")
        # Cabeceras de seguridad deben estar presentes
        assert "Content-Security-Policy" in response.headers
        assert response.headers.get("X-Frame-Options") == "DENY"
        assert response.headers.get("X-Content-Type-Options") == "nosniff"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "path",
    [
        "/landing/calidad-energia",
        "/landing/telemetria-industrial",
        "/landing/planos-electricos",
        "/landing/montaje-electromecanico-bt",
        "/landing/eficiencia-energetica",
        "/guias",
        "/casos",
        "/cursos",
        "/contact",
        "/terminos-y-condiciones",
    ],
)
async def test_head_rutas_publicas_html_responden_200_sin_cuerpo(path: str) -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar") as client:
        response = await client.head(path)
        assert response.status_code == 200
        assert len(response.content) == 0
        assert "text/html" in response.headers.get("content-type", "")
        assert "Content-Security-Policy" in response.headers


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("path", "expected_content_type"),
    [
        ("/robots.txt", "text/plain"),
        ("/humans.txt", "text/plain"),
        ("/llms.txt", "text/plain"),
        ("/sitemap.xml", "application/xml"),
        ("/healthz", "application/json"),
        ("/ready", "application/json"),
    ],
)
async def test_head_endpoints_tecnicos_responden_200_sin_cuerpo(path: str, expected_content_type: str) -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar") as client:
        response = await client.head(path)
        assert response.status_code == 200
        assert len(response.content) == 0
        assert expected_content_type in response.headers.get("content-type", "")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("path", "expected_location"),
    [
        ("/planes", "/"),
        ("/calidad-energia", "/landing/calidad-energia"),
        ("/landing/calidad-energia.html", "/landing/calidad-energia"),
    ],
)
async def test_head_redirecciones_responden_301_sin_cuerpo(path: str, expected_location: str) -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar", follow_redirects=False) as client:
        response = await client.head(path)
        assert response.status_code == 301
        assert len(response.content) == 0
        assert response.headers.get("location") == expected_location
