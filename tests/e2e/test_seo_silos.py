"""tests/e2e/test_seo_silos.py — Verificaciones de Silo SEO, ENRE 303/2025 y E-E-A-T (Issue #72)"""

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app


@pytest.mark.asyncio  # type: ignore
async def test_guias_detail_contiene_silo_seo_landings() -> None:
    """Verifica que el detalle de una guía técnica enlace a las landings comerciales de servicio."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar") as client:
        # Obtenemos el listado o una guía concreta conocida
        res = await client.get("/guias/armonicos-variadores-frecuencia-diagnostico")
        assert res.status_code == 200
        text = res.text
        # Enlaces de Silo SEO a landings de conversión
        assert "/landing/bancos-capacitores" not in text
        assert "/landing/calidad-energia" in text
        assert "/landing/telemetria-industrial" in text
        assert "/landing/montaje-electromecanico-bt" in text
        assert "Servicios Técnicos de Planta en Zona Norte GBA" in text


@pytest.mark.asyncio  # type: ignore
async def test_casos_detail_contiene_silo_seo_landings() -> None:
    """Verifica que el detalle de un caso de éxito enlace a las landings comerciales de servicio."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar") as client:
        res = await client.get("/casos/cooperativa-empaques-eficiencia-vision-40")
        assert res.status_code == 200
        text = res.text
        assert "/landing/bancos-capacitores" not in text
        assert "/landing/calidad-energia" in text
        assert "/landing/telemetria-industrial" in text
        assert "/landing/montaje-electromecanico-bt" in text


@pytest.mark.asyncio  # type: ignore
async def test_localidad_incorpora_enre_303_2025() -> None:
    """Verifica que las páginas de localidad incorporen la Res. ENRE 303/2025 en sus metadatos y hero."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar") as client:
        res = await client.get("/buenos-aires/escobar/garin")
        assert res.status_code == 200
        text = res.text
        assert "Res. ENRE 303/2025" in text
        assert "Res. ENRE 628/2024" not in text


@pytest.mark.asyncio  # type: ignore
async def test_schema_person_eeat_knows_about() -> None:
    """Verifica que el Schema Person del fundador incluya campos de autoridad técnica (E-E-A-T)."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar") as client:
        res = await client.get("/")
        assert res.status_code == 200
        text = res.text
        assert '"@type": "Person"' in text
        assert "Calidad de Energía y Armónicos IEEE 519" in text
        assert "Optimización de Potencia Contratada (Res. ENRE 303/2025)" in text
