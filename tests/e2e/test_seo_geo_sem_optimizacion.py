"""tests/e2e/test_seo_geo_sem_optimizacion.py — Validación integral SEO, GEO y SEM (#3).
# SPDX-License-Identifier: AGPL-3.0-or-later
"""

from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app

REPO_ROOT = Path(__file__).resolve().parents[2]

LANDINGS: tuple[str, ...] = (
    "/landing/calidad-energia",
    "/landing/telemetria-industrial",
    "/landing/adquisicion-datos-produccion",
    "/landing/planos-electricos",
    "/landing/montaje-electromecanico-bt",
    "/landing/eficiencia-energetica",
    "/landing/electronica-industrial-grafica-papelera",
)


@pytest.mark.asyncio
@pytest.mark.parametrize("ruta", LANDINGS)
async def test_landings_emiten_evento_sem_y_jsonld_faq(ruta: str) -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        resp = await ac.get(ruta)
    assert resp.status_code == 200
    html = resp.text
    assert 'data-lead-event="generate_lead_industrial"' in html

    bloques = re.findall(r'<script\s+type="application/ld\+json"[^>]*>(.*?)</script>', html, re.S)
    tipos: list[str] = []
    for raw in bloques:
        data: Any = json.loads(raw)
        if isinstance(data, dict):
            if "@type" in data and isinstance(data["@type"], str):
                tipos.append(data["@type"])
            if "@graph" in data and isinstance(data["@graph"], list):
                for nodo in data["@graph"]:
                    if isinstance(nodo, dict) and isinstance(nodo.get("@type"), str):
                        tipos.append(nodo["@type"])
    assert "Service" in tipos
    assert "FAQPage" in tipos


@pytest.mark.asyncio
async def test_terminos_meta_description_en_rango_seo() -> None:
    class _MetaDescParser(HTMLParser):
        def __init__(self) -> None:
            super().__init__()
            self.description = ""

        def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
            if tag == "meta":
                mapping = {k.lower(): (v or "") for k, v in attrs}
                if mapping.get("name", "").lower() == "description":
                    self.description = mapping.get("content", "").strip()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        resp = await ac.get("/terminos-y-condiciones")
    assert resp.status_code == 200
    parser = _MetaDescParser()
    parser.feed(resp.text)
    assert 70 <= len(parser.description) <= 160


def test_attribution_tracker_separa_gclid_gbraid_wbraid() -> None:
    js = (REPO_ROOT / "static/js/modules/AttributionTracker.js").read_text(encoding="utf-8")
    assert "gbraid: gbraid || null" in js
    assert "wbraid: wbraid || null" in js
    assert "gclid: gclid || null" in js


@pytest.mark.asyncio
async def test_llms_txt_sin_enlaces_internos_rotos() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        for nombre in ("static/llms.txt", "static/llms-full.txt"):
            texto = (REPO_ROOT / nombre).read_text(encoding="utf-8")
            urls = sorted(set(re.findall(r"https://datamaq\.com\.ar(/[^)\s\]\">]+)", texto)))
            assert urls
            for ruta in urls:
                resp = await ac.get(ruta, follow_redirects=False)
                assert resp.status_code == 200, f"{nombre} -> {ruta} devolvió {resp.status_code}"
