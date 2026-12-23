"""tests/e2e/test_enlaces_internos_261.py — Enlaces internos y datos estructurados de las páginas nuevas (#261)."""

import json
import re
from typing import Any, cast

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app

GUIA_LIMPIEZA = "/guias/limpieza-condensador-aire-acondicionado"
DESTINOS = [
    "/landing/electronica-industrial-grafica-papelera",
    "/landing/factor-potencia",
    "/landing/control-demanda",
    GUIA_LIMPIEZA,
]


async def _html(ruta: str) -> str:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        response = await ac.get(ruta)
    assert response.status_code == 200, ruta
    return response.text


def _nodos(pagina: str) -> list[dict[str, Any]]:
    nodos: list[dict[str, Any]] = []
    for crudo in re.findall(r'<script type="application/ld\+json">(.*?)</script>', pagina, re.DOTALL):
        dato = cast("dict[str, Any]", json.loads(crudo))
        nodos.extend(cast("list[dict[str, Any]]", dato.get("@graph", [dato])))
    return nodos


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize("origen", ["/contact", "/guias", "/industria/grafica", "/industria/papelera"])
async def test_el_pie_enlaza_las_paginas_nuevas(origen: str) -> None:
    pie = (await _html(origen)).split("<footer")[1]
    for destino in DESTINOS:
        assert f'href="{destino}"' in pie, destino


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize("origen", ["/industria/grafica", "/industria/papelera"])
async def test_las_industrias_del_foco_enlazan_desde_el_cuerpo(origen: str) -> None:
    cuerpo = (await _html(origen)).split("<footer")[0]
    for destino in DESTINOS[1:]:
        assert f'href="{destino}"' in cuerpo, destino


@pytest.mark.asyncio  # type: ignore
async def test_la_guia_de_limpieza_declara_service_y_no_usa_distribuidora_ni_tarifa() -> None:
    pagina = await _html(GUIA_LIMPIEZA)

    servicios = [n for n in _nodos(pagina) if n.get("@type") == "Service"]
    assert len(servicios) == 1
    assert "Zona Norte GBA" in servicios[0]["areaServed"]
    assert 'name="equipo"' in pagina and 'name="lugar"' in pagina
    assert 'name="distribuidora"' not in pagina and 'name="tarifa"' not in pagina


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize("ruta", ["/landing/factor-potencia", "/landing/control-demanda"])
async def test_la_organizacion_incluye_caba_donde_la_linea_la_atiende(ruta: str) -> None:
    organizacion = next(n for n in _nodos(await _html(ruta)) if "contactPoint" in n)

    assert {"@type": "AdministrativeArea", "name": "CABA"} in organizacion["areaServed"]
    assert organizacion["contactPoint"]["areaServed"] == "CABA y GBA"
