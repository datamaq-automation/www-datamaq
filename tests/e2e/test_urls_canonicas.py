"""tests/e2e/test_urls_canonicas.py

Forma canónica única del sitio: URLs sin `.html`. La versión `.html` de cada página
responde 301 de un solo salto a la canónica; el sitemap, el canonical y los enlaces
internos usan solo la forma canónica.
"""

import re

import pytest
from httpx import ASGITransport, AsyncClient  # type: ignore

from src.infrastructure.fastapi.app import app
from src.infrastructure.plantillas.urls_seo import destino_redireccion

BASE = "https://datamaq.com.ar"
# Archivo de verificación de Search Console: su nombre con .html lo fija Google.
EXCEPCIONES_HTML = {"/google1be4ebe73ffd0291.html"}


async def _client() -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url=BASE)


async def _rutas_sitemap() -> list[str]:
    async with await _client() as ac:
        texto = str((await ac.get("/sitemap.xml")).text)
    return [re.sub(r"^https?://[^/]+", "", loc) or "/" for loc in re.findall(r"<loc>(.*?)</loc>", texto)]


@pytest.mark.asyncio  # type: ignore
async def test_sitemap_sin_html() -> None:
    rutas = await _rutas_sitemap()
    assert len(rutas) > 40
    assert [r for r in rutas if r.endswith(".html")] == []


@pytest.mark.asyncio  # type: ignore
async def test_html_redirige_301_de_un_salto_y_canonical_coincide() -> None:
    rutas = [r for r in await _rutas_sitemap() if r != "/"]
    async with await _client() as ac:
        for ruta in rutas:
            r = await ac.get(f"{ruta}.html", follow_redirects=False)
            assert r.status_code == 301, f"{ruta}.html → {r.status_code}"
            assert r.headers["location"] == ruta
            pagina = await ac.get(ruta, follow_redirects=False)
            assert pagina.status_code == 200, ruta
            assert f"rel='canonical' href='{BASE}{ruta}'" in str(pagina.text), ruta


@pytest.mark.asyncio  # type: ignore
async def test_enlaces_internos_sin_html() -> None:
    rutas = await _rutas_sitemap()
    patron = re.compile(r"""href=["'](?:https?://datamaq\.com\.ar)?(/[^"'#?]*\.html)["']""")
    async with await _client() as ac:
        for ruta in rutas:
            html = str((await ac.get(ruta)).text)
            enlaces = set(patron.findall(html)) - EXCEPCIONES_HTML
            assert not enlaces, f"{ruta} enlaza a {sorted(enlaces)}"


def test_destino_redireccion() -> None:
    mapa = {"/viejo": "/nuevo", "/retirada.html": "/hub", "/guia-vieja": "/guia-nueva"}
    assert destino_redireccion("/viejo", mapa) == "/nuevo"
    # Forma histórica .html en el mapa: también con la URL sin extensión.
    assert destino_redireccion("/retirada.html", mapa) == "/hub"
    assert destino_redireccion("/retirada", mapa) == "/hub"
    # .html genérico: la misma ruta sin extensión, o su destino si fue retirada (un salto).
    assert destino_redireccion("/guias/x.html", mapa) == "/guias/x"
    assert destino_redireccion("/guia-vieja.html", mapa) == "/guia-nueva"
    assert destino_redireccion("/no-existe", mapa) is None
    assert destino_redireccion("/.html", mapa) is None
