"""tests/unit/test_pricing_factory.py — Delegación de presupuestos apagada por defecto y con fallback (D23, #230)."""

from collections.abc import Iterator
from contextlib import contextmanager
from unittest.mock import MagicMock, patch

import httpx
import pytest

from src.application.content.dtos.pricing_dto import PresupuestoCalculadoDTO
from src.application.content.use_cases.pricing_service import PricingService
from src.infrastructure.composicion.pricing import crear_pricing_service
from src.infrastructure.settings import config

URL = "http://fake-telemetry:8885"
TOKEN = "secreto-de-prueba"


@contextmanager
def _configuracion(url: str | None, token: str | None) -> Iterator[None]:
    with (
        patch.object(config, "DATAMAQ_TELEMETRY_URL", url),
        patch.object(config, "DATAMAQ_INTERNAL_SERVICE_TOKEN", token),
    ):
        yield


def _presupuesto_local() -> PresupuestoCalculadoDTO:
    return PricingService().calcular_presupuesto_obra(cp="1619", aplico_diagnostico_previo=True)


def _respuesta(status: int, cuerpo: object = None) -> MagicMock:
    respuesta = MagicMock()
    respuesta.status_code = status
    respuesta.json.return_value = cuerpo
    return respuesta


@pytest.mark.parametrize(("url", "token"), [(None, None), (URL, None), (None, TOKEN)])
def test_sin_configuracion_completa_no_llama_y_los_precios_no_cambian(url: str | None, token: str | None) -> None:
    with _configuracion(url, token), patch("httpx.Client.post") as post:
        resultado = crear_pricing_service().calcular_presupuesto_obra(cp="1619", aplico_diagnostico_previo=True)

    post.assert_not_called()
    assert resultado == _presupuesto_local()


@pytest.mark.parametrize(
    "falla",
    [
        {"return_value": _respuesta(404)},
        {"return_value": _respuesta(401)},
        {"side_effect": httpx.ReadTimeout("timeout")},
        {"return_value": _respuesta(200, {})},
        {"return_value": _respuesta(200, {"zona_nombre": "x"})},
    ],
    ids=["404", "401", "timeout", "200-vacio", "200-incompleto"],
)
def test_conectado_y_con_falla_devuelve_el_calculo_local(falla: dict[str, object]) -> None:
    with _configuracion(URL, TOKEN), patch("httpx.Client.post", **falla) as post:
        resultado = crear_pricing_service().calcular_presupuesto_obra(cp="1619", aplico_diagnostico_previo=True)

    post.assert_called_once()
    assert post.call_args.args[0] == f"{URL}/api/v1/presupuestos/obra"
    assert resultado == _presupuesto_local()


def test_conectado_y_con_respuesta_valida_usa_telemetria() -> None:
    remoto = _presupuesto_local().model_copy(update={"zona_nombre": "Zona remota"})
    with _configuracion(URL, TOKEN), patch("httpx.Client.post", return_value=_respuesta(200, remoto.model_dump())):
        resultado = crear_pricing_service().calcular_presupuesto_obra(cp="1619", aplico_diagnostico_previo=True)

    assert resultado == remoto
