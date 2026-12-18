"""tests/e2e/test_csp_navegacion_coop.py — Directivas de navegación de la CSP y COOP (issue #102).

`frame-ancestors`, `base-uri` y `form-action` no heredan de `default-src` (MDN,
OWASP CSP Cheat Sheet): si no se declaran, quedan abiertas.
"""

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app
from src.infrastructure.fastapi.csp import build_csp


def _directivas(csp: str) -> dict[str, str]:
    return dict(directiva.split(" ", 1) for directiva in csp.split("; "))


@pytest.mark.parametrize("entorno", ["production", "staging", "development"])
def test_csp_declara_directivas_de_navegacion(entorno: str) -> None:
    directivas = _directivas(build_csp(environment=entorno))
    assert directivas["object-src"] == "'none'"
    assert directivas["base-uri"] == "'self'"
    assert directivas["form-action"] == "'self'"
    # Equivale al X-Frame-Options: SAMEORIGIN que hoy publica Nginx en producción.
    assert directivas["frame-ancestors"] == "'self'"


def test_csp_report_uri_sigue_al_final() -> None:
    assert build_csp().endswith("report-uri /csp-report")


@pytest.mark.asyncio  # type: ignore
async def test_html_envia_csp_con_frame_ancestors_y_coop() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        response = await ac.get("/")
    assert response.status_code == 200
    assert "frame-ancestors 'self'" in response.headers["content-security-policy"]
    assert response.headers["cross-origin-opener-policy"] == "same-origin"
    assert response.headers["cross-origin-resource-policy"] == "same-origin"
    assert response.headers["x-permitted-cross-domain-policies"] == "none"


@pytest.mark.asyncio  # type: ignore
async def test_coop_tambien_en_respuestas_no_html() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        response = await ac.get("/healthz")
    assert response.headers["cross-origin-opener-policy"] == "same-origin"
    assert response.headers["cross-origin-resource-policy"] == "same-origin"
    assert response.headers["x-permitted-cross-domain-policies"] == "none"


@pytest.mark.asyncio  # type: ignore
async def test_corp_cross_origin_solo_en_og_images() -> None:
    """Las og:image se pueden embeber desde otro origen; el resto de los estáticos y el HTML, no."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        og = await ac.get("/static/og/og-default.jpg")
        css = await ac.get("/static/css/index.css")
        html = await ac.get("/")
    assert og.status_code == 200
    assert og.headers["cross-origin-resource-policy"] == "cross-origin"
    assert css.headers["cross-origin-resource-policy"] == "same-origin"
    assert html.headers["cross-origin-resource-policy"] == "same-origin"
