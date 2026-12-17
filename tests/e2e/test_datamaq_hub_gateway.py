"""tests/e2e/test_datamaq_hub_gateway.py"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.infrastructure.gateways.datamaq_hub_gateway import DatamaqHubGateway


@pytest.mark.asyncio
async def test_datamaq_hub_gateway_notify_lead_success():
    gateway = DatamaqHubGateway(hub_url="https://hub.datamaq.com.ar", api_key="test-api-key-placeholder")
    lead_data = {
        "name": "Maria Lopez",
        "email": "maria@empresa.com",
        "phone": "+54 11 1234-5678",
        "company": "Industrias Metalicas",
        "comment": "Consulta por retrofit IoT",
        "traffic_source": "google_ads",
        "utm_campaign": "retrofit-iot",
    }

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.text = '{"status":"ok"}'

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response
        result = await gateway.notify_lead(lead_data)
        assert result["status"] == "sent"
        assert result["channel"] == "datamaq_hub"
        assert mock_post.called
        # Verificar que se envió el header de API key
        args, kwargs = mock_post.call_args
        assert kwargs["headers"]["X-Api-Key"] == "test-api-key-placeholder"


@pytest.mark.asyncio
async def test_datamaq_hub_gateway_notify_lead_failure():
    gateway = DatamaqHubGateway(hub_url="https://hub.datamaq.com.ar")
    lead_data = {"name": "Maria Lopez"}

    mock_response = MagicMock()
    mock_response.status_code = 500
    mock_response.text = "Internal Server Error"

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response
        result = await gateway.notify_lead(lead_data)
        assert result["status"] == "failed"


@pytest.mark.asyncio
async def test_datamaq_hub_gateway_network_error():
    gateway = DatamaqHubGateway(hub_url="https://hub.datamaq.com.ar")
    lead_data = {"name": "Maria Lopez"}

    with patch("httpx.AsyncClient.post", side_effect=Exception("Timeout connecting to hub")):
        result = await gateway.notify_lead(lead_data)
        assert result["status"] == "error"
        assert "Timeout connecting to hub" in result["error"]


@pytest.mark.asyncio
async def test_datamaq_hub_gateway_envia_las_claves_en_espanol_del_dto_del_hub():
    """El hub valida con `IngestLeadDTO`, cuyos campos están en español.

    Con las claves en inglés el hub respondía 422 y descartaba el lead en silencio,
    de modo que nunca se creaba ni el contacto en Roundcube ni el evento de seguimiento.
    """
    gateway = DatamaqHubGateway(hub_url="https://hub.datamaq.com.ar")
    lead_data = {
        "name": "Maria Lopez",
        "email": "maria@empresa.com",
        "phone": "+54 11 1234-5678",
        "company": "Industrias Metalicas",
        "comment": "Consulta por retrofit IoT",
        "traffic_source": "🎯 Google Ads (SEM)",
        "lead_source": "web_form",
        "utm_campaign": "retrofit-iot",
    }

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.text = '{"status":"ok"}'

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response
        await gateway.notify_lead(lead_data)
        payload = mock_post.call_args[1]["json"]

    assert payload == {
        "nombre": "Maria Lopez",
        "email": "maria@empresa.com",
        "telefono": "+54 11 1234-5678",
        "empresa": "Industrias Metalicas",
        "mensaje": "Consulta por retrofit IoT",
        "fuente": "🎯 Google Ads (SEM)",
        "utm_campaign": "retrofit-iot",
    }
    # Ninguna clave en inglés debe filtrarse: son las que producían el 422.
    assert not {"name", "phone", "company", "comment", "traffic_source", "metadata"} & payload.keys()


@pytest.mark.asyncio
async def test_datamaq_hub_gateway_omite_lead_sin_nombre_valido():
    """`IngestLeadDTO.nombre` exige min_length=2: sin eso el POST es un 422 asegurado."""
    gateway = DatamaqHubGateway(hub_url="https://hub.datamaq.com.ar")

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        result = await gateway.notify_lead({"name": "A", "email": "a@b.com"})
        assert result["status"] == "skipped"
        assert result["reason"] == "nombre_invalido"
        mock_post.assert_not_called()


@pytest.mark.asyncio
async def test_datamaq_hub_gateway_usa_lead_source_si_no_hay_traffic_source():
    gateway = DatamaqHubGateway(hub_url="https://hub.datamaq.com.ar")
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.text = "{}"

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response
        await gateway.notify_lead({"name": "Maria Lopez", "lead_source": "landing_energia"})
        assert mock_post.call_args[1]["json"]["fuente"] == "landing_energia"
