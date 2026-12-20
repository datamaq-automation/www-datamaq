"""src/infrastructure/fastapi/routers/industry_routes.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request

from src.adapters.contenido.presentador import present_contenido
from src.adapters.seo.presentador import renderizar_plantilla_geo, seo_de_plantilla
from src.application.content.content_dto import (
    ContenidoModel,
    IndustriaModel,
)
from src.application.content.data_service import DataService
from src.application.seo.seo_dto import LandingContentModel, PlantillasGeoModel
from src.infrastructure.fastapi.dependencies import (
    get_contenido,
    get_cursos_service,
    get_industrias,
    get_landing_content,
    get_plantillas_geo,
    templates,
)
from src.infrastructure.fastapi.utils.seo import canonical_url

router = APIRouter()

# Slug de la landing del foco comercial (electrónica industrial gráfica y papelera).
CAMPANIA_FOCO = "electronica-industrial-grafica-papelera"


@router.api_route("/industria/{industria}", methods=["GET", "HEAD"])
async def pagina_industria(
    request: Request,
    industria: str,
    contenido: ContenidoModel = Depends(get_contenido),
    industrias_data: IndustriaModel = Depends(get_industrias),
    landing_content: LandingContentModel = Depends(get_landing_content),
    plantillas_geo: PlantillasGeoModel = Depends(get_plantillas_geo),
    cursos_service: DataService = Depends(get_cursos_service),
):

    nombre_industria = industrias_data.industrias.get(industria)

    if not nombre_industria:
        raise HTTPException(status_code=404, detail="Industria no encontrada")

    presented = present_contenido(contenido)
    brand_data = presented["brand"]
    content_data = presented["content"]
    servicios_data = content_data["services"]["cards"]

    industria_content = landing_content.industrias.get(industria)
    textos = renderizar_plantilla_geo(
        plantillas_geo.industria, slug=industria, marca=brand_data["brandName"], industria=nombre_industria
    )

    seo = seo_de_plantilla(
        textos,
        canonical=canonical_url(request.url),
        site_name=brand_data["brandName"],
        og_image=presented["seo"]["og_image"],
    )

    context: dict[str, Any] = {
        "brand": brand_data,
        "content": content_data,
        "servicios": servicios_data,
        "faq": content_data["faq"]["questions"],
        "industria_nombre": nombre_industria,
        "industria_slug": industria,
        "seo": seo,
        "footer": presented.get("footer"),
        "hero_title": textos["encabezado"],
        "hero_subtitle": textos["bajada"],
        "landing_industria": industria_content.model_dump() if industria_content else None,
        "casos": cursos_service.get_casos(),
        "guias": cursos_service.get_guias(),
    }
    # Industrias del foco comercial: página propia, sin el bloque común de la home. Su
    # formulario y sus CTA salen de la campaña del foco (evaluación inicial en línea).
    campaign = cursos_service.get_landing_campaign(CAMPANIA_FOCO)
    plantilla = "index.html"
    if industria_content and industria_content.servicios and campaign:
        plantilla = "seo/industria_foco.html"
        context["campaign"] = campaign.model_dump()
    return templates.TemplateResponse(request=request, name=plantilla, context=context)
