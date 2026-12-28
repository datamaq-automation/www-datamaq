"""src/infrastructure/fastapi/routers/rastreo_routes.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

# Archivos para buscadores y agentes: robots, security.txt, llms, verificación,
# reportes de CSP y sitemap.

import logging

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse, PlainTextResponse, Response

from src.adapters.seo.presenters.presentador import renderizar_robots, renderizar_security_txt
from src.application.content.use_cases.data_service import DataService
from src.infrastructure.fastapi.dependencies import (
    get_cursos_service,
    respuesta_publica,
)
from src.infrastructure.settings.config import config

logger = logging.getLogger(config.LOGGER_NAME)

router = APIRouter()


@router.api_route("/robots.txt", methods=["GET", "HEAD"])
async def robots(cursos_service: DataService = Depends(get_cursos_service)) -> PlainTextResponse:
    """robots.txt generado desde data/config/robots.yaml (política de crawlers D21)."""
    if config.NOINDEX_ALL or config.IS_STAGING:
        return PlainTextResponse("User-agent: *\nDisallow: /\n")
    sitemap_url = f"{config.BASE_URL.rstrip('/')}/sitemap.xml"
    return PlainTextResponse(renderizar_robots(cursos_service.get_robots(), sitemap_url))


@router.api_route("/.well-known/security.txt", methods=["GET", "HEAD"])
async def security_txt(cursos_service: DataService = Depends(get_cursos_service)) -> PlainTextResponse:
    """security.txt (RFC 9116) generado desde data/config/security_txt.yaml (issue #100)."""
    canonical = f"{config.BASE_URL.rstrip('/')}/.well-known/security.txt"
    texto = renderizar_security_txt(cursos_service.get_security_txt(), canonical)
    return PlainTextResponse(texto, media_type="text/plain; charset=utf-8")


@router.api_route("/humans.txt", methods=["GET", "HEAD"])
async def humans() -> FileResponse:
    return FileResponse(config.HUMANS_TXT_PATH, media_type="text/plain")


def _llms(ruta: str, contenido: DataService) -> Response:
    """llms*.txt tal cual está en disco; en modo chat se ajusta lo que dice del canal de contacto."""
    if not config.chat_reemplaza_whatsapp():
        return FileResponse(ruta, media_type="text/plain; charset=utf-8")
    with open(ruta, encoding="utf-8") as f:
        texto = f.read()
    for cambio in contenido.get_canal_contacto()["llms"]:
        texto = texto.replace(cambio["buscar"], cambio["reemplazar"])
    return PlainTextResponse(texto, media_type="text/plain; charset=utf-8")


@router.api_route("/llms.txt", methods=["GET", "HEAD"])
async def llms_txt(cursos_service: DataService = Depends(get_cursos_service)) -> Response:
    return _llms(config.LLMS_TXT_PATH, cursos_service)


@router.api_route("/llms-full.txt", methods=["GET", "HEAD"])
async def llms_full_txt(cursos_service: DataService = Depends(get_cursos_service)) -> Response:
    return _llms(config.LLMS_FULL_TXT_PATH, cursos_service)


@router.api_route("/google1be4ebe73ffd0291.html", methods=["GET", "HEAD"])
async def google_verification() -> FileResponse:
    return FileResponse("static/google1be4ebe73ffd0291.html")


_CSP_REPORT_TIPOS = ("application/csp-report", "application/json", "application/reports+json")


@router.post("/csp-report", status_code=204)
async def csp_report_endpoint(request: Request) -> Response:
    """Receptor de reportes de violación de CSP (#228: tamaño y content-type acotados)."""
    tipo = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if tipo not in _CSP_REPORT_TIPOS:
        return Response(status_code=415)
    limite = config.CSP_REPORT_MAX_BYTES
    declarado = request.headers.get("content-length", "")
    if declarado.isdigit() and int(declarado) > limite:
        return Response(status_code=413)
    cuerpo = bytearray()
    async for parte in request.stream():
        cuerpo.extend(parte)
        if len(cuerpo) > limite:
            return Response(status_code=413)
    report = cuerpo.decode("utf-8", errors="replace")
    logger.warning("Violación CSP reportada: %s", report[:4096])
    return Response(status_code=204)


@router.api_route("/sitemap.xml", methods=["GET", "HEAD"])
async def sitemap() -> Response:
    return respuesta_publica("/sitemap.xml", media_type="application/xml")
