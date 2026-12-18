"""tests/e2e/test_enlaces_calculadora.py — Un enlace a "calculadora" lleva a una calculadora (issue #106).

El menú enlazaba "Calculadora ENRE" a /landing/calidad-energia, que no tiene el
componente interactivo: una promesa de navegación que la página no cumplía.
Falla si cualquier enlace cuyo texto mencione una calculadora apunta a una página
sin el componente (o a un ancla que no existe en ella).
"""

import html
import re

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app

BASE = "https://datamaq.com.ar"
_ENLACE: re.Pattern[str] = re.compile(r"""<a\b[^>]*\bhref\s*=\s*["']([^"']*)["'][^>]*>(.*?)</a>""", re.S | re.I)
_COMPONENTE = 'data-component="power-factor-calculator"'
# Páginas con el header por defecto (menú de respaldo) además de las del sitemap.
_EXTRA = ["/contact", "/cursos", "/terminos-y-condiciones", "/ruta-que-no-existe"]


def _texto(fragmento_html: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", " ", fragmento_html)).strip()


@pytest.mark.asyncio  # type: ignore
async def test_enlaces_a_calculadora_llevan_a_una_calculadora() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url=BASE) as ac:
        sitemap = (await ac.get("/sitemap.xml")).text
        rutas = [re.sub(r"^https?://[^/]+", "", loc) or "/" for loc in re.findall(r"<loc>(.*?)</loc>", sitemap)]
        enlaces: dict[str, set[str]] = {}
        for ruta in [*rutas, *_EXTRA]:
            pagina = (await ac.get(ruta)).text
            for href, contenido in _ENLACE.findall(pagina):
                if "calculadora" in _texto(contenido).lower():
                    enlaces.setdefault(href, set()).add(ruta)
        malos: list[str] = []
        for href, origenes in enlaces.items():
            destino, _, ancla = href.partition("#")
            destino = destino.removeprefix(BASE) or "/"
            if not destino.startswith("/"):
                continue
            pagina = (await ac.get(destino, follow_redirects=True)).text
            if _COMPONENTE not in pagina or (ancla and f'id="{ancla}"' not in pagina):
                malos.append(f"{href} (desde {sorted(origenes)[:3]}) no lleva a la calculadora")
    assert not malos, "\n".join(malos)
