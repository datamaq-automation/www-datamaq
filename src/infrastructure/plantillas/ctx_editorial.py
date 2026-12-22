"""src/infrastructure/plantillas/ctx_editorial.py — Contextos de casos, guías y landings."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

from typing import Any

from src.adapters.content.presenters.presentador import present_contenido
from src.adapters.lms.presenters.presentador import present_caso, present_guia
from src.adapters.seo.presenters.presentador import resolver_titulo_y_descripcion
from src.application.content.dtos.content_dto import ContenidoModel, GuiasHeroModel
from src.application.content.use_cases.data_service import DataService
from src.infrastructure.fastapi.utils import lastmod as lastmod_util
from src.infrastructure.plantillas.ctx_sitio import canonica_ruta


def contexto_listado_casos(contenido: ContenidoModel, service: DataService) -> tuple[str, dict[str, Any]]:
    """Contexto de `/casos`."""
    presented = present_contenido(contenido)
    brand_data = presented["brand"]
    content_data = presented["content"]
    cases_data = content_data["cases"]
    return "casos/list.html", {
        "brand": brand_data,
        "content": content_data,
        "cases": cases_data,
        "casos": [present_caso(c) for c in service.get_casos()],
        "seo": {
            "title": f"{cases_data['title']} | {brand_data['brandName']}",
            "description": cases_data["subtitle"],
            "canonical_url": canonica_ruta("/casos"),
            "site_name": brand_data["brandName"],
            "og_image": presented["seo"]["og_image"],
            "og_image_width": 1200,
            "og_image_height": 630,
        },
        "footer": presented.get("footer"),
    }


def contexto_detalle_caso(
    contenido: ContenidoModel, service: DataService, caso_slug: str
) -> tuple[str, dict[str, Any]]:
    """Contexto de `/casos/{caso_slug}`."""
    caso = service.get_caso_por_slug(caso_slug)
    if not caso:
        raise ValueError(f"Caso no encontrado: {caso_slug}")
    presented = present_contenido(contenido)
    brand_data = presented["brand"]
    content_data = presented["content"]
    presented_caso = present_caso(caso)
    titulo_seo, descripcion_seo = resolver_titulo_y_descripcion(
        titulo=f"Caso: {presented_caso['title']}",
        descripcion=presented_caso["summary"],
        marca=brand_data["brandName"],
        seo_title=caso.seo_title,
        meta_description=caso.meta_description,
    )
    return "casos/detail.html", {
        "brand": brand_data,
        "content": content_data,
        "cases": content_data["cases"],
        "caso": presented_caso,
        "seo": {
            "title": titulo_seo,
            "description": descripcion_seo,
            "canonical_url": canonica_ruta(f"/casos/{caso_slug}"),
            "site_name": brand_data["brandName"],
            "og_image": presented_caso["og_image"] or presented["seo"]["og_image"],
            "og_image_width": 1200,
            "og_image_height": 630,
        },
        "date_modified": lastmod_util.fecha_modificacion(
            service.get_commits_ignorados_lastmod(), [f"data/core/casos/{caso_slug}"], caso.published_at
        ),
        "footer": presented.get("footer"),
    }


def contexto_listado_guias(contenido: ContenidoModel, service: DataService) -> tuple[str, dict[str, Any]]:
    """Contexto de `/guias`."""
    presented = present_contenido(contenido)
    brand_data = presented["brand"]
    content_data = presented["content"]
    guias_data = content_data.get("guias") or GuiasHeroModel().model_dump()
    return "guias/list.html", {
        "brand": brand_data,
        "content": content_data,
        "guias_hero": guias_data,
        "guias": [present_guia(g) for g in service.get_guias()],
        "seo": {
            "title": f"{guias_data['title']} | {brand_data['brandName']}",
            "description": guias_data["subtitle"],
            "canonical_url": canonica_ruta("/guias"),
            "site_name": brand_data["brandName"],
            "og_image": presented["seo"]["og_image"],
            "og_image_width": 1200,
            "og_image_height": 630,
        },
        "footer": presented.get("footer"),
    }


def contexto_detalle_guia(
    contenido: ContenidoModel, service: DataService, guia_slug: str
) -> tuple[str, dict[str, Any]]:
    """Contexto de `/guias/{guia_slug}`."""
    guia = service.get_guia_por_slug(guia_slug)
    if not guia:
        raise ValueError(f"Guía no encontrada: {guia_slug}")
    presented = present_contenido(contenido)
    brand_data = presented["brand"]
    content_data = presented["content"]
    guias_data = content_data.get("guias") or GuiasHeroModel().model_dump()
    presented_guia = present_guia(guia)
    titulo_seo, descripcion_seo = resolver_titulo_y_descripcion(
        titulo=presented_guia["title"],
        descripcion=presented_guia["summary"],
        marca=brand_data["brandName"],
        seo_title=guia.seo_title,
        meta_description=guia.meta_description,
    )
    return "guias/detail.html", {
        "brand": brand_data,
        "content": content_data,
        "guias_hero": guias_data,
        "guia": presented_guia,
        "seo": {
            "title": titulo_seo,
            "description": descripcion_seo,
            "canonical_url": canonica_ruta(f"/guias/{guia_slug}"),
            "site_name": brand_data["brandName"],
            "og_image": presented_guia["og_image"] or presented["seo"]["og_image"],
            "og_image_width": 1200,
            "og_image_height": 630,
        },
        "date_modified": lastmod_util.fecha_modificacion(
            service.get_commits_ignorados_lastmod(), [f"data/core/guias/{guia_slug}"], guia.published_at
        ),
        "footer": presented.get("footer"),
    }


def contexto_landing(
    contenido: ContenidoModel, service: DataService, slug: str, plantilla: str
) -> tuple[str, dict[str, Any]]:
    """Contexto de `/landing/{slug}`."""
    campaign = service.get_landing_campaign(slug)
    if not campaign:
        raise ValueError(f"Landing no encontrada: {slug}")
    presented = present_contenido(contenido)
    brand_data = presented["brand"]
    titulo_seo, descripcion_seo = resolver_titulo_y_descripcion(
        titulo=campaign.hero_title,
        descripcion=campaign.hero_subtitle,
        marca=brand_data["brandName"],
        seo_title=campaign.seo_title,
        meta_description=campaign.meta_description,
    )
    return plantilla, {
        "brand": brand_data,
        "content": presented["content"],
        "seo": {
            "title": titulo_seo,
            "description": descripcion_seo,
            "canonical_url": canonica_ruta(f"/landing/{slug}"),
            "site_name": brand_data["brandName"],
            "og_image": presented["seo"]["og_image"],
            "og_image_width": 1200,
            "og_image_height": 630,
        },
        "footer": presented.get("footer"),
        "campaign": campaign.model_dump(),
        "casos": service.get_casos(),
        "cursos": service.get_cursos(),
    }
