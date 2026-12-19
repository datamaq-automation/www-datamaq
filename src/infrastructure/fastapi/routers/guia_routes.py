"""src/infrastructure/fastapi/routers/guia_routes.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request

from src.adapters.contenido.presentador import present_contenido
from src.adapters.cursos.presentador import present_guia
from src.adapters.seo.presentador import resolver_titulo_y_descripcion
from src.application.content.content_dto import (
    ContenidoModel,
    GuiasHeroModel,
)
from src.application.content.data_service import DataService
from src.infrastructure.fastapi.dependencies import get_contenido, get_cursos_service, templates
from src.infrastructure.fastapi.utils import lastmod as lastmod_util
from src.infrastructure.fastapi.utils.seo import canonical_url

router = APIRouter(prefix="/guias", tags=["guias"])

_GUIAS_RETIRADAS: frozenset[str] = frozenset(
    {
        "factor-potencia-normativa-edenor-edesur",
        "factor-potencia-normativa-edenor-edesur.html",
        "leer-factura-edenor-t3-recargos-reactivo",
        "leer-factura-edenor-t3-recargos-reactivo.html",
        "enre-544-2024-evitar-cortes-cos-phi",
        "enre-544-2024-evitar-cortes-cos-phi.html",
    }
)


@router.api_route("", methods=["GET", "HEAD"])
async def listado_guias(
    request: Request,
    contenido: ContenidoModel = Depends(get_contenido),
    guias_service: DataService = Depends(get_cursos_service),
):
    presented = present_contenido(contenido)
    brand_data = presented["brand"]
    content_data = presented["content"]
    guias_data = content_data.get("guias") or GuiasHeroModel().model_dump()

    guias = [present_guia(g) for g in guias_service.get_guias()]

    seo: dict[str, Any] = {
        "title": f"{guias_data['title']} | {brand_data['brandName']}",
        "description": guias_data["subtitle"],
        "canonical_url": canonical_url(request.url),
        "site_name": brand_data["brandName"],
        "og_image": presented["seo"]["og_image"],
        "og_image_width": 1200,
        "og_image_height": 630,
    }

    context: dict[str, Any] = {
        "brand": brand_data,
        "content": content_data,
        "guias_hero": guias_data,
        "guias": guias,
        "seo": seo,
        "footer": presented.get("footer"),
    }
    return templates.TemplateResponse(request=request, name="guias/list.html", context=context)


@router.api_route("/{guia_slug}", methods=["GET", "HEAD"])
async def detalle_guia(
    request: Request,
    guia_slug: str,
    contenido: ContenidoModel = Depends(get_contenido),
    guias_service: DataService = Depends(get_cursos_service),
):
    if guia_slug in _GUIAS_RETIRADAS:
        raise HTTPException(status_code=410, detail="Guía retirada")
    guia = guias_service.get_guia_por_slug(guia_slug)
    if not guia:
        raise HTTPException(status_code=404, detail="Guía no encontrada")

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
    seo: dict[str, Any] = {
        "title": titulo_seo,
        "description": descripcion_seo,
        "canonical_url": canonical_url(request.url),
        "site_name": brand_data["brandName"],
        "og_image": presented_guia["og_image"] or presented["seo"]["og_image"],
        "og_image_width": 1200,
        "og_image_height": 630,
    }

    context: dict[str, Any] = {
        "brand": brand_data,
        "content": content_data,
        "guias_hero": guias_data,
        "guia": presented_guia,
        "seo": seo,
        "date_modified": lastmod_util.fecha_modificacion(
            guias_service.get_commits_ignorados_lastmod(), [f"data/core/guias/{guia_slug}"], guia.published_at
        ),
        "footer": presented.get("footer"),
    }
    return templates.TemplateResponse(request=request, name="guias/detail.html", context=context)
