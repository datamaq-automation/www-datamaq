"""tests/e2e/test_json_ld_paginas_geo.py

D18 (decisions/2026-11-28_json-ld-localidades-servicio-en-zona.md del repo padre):
las páginas geo no declaran negocios propios. Cada localidad publica un Service con
areaServed = la localidad (→ municipio → provincia) y provider → @id de la organización.
"""

import json
import re
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient  # type: ignore

from src.infrastructure.composicion.content import crear_data_service
from src.infrastructure.fastapi.app import app
from src.infrastructure.settings.config import config

ORG_ID = f"{config.BASE_URL.rstrip('/')}/#organization"
GEO = crear_data_service().get_geografia()
NOMBRES_MUN: dict[str, str] = GEO["nombres"]["municipios"]
NOMBRES_PROV: dict[str, str] = GEO["nombres"]["provincias"]


def _paginas_geo() -> list[tuple[str, dict[str, str] | None]]:
    """(ruta, datos de la localidad o None para hubs e industrias)."""
    paginas: list[tuple[str, dict[str, str] | None]] = []
    for prov, municipios in GEO["localidades"].items():
        paginas.append((f"/{prov}", None))
        for mun, locs in municipios.items():
            paginas.append((f"/{prov}/{mun}", None))
            for loc, nombre in locs.items():
                datos = {"localidad": nombre, "municipio": NOMBRES_MUN[mun], "provincia": NOMBRES_PROV[prov]}
                paginas.append((f"/{prov}/{mun}/{loc}", datos))
    for industria in crear_data_service().get_industrias().industrias:
        paginas.append((f"/industria/{industria}", None))
    return paginas


PAGINAS = _paginas_geo()


def _nodos(html: str) -> list[dict[str, Any]]:
    nodos: list[dict[str, Any]] = []
    for raw in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        bloque: Any = json.loads(raw)
        grafo: Any = bloque.get("@graph") if isinstance(bloque, dict) else None
        nodos.extend(grafo if isinstance(grafo, list) else [bloque])
    return nodos


def _tipos(nodo: dict[str, Any]) -> list[str]:
    tipo: Any = nodo.get("@type")
    return [str(t) for t in tipo] if isinstance(tipo, list) else [str(tipo)]


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize(("ruta", "localidad"), PAGINAS, ids=[p[0] for p in PAGINAS])
async def test_pagina_geo_sin_negocios_propios(ruta: str, localidad: dict[str, str] | None) -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        r = await ac.get(ruta)
    assert r.status_code == 200
    html = str(r.text)
    nodos = _nodos(html)  # json.loads: el JSON-LD parsea

    # Ningún LocalBusiness ni nodo con dirección propia, salvo la organización (@id único).
    for nodo in nodos:
        if nodo.get("@id") == ORG_ID:
            continue
        assert "LocalBusiness" not in _tipos(nodo), f"{ruta}: LocalBusiness propio"
        assert "address" not in nodo, f"{ruta}: nodo {_tipos(nodo)} con address propio"

    # Toda página geo referencia el @id de la organización.
    assert ORG_ID in html

    if localidad is not None:
        servicios = [n for n in nodos if "Service" in _tipos(n) and "provider" in n]
        assert len(servicios) == 1, f"{ruta}: {len(servicios)} Service"
        servicio = servicios[0]
        assert servicio["provider"] == {"@id": ORG_ID}
        area = servicio["areaServed"]
        assert area["@type"] == "City"
        assert area["name"] == localidad["localidad"]
        assert area["containedInPlace"]["name"] == localidad["municipio"]
        assert area["containedInPlace"]["containedInPlace"]["name"] == localidad["provincia"]
        assert any("BreadcrumbList" in _tipos(n) for n in nodos)


def test_cubre_todas_las_paginas_geo() -> None:
    # 1 provincia + 5 municipios + 10 localidades + 7 industrias
    assert len(PAGINAS) == 23
