"""tests/e2e/test_guia_formulario.py — Formulario de consulta en la guía de potencia contratada (#261)."""

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app

SLUG = "guia-calculo-potencia-contratada-t2-t3"


async def _html(ruta: str) -> str:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.get(ruta)
    assert response.status_code == 200
    return response.text


@pytest.mark.asyncio  # type: ignore
async def test_guia_de_potencia_muestra_el_formulario() -> None:
    html = await _html(f"/guias/{SLUG}")

    assert f'data-lead-source="guia_{SLUG}"' in html
    assert 'data-lead-event="generate_lead_guia"' in html
    for campo in ("nombre", "telefono", "empresa", "distribuidora", "tarifa", "comentario"):
        assert f'name="{campo}"' in html
    for opcion in ("EDELAP", "T3 BT", "T3 MT"):
        assert f'<option value="{opcion}">' in html
    assert 'name="maquinas"' not in html
    assert html.index('href="#consulta"') < html.index('id="consulta"')
    assert "/landing/calidad-energia" not in html.split("<article")[1].split("</aside>")[0]
    assert "/landing/telemetria-industrial" not in html.split("<article")[1].split("</aside>")[0]


@pytest.mark.asyncio  # type: ignore
async def test_guia_sin_formulario_conserva_los_enlaces_de_servicios() -> None:
    html = await _html("/guias/armonicos-variadores-frecuencia-diagnostico")

    assert 'id="consulta"' not in html
    assert "Servicios Técnicos de Planta" in html
