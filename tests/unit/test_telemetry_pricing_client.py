# tests/unit/test_telemetry_pricing_client.py
"""Tests unitarios para TelemetryPricingGateway y la delegación en PricingService (D23)."""

import runpy
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import httpx
import pytest

from src.adapters.content.gateways.telemetry_pricing_gateway import TelemetryPricingGateway
from src.application.content.dtos.pricing_dto import PresupuestoCalculadoDTO
from src.application.content.use_cases.pricing_service import PricingService
from src.infrastructure.composicion.pricing import crear_pricing_service
from src.infrastructure.settings import config


def test_gateway_exitoso():
    """Valida mapeo correcto cuando telemetría responde 200 OK."""
    fake_response = MagicMock()
    fake_response.status_code = 200
    fake_response.json.return_value = {
        "zona_nombre": "Zona Norte (Panamericana)",
        "cp_destino": "1619",
        "subitems": [
            {
                "codigo": "b",
                "nombre": "Montaje en riel DIN",
                "descripcion": "Instalación",
                "tarifa_ars": 180000.0,
                "seleccionado": True,
            }
        ],
        "subtotal_mano_obra_ars": 180000.0,
        "viaticos_ars": 45000.0,
        "subtotal_bruto_ars": 225000.0,
        "descuentos_aplicados": [],
        "total_descuentos_ars": 0.0,
        "diagnostico_previo_bonificado_ars": 55000.0,
        "total_neto_ars": 170000.0,
        "ahorro_total_ars": 55000.0,
        "resumen_whatsapp": "Resumen WA Test",
        "resumen_texto_formal": "Resumen Formal Test",
        "enlace_whatsapp": "https://wa.me/?text=test",
    }

    with patch("httpx.Client.post", return_value=fake_response):
        gateway = TelemetryPricingGateway(base_url="http://fake-telemetry:8885")
        result = gateway.calcular_presupuesto_obra(cp="1619", aplico_diagnostico_previo=True)

        assert isinstance(result, PresupuestoCalculadoDTO)
        assert result.zona_nombre == "Zona Norte (Panamericana)"
        assert result.total_neto_ars == 170000.0
        assert len(result.subitems) == 1


def test_gateway_falla_red_devuelve_none():
    """Valida que ante fallo de red o timeout devuelva None sin lanzar excepción."""
    with patch("httpx.Client.post", side_effect=httpx.ConnectError("Connection refused")):
        gateway = TelemetryPricingGateway(base_url="http://servidor-caido:8885")
        result = gateway.calcular_presupuesto_obra(cp="1619")
        assert result is None


def test_pricing_service_delegacion_y_fallback():
    """Valida delegación al gateway y fallback transparente ante error."""
    mock_gateway = MagicMock()
    mock_resultado = PresupuestoCalculadoDTO(
        zona_nombre="Zona Remota Delegada",
        subtotal_mano_obra_ars=100.0,
        viaticos_ars=50.0,
        subtotal_bruto_ars=150.0,
        total_descuentos_ars=0.0,
        diagnostico_previo_bonificado_ars=0.0,
        total_neto_ars=150.0,
        ahorro_total_ars=0.0,
        resumen_whatsapp="wa",
        resumen_texto_formal="formal",
    )

    # 1. Gateway responde exitosamente
    mock_gateway.calcular_presupuesto_obra.return_value = mock_resultado
    service = PricingService(telemetry_gateway=mock_gateway)
    res = service.calcular_presupuesto_obra(cp="1619")
    assert res.zona_nombre == "Zona Remota Delegada"

    # 2. Gateway falla (devuelve None) -> activa fallback local
    mock_gateway.calcular_presupuesto_obra.return_value = None
    res_fallback = service.calcular_presupuesto_obra(cp="1619")
    assert res_fallback.zona_nombre != "Zona Remota Delegada"
    assert res_fallback.total_neto_ars > 0


def _token_cargado(monkeypatch: pytest.MonkeyPatch, valor: str | None) -> object:
    """Evalúa config.py en un espacio de nombres aparte, sin leer el .env local."""
    if valor is None:
        monkeypatch.delenv("DATAMAQ_INTERNAL_SERVICE_TOKEN", raising=False)
    else:
        monkeypatch.setenv("DATAMAQ_INTERNAL_SERVICE_TOKEN", valor)
    with patch("dotenv.load_dotenv"):
        return runpy.run_path(str(Path(config.__file__)))["DATAMAQ_INTERNAL_SERVICE_TOKEN"]


@pytest.mark.parametrize("valor", [None, "", "   "])
def test_sin_variable_no_hay_token_por_defecto(monkeypatch: pytest.MonkeyPatch, valor: str | None) -> None:
    assert _token_cargado(monkeypatch, valor) is None


@pytest.mark.parametrize(("token", "esperado"), [(None, None), ("secreto-de-prueba", "secreto-de-prueba")])
def test_gateway_envia_credencial_solo_si_hay_token(token: str | None, esperado: str | None) -> None:
    respuesta = MagicMock()
    respuesta.status_code = 401
    with patch("httpx.Client.post", return_value=respuesta) as post:
        gateway = TelemetryPricingGateway(base_url="http://fake-telemetry:8885", service_token=token)
        resultado = gateway.calcular_presupuesto_obra()

    assert resultado is None
    assert post.call_args.kwargs["headers"].get("X-Service-Token") == esperado


def test_la_composicion_entrega_url_y_token_al_gateway(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "DATAMAQ_TELEMETRY_URL", "http://fake-telemetry:8885")
    monkeypatch.setattr(config, "DATAMAQ_INTERNAL_SERVICE_TOKEN", "secreto-de-prueba")

    gateway: Any = vars(crear_pricing_service())["_telemetry_gateway"]

    assert vars(gateway)["_base_url"] == "http://fake-telemetry:8885"
    assert vars(gateway)["_service_token"] == "secreto-de-prueba"
