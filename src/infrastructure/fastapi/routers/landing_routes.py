"""src/infrastructure/fastapi/routers/landing_routes.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse, Response

from src.adapters.contenido.presentador import present_contenido
from src.adapters.seo.presentador import resolver_titulo_y_descripcion
from src.application.content.content_dto import ContenidoModel
from src.application.content.data_service import DataService
from src.infrastructure.fastapi.dependencies import get_contenido, get_cursos_service, templates
from src.infrastructure.fastapi.utils.seo import canonical_url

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
)

# 301 desde el slug anterior (#242): la landing ya no trata de subestaciones.
SLUGS_ANTERIORES: dict[str, str] = {
    "obras-montaje-subestaciones": "montaje-electromecanico-bt",
    "obras-montaje-subestaciones.html": "montaje-electromecanico-bt",
}


def _pagina(landing: Landing) -> Callable[..., Awaitable[Response]]:
    async def mostrar(
        request: Request,
        contenido: ContenidoModel = Depends(get_contenido),
        cursos_service: DataService = Depends(get_cursos_service),
    ) -> Response:
        campaign = cursos_service.get_landing_campaign(landing.slug)
        if not campaign:
            raise HTTPException(status_code=404, detail=landing.no_encontrada)

        presented = present_contenido(contenido)
        brand_data = presented["brand"]
        titulo_seo, descripcion_seo = resolver_titulo_y_descripcion(
            titulo=campaign.hero_title,
            descripcion=campaign.hero_subtitle,
            marca=brand_data["brandName"],
            seo_title=campaign.seo_title,
            meta_description=campaign.meta_description,
        )
        seo: dict[str, Any] = {
            "title": titulo_seo,
            "description": descripcion_seo,
            "canonical_url": canonical_url(request.url),
            "site_name": brand_data["brandName"],
            "og_image": presented["seo"]["og_image"],
            "og_image_width": 1200,
            "og_image_height": 630,
        }
        context: dict[str, Any] = {
            "brand": brand_data,
            "content": presented["content"],
            "seo": seo,
            "footer": presented.get("footer"),
            "campaign": campaign.model_dump(),
            "casos": cursos_service.get_casos(),
            "cursos": cursos_service.get_cursos(),
        }
        return templates.TemplateResponse(request=request, name=landing.plantilla, context=context)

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
