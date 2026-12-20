"""src/infrastructure/fastapi/routers/rastreo_routes.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

# Archivos para buscadores y agentes: robots, security.txt, llms, verificación,
# reportes de CSP y sitemap.

import logging
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse, PlainTextResponse, Response

from src.adapters.seo.presentador import renderizar_robots, renderizar_security_txt
from src.application.content.content_dto import ContenidoModel, IndustriaModel
from src.application.content.data_service import DataService
from src.infrastructure.fastapi.dependencies import (
    get_contenido,
    get_cursos_service,
    get_geografia,
    get_industrias,
    templates,
)
from src.infrastructure.fastapi.utils import lastmod as lastmod_util
from src.infrastructure.settings import config

logger = logging.getLogger(config.LOGGER_NAME)

router = APIRouter()


@router.api_route("/robots.txt", methods=["GET", "HEAD"])
async def robots(cursos_service: DataService = Depends(get_cursos_service)):
    """robots.txt generado desde data/config/robots.yaml (política de crawlers D21)."""
    if config.NOINDEX_ALL or config.IS_STAGING:
        return PlainTextResponse("User-agent: *\nDisallow: /\n")
    sitemap_url = f"{config.BASE_URL.rstrip('/')}/sitemap.xml"
    return PlainTextResponse(renderizar_robots(cursos_service.get_robots(), sitemap_url))


@router.api_route("/.well-known/security.txt", methods=["GET", "HEAD"])
async def security_txt(cursos_service: DataService = Depends(get_cursos_service)):
    """security.txt (RFC 9116) generado desde data/config/security_txt.yaml (issue #100)."""
    canonical = f"{config.BASE_URL.rstrip('/')}/.well-known/security.txt"
    texto = renderizar_security_txt(cursos_service.get_security_txt(), canonical)
    return PlainTextResponse(texto, media_type="text/plain; charset=utf-8")


@router.api_route("/humans.txt", methods=["GET", "HEAD"])
async def humans():
    return FileResponse(config.HUMANS_TXT_PATH, media_type="text/plain")


@router.api_route("/llms.txt", methods=["GET", "HEAD"])
async def llms_txt():
    return FileResponse(config.LLMS_TXT_PATH, media_type="text/plain; charset=utf-8")


@router.api_route("/llms-full.txt", methods=["GET", "HEAD"])
async def llms_full_txt():
    return FileResponse(config.LLMS_FULL_TXT_PATH, media_type="text/plain; charset=utf-8")


@router.api_route("/google1be4ebe73ffd0291.html", methods=["GET", "HEAD"])
async def google_verification():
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
async def sitemap(
    request: Request,
    contenido: ContenidoModel = Depends(get_contenido),
    geografia: dict[str, Any] = Depends(get_geografia),
    industrias_data: IndustriaModel = Depends(get_industrias),
    cursos_service: DataService = Depends(get_cursos_service),
):
    base_url = config.BASE_URL.rstrip("/")
    # lastmod real por URL: último commit que tocó sus fuentes en data/ (issue #107).
    fechas = lastmod_util.fechas_por_archivo(ignorados=cursos_service.get_commits_ignorados_lastmod())

    def fecha(*fuentes: str) -> str | None:
        return lastmod_util.ultima_fecha(fechas, fuentes)

    landings = fecha("data/content/landings.yaml", "data/seo/landing_content.yaml")
    geo = fecha("data/meta/geografia.yaml", "data/seo/plantillas_geo.yaml")

    urls: list[dict[str, str | None]] = [
        {
            "loc": f"{base_url}/",
            "lastmod": fecha("data/content/home_sections.yaml", "data/seo/seo.yaml"),
            "changefreq": "monthly",
            "priority": "1.0",
        },
        {"loc": f"{base_url}/landing/calidad-energia", "lastmod": landings, "changefreq": "monthly", "priority": "0.9"},
        {"loc": f"{base_url}/landing/factor-potencia", "lastmod": landings, "changefreq": "monthly", "priority": "0.9"},
        {"loc": f"{base_url}/landing/control-demanda", "lastmod": landings, "changefreq": "monthly", "priority": "0.9"},
        {
            "loc": f"{base_url}/landing/telemetria-industrial",
            "lastmod": landings,
            "changefreq": "monthly",
            "priority": "0.9",
        },
        {
            "loc": f"{base_url}/landing/adquisicion-datos-produccion",
            "lastmod": landings,
            "changefreq": "monthly",
            "priority": "0.9",
        },
        {
            "loc": f"{base_url}/landing/planos-electricos",
            "lastmod": landings,
            "changefreq": "monthly",
            "priority": "0.9",
        },
        {
            "loc": f"{base_url}/landing/montaje-electromecanico-bt",
            "lastmod": landings,
            "changefreq": "monthly",
            "priority": "0.9",
        },
        {
            "loc": f"{base_url}/landing/eficiencia-energetica",
            "lastmod": landings,
            "changefreq": "monthly",
            "priority": "0.9",
        },
        {
            "loc": f"{base_url}/landing/electronica-industrial-grafica-papelera",
            "lastmod": landings,
            "changefreq": "monthly",
            "priority": "0.9",
        },
        {
            "loc": f"{base_url}/contact",
            "lastmod": fecha("data/content/home_sections.yaml"),
            "changefreq": "monthly",
            "priority": "0.6",
        },
        {
            "loc": f"{base_url}/terminos-y-condiciones",
            "lastmod": fecha("data/content/legal.yaml"),
            "changefreq": "yearly",
            "priority": "0.3",
        },
        {
            "loc": f"{base_url}/privacidad",
            "lastmod": fecha("data/content/legal.yaml"),
            "changefreq": "yearly",
            "priority": "0.3",
        },
        {"loc": f"{base_url}/cursos", "lastmod": fecha("data/core/cursos"), "changefreq": "monthly", "priority": "0.5"},
        {"loc": f"{base_url}/casos", "lastmod": fecha("data/core/casos"), "changefreq": "monthly", "priority": "0.8"},
        {"loc": f"{base_url}/guias", "lastmod": fecha("data/core/guias"), "changefreq": "monthly", "priority": "0.8"},
    ]

    localidades = geografia.get("localidades", {})
    for provincia_key, provincia in localidades.items():
        # Página hub de provincia
        urls.append(
            {
                "loc": f"{base_url}/{provincia_key}",
                "lastmod": geo,
                "changefreq": "monthly",
                "priority": "0.6",
            }
        )
        for municipio_key, municipio in provincia.items():
            # Página hub de municipio
            urls.append(
                {
                    "loc": f"{base_url}/{provincia_key}/{municipio_key}",
                    "lastmod": geo,
                    "changefreq": "monthly",
                    "priority": "0.6",
                }
            )
            for localidad_key in municipio.keys():
                urls.append(
                    {
                        "loc": f"{base_url}/{provincia_key}/{municipio_key}/{localidad_key}",
                        "lastmod": geo,
                        "changefreq": "monthly",
                        "priority": "0.7",
                    }
                )

    for industria_key in industrias_data.industrias.keys():
        urls.append(
            {
                "loc": f"{base_url}/industria/{industria_key}",
                "lastmod": fecha("data/meta/industrias.yaml", "data/seo/plantillas_industria.yaml"),
                "changefreq": "monthly",
                "priority": "0.7",
            }
        )

    # Los cursos sostienen la actividad docente, no el embudo comercial: se mantienen
    # indexables pero por debajo de casos, guías y landings de servicio.
    for curso in cursos_service.get_cursos_publicos():
        urls.append(
            {
                "loc": f"{base_url}/cursos/{curso.slug}",
                "lastmod": fecha(f"data/core/cursos/{curso.slug}"),
                "changefreq": "monthly",
                "priority": "0.4",
            }
        )

    for instructor_id in cursos_service.get_instructores_dict().keys():
        urls.append(
            {
                "loc": f"{base_url}/cursos/instructor/{instructor_id}",
                "lastmod": fecha("data/core/instructores.yaml"),
                "changefreq": "monthly",
                "priority": "0.3",
            }
        )

    for caso in cursos_service.get_casos():
        urls.append(
            {
                "loc": f"{base_url}/casos/{caso.slug}",
                "lastmod": fecha(f"data/core/casos/{caso.slug}"),
                "changefreq": "monthly",
                "priority": "0.9",
            }
        )

    for guia in cursos_service.get_guias():
        urls.append(
            {
                "loc": f"{base_url}/guias/{guia.slug}",
                "lastmod": fecha(f"data/core/guias/{guia.slug}"),
                "changefreq": "monthly",
                "priority": "0.9",
            }
        )

    return templates.TemplateResponse(
        request=request, name="sitemap.xml", context={"urls": urls}, media_type="application/xml"
    )
