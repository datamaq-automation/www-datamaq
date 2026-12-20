"""tests/e2e/test_landing_factor_potencia.py — Landing de factor de potencia (datamaq-automation/0-datamaq-orquestador#261)."""

import re

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app

BASE = "https://datamaq.com.ar"


@pytest.mark.asyncio
async def test_landing_factor_potencia_200_con_tracking_y_formulario() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url=BASE) as client:
        response = await client.get("/landing/factor-potencia")

    assert response.status_code == 200
    text = response.text
    assert 'data-landing="factor-potencia"' in text
    assert "form_factor_potencia" in text
    assert "generate_lead_industrial" in text
    assert "landing_factor_potencia" in text
    assert "#organization" in text
    assert f"{BASE}/landing/factor-potencia" in text


@pytest.mark.asyncio
async def test_title_y_meta_nombran_factor_potencia_multas_y_distribuidoras() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url=BASE) as client:
        text = (await client.get("/landing/factor-potencia")).text

    title = re.search(r"<title>([^<]*)</title>", text)
    assert title is not None
    assert len(title.group(1)) <= 60, title.group(1)
    assert "factor de potencia" in title.group(1).lower()

    meta = re.search(r"<meta name=['\"]description['\"] content=['\"]([^'\"]*)['\"]", text)
    assert meta is not None
    descripcion = meta.group(1).lower()
    for termino in ("factor de potencia", "multas", "edenor", "edesur"):
        assert termino in descripcion, termino


@pytest.mark.asyncio
async def test_no_cita_normas_retiradas_ni_menciona_derivaciones() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url=BASE) as client:
        text = (await client.get("/landing/factor-potencia")).text

    # Decisión 2026-10-31: se cita la 628/2024, sin cifras; 85/2024 y 544/2024 no van como vigentes.
    assert "628/2024" in text
    assert "85/2024" not in text
    assert "544/2024" not in text
    # Nada de derivaciones ni comisiones en el texto público.
    for palabra in ("derivación", "derivamos", "colega", "comisión", "10 %", "10%"):
        assert palabra.lower() not in text.lower(), palabra


@pytest.mark.asyncio
async def test_sitemap_incluye_la_landing() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url=BASE) as client:
        text = (await client.get("/sitemap.xml")).text

    assert f"<loc>{BASE}/landing/factor-potencia</loc>" in text
