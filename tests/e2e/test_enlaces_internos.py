"""tests/e2e/test_enlaces_internos.py — Enlaces internos sanos en las páginas del sitemap (issue #104).

1. Ningún enlace interno pasa por una redirección ni termina en 404: cada salto
   extra gasta crawl budget y diluye la señal del enlace (Google Search Central).
2. Ningún href, src, content ni URL de JSON-LD termina en null, None o undefined:
   los bots pedían /industria/null, /null y /buenos-aires/pilar/null, el patrón de
   un href relativo "null" resuelto contra la página actual.
"""

import re

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app

BASE = "https://datamaq.com.ar"
_ATRIBUTO_URL: re.Pattern[str] = re.compile(r"""\b(?:href|src|content|action)\s*=\s*["']([^"']*)["']""")
_URL_JSON: re.Pattern[str] = re.compile(r'"(?:@id|url|item|logo|image|sameAs)"\s*:\s*"([^"]*)"')
_VALOR_VACIO: re.Pattern[str] = re.compile(r"(?:^|/)(?:null|None|undefined)/?$")


async def _paginas(ac: AsyncClient) -> dict[str, str]:
    sitemap = (await ac.get("/sitemap.xml")).text
    rutas = [re.sub(r"^https?://[^/]+", "", loc) or "/" for loc in re.findall(r"<loc>(.*?)</loc>", sitemap)]
    return {ruta: (await ac.get(ruta)).text for ruta in rutas}


def _ruta_interna(href: str) -> str | None:
    """Ruta (sin query ni fragmento) si el href apunta al propio sitio; None si no."""
    if href.startswith(BASE):
        href = href[len(BASE) :] or "/"
    if not href.startswith("/") or href.startswith("//"):
        return None
    ruta = re.split(r"[?#]", href, maxsplit=1)[0]
    return ruta or "/"


@pytest.mark.asyncio  # type: ignore
async def test_enlaces_internos_sin_redireccion_ni_404() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url=BASE) as ac:
        paginas = await _paginas(ac)
        destinos: dict[str, set[str]] = {}
        for origen, html in paginas.items():
            for href in re.findall(r"""<a\b[^>]*\bhref\s*=\s*["']([^"']*)["']""", html):
                ruta = _ruta_interna(href)
                if ruta is not None and not ruta.startswith("/static/"):
                    destinos.setdefault(ruta, set()).add(origen)
        malos: list[str] = []
        for ruta, origenes in sorted(destinos.items()):
            status = (await ac.get(ruta, follow_redirects=False)).status_code
            if status != 200:
                malos.append(f"{ruta} -> {status} (enlazado desde {sorted(origenes)[:3]})")
    assert not malos, "\n".join(malos)


@pytest.mark.asyncio  # type: ignore
async def test_ninguna_url_termina_en_null_none_o_undefined() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url=BASE) as ac:
        paginas = await _paginas(ac)
    malos: list[str] = []
    for ruta, html in paginas.items():
        for valor in [*_ATRIBUTO_URL.findall(html), *_URL_JSON.findall(html)]:
            if _VALOR_VACIO.search(valor.strip()):
                malos.append(f"{ruta}: {valor!r}")
    assert not malos, "\n".join(malos)


def test_detector_reconoce_valores_vacios() -> None:
    for valor in ["null", "None", "undefined", "/industria/null", f"{BASE}/buenos-aires/pilar/None"]:
        assert _VALOR_VACIO.search(valor), valor
    for valor in ["/industria/energia", "/annulled", "https://wa.me/541156297160"]:
        assert not _VALOR_VACIO.search(valor), valor


@pytest.mark.asyncio  # type: ignore
async def test_favicon_ico_redirige_al_svg() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url=BASE) as ac:
        response = await ac.get("/favicon.ico", follow_redirects=False)
        assert response.status_code == 301
        assert response.headers["location"].endswith("/static/favicon.svg")
        assert (await ac.get("/static/favicon.svg")).status_code == 200
