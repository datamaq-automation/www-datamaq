"""src/infrastructure/fastapi/routers/landing_routes.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse, Response

from src.application.content.use_cases.data_service import DataService
from src.infrastructure.fastapi.dependencies import get_cursos_service, respuesta_publica

router = APIRouter(prefix="/landing", tags=["Landings"])


@dataclass(frozen=True)
class Landing:
    slug: str
    plantilla: str
    no_encontrada: str


# Una landing nueva es una fila: su página y su alias .html salen de acá.
LANDINGS: tuple[Landing, ...] = (
    Landing("calidad-energia", "landings/calidad_energia.html", "Landing de Calidad de Energía no encontrada"),
    Landing(
        "telemetria-industrial", "landings/telemetria_industrial.html", "Landing de Telemetría Industrial no encontrada"
    ),
    Landing(
        "adquisicion-datos-produccion",
        "landings/adquisicion_datos_produccion.html",
        "Landing de Adquisición de Datos de Producción no encontrada",
    ),
    Landing("planos-electricos", "landings/planos_electricos.html", "Landing de Planos Eléctricos no encontrada"),
    Landing("montaje-electromecanico-bt", "landings/obras_montaje.html", "Landing de Obras de Montaje no encontrada"),
    Landing(
        "eficiencia-energetica", "landings/eficiencia_energetica.html", "Landing de Eficiencia Energética no encontrada"
    ),
    Landing(
        "electronica-industrial-grafica-papelera",
        "landings/electronica_industrial_grafica_papelera.html",
        "Landing de Electrónica Industrial Gráfica y Papelera no encontrada",
    ),
    Landing("factor-potencia", "landings/factor_potencia.html", "Landing de Factor de Potencia no encontrada"),
    Landing("control-demanda", "landings/control_demanda.html", "Landing de Control de Demanda no encontrada"),
    Landing(
        "instalacion-powermeter",
        "landings/instalacion_powermeter.html",
        "Landing de Instalación de Powermeter no encontrada",
    ),
)

# 301 desde el slug anterior (#242): la landing ya no trata de subestaciones.
SLUGS_ANTERIORES: dict[str, str] = {
    "obras-montaje-subestaciones": "montaje-electromecanico-bt",
    "obras-montaje-subestaciones.html": "montaje-electromecanico-bt",
}


def _pagina(landing: Landing) -> Callable[..., Awaitable[Response]]:
    async def mostrar(
        cursos_service: DataService = Depends(get_cursos_service),
    ) -> Response:
        if not cursos_service.get_landing_campaign(landing.slug):
            raise HTTPException(status_code=404, detail=landing.no_encontrada)
        return respuesta_publica(f"/landing/{landing.slug}")

    return mostrar


def _redireccion(slug: str) -> Callable[[], Awaitable[RedirectResponse]]:
    async def redirigir() -> RedirectResponse:
        return RedirectResponse(url=f"/landing/{slug}", status_code=301)

    return redirigir


for _landing in LANDINGS:
    _nombre = f"landing_{_landing.slug.replace('-', '_')}"
    router.add_api_route(f"/{_landing.slug}", _pagina(_landing), methods=["GET", "HEAD"], name=_nombre)
    router.add_api_route(
        f"/{_landing.slug}.html", _redireccion(_landing.slug), methods=["GET", "HEAD"], name=f"{_nombre}_alias"
    )

for _anterior, _slug in SLUGS_ANTERIORES.items():
    router.add_api_route(f"/{_anterior}", _redireccion(_slug), methods=["GET", "HEAD"], name=f"anterior_{_anterior}")
