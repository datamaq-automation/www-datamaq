"""src/infrastructure/fastapi/routers/course_routes.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from src.application.content.use_cases.data_service import DataService
from src.infrastructure.fastapi.dependencies import get_cursos_service, respuesta_publica
from src.infrastructure.plantillas.motor import leer_pagina_publica
from src.infrastructure.plantillas.urls_seo import destino_redireccion, query_no_canonica

router = APIRouter(prefix="/cursos", tags=["cursos"])


@router.api_route("", methods=["GET", "HEAD"])
async def listado_cursos(request: Request, view: str | None = None) -> Response:
    if view == "all":
        return respuesta_publica("/cursos/todos.html")
    if query_no_canonica(request.query_params):
        html = leer_pagina_publica("/cursos")
        if html is None:
            raise HTTPException(status_code=404, detail="Página no encontrada")
        html = html.replace(
            "<meta name='robots' content='index,follow'>", "<meta name='robots' content='noindex, follow'>"
        )
        return HTMLResponse(content=html)
    return respuesta_publica("/cursos")


@router.api_route("/instructor", methods=["GET", "HEAD"])
@router.api_route("/instructor/", methods=["GET", "HEAD"])
async def redireccionar_instructor_por_defecto(cursos_service: DataService = Depends(get_cursos_service)):
    instructores = list(cursos_service.get_instructores_dict().values())
    if not instructores:
        raise HTTPException(status_code=404, detail="No se encontraron instructores")
    default_id = instructores[0].id
    return RedirectResponse(url=f"/cursos/instructor/{default_id}", status_code=307)


@router.api_route("/instructor/{instructor_id}", methods=["GET", "HEAD"])
async def detalle_instructor(
    instructor_id: str,
    cursos_service: DataService = Depends(get_cursos_service),
) -> Response:
    if not cursos_service.get_instructor_por_id(instructor_id):
        raise HTTPException(status_code=404, detail="Instructor no encontrado")
    return respuesta_publica(f"/cursos/instructor/{instructor_id}")


@router.api_route("/{curso_slug}", methods=["GET", "HEAD"])
async def detalle_curso(
    request: Request,
    curso_slug: str,
    cursos_service: DataService = Depends(get_cursos_service),
) -> Response:
    if not cursos_service.get_curso_por_slug(curso_slug):
        return _curso_retirado(request.url.path, cursos_service)
    return respuesta_publica(f"/cursos/{curso_slug}")


@router.api_route("/{curso_slug}/{leccion_slug}", methods=["GET", "HEAD"])
async def vista_leccion(
    request: Request,
    curso_slug: str,
    leccion_slug: str,
    cursos_service: DataService = Depends(get_cursos_service),
) -> Response:
    resultado = cursos_service.get_leccion(curso_slug, leccion_slug)
    if not resultado:
        return _curso_retirado(request.url.path, cursos_service)
    if not resultado[1].disponible:
        # No es un 301: la lección va a existir, y el navegador guardaría la redirección.
        raise HTTPException(status_code=404, detail="Lección sin publicar")
    return respuesta_publica(f"/cursos/{curso_slug}/{leccion_slug}")


@router.api_route("/{path:path}", methods=["GET", "HEAD"])
async def catch_all_cursos_legacy(
    request: Request, path: str, cursos_service: DataService = Depends(get_cursos_service)
) -> RedirectResponse:
    return _curso_retirado(request.url.path, cursos_service)


def _curso_retirado(path: str, cursos_service: DataService) -> RedirectResponse:
    """URL de curso o lección que ya no existe.

    301 al equivalente vigente: el de data/config/redirects.yaml, la forma sin
    .html o, para una lección vieja, su curso (o el reemplazo del curso retirado).
    Sin equivalente, 410: un 301 masivo a /cursos Google lo trata como soft-404.
    """
    redirects = cursos_service.get_redirects()
    destino = destino_redireccion(path, redirects)
    if not destino:
        partes = path.removeprefix("/cursos/").split("/")
        curso_path = f"/cursos/{partes[0]}"
        if len(partes) > 1 and cursos_service.get_curso_por_slug(partes[0]):
            destino = curso_path
        elif len(partes) > 1:
            destino = redirects.get(curso_path)
    if not destino:
        raise HTTPException(status_code=410, detail="Curso o lección retirados")
    return RedirectResponse(url=destino, status_code=301)
