"""src/infrastructure/fastapi/routers/landing_routes.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse

from src.adapters.contenido.presentador import present_contenido
from src.adapters.seo.presentador import resolver_titulo_y_descripcion
from src.application.content.content_dto import (
    ContenidoModel,
    LandingCampaignModel,
)
from src.application.content.data_service import DataService
from src.infrastructure.fastapi.dependencies import (
    get_contenido,
    get_cursos_service,
    templates,
)
from src.infrastructure.fastapi.utils.seo import canonical_url
from src.infrastructure.settings import config

router = APIRouter(prefix="/landing", tags=["Landings"])


@router.api_route("/calidad-energia", methods=["GET", "HEAD"])
async def landing_calidad_energia(
    request: Request,
    contenido: ContenidoModel = Depends(get_contenido),
    cursos_service: DataService = Depends(get_cursos_service),
):
    campaign: LandingCampaignModel | None = cursos_service.get_landing_campaign("calidad-energia")
    if not campaign:
        raise HTTPException(status_code=404, detail="Landing de Calidad de Energía no encontrada")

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
    return templates.TemplateResponse(request=request, name="landings/calidad_energia.html", context=context)


@router.api_route("/calidad-energia.html", methods=["GET", "HEAD"])
async def landing_calidad_energia_alias() -> RedirectResponse:
    return RedirectResponse(url="/landing/calidad-energia", status_code=301)


@router.api_route("/telemetria-industrial", methods=["GET", "HEAD"])
async def landing_telemetria_industrial(
    request: Request,
    contenido: ContenidoModel = Depends(get_contenido),
    cursos_service: DataService = Depends(get_cursos_service),
):
    campaign: LandingCampaignModel | None = cursos_service.get_landing_campaign("telemetria-industrial")
    if not campaign:
        raise HTTPException(status_code=404, detail="Landing de Telemetría Industrial no encontrada")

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
    return templates.TemplateResponse(request=request, name="landings/telemetria_industrial.html", context=context)


@router.api_route("/telemetria-industrial.html", methods=["GET", "HEAD"])
async def landing_telemetria_industrial_alias() -> RedirectResponse:
    return RedirectResponse(url="/landing/telemetria-industrial", status_code=301)


@router.api_route("/adquisicion-datos-produccion", methods=["GET", "HEAD"])
async def landing_adquisicion_datos_produccion(
    request: Request,
    contenido: ContenidoModel = Depends(get_contenido),
    cursos_service: DataService = Depends(get_cursos_service),
):
    campaign: LandingCampaignModel | None = cursos_service.get_landing_campaign("adquisicion-datos-produccion")
    if not campaign:
        raise HTTPException(status_code=404, detail="Landing de Adquisición de Datos de Producción no encontrada")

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
    return templates.TemplateResponse(
        request=request, name="landings/adquisicion_datos_produccion.html", context=context
    )


@router.api_route("/adquisicion-datos-produccion.html", methods=["GET", "HEAD"])
async def landing_adquisicion_datos_produccion_alias() -> RedirectResponse:
    return RedirectResponse(url="/landing/adquisicion-datos-produccion", status_code=301)


@router.api_route("/planos-electricos", methods=["GET", "HEAD"])
async def landing_planos_electricos(
    request: Request,
    contenido: ContenidoModel = Depends(get_contenido),
    cursos_service: DataService = Depends(get_cursos_service),
):
    campaign: LandingCampaignModel | None = cursos_service.get_landing_campaign("planos-electricos")
    if not campaign:
        raise HTTPException(status_code=404, detail="Landing de Planos Eléctricos no encontrada")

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
        "footer": presented["footer"],
        "config": config,
        "campaign": campaign.model_dump(),
        "casos": cursos_service.get_casos(),
        "cursos": cursos_service.get_cursos(),
    }
    return templates.TemplateResponse(request=request, name="landings/planos_electricos.html", context=context)


@router.api_route("/planos-electricos.html", methods=["GET", "HEAD"])
async def landing_planos_electricos_alias() -> RedirectResponse:
    return RedirectResponse(url="/landing/planos-electricos", status_code=301)


@router.api_route("/montaje-electromecanico-bt", methods=["GET", "HEAD"])
async def landing_obras_montaje(
    request: Request,
    contenido: ContenidoModel = Depends(get_contenido),
    cursos_service: DataService = Depends(get_cursos_service),
):
    campaign: LandingCampaignModel | None = cursos_service.get_landing_campaign("montaje-electromecanico-bt")
    if not campaign:
        raise HTTPException(status_code=404, detail="Landing de Obras de Montaje no encontrada")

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
        "config": config,
        "campaign": campaign.model_dump(),
        "casos": cursos_service.get_casos(),
        "cursos": cursos_service.get_cursos(),
    }
    return templates.TemplateResponse(request=request, name="landings/obras_montaje.html", context=context)


@router.api_route("/obras-montaje-subestaciones", methods=["GET", "HEAD"])
@router.api_route("/obras-montaje-subestaciones.html", methods=["GET", "HEAD"])
async def landing_obras_montaje_slug_anterior() -> RedirectResponse:
    """301 desde el slug anterior (#242): la landing ya no trata de subestaciones."""
    return RedirectResponse(url="/landing/montaje-electromecanico-bt", status_code=301)


@router.api_route("/montaje-electromecanico-bt.html", methods=["GET", "HEAD"])
async def landing_obras_montaje_alias() -> RedirectResponse:
    return RedirectResponse(url="/landing/montaje-electromecanico-bt", status_code=301)


@router.api_route("/eficiencia-energetica", methods=["GET", "HEAD"])
async def landing_eficiencia_energetica(
    request: Request,
    contenido: ContenidoModel = Depends(get_contenido),
    cursos_service: DataService = Depends(get_cursos_service),
):
    campaign: LandingCampaignModel | None = cursos_service.get_landing_campaign("eficiencia-energetica")
    if not campaign:
        raise HTTPException(status_code=404, detail="Landing de Eficiencia Energética no encontrada")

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
        "config": config,
        "campaign": campaign.model_dump(),
        "casos": cursos_service.get_casos(),
        "cursos": cursos_service.get_cursos(),
    }
    return templates.TemplateResponse(request=request, name="landings/eficiencia_energetica.html", context=context)


@router.api_route("/eficiencia-energetica.html", methods=["GET", "HEAD"])
async def landing_eficiencia_energetica_alias() -> RedirectResponse:
    return RedirectResponse(url="/landing/eficiencia-energetica", status_code=301)


@router.api_route("/electronica-industrial-grafica-papelera", methods=["GET", "HEAD"])
async def landing_electronica_industrial_grafica_papelera(
    request: Request,
    contenido: ContenidoModel = Depends(get_contenido),
    cursos_service: DataService = Depends(get_cursos_service),
):
    campaign: LandingCampaignModel | None = cursos_service.get_landing_campaign(
        "electronica-industrial-grafica-papelera"
    )
    if not campaign:
        raise HTTPException(
            status_code=404, detail="Landing de Electrónica Industrial Gráfica y Papelera no encontrada"
        )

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
        "config": config,
        "campaign": campaign.model_dump(),
        "casos": cursos_service.get_casos(),
        "cursos": cursos_service.get_cursos(),
    }
    return templates.TemplateResponse(
        request=request, name="landings/electronica_industrial_grafica_papelera.html", context=context
    )


@router.api_route("/electronica-industrial-grafica-papelera.html", methods=["GET", "HEAD"])
async def landing_electronica_industrial_grafica_papelera_alias() -> RedirectResponse:
    return RedirectResponse(url="/landing/electronica-industrial-grafica-papelera", status_code=301)


@router.api_route("/factor-potencia", methods=["GET", "HEAD"])
async def landing_factor_potencia(
    request: Request,
    contenido: ContenidoModel = Depends(get_contenido),
    cursos_service: DataService = Depends(get_cursos_service),
):
    campaign: LandingCampaignModel | None = cursos_service.get_landing_campaign("factor-potencia")
    if not campaign:
        raise HTTPException(status_code=404, detail="Landing de Factor de Potencia no encontrada")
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
        "config": config,
        "campaign": campaign.model_dump(),
        "casos": cursos_service.get_casos(),
    }
    return templates.TemplateResponse(request=request, name="landings/factor_potencia.html", context=context)


@router.api_route("/control-demanda", methods=["GET", "HEAD"])
async def landing_control_demanda(
    request: Request,
    contenido: ContenidoModel = Depends(get_contenido),
    cursos_service: DataService = Depends(get_cursos_service),
):
    campaign: LandingCampaignModel | None = cursos_service.get_landing_campaign("control-demanda")
    if not campaign:
        raise HTTPException(status_code=404, detail="Landing de Control de Demanda no encontrada")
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
        "config": config,
        "campaign": campaign.model_dump(),
        "casos": cursos_service.get_casos(),
    }
    return templates.TemplateResponse(request=request, name="landings/control_demanda.html", context=context)
