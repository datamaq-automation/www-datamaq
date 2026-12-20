"""tests/e2e/test_guias_routes.py"""

import pytest
from httpx import ASGITransport, AsyncClient

from src.application.content.data_service import DataService
from src.infrastructure.fastapi.app import app


@pytest.mark.asyncio  # type: ignore
async def test_guias_list_endpoint_returns_200() -> None:
    """Verifica que el listado /guias retorne 200 OK y liste las guías técnicas."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/guias")

    assert response.status_code == 200
    text = response.text
    assert "Guías de Ingeniería de Datos y Eficiencia Energética" in text
    assert "Optimización de Potencia Contratada" in text
    assert "Retrofit IoT Industrial" in text
    assert "Armónicos en plantas con variadores de frecuencia" in text


@pytest.mark.asyncio  # type: ignore
async def test_guia_detail_endpoint_returns_200() -> None:
    """Verifica que la página de detalle /guias/{slug} y /{slug}.html retorne 200 OK."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response1 = await ac.get("/guias/armonicos-variadores-frecuencia-diagnostico")
        assert response1.status_code == 200
        assert "Armónicos en plantas con variadores de frecuencia" in response1.text
        assert "IEEE 519" in response1.text
        assert "TechArticle" in response1.text

        response2 = await ac.get("/guias/guia-calculo-potencia-contratada-t2-t3")
        assert response2.status_code == 200
        assert "Optimización de Potencia Contratada" in response2.text

        response3 = await ac.get("/guias/como-digitalizar-maquinas-modbus-gateway-iot")
        assert response3.status_code == 200
        assert "Retrofit IoT Industrial" in response3.text


@pytest.mark.asyncio  # type: ignore
async def test_guias_factor_potencia_retiradas_responden_410() -> None:
    """Verifica que las guías y rutas legacy de factor de potencia respondan 410 Gone."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test", follow_redirects=False) as ac:
        for ruta in (
            "/guias/factor-potencia-normativa-edenor-edesur",
            "/guias/leer-factura-edenor-t3-recargos-reactivo",
            "/guias/enre-544-2024-evitar-cortes-cos-phi",
            "/normativas",
        ):
            resp = await ac.get(ruta)
            assert resp.status_code == 410, f"Se esperaba 410 en {ruta}, fue {resp.status_code}"


@pytest.mark.asyncio  # type: ignore
async def test_guia_not_found_returns_404() -> None:
    """Verifica que una guía inexistente retorne 404."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/guias/guia-inexistente-12345")
        assert response.status_code == 404


def test_data_service_guias() -> None:
    """Verifica que DataService cargue y parse correctamente las guías."""
    service = DataService()
    guias = service.get_guias()
    assert len(guias) >= 3

    slugs = [g.slug for g in guias]
    assert "factor-potencia-normativa-edenor-edesur" not in slugs
    assert "leer-factura-edenor-t3-recargos-reactivo" not in slugs
    assert "guia-calculo-potencia-contratada-t2-t3" in slugs
    assert "como-digitalizar-maquinas-modbus-gateway-iot" in slugs

    guia_armonicos = service.get_guia_por_slug("armonicos-variadores-frecuencia-diagnostico")
    assert guia_armonicos is not None
    assert guia_armonicos.category == "Calidad de Red & Potencia"
    assert guia_armonicos.content is not None
    assert "IEEE 519" in guia_armonicos.content


@pytest.mark.asyncio  # type: ignore
async def test_sitemap_includes_new_guia_slug() -> None:
    """Verifica que el sitemap.xml incluya las guías vigentes y excluya las retiradas."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar") as ac:
        response = await ac.get("/sitemap.xml")
        assert response.status_code == 200
        text = response.text
        assert "/guias/armonicos-variadores-frecuencia-diagnostico" in text
        assert "/guias/factor-potencia-normativa-edenor-edesur" not in text
        assert "/guias/enre-544-2024-evitar-cortes-cos-phi" not in text
