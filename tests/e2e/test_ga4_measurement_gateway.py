"""tests/e2e/test_ga4_measurement_gateway.py"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.infrastructure.gateways.ga4_measurement_gateway import GA4MeasurementGateway


@pytest.mark.asyncio
async def test_ga4_measurement_gateway_notify_lead_success():
    gateway = GA4MeasurementGateway(measurement_id="G-TEST123", api_secret="SECRET123")
    lead_data = {
        "cookie_consent": "accepted",
        "name": "Juan Perez",
        "email": "juan@test.com",
        "lead_source": "landing_calidad_energia",
        "traffic_source": "google_ads",
        "utm_campaign": "calidad-energia",
        "gclid": "gclid_test_123",
        "page_location": "https://datamaq.com.ar/landing/calidad-energia",
    }

    mock_response = MagicMock()
    mock_response.status_code = 204
    mock_response.text = ""

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response
        result = await gateway.notify_lead(lead_data)
        assert result["status"] == "sent"
        assert result["channel"] == "ga4_measurement_protocol"
        assert mock_post.called
        sent_payload = mock_post.call_args.kwargs["json"]
        assert sent_payload["events"][0]["name"] == "generate_lead_server"
        assert sent_payload["events"][0]["params"]["tracking_source"] == "server_side_backup"


@pytest.mark.asyncio
async def test_ga4_measurement_gateway_notify_lead_failure():
    gateway = GA4MeasurementGateway(measurement_id="G-TEST123", api_secret="SECRET123")
    lead_data = {"name": "Juan Perez", "cookie_consent": "accepted"}

    mock_response = MagicMock()
    mock_response.status_code = 400
    mock_response.text = "Bad Request"

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response
        result = await gateway.notify_lead(lead_data)
        assert result["status"] == "failed"


@pytest.mark.asyncio
async def test_ga4_measurement_gateway_network_error():
    gateway = GA4MeasurementGateway(measurement_id="G-TEST123", api_secret="SECRET123")
    lead_data = {"name": "Juan Perez", "cookie_consent": "accepted"}

    with patch("httpx.AsyncClient.post", side_effect=Exception("Connection refused")):
        result = await gateway.notify_lead(lead_data)
        assert result["status"] == "error"
        assert "Connection refused" in result["error"]


@pytest.mark.asyncio
async def test_ga4_measurement_gateway_notify_whatsapp_click():
    gateway = GA4MeasurementGateway(measurement_id="G-TEST123", api_secret="SECRET123")
    click_data = {
        "cookie_consent": "accepted",
        "element": "Hero CTA",
        "page_location": "https://datamaq.com.ar/landing/calidad-energia",
        "utm_campaign": "calidad-energia",
    }

    mock_response = MagicMock()
    mock_response.status_code = 204

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response
        result = await gateway.notify_whatsapp_click(click_data)
        assert result["status"] == "sent"
        sent_payload = mock_post.call_args.kwargs["json"]
        assert sent_payload["events"][0]["name"] == "whatsapp_click_server"
        assert sent_payload["events"][0]["params"]["tracking_source"] == "server_side_backup"


@pytest.mark.asyncio
@pytest.mark.parametrize("consentimiento", [None, "", "rejected", "pending", "ACCEPTED"])  # type: ignore
@pytest.mark.parametrize("metodo", ["notify_lead", "notify_whatsapp_click"])  # type: ignore
async def test_sin_consentimiento_explicito_no_se_envia_nada(metodo: str, consentimiento: str | None) -> None:
    gateway = GA4MeasurementGateway(measurement_id="G-TEST123", api_secret="SECRET123")
    datos: dict[str, str | None] = {"page_location": "https://datamaq.com.ar/", "cookie_consent": consentimiento}

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        result = await getattr(gateway, metodo)(datos)
        assert result["status"] == "skipped"
        assert result["reason"] == "sin_consentimiento"
        mock_post.assert_not_called()


@pytest.mark.asyncio
async def test_sin_la_clave_de_consentimiento_no_se_envia() -> None:
    gateway = GA4MeasurementGateway(measurement_id="G-TEST123", api_secret="SECRET123")
    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        assert (await gateway.notify_lead({"name": "Juan Perez"}))["status"] == "skipped"
        mock_post.assert_not_called()
