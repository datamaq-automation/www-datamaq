"""tests/e2e/test_normalizacion_un_salto.py

Toda normalización de URL (http, www, barra final, .html y sus combinaciones)
llega a la URL canónica en UN solo salto 301: nunca 307/308 ni cadenas en
GET/HEAD, que es lo que siguen Googlebot y Bingbot.
"""

import re
from urllib.parse import urljoin

import pytest
from httpx import ASGITransport, AsyncClient  # type: ignore

from src.infrastructure.fastapi.app import app

CANONICO = "https://datamaq.com.ar"


def _rutas_sitemap() -> list[str]:
    import asyncio

    async def _leer() -> str:
        async with AsyncClient(transport=ASGITransport(app=app), base_url=CANONICO) as ac:
            return str((await ac.get("/sitemap.xml")).text)

    texto = asyncio.run(_leer())
    return [re.sub(r"^https?://[^/]+", "", loc) or "/" for loc in re.findall(r"<loc>(.*?)</loc>", texto)]


RUTAS = _rutas_sitemap()
# Con la lista vacía, pytest omite todos los casos sin fallar.
assert RUTAS, "Falta el sitio generado: corré `python3 -m src.infrastructure.cli.generar_sitio`"


def _variantes(ruta: str) -> list[tuple[str, str, dict[str, str]]]:
    """(base_url, path, headers) de cada forma no canónica de `ruta`.

    Detrás de Nginx la app recibe http con `X-Forwarded-Proto: http` cuando el
    cliente pidió http.
    """
    http = {"X-Forwarded-Proto": "http"}
    if ruta == "/":
        return [
            ("https://www.datamaq.com.ar", "/", {}),
            ("http://datamaq.com.ar", "/", http),
            ("http://www.datamaq.com.ar", "/", http),
        ]
    return [
        (CANONICO, f"{ruta}/", {}),
        (CANONICO, f"{ruta}.html", {}),
        (CANONICO, f"{ruta}.html/", {}),
        ("https://www.datamaq.com.ar", ruta, {}),
        ("http://datamaq.com.ar", ruta, http),
        ("http://www.datamaq.com.ar", f"{ruta}.html/", http),
    ]


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize("ruta", RUTAS)
@pytest.mark.parametrize("metodo", ["GET", "HEAD"])
async def test_normalizacion_301_de_un_salto(ruta: str, metodo: str) -> None:
    for base, path, headers in _variantes(ruta):
        async with AsyncClient(transport=ASGITransport(app=app), base_url=base) as ac:
            r = await ac.request(metodo, path, headers=headers, follow_redirects=False)
        assert r.status_code not in (307, 308), f"{metodo} {base}{path} → {r.status_code}"
        assert r.status_code == 301, f"{metodo} {base}{path} → {r.status_code}"
        # Location relativo (RFC 9110 §10.2.2) o absoluto: se resuelve contra la URL pedida.
        destino = urljoin(f"{base}{path}", r.headers["location"])
        assert destino == f"{CANONICO}{ruta}", f"{base}{path} → {destino}"
        async with AsyncClient(transport=ASGITransport(app=app), base_url=CANONICO) as ac:
            final = await ac.request(metodo, ruta, follow_redirects=False)
        assert final.status_code == 200, f"{ruta} → {final.status_code}"
