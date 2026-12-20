"""tests/e2e/test_landing_control_demanda.py — Landing de control de demanda y potencia contratada (#261)."""

import re

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app

BASE = "https://datamaq.com.ar"


@pytest.mark.asyncio
async def test_landing_control_demanda_200_con_tracking_y_formulario() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url=BASE) as client:
        response = await client.get("/landing/control-demanda")

    assert response.status_code == 200
    text = response.text
    assert 'data-landing="control-demanda"' in text
    assert "form_control_demanda" in text
    assert "generate_lead_industrial" in text
    assert "landing_control_demanda" in text
    assert "#organization" in text
    assert f"{BASE}/landing/control-demanda" in text


@pytest.mark.asyncio
async def test_title_y_meta_nombran_potencia_contratada_y_distribuidoras() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url=BASE) as client:
        text = (await client.get("/landing/control-demanda")).text

    title = re.search(r"<title>([^<]*)</title>", text)
    assert title is not None
    assert len(title.group(1)) <= 60, title.group(1)

    meta = re.search(r"<meta name=['\"]description['\"] content=['\"]([^'\"]*)['\"]", text)
    assert meta is not None
    descripcion = meta.group(1).lower()
    for termino in ("potencia contratada", "control de demanda", "edenor", "edesur"):
        assert termino in descripcion, termino


@pytest.mark.asyncio
async def test_guia_de_control_de_cargas_tiene_formulario_propio() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url=BASE) as client:
        response = await client.get("/guias/control-automatico-cargas-no-criticas-picos-demanda")

    assert response.status_code == 200
    assert "<form" in response.text
    assert "form_guia_control-automatico-cargas-no-criticas-picos-demanda" in response.text


@pytest.mark.asyncio
async def test_sitemap_incluye_la_landing() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url=BASE) as client:
        text = (await client.get("/sitemap.xml")).text

    assert f"<loc>{BASE}/landing/control-demanda</loc>" in text
