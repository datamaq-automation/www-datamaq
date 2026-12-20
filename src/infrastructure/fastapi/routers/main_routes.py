"""src/infrastructure/fastapi/routers/main_routes.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse

from src.adapters.contenido.presentador import present_contenido
from src.application.content.content_dto import (
    ContenidoModel,
)
from src.application.content.data_service import DataService
from src.infrastructure.fastapi.dependencies import (
    get_contenido,
    get_cursos_service,
    templates,
)
from src.infrastructure.fastapi.utils.seo import canonical_url
from src.infrastructure.settings import config

logger = logging.getLogger(config.LOGGER_NAME)

router = APIRouter()


def _es_desarrollo() -> bool:
    return config.DEBUG and config.ENVIRONMENT == "development" and not config.IS_STAGING


@router.api_route("/dev/preview/{partial_name:path}", methods=["GET", "HEAD"])
async def preview(
    request: Request,
    partial_name: str,
    contenido: ContenidoModel = Depends(get_contenido),
    cursos_service: DataService = Depends(get_cursos_service),
):
    # Solo en desarrollo local (#228): recibe la config completa en el contexto.
    # www-dev (staging) se comporta como producción.
    if not _es_desarrollo():
        raise HTTPException(status_code=404)
    presented = present_contenido(contenido)
    context: dict[str, Any] = {
        "brand": presented["brand"],
        "content": presented["content"],
        "seo": presented["seo"],
        "footer": presented.get("footer"),
        "partial_name": partial_name,
        "config": config,
        "planes": cursos_service.get_planes(),
    }
    response = templates.TemplateResponse(request=request, name="preview.html", context=context)
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    return response


@router.api_route("/", methods=["GET", "HEAD"])
async def root(
    request: Request,
    contenido: ContenidoModel = Depends(get_contenido),
    cursos_service: DataService = Depends(get_cursos_service),
):
    presented = present_contenido(contenido)
    base_seo: dict[str, Any] = presented["seo"]
    seo: dict[str, Any] = {
        **base_seo,
        "canonical_url": canonical_url(request.url),
        "og_image_width": 1200,
        "og_image_height": 630,
    }
    context: dict[str, Any] = {
        "brand": presented["brand"],
        "content": presented["content"],
        "seo": seo,
        "footer": presented.get("footer"),
        "casos": cursos_service.get_casos(),
        "guias": cursos_service.get_guias(),
        "cursos": cursos_service.get_cursos(),
        "planes": cursos_service.get_planes(),
    }
    return templates.TemplateResponse(request=request, name="index.html", context=context)


@router.api_route("/monitoreo", methods=["GET", "HEAD"])
async def monitoreo() -> RedirectResponse:
    return RedirectResponse(url=config.APP_DATAMAQ_URL, status_code=301)


@router.api_route("/planes", methods=["GET", "HEAD"])
async def planes_alias() -> RedirectResponse:
    return RedirectResponse(url="/", status_code=301)


@router.api_route("/calidad-energia", methods=["GET", "HEAD"])
async def calidad_energia_canonical_alias() -> RedirectResponse:
    return RedirectResponse(url="/landing/calidad-energia", status_code=301)


@router.api_route("/planos-electricos", methods=["GET", "HEAD"])
async def planos_electricos_canonical_alias() -> RedirectResponse:
    return RedirectResponse(url="/landing/planos-electricos", status_code=301)


@router.api_route("/normativas", methods=["GET", "HEAD"])
async def ruta_normativas_retirada() -> None:
    """Ruta normativa genérica retirada sin reemplazo (410 Gone).

    /bancos-capacitores se redirige a la landing de factor de potencia (data/config/redirects.yaml).
    """
    raise HTTPException(status_code=410, detail="Contenido retirado")


@router.api_route("/montaje-electromecanico-bt", methods=["GET", "HEAD"])
async def obras_montaje_canonical_alias() -> RedirectResponse:
    return RedirectResponse(url="/landing/montaje-electromecanico-bt", status_code=301)


@router.api_route("/eficiencia-energetica", methods=["GET", "HEAD"])
async def eficiencia_energetica_canonical_alias() -> RedirectResponse:
    return RedirectResponse(url="/landing/eficiencia-energetica", status_code=301)


@router.api_route("/pricing", methods=["GET", "HEAD"])
async def pricing_alias() -> RedirectResponse:
    return RedirectResponse(url="/", status_code=301)


@router.api_route("/terminos-y-condiciones", methods=["GET", "HEAD"])
async def terms(request: Request, contenido: ContenidoModel = Depends(get_contenido)):
    presented = present_contenido(contenido)
    base_seo: dict[str, Any] = presented["seo"]
    seo: dict[str, Any] = {
        **base_seo,
        "title": f"{presented['legal_pages']['terms']['title']} | {presented['brand']['brandName']}",
        "description": (
            f"Términos y condiciones de uso del sitio web de {presented['brand']['brandName']}, "
            "propiedad intelectual AGPL-3.0-or-later y alcances de contratación."
        ),
        "canonical_url": canonical_url(request.url),
        "og_image_width": 1200,
        "og_image_height": 630,
    }
    context: dict[str, Any] = {
        "brand": presented["brand"],
        "content": presented["content"],
        "terms": presented["legal_pages"]["terms"],
        "cookie_banner": presented["content"]["cookie_banner"],
        "seo": seo,
        "footer": presented.get("footer"),
    }
    return templates.TemplateResponse(request=request, name="terms.html", context=context)


@router.api_route("/privacidad", methods=["GET", "HEAD"])
async def privacy(request: Request, contenido: ContenidoModel = Depends(get_contenido)):
    presented = present_contenido(contenido)
    if not presented["legal_pages"].get("privacy"):
        raise HTTPException(status_code=404, detail="Política de privacidad no encontrada")
    base_seo: dict[str, Any] = presented["seo"]
    seo: dict[str, Any] = {
        **base_seo,
        "title": f"{presented['legal_pages']['privacy']['title']} | {presented['brand']['brandName']}",
        "description": f"Política de privacidad de {presented['brand']['brandName']}: qué datos personales recibe el sitio, para qué se usan, cuánto se conservan y cómo ejercer tus derechos.",
        "canonical_url": canonical_url(request.url),
        "og_image_width": 1200,
        "og_image_height": 630,
    }
    context: dict[str, Any] = {
        "brand": presented["brand"],
        "content": presented["content"],
        "terms": presented["legal_pages"]["privacy"],
        "page_name": "Política de privacidad",
        "cookie_banner": presented["content"]["cookie_banner"],
        "seo": seo,
        "footer": presented.get("footer"),
    }
    return templates.TemplateResponse(request=request, name="terms.html", context=context)
