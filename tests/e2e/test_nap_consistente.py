"""tests/e2e/test_nap_consistente.py — NAP idéntico en todo el sitio (#118).

La entidad `/#organization` se declara una sola vez con el NAP completo (partials/head.html).
Cualquier otro nodo con el mismo @id (home, /contact) solo agrega propiedades propias:
ninguna propiedad puede tener dos valores distintos, porque Google fusiona los nodos por
@id y un valor contradictorio invalida el dato. El NAP sale de data/config/brand.yaml.
"""

import json
import re
from typing import Any

import pytest
import yaml
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app
from src.infrastructure.settings.config import config

ORG_ID = "https://datamaq.com.ar/#organization"


def _brand() -> dict[str, Any]:
    with open("data/config/brand.yaml", encoding="utf-8") as f:
        datos: dict[str, Any] = yaml.safe_load(f)
    return datos


def _nodos(nodo: Any) -> list[dict[str, Any]]:
    encontrados: list[dict[str, Any]] = []
    if isinstance(nodo, dict):
        encontrados.append(nodo)  # type: ignore[reportUnknownArgumentType]
        for valor in nodo.values():  # type: ignore[reportUnknownVariableType]
            encontrados.extend(_nodos(valor))
    elif isinstance(nodo, list):
        for valor in nodo:  # type: ignore[reportUnknownVariableType]
            encontrados.extend(_nodos(valor))
    return encontrados


def _nodos_org(html: str) -> list[dict[str, Any]]:
    nodos: list[dict[str, Any]] = []
    for bloque in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        nodos.extend(n for n in _nodos(json.loads(bloque)) if n.get("@id") == ORG_ID)
    return nodos


@pytest.mark.asyncio  # type: ignore
async def test_nodos_de_la_organizacion_no_se_contradicen_en_ninguna_pagina() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        locs: list[str] = re.findall(r"<loc>https://datamaq\.com\.ar(.*?)</loc>", (await ac.get("/sitemap.xml")).text)
        for ruta in locs:
            valores: dict[str, Any] = {}
            con_nap = 0
            for nodo in _nodos_org((await ac.get(ruta or "/")).text):
                if "address" in nodo:
                    con_nap += 1
                for clave, valor in nodo.items():
                    if clave in ("@context",):
                        continue
                    if clave in valores:
                        assert valores[clave] == valor, f"{ruta}: {clave} contradictorio: {valores[clave]} != {valor}"
                    valores[clave] = valor
            assert con_nap == 1, f"{ruta}: la dirección se declara {con_nap} veces"


@pytest.mark.asyncio  # type: ignore
async def test_nap_del_json_ld_igual_a_brand_yaml() -> None:
    brand = _brand()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        for ruta in ("/", "/contact", "/guias"):
            org = next(n for n in _nodos_org((await ac.get(ruta)).text) if "address" in n)
            assert org["name"] == brand["brandName"]
            assert org["telephone"] == f"+{config.WHATSAPP_PHONE}"
            assert org["email"] == brand["contactEmail"]
            direccion = {k: v for k, v in org["address"].items() if k != "@type"}
            assert direccion == {k: str(v) for k, v in brand["address"].items()}
            assert org["openingHours"] == brand["openingHours"]
            assert "geo" not in org, "D49: sin coordenadas del domicilio"


@pytest.mark.asyncio  # type: ignore
async def test_telefono_de_llms_igual_al_del_sitio() -> None:
    telefono = config.WHATSAPP_PHONE  # 541156297160
    legible = f"+{telefono[:2]} {telefono[2:4]} {telefono[4:8]} {telefono[8:]}"
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        for archivo in ("/llms.txt", "/llms-full.txt"):
            texto = (await ac.get(archivo)).text
            assert legible in texto, f"{archivo} sin {legible}"
            otros = set(re.findall(r"\+54 ?9? ?11 ?\d{4} ?\d{4}", texto)) - {legible}
            assert not otros, f"{archivo}: otros teléfonos {otros}"


@pytest.mark.asyncio  # type: ignore
async def test_home_declara_la_organizacion_en_un_solo_nodo_con_makes_offer() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        home = _nodos_org((await ac.get("/")).text)
        localidad = _nodos_org((await ac.get("/buenos-aires/escobar/garin")).text)
    completos = [n for n in home if "address" in n]
    assert len(completos) == 1 and [n for n in home if len(n) > 1] == completos
    assert completos[0]["makesOffer"], "el home lista sus servicios en el nodo único"
    assert all("makesOffer" not in n for n in localidad), "makesOffer solo en el home"
