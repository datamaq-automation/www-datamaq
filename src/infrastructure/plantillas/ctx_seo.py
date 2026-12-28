"""src/infrastructure/plantillas/ctx_seo.py — Contextos de industrias y páginas geográficas."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

from typing import Any

from src.adapters.content.presenters.presentador import present_contenido
from src.adapters.seo.presenters.presentador import (
    localidad_y_municipio,
    nombre_geo,
    renderizar_plantilla_geo,
    seo_de_plantilla,
)
from src.application.content.dtos.content_dto import ContenidoModel
from src.application.content.dtos.datos_dto import Geografia
from src.application.content.use_cases.data_service import DataService
from src.application.seo.dtos.seo_dto import LandingContentModel, PlantillasGeoModel
from src.infrastructure.plantillas.ctx_sitio import PARTES_DE_INDEX, canonica_ruta

CAMPANIA_FOCO = "electronica-industrial-grafica-papelera"


def contexto_industria(
    contenido: ContenidoModel,
    service: DataService,
    landing_content: LandingContentModel,
    plantillas_geo: PlantillasGeoModel,
    industria: str,
    nombre_industria: str,
) -> tuple[str, dict[str, Any]]:
    """Contexto de `/industria/{industria}`."""
    presented = present_contenido(contenido)
    brand_data = presented["brand"]
    content_data = presented["content"]
    industria_content = landing_content.industrias.get(industria)
    textos = renderizar_plantilla_geo(
        plantillas_geo.industria, slug=industria, marca=brand_data["brandName"], industria=nombre_industria
    )
    seo = seo_de_plantilla(
        textos,
        canonical=canonica_ruta(f"/industria/{industria}"),
        site_name=brand_data["brandName"],
        og_image=presented["seo"]["og_image"],
    )
    context: dict[str, Any] = {
        **PARTES_DE_INDEX,
        "brand": brand_data,
        "content": content_data,
        "servicios": content_data["services"]["cards"],
        "faq": content_data["faq"]["questions"],
        "industria_nombre": nombre_industria,
        "industria_slug": industria,
        "seo": seo,
        "footer": presented.get("footer"),
        "hero_title": textos["encabezado"],
        "hero_subtitle": textos["bajada"],
        "landing_industria": industria_content.model_dump() if industria_content else None,
        "casos": service.get_casos(),
        "guias": service.get_guias(),
    }
    campaign = service.get_landing_campaign(CAMPANIA_FOCO)
    plantilla = "index.html"
    if industria_content and industria_content.servicios and campaign:
        plantilla = "seo/industria_foco.html"
        context["campaign"] = campaign.model_dump()
    return plantilla, context


def contexto_provincia(
    contenido: ContenidoModel,
    service: DataService,
    geografia: Geografia,
    plantillas_geo: PlantillasGeoModel,
    provincia: str,
) -> tuple[str, dict[str, Any]]:
    """Contexto de `/{provincia}`."""
    prov = geografia.get("localidades", {}).get(provincia)
    if not prov:
        raise ValueError(f"Provincia no encontrada: {provincia}")
    presented = present_contenido(contenido)
    brand_data = presented["brand"]
    provincia_nombre = nombre_geo(geografia, "provincias", provincia)
    textos = renderizar_plantilla_geo(
        plantillas_geo.provincia, marca=brand_data["brandName"], provincia=provincia_nombre
    )
    municipios_list: list[dict[str, Any]] = []
    for muni_key, localidades in prov.items():
        muni_nombre = muni_key.replace("-", " ").title()
        loc_list: list[dict[str, str]] = [
            {"nombre": loc_nombre, "url": f"/{provincia}/{muni_key}/{loc_key}"}
            for loc_key, loc_nombre in localidades.items()
        ]
        municipios_list.append({"nombre": muni_nombre, "slug": muni_key, "localidades": loc_list})
    seo = seo_de_plantilla(
        textos,
        canonical=canonica_ruta(f"/{provincia}"),
        site_name=brand_data["brandName"],
        og_image=presented["seo"]["og_image"],
    )
    return "index.html", {
        **PARTES_DE_INDEX,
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
        "casos": service.get_casos(),
        "guias": service.get_guias(),
    }


def contexto_municipio(
    contenido: ContenidoModel,
    service: DataService,
    geografia: Geografia,
    plantillas_geo: PlantillasGeoModel,
    provincia: str,
    municipio: str,
) -> tuple[str, dict[str, Any]]:
    """Contexto de `/{provincia}/{municipio}`."""
    muni_locs = geografia.get("localidades", {}).get(provincia, {}).get(municipio)
    if not muni_locs:
        raise ValueError(f"Municipio no encontrado: {provincia}/{municipio}")
    presented = present_contenido(contenido)
    brand_data = presented["brand"]
    provincia_nombre = nombre_geo(geografia, "provincias", provincia)
    municipio_nombre = nombre_geo(geografia, "municipios", municipio)
    textos = renderizar_plantilla_geo(
        plantillas_geo.municipio,
        marca=brand_data["brandName"],
        municipio=municipio_nombre,
        provincia=provincia_nombre,
    )
    loc_list: list[dict[str, str]] = [
        {"nombre": loc_nombre, "url": f"/{provincia}/{municipio}/{loc_key}"}
        for loc_key, loc_nombre in muni_locs.items()
    ]
    seo = seo_de_plantilla(
        textos,
        canonical=canonica_ruta(f"/{provincia}/{municipio}"),
        site_name=brand_data["brandName"],
        og_image=presented["seo"]["og_image"],
    )
    return "index.html", {
        **PARTES_DE_INDEX,
        "brand": brand_data,
        "content": presented["content"],
        "seo": seo,
        "footer": presented.get("footer"),
        "hub_type": "municipio",
        "hub_title": textos["encabezado"],
        "hub_subtitle": textos["bajada"],
        "localidades": loc_list,
        "municipio": municipio_nombre,
        "municipio_slug": municipio,
        "provincia": provincia_nombre,
        "provincia_slug": provincia,
        "casos": service.get_casos(),
        "guias": service.get_guias(),
    }


def contexto_localidad(
    contenido: ContenidoModel,
    service: DataService,
    geografia: Geografia,
    plantillas_geo: PlantillasGeoModel,
    landing_content: LandingContentModel,
    provincia: str,
    municipio: str,
    localidad: str,
) -> tuple[str, dict[str, Any]]:
    """Contexto de `/{provincia}/{municipio}/{localidad}`."""
    nombre_localidad: str | None = geografia.get("localidades", {}).get(provincia, {}).get(municipio, {}).get(localidad)
    if not nombre_localidad:
        raise ValueError(f"Localidad no encontrada: {provincia}/{municipio}/{localidad}")
    presented = present_contenido(contenido)
    brand_data = presented["brand"]
    content_data = presented["content"]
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
        canonical=canonica_ruta(f"/{provincia}/{municipio}/{localidad}"),
        site_name=brand_data["brandName"],
        og_image=presented["seo"]["og_image"],
    )
    return "seo/localidad.html", {
        "brand": brand_data,
        "content": content_data,
        "servicios": content_data["services"]["cards"],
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
        "casos": service.get_casos(),
        "guias": service.get_guias(),
    }
