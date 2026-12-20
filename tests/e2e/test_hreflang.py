"""tests/e2e/test_hreflang.py — Los hreflang del head son válidos en todas las URLs del sitemap (issue #261).

Google exige idioma ISO 639-1 con región ISO 3166-1 opcional, separados por guion (`es-AR`);
con guion bajo (`es_AR`) ignora la anotación. El sitio tiene un solo idioma: `es-AR` y `x-default`
apuntan al canonical.
"""

import re

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app

HREFLANG_VALIDO = re.compile(r"^[a-z]{2}(-[A-Z]{2})?$|^x-default$")
LINK_ALTERNATE = re.compile(r"<link[^>]*rel=['\"]alternate['\"][^>]*>")


def _hreflangs(html: str) -> list[tuple[str, str]]:
    """(hreflang, href) de cada <link rel=alternate hreflang=...> del HTML."""
    resultado: list[tuple[str, str]] = []
    for tag in LINK_ALTERNATE.findall(html):
        lang = re.search(r"hreflang=['\"]([^'\"]*)['\"]", tag)
        href = re.search(r"href=['\"]([^'\"]*)['\"]", tag)
        if lang:
            resultado.append((lang.group(1), href.group(1) if href else ""))
    return resultado


@pytest.mark.parametrize(  # type: ignore
    ("valor", "valido"),
    [("es-AR", True), ("es", True), ("x-default", True), ("es_AR", False), ("es-ar", False), ("spa", False)],
)
def test_patron_de_hreflang(valor: str, valido: bool) -> None:
    assert bool(HREFLANG_VALIDO.match(valor)) is valido


@pytest.mark.asyncio  # type: ignore
async def test_hreflang_valido_en_todas_las_urls_del_sitemap() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        locs: list[str] = re.findall(r"<loc>https://datamaq\.com\.ar(.*?)</loc>", (await ac.get("/sitemap.xml")).text)
        assert locs, "el sitemap no lista URLs"
        for ruta in locs:
            html = (await ac.get(ruta or "/")).text
            pares = _hreflangs(html)
            langs = [lang for lang, _ in pares]
            assert "es-AR" in langs and "x-default" in langs, f"{ruta}: {langs}"
            for lang, href in pares:
                assert HREFLANG_VALIDO.match(lang), f"{ruta}: hreflang inválido {lang!r}"
                assert href.startswith("https://"), f"{ruta}: href no absoluto {href!r}"
