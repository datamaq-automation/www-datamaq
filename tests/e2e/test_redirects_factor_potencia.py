"""tests/e2e/test_redirects_factor_potencia.py

Las URLs de factor de potencia retiradas en el pivote redirigen (301) a la landing vigente
en vez de responder 410: así se conservan enlaces y señal. /normativas sigue en 410.
Decisión 2026-12-20 (repo padre): la línea de energía se reactivó.
"""

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app

DESTINO = "/landing/factor-potencia"

RUTAS_CON_301 = (
    "/bancos-capacitores",
    "/landing/bancos-capacitores",
    "/landing/bancos-capacitores.html",
    "/guias/enre-544-2024-evitar-cortes-cos-phi",
    "/guias/enre-544-2024-evitar-cortes-cos-phi.html",
    "/guias/factor-potencia-normativa-edenor-edesur",
    "/guias/factor-potencia-normativa-edenor-edesur.html",
    "/guias/leer-factura-edenor-t3-recargos-reactivo",
    "/guias/leer-factura-edenor-t3-recargos-reactivo.html",
)


@pytest.mark.asyncio
@pytest.mark.parametrize("ruta", RUTAS_CON_301)
async def test_url_retirada_de_factor_potencia_redirige_301_a_la_landing(ruta: str) -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar", follow_redirects=False) as client:
        response = await client.get(ruta)

    assert response.status_code == 301, f"{ruta}: se esperaba 301, fue {response.status_code}"
    assert response.headers["location"] == DESTINO, f"{ruta}: destino {response.headers.get('location')}"


@pytest.mark.asyncio
async def test_normativas_sigue_en_410() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar", follow_redirects=False) as client:
        response = await client.get("/normativas")

    assert response.status_code == 410
