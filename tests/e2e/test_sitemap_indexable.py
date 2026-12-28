"""tests/e2e/test_sitemap_indexable.py — el sitemap lista solo URLs indexables (issue #117).

Search Console marca como error una URL enviada en el sitemap que tiene noindex
("Submitted URL marked 'noindex'"), y Google trata títulos o descripciones duplicados
como señal de páginas casi iguales. Contrato para las URLs del sitemap:
- 200 sin redirección, sin noindex en <meta name="robots"> ni en X-Robots-Tag;
- un solo <h1>;
- <title> y meta description presentes y únicos en todo el sitemap.
Y al revés: los cursos de alumnos (academic_only, noindex) no van al sitemap.
"""

import re
from collections import Counter

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.composicion.content import crear_data_service
from src.infrastructure.fastapi.app import app
from tests.unit.soporte.sitemap_datos import rutas_del_sitemap

_COMILLA = r"""["']"""
_ROBOTS = re.compile(rf"<meta name={_COMILLA}robots{_COMILLA} content={_COMILLA}([^\"']*)")
_DESCRIPTION = re.compile(rf"<meta name={_COMILLA}description{_COMILLA} content={_COMILLA}([^\"']*)")
_TITLE = re.compile(r"<title>(.*?)</title>", re.S)


@pytest.mark.asyncio  # type: ignore
async def test_cada_url_del_sitemap_es_indexable_y_unica() -> None:
    titulos: Counter[str] = Counter()
    descripciones: Counter[str] = Counter()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        locs: list[str] = re.findall(r"<loc>(.*?)</loc>", (await ac.get("/sitemap.xml")).text)
        assert sorted(loc.removeprefix("https://datamaq.com.ar") or "/" for loc in locs) == sorted(rutas_del_sitemap())
        for loc in locs:
            ruta = loc.removeprefix("https://datamaq.com.ar") or "/"
            resp = await ac.get(ruta, follow_redirects=False)
            assert resp.status_code == 200, ruta
            assert "noindex" not in resp.headers.get("x-robots-tag", ""), ruta
            robots = _ROBOTS.search(resp.text)
            assert robots is None or "noindex" not in robots.group(1), f"{ruta}: {robots.group(1) if robots else ''}"
            assert len(re.findall(r"<h1[\s>]", resp.text)) == 1, f"{ruta}: cantidad de <h1>"
            titulo = _TITLE.search(resp.text)
            descripcion = _DESCRIPTION.search(resp.text)
            assert titulo and titulo.group(1).strip(), f"{ruta}: sin <title>"
            assert descripcion and descripcion.group(1).strip(), f"{ruta}: sin meta description"
            titulos[titulo.group(1).strip()] += 1
            descripciones[descripcion.group(1).strip()] += 1
    assert [t for t, n in titulos.items() if n > 1] == []
    assert [d for d, n in descripciones.items() if n > 1] == []


@pytest.mark.asyncio  # type: ignore
async def test_cursos_de_alumnos_no_van_al_sitemap() -> None:
    academicos: list[str] = [c.slug for c in crear_data_service().get_cursos() if c.academic_only]
    assert academicos, "se esperaba al menos un curso academic_only"
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        sitemap = (await ac.get("/sitemap.xml")).text
    for slug in academicos:
        assert f"/cursos/{slug}<" not in sitemap, slug
