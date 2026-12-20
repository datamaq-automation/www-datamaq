"""tests/e2e/test_jsonld_por_tipo.py — propiedades requeridas y recomendadas por Google, por tipo (#117).

Recorre las 53 URLs del sitemap, junta los nodos JSON-LD por @type y valida cada tipo
contra la documentación de datos estructurados de Google Search Central:
- FAQPage: mainEntity con Question (name) y acceptedAnswer.text.
- BreadcrumbList: itemListElement con position, name e item.
- Organization: name, url y logo; la entidad completa trae address y telephone.
- Service: name, description y provider que referencia a la organización.
- Course: name, description, provider, offers.category y hasCourseInstance con courseMode
  y courseWorkload o courseSchedule.
- TechArticle: headline, image, datePublished, dateModified >= datePublished, author.name
  y publisher con name y logo.
También exige que ningún nodo mezcle Service con un subtipo de LocalBusiness.
"""

import json
import re
from collections import defaultdict
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app
from src.infrastructure.fastapi.dependencies import get_cursos_service

ORG_ID = "https://datamaq.com.ar/#organization"
NodosPorTipo = dict[str, list[tuple[str, dict[str, Any]]]]


def _recorrer(nodo: Any, ruta: str, salida: NodosPorTipo) -> None:
    if isinstance(nodo, dict):
        tipo = nodo.get("@type")  # type: ignore[reportUnknownMemberType]
        for t in tipo if isinstance(tipo, list) else [tipo]:  # type: ignore[reportUnknownVariableType]
            if isinstance(t, str):
                salida[t].append((ruta, nodo))  # type: ignore[reportUnknownArgumentType]
        for valor in nodo.values():  # type: ignore[reportUnknownVariableType]
            _recorrer(valor, ruta, salida)
    elif isinstance(nodo, list):
        for valor in nodo:  # type: ignore[reportUnknownVariableType]
            _recorrer(valor, ruta, salida)


_cache: NodosPorTipo = {}


async def _nodos() -> NodosPorTipo:
    if _cache:
        return _cache
    salida: NodosPorTipo = defaultdict(list)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        locs: list[str] = re.findall(r"<loc>https://datamaq\.com\.ar(.*?)</loc>", (await ac.get("/sitemap.xml")).text)
        for loc in locs:
            ruta = loc or "/"
            html = (await ac.get(ruta)).text
            for bloque in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
                _recorrer(json.loads(bloque), ruta, salida)
    _cache.update(salida)
    return _cache


@pytest.mark.asyncio  # type: ignore
async def test_faqpage() -> None:
    faqs = (await _nodos())["FAQPage"]
    assert faqs
    for ruta, faq in faqs:
        preguntas = faq["mainEntity"]
        assert preguntas, ruta
        for q in preguntas:
            assert q["@type"] == "Question" and q["name"].strip(), ruta
            assert q["acceptedAnswer"]["@type"] == "Answer" and q["acceptedAnswer"]["text"].strip(), ruta


@pytest.mark.asyncio  # type: ignore
async def test_breadcrumblist() -> None:
    for ruta, bl in (await _nodos())["BreadcrumbList"]:
        items = bl["itemListElement"]
        assert len(items) >= 2, ruta
        for i, item in enumerate(items, start=1):
            assert item["position"] == i and item["name"] and item["item"].startswith("https://"), ruta


@pytest.mark.asyncio  # type: ignore
async def test_organization() -> None:
    orgs = (await _nodos())["Organization"]
    completas = [(r, o) for r, o in orgs if "address" in o]
    assert {r for r, _ in completas} == {r for r, _ in orgs}, "cada página declara la entidad completa una vez"
    for ruta, org in completas:
        assert org["@id"] == ORG_ID, ruta
        for prop in ("name", "url", "logo", "telephone", "email"):
            assert org.get(prop), f"{ruta}: Organization sin {prop}"
        assert org["address"]["addressLocality"] and org["address"]["addressCountry"], ruta
        assert "streetAddress" not in org["address"], f"{ruta}: D49, sin calle"


@pytest.mark.asyncio  # type: ignore
async def test_service() -> None:
    servicios = (await _nodos())["Service"]
    con_provider = [(r, s) for r, s in servicios if "provider" in s]
    assert len(con_provider) >= 6 + 10, "6 landings y 10 localidades declaran un Service con provider"
    for ruta, s in servicios:
        assert s.get("name") and s.get("description"), f"{ruta}: Service sin name o description"
        assert "ElectricalContractor" not in (s["@type"] if isinstance(s["@type"], list) else [s["@type"]]), ruta
    for ruta, s in con_provider:
        assert s["provider"].get("@id") == ORG_ID, f"{ruta}: provider no referencia a la organización"


@pytest.mark.asyncio  # type: ignore
async def test_course() -> None:
    cursos = (await _nodos())["Course"]
    assert cursos
    for ruta, c in cursos:
        for prop in ("name", "description", "provider", "offers", "hasCourseInstance"):
            assert c.get(prop), f"{ruta}: Course sin {prop}"
        ofertas = c["offers"] if isinstance(c["offers"], list) else [c["offers"]]
        assert all(o.get("category") for o in ofertas), ruta
        instancias = c["hasCourseInstance"] if isinstance(c["hasCourseInstance"], list) else [c["hasCourseInstance"]]
        for inst in instancias:
            assert inst.get("courseMode"), ruta
            assert inst.get("courseWorkload") or inst.get("courseSchedule"), ruta


@pytest.mark.asyncio  # type: ignore
async def test_techarticle() -> None:
    articulos = (await _nodos())["TechArticle"]
    datos = get_cursos_service()
    assert len(articulos) == len(datos.get_guias()) + len(datos.get_casos()), "un TechArticle por guía y por caso"
    for ruta, a in articulos:
        for prop in ("headline", "image", "datePublished", "dateModified"):
            assert a.get(prop), f"{ruta}: TechArticle sin {prop}"
        assert a["dateModified"] >= a["datePublished"], ruta
        assert a["author"].get("name"), f"{ruta}: author sin name"
        assert a["publisher"].get("name") and a["publisher"].get("logo"), ruta
        assert "&lt;" not in a["headline"] and "&amp;" not in a["headline"], ruta
