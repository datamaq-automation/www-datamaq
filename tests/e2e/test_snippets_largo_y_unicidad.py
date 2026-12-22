"""tests/e2e/test_snippets_largo_y_unicidad.py

D17 (decisions/2026-11-28_copy-seo-titles-descriptions-cortos.md del repo padre):
en las URLs del sitemap, cada <title> tiene ≤ 62 caracteres y cada meta description
entre 70 y 160, y no hay titles ni descriptions duplicados.
"""

import html
import re

import pytest
from httpx import ASGITransport, AsyncClient  # type: ignore

from src.infrastructure.fastapi.app import app
from tests.unit.soporte.sitemap_datos import rutas_del_sitemap

TITLE_MAX = 62
DESCRIPTION_MIN, DESCRIPTION_MAX = 70, 160
# Excepción decidida por el dueño en D17: /terminos-y-condiciones queda sin cambio
# (su description, de 55 caracteres, es texto legal).
EXCEPCIONES_DESCRIPTION = {"/terminos-y-condiciones"}


async def _snippets() -> dict[str, tuple[str, str]]:
    snippets: dict[str, tuple[str, str]] = {}
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        sitemap = str((await ac.get("/sitemap.xml")).text)
        rutas = [re.sub(r"^https?://[^/]+", "", loc) or "/" for loc in re.findall(r"<loc>(.*?)</loc>", sitemap)]
        for ruta in rutas:
            pagina = str((await ac.get(ruta)).text)
            title = re.search(r"<title>(.*?)</title>", pagina, re.S)
            description = re.search(r"<meta name=['\"]description['\"] content=['\"](.*?)['\"]>", pagina, re.S)
            assert title and description, ruta
            snippets[ruta] = (html.unescape(title.group(1).strip()), html.unescape(description.group(1)))
    return snippets


@pytest.mark.asyncio  # type: ignore
async def test_largo_de_title_y_description() -> None:
    snippets = await _snippets()
    assert len(snippets) == len(rutas_del_sitemap())
    fuera: list[str] = []
    for ruta, (title, description) in snippets.items():
        if len(title) > TITLE_MAX:
            fuera.append(f"{ruta}: title de {len(title)}")
        if ruta not in EXCEPCIONES_DESCRIPTION and not DESCRIPTION_MIN <= len(description) <= DESCRIPTION_MAX:
            fuera.append(f"{ruta}: description de {len(description)}")
    assert not fuera, fuera


@pytest.mark.asyncio  # type: ignore
async def test_sin_titles_ni_descriptions_duplicados() -> None:
    snippets = await _snippets()
    titles = [t for t, _ in snippets.values()]
    descriptions = [d for _, d in snippets.values()]
    assert len(set(titles)) == len(titles), sorted({t for t in titles if titles.count(t) > 1})
    assert len(set(descriptions)) == len(descriptions), sorted({d for d in descriptions if descriptions.count(d) > 1})
