"""tests/e2e/test_guia_limpieza_condensador.py — Guía de limpieza de condensadores de aire acondicionado (#261)."""

import re
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app

BASE = "https://datamaq.com.ar"
SLUG = "limpieza-condensador-aire-acondicionado"
RUTA_GUIA = Path(__file__).resolve().parent.parent.parent / "data" / "core" / "guias" / SLUG / "guia.yaml"


@pytest.mark.asyncio  # type: ignore
async def test_guia_200_con_formulario_propio_y_techarticle() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url=BASE) as client:
        response = await client.get(f"/guias/{SLUG}")

    assert response.status_code == 200
    text = response.text
    assert "<form" in text
    assert f"form_guia_{SLUG}" in text
    assert "generate_lead_guia" in text
    assert "TechArticle" in text
    assert "Zona Norte GBA" in text  # localidad por defecto del formulario


@pytest.mark.asyncio  # type: ignore
async def test_title_y_meta_con_los_terminos_pedidos() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url=BASE) as client:
        text = (await client.get(f"/guias/{SLUG}")).text

    title = re.search(r"<title>([^<]*)</title>", text)
    assert title is not None
    assert len(title.group(1)) <= 60, title.group(1)

    meta = re.search(r"<meta name=['\"]description['\"] content=['\"]([^'\"]*)['\"]", text)
    assert meta is not None
    descripcion = meta.group(1).lower()
    for termino in ("limpieza", "condensador", "aire acondicionado", "gba norte"):
        assert termino in descripcion, termino


@pytest.mark.asyncio  # type: ignore
async def test_aclara_que_condensador_no_es_un_capacitor() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url=BASE) as client:
        text = (await client.get(f"/guias/{SLUG}")).text

    assert "no tiene nada que ver con el capacitor" in text.lower()


def test_la_guia_no_tiene_cifras_de_porcentaje() -> None:
    assert "%" not in RUTA_GUIA.read_text(encoding="utf-8")


@pytest.mark.asyncio  # type: ignore
async def test_sitemap_llms_y_llms_full_la_incluyen() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url=BASE) as client:
        sitemap = (await client.get("/sitemap.xml")).text
        llms = (await client.get("/llms.txt")).text
        llms_full = (await client.get("/llms-full.txt")).text

    assert f"<loc>{BASE}/guias/{SLUG}</loc>" in sitemap
    assert f"{BASE}/guias/{SLUG}" in llms
    assert f"{BASE}/guias/{SLUG}" in llms_full
