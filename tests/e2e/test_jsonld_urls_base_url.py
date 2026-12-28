"""tests/e2e/test_jsonld_urls_base_url.py — URLs absolutas propias con el host de BASE_URL (#110).

`request.url_for` arma la URL con el esquema y el host del request. Detrás de Nginx
y HAProxy eso depende de que uvicorn confíe en X-Forwarded-*. Además, un host de
producción fijo en una plantilla hace que www-dev publique JSON-LD y og:image
apuntando a producción.

El test cambia BASE_URL por un host que no es el de producción, pide las URLs del
sitemap como las vería la app sin headers de proxy (http, 127.0.0.1:8005) y exige que
toda URL absoluta del JSON-LD, de og:* / twitter:image y del canonical sea de BASE_URL
o de un tercero de la lista blanca.
"""

import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app
from src.infrastructure.plantillas.generador import generar_sitio_publico
from src.infrastructure.settings.config import config
from tests.unit.soporte.sitemap_datos import rutas_del_sitemap

_HOST_INTERNO = "http://127.0.0.1:8005"
_BASE_DE_PRUEBA = "https://base-de-prueba.datamaq.test"

# Terceros que el JSON-LD o las meta pueden referenciar a propósito.
_HOSTS_TERCEROS: frozenset[str] = frozenset(
    {
        "schema.org",
        "www.linkedin.com",
        "linkedin.com",
        "wa.me",
        "app.datamaq.com.ar",
        "www.google.com",
        "maps.google.com",
        "www.instagram.com",
        "www.facebook.com",
        "www.youtube.com",
        "github.com",
        "www.enre.gov.ar",
        "www.argentina.gob.ar",
        "www.boletinoficial.gob.ar",
    }
)

_META_URL = re.compile(
    r"<(?:meta (?:property|name)=[\"'](?:og:url|og:image|og:image:secure_url|twitter:image)[\"'] content"
    r"|link rel=[\"']canonical[\"'] href)=[\"']([^\"']+)[\"']"
)


def _urls_jsonld(nodo: Any) -> list[str]:
    urls: list[str] = []
    if isinstance(nodo, dict):
        for valor in nodo.values():  # type: ignore[reportUnknownVariableType]
            urls.extend(_urls_jsonld(valor))
    elif isinstance(nodo, list):
        for valor in nodo:  # type: ignore[reportUnknownVariableType]
            urls.extend(_urls_jsonld(valor))
    elif isinstance(nodo, str) and re.match(r"^https?://", nodo):
        urls.append(nodo)
    return urls


@pytest.mark.asyncio  # type: ignore
async def test_urls_absolutas_propias_usan_base_url(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(config, "BASE_URL", _BASE_DE_PRUEBA)
    monkeypatch.setattr(config, "PUBLIC_DIR", str(tmp_path))
    generar_sitio_publico(public_dir=tmp_path)
    base = urlsplit(_BASE_DE_PRUEBA)
    async with AsyncClient(transport=ASGITransport(app=app), base_url=_HOST_INTERNO) as ac:
        sitemap = (await ac.get("/sitemap.xml")).text
        locs: list[str] = re.findall(r"<loc>(.*?)</loc>", sitemap)
        rutas: list[str] = [urlsplit(u).path or "/" for u in locs]
        assert len(rutas) == len(rutas_del_sitemap())

        propias = 0
        for ruta in rutas:
            resp = await ac.get(ruta, follow_redirects=False)
            assert resp.status_code == 200, ruta
            urls: list[str] = list(_META_URL.findall(resp.text))
            for bloque in re.findall(r'<script type="application/ld\+json">(.*?)</script>', resp.text, re.S):
                urls.extend(_urls_jsonld(json.loads(bloque)))
            for url in urls:
                partes = urlsplit(url)
                if partes.hostname in _HOSTS_TERCEROS:
                    continue
                propias += 1
                assert (partes.scheme, partes.netloc) == (base.scheme, base.netloc), f"{ruta}: {url}"
        assert propias > len(rutas) * 3


def test_url_absoluta(monkeypatch: pytest.MonkeyPatch) -> None:
    from src.infrastructure.plantillas.urls_seo import url_absoluta

    monkeypatch.setattr(config, "BASE_URL", _BASE_DE_PRUEBA + "/")
    assert url_absoluta("/static/og.webp") == f"{_BASE_DE_PRUEBA}/static/og.webp"
    assert url_absoluta("https://datamaq.com.ar/static/og.webp?v=2") == f"{_BASE_DE_PRUEBA}/static/og.webp?v=2"
    assert url_absoluta("https://www.datamaq.com.ar/x") == f"{_BASE_DE_PRUEBA}/x"
    assert url_absoluta("static/og.webp") == f"{_BASE_DE_PRUEBA}/static/og.webp"
    assert url_absoluta("https://www.linkedin.com/in/x") == "https://www.linkedin.com/in/x"
    assert url_absoluta(None) == ""
