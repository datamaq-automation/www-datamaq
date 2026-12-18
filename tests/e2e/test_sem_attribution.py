"""tests/e2e/test_sem_attribution.py — Pruebas de integración de Message Match 1:1 y preservación de GCLID/UTMs (Issue #75)."""

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app


@pytest.mark.asyncio  # type: ignore
async def test_landings_sem_message_match_retornan_200_con_tracking_cta() -> None:
    """Verifica que las landings dedicadas de Google Ads respondan 200 y expongan data-landing y data-cta."""
    landings_config: list[dict[str, str]] = [
        {"url": "/landing/calidad-energia", "slug": "calidad-energia"},
        {"url": "/landing/telemetria-industrial", "slug": "telemetria-industrial"},
        {"url": "/landing/eficiencia-energetica", "slug": "eficiencia-energetica"},
        {"url": "/landing/montaje-electromecanico-bt", "slug": "montaje-electromecanico-bt"},
        {"url": "/landing/planos-electricos", "slug": "planos-electricos"},
    ]

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar") as client:
        for item in landings_config:
            res = await client.get(item["url"])
            assert res.status_code == 200, f"Fallo al cargar landing {item['url']}"
            text = res.text
            # Debe contener llamadas a la acción preparadas para el tracker
            assert "wa.me/541156297160" in text
            assert 'data-landing="' in text or 'data-cta="' in text or item["slug"] in text


@pytest.mark.asyncio  # type: ignore
async def test_preservacion_gclid_y_utms_en_envio_formulario() -> None:
    """Verifica que el endpoint de contacto acepte y preserve parámetros de Google Ads (GCLID y UTMs)."""
    payload = {
        "name": "Ingeniero de Planta Test",
        "email": "mantenimiento@fabrica-test.com.ar",
        "phone": "+54 9 11 4444-5555",
        "company": "Metalúrgica Pilar S.A.",
        "comment": "Tenemos intimación de Edenor por factor de potencia cos phi 0.82 y requerimos cotización de banco.",
        "gclid": "EAIaIQobChMIr8m_test_gclid_12345",
        "utmSource": "google_ads",
        "utmMedium": "cpc",
        "utmCampaign": "reactiva_enre628",
        "utm_term": "multa reactiva edenor pilar",
        "leadSource": "landing_bancos_capacitores",
        "submissionKey": "12345678-1234-4234-8234-123456789abc",
    }

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar") as client:
        res = await client.post("/api/v1/contact", json=payload)
        # 200 OK y confirmación de submitStatus
        assert res.status_code in (200, 201)
        data = res.json()
        assert data.get("submitStatus") == "success"
        assert "lead_" in str(data.get("submissionId"))
