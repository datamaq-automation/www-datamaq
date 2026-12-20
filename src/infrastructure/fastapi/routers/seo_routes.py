"""src/infrastructure/fastapi/routers/seo_routes.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request

from src.adapters.contenido.presentador import present_contenido
from src.adapters.seo.presentador import localidad_y_municipio, nombre_geo, renderizar_plantilla_geo, seo_de_plantilla
from src.application.content.content_dto import ContenidoModel
from src.application.content.data_service import DataService
from src.application.seo.seo_dto import LandingContentModel, PlantillasGeoModel
from src.infrastructure.fastapi.dependencies import (
    get_contenido,
    get_cursos_service,
    get_geografia,
    get_landing_content,
    get_plantillas_geo,
    templates,
)
from src.infrastructure.fastapi.utils.seo import canonical_url

router = APIRouter()


@router.api_route("/{provincia}", methods=["GET", "HEAD"])
async def pagina_provincia(
    request: Request,
    provincia: str,
    contenido: ContenidoModel = Depends(get_contenido),
    geografia: dict[str, Any] = Depends(get_geografia),
    plantillas_geo: PlantillasGeoModel = Depends(get_plantillas_geo),
    cursos_service: DataService = Depends(get_cursos_service),
):
    """Página hub de provincia: lista los municipios y sus localidades."""
    locs: dict[str, Any] = geografia.get("localidades", {})
    prov = locs.get(provincia)

    if not prov:
        raise HTTPException(status_code=404, detail="Provincia no encontrada")

    presented = present_contenido(contenido)
    brand_data = presented["brand"]
    provincia_nombre = nombre_geo(geografia, "provincias", provincia)
    textos = renderizar_plantilla_geo(
        plantillas_geo.provincia, marca=brand_data["brandName"], provincia=provincia_nombre
    )

    # Armar lista de municipios con sus localidades
    municipios_list: list[dict[str, Any]] = []
    all_localidades: list[dict[str, str]] = []
    for muni_key, localidades in prov.items():
        muni_nombre = muni_key.replace("-", " ").title()
        loc_list: list[dict[str, str]] = []
        for loc_key, loc_nombre in localidades.items():
            loc_url = f"/{provincia}/{muni_key}/{loc_key}"
            loc_list.append({"nombre": loc_nombre, "url": loc_url})
            all_localidades.append({"nombre": loc_nombre, "url": loc_url, "municipio": muni_nombre})
        municipios_list.append({"nombre": muni_nombre, "slug": muni_key, "localidades": loc_list})

    seo = seo_de_plantilla(
        textos,
        canonical=canonical_url(request.url),
        site_name=brand_data["brandName"],
        og_image=presented["seo"]["og_image"],
    )

    context: dict[str, Any] = {
        "brand": brand_data,
        "content": presented["content"],
        "seo": seo,
        "footer": presented.get("footer"),
        "hub_type": "provincia",
        "hub_title": textos["encabezado"],
        "hub_subtitle": textos["bajada"],
        "municipios": municipios_list,
        "provincia": provincia_nombre,
        "provincia_slug": provincia,
        "casos": cursos_service.get_casos(),
        "guias": cursos_service.get_guias(),
    }
    return templates.TemplateResponse(request=request, name="index.html", context=context)


@router.api_route("/{provincia}/{municipio}", methods=["GET", "HEAD"])
async def pagina_municipio(
    request: Request,
    provincia: str,
    municipio: str,
    contenido: ContenidoModel = Depends(get_contenido),
    geografia: dict[str, Any] = Depends(get_geografia),
    plantillas_geo: PlantillasGeoModel = Depends(get_plantillas_geo),
    cursos_service: DataService = Depends(get_cursos_service),
):
    """Página hub de municipio: lista las localidades."""
    locs: dict[str, Any] = geografia.get("localidades", {})
    prov = locs.get(provincia)

    if not prov:
        raise HTTPException(status_code=404, detail="Provincia no encontrada")

    mun = prov.get(municipio)
    if not mun:
        raise HTTPException(status_code=404, detail="Municipio no encontrado")

    presented = present_contenido(contenido)
    brand_data = presented["brand"]
    provincia_nombre = nombre_geo(geografia, "provincias", provincia)
    municipio_nombre = nombre_geo(geografia, "municipios", municipio)
    textos = renderizar_plantilla_geo(
        plantillas_geo.municipio,
        marca=brand_data["brandName"],
        provincia=provincia_nombre,
        municipio=municipio_nombre,
    )

    localidades_list: list[dict[str, str]] = [
        {"nombre": loc_nombre, "url": f"/{provincia}/{municipio}/{loc_key}"} for loc_key, loc_nombre in mun.items()
    ]

    seo = seo_de_plantilla(
        textos,
        canonical=canonical_url(request.url),
        site_name=brand_data["brandName"],
        og_image=presented["seo"]["og_image"],
    )

    context: dict[str, Any] = {
        "brand": brand_data,
        "content": presented["content"],
        "seo": seo,
        "footer": presented.get("footer"),
        "hub_type": "municipio",
        "hub_title": textos["encabezado"],
        "hub_subtitle": textos["bajada"],
        "localidades": localidades_list,
        "municipio": municipio_nombre,
        "municipio_slug": municipio,
        "provincia": provincia_nombre,
        "provincia_slug": provincia,
        "casos": cursos_service.get_casos(),
        "guias": cursos_service.get_guias(),
    }
    return templates.TemplateResponse(request=request, name="index.html", context=context)


@router.api_route("/{provincia}/{municipio}/{localidad}", methods=["GET", "HEAD"])
async def pagina_localidad(
    request: Request,
    provincia: str,
    municipio: str,
    localidad: str,
    contenido: ContenidoModel = Depends(get_contenido),
    geografia: dict[str, Any] = Depends(get_geografia),
    plantillas_geo: PlantillasGeoModel = Depends(get_plantillas_geo),
    landing_content: LandingContentModel = Depends(get_landing_content),
    cursos_service: DataService = Depends(get_cursos_service),
):
    nombre_localidad: str | None = geografia.get("localidades", {}).get(provincia, {}).get(municipio, {}).get(localidad)

    if not nombre_localidad:
        raise HTTPException(status_code=404, detail="Localidad no encontrada")

    presented = present_contenido(contenido)
    brand_data = presented["brand"]
    content_data = presented["content"]
    servicios_data = content_data["services"]["cards"]

    municipio_formateado = nombre_geo(geografia, "municipios", municipio)
    textos = renderizar_plantilla_geo(
        plantillas_geo.localidad,
        slug=localidad,
        marca=brand_data["brandName"],
        localidad=nombre_localidad,
        municipio=municipio_formateado,
        localidad_y_municipio=localidad_y_municipio(nombre_localidad, municipio_formateado),
    )

    localidad_content = landing_content.localidades.get(provincia, {}).get(municipio, {}).get(localidad)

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
        "localidad_nombre": nombre_localidad,
        "municipio": municipio_formateado,
        "localidad_y_municipio": localidad_y_municipio(nombre_localidad, municipio_formateado),
        "municipio_slug": municipio,
        "provincia": nombre_geo(geografia, "provincias", provincia),
        "provincia_slug": provincia,
        "seo": seo,
        "footer": presented.get("footer"),
        "hero_title": textos["encabezado"],
        "hero_subtitle": textos["bajada"],
        "landing_localidad": localidad_content.model_dump() if localidad_content else None,
        "casos": cursos_service.get_casos(),
        "guias": cursos_service.get_guias(),
    }
    return templates.TemplateResponse(request=request, name="seo/localidad.html", context=context)
