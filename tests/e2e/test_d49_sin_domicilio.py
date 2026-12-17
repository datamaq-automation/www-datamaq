"""tests/e2e/test_d49_sin_domicilio.py — el sitio no publica el domicilio del dueño (D49).

DataMaq es un negocio de área de servicio: su base operativa es el domicilio personal
del dueño. No se publican calle, código postal ni coordenadas en ninguna página, en el
JSON-LD ni en llms*.txt; solo la localidad (Garín) y la región, más areaServed.
"""

import re

import pytest
import yaml
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app

_PROHIBIDO = re.compile(r"Centenario|2795|streetAddress|postalCode|GeoCoordinates|-34\.428|-58\.741", re.I)


def test_brand_yaml_sin_calle_cp_ni_coordenadas() -> None:
    with open("data/config/brand.yaml", encoding="utf-8") as f:
        brand = yaml.safe_load(f)
    assert set(brand["address"]) == {"addressLocality", "addressRegion", "addressCountry"}
    assert "geo" not in brand


@pytest.mark.asyncio  # type: ignore
async def test_ninguna_pagina_ni_llms_publica_el_domicilio() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        locs: list[str] = re.findall(r"<loc>https://datamaq\.com\.ar(.*?)</loc>", (await ac.get("/sitemap.xml")).text)
        rutas = [loc or "/" for loc in locs] + [
            "/llms.txt",
            "/llms-full.txt",
            "/robots.txt",
            "/.well-known/security.txt",
        ]
        for ruta in rutas:
            texto = (await ac.get(ruta)).text
            hallado = _PROHIBIDO.search(texto)
            assert hallado is None, f"{ruta}: publica {hallado.group(0) if hallado else ''}"


@pytest.mark.asyncio  # type: ignore
async def test_la_organizacion_es_de_area_de_servicio() -> None:
    import json

    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        html = (await ac.get("/")).text
    for bloque in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        datos = json.loads(bloque)
        for nodo in datos.get("@graph", [datos]):
            if "address" in nodo:
                assert nodo["address"]["addressLocality"] == "Garín"
                assert nodo["areaServed"], "área de servicio declarada"
