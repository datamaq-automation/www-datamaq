"""src/infrastructure/fastapi/routers/course_routes.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse

from src.adapters.contenido.presentador import present_contenido
from src.adapters.cursos.presentador import present_course
from src.adapters.seo.presentador import resolver_titulo_y_descripcion
from src.application.content.content_dto import ContenidoModel
from src.application.content.data_service import DataService
from src.application.lms.course_dto import (
    LessonModel,
    QuizModel,
)
from src.infrastructure.fastapi.dependencies import get_contenido, get_cursos_service, templates
from src.infrastructure.fastapi.utils.seo import canonical_url, destino_redireccion, query_no_canonica

router = APIRouter(prefix="/cursos", tags=["cursos"])


@router.api_route("", methods=["GET", "HEAD"])
async def listado_cursos(
    request: Request,
    view: str | None = None,
    contenido: ContenidoModel = Depends(get_contenido),
    cursos_service: DataService = Depends(get_cursos_service),
):
    presented = present_contenido(contenido)
    brand_data = presented["brand"]
    content_data = presented["content"]
    courses_data = content_data["courses"]

    mostrar_todos = view == "all"
    cursos_fuente = cursos_service.get_cursos() if mostrar_todos else cursos_service.get_cursos_publicos()
    cursos = [present_course(c) for c in cursos_fuente if not c.academic_only]
    alumnos_por_anio: list[dict[str, Any]] = (
        [
            {"anio": anio, "cursos": [present_course(c) for c in grupo]}
            for anio, grupo in cursos_service.get_cursos_academicos_por_anio().items()
        ]
        if mostrar_todos
        else []
    )

    titulo_seo, descripcion_seo = resolver_titulo_y_descripcion(
        titulo=courses_data["title"],
        descripcion=courses_data["subtitle"],
        marca=brand_data["brandName"],
        seo_title=courses_data.get("seo_title"),
        meta_description=courses_data.get("meta_description"),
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
    if mostrar_todos:
        seo["meta_robots"] = "noindex, nofollow"
    elif query_no_canonica(request.query_params):
        seo["meta_robots"] = "noindex, follow"

    context: dict[str, Any] = {
        "brand": brand_data,
        "content": content_data,
        "courses": courses_data,
        "cursos": cursos,
        "alumnos_por_anio": alumnos_por_anio,
        "mostrando_todos": mostrar_todos,
        "seo": seo,
        "footer": presented.get("footer"),
    }
    return templates.TemplateResponse(request=request, name="cursos/list.html", context=context)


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
    request: Request,
    instructor_id: str,
    contenido: ContenidoModel = Depends(get_contenido),
    cursos_service: DataService = Depends(get_cursos_service),
):
    instructor = cursos_service.get_instructor_por_id(instructor_id)
    if not instructor:
        raise HTTPException(status_code=404, detail="Instructor no encontrado")

    presented = present_contenido(contenido)
    brand_data = presented["brand"]
    content_data = presented["content"]

    cursos = [present_course(c) for c in cursos_service.get_cursos_publicos() if c.instructor.id == instructor_id]

    seo: dict[str, Any] = {
        "title": f"Instructor: {instructor.name} | DataMaq",
        "description": instructor.bio[:150],
        "canonical_url": canonical_url(request.url),
        "site_name": brand_data["brandName"],
        # La foto del instructor es cuadrada; og-default es su encuadre de 1200×630.
        "og_image": presented["seo"]["og_image"],
        "og_image_width": 1200,
        "og_image_height": 630,
    }

    context: dict[str, Any] = {
        "brand": brand_data,
        "content": content_data,
        "courses": content_data["courses"],
        "instructor": instructor.model_dump(),
        "cursos": cursos,
        "seo": seo,
        "footer": presented.get("footer"),
    }
    return templates.TemplateResponse(request=request, name="cursos/instructor.html", context=context)


@router.api_route("/{curso_slug}", methods=["GET", "HEAD"])
async def detalle_curso(
    request: Request,
    curso_slug: str,
    contenido: ContenidoModel = Depends(get_contenido),
    cursos_service: DataService = Depends(get_cursos_service),
):
    curso = cursos_service.get_curso_por_slug(curso_slug)
    if not curso:
        return _curso_retirado(request.url.path, cursos_service)

    presented = present_contenido(contenido)
    brand_data = presented["brand"]
    content_data = presented["content"]

    presented_c = present_course(curso)

    titulo_seo, descripcion_seo = resolver_titulo_y_descripcion(
        titulo=f"Curso: {presented_c['title']}",
        descripcion=presented_c["description_short"],
        marca=brand_data["brandName"],
        seo_title=curso.seo_title,
        meta_description=curso.meta_description,
    )
    seo: dict[str, Any] = {
        "title": titulo_seo,
        "description": descripcion_seo,
        "canonical_url": canonical_url(request.url),
        "site_name": brand_data["brandName"],
        "og_image": presented_c["og_image"] or presented["seo"]["og_image"],
        "og_image_width": 1200,
        "og_image_height": 630,
    }
    if curso.academic_only:
        seo["meta_robots"] = "noindex, nofollow"

    context: dict[str, Any] = {
        "brand": brand_data,
        "content": content_data,
        "courses": content_data["courses"],
        "curso": presented_c,
        "seo": seo,
        "footer": presented.get("footer"),
    }
    return templates.TemplateResponse(request=request, name="cursos/detail.html", context=context)


@router.api_route("/{curso_slug}/{leccion_slug}", methods=["GET", "HEAD"])
async def vista_leccion(
    request: Request,
    curso_slug: str,
    leccion_slug: str,
    contenido: ContenidoModel = Depends(get_contenido),
    cursos_service: DataService = Depends(get_cursos_service),
):
    resultado = cursos_service.get_leccion(curso_slug, leccion_slug)
    if not resultado:
        return _curso_retirado(request.url.path, cursos_service)

    curso, leccion = resultado
    presented = present_contenido(contenido)
    brand_data = presented["brand"]
    content_data = presented["content"]

    presented_c = present_course(curso)

    meta_robots = "noindex, nofollow" if curso.academic_only else "noindex, follow"
    seo: dict[str, Any] = {
        "title": f"{leccion.title} - Curso: {presented_c['title']} | DataMaq",
        "description": f"Lección sobre {leccion.title} en el curso {presented_c['title']}. Cursado gratuito en DataMaq.",
        "canonical_url": canonical_url(request.url),
        "site_name": brand_data["brandName"],
        "og_image": presented_c["og_image"] or presented["seo"]["og_image"],
        "og_image_width": 1200,
        "og_image_height": 630,
        "meta_robots": meta_robots,
    }

    # Determinamos lección anterior y siguiente para facilitar la navegación fluida
    prev_lesson = None
    next_lesson = None
    all_lessons: list[LessonModel | QuizModel] = []

    for section in curso.sections:
        for chapter in section.chapters:
            for item in chapter.items:
                all_lessons.append(item)

    for i, item in enumerate(all_lessons):
        if item.id == leccion.id:
            if i > 0:
                prev_lesson = all_lessons[i - 1]
            if i < len(all_lessons) - 1:
                next_lesson = all_lessons[i + 1]
            break

    context: dict[str, Any] = {
        "brand": brand_data,
        "content": content_data,
        "courses": content_data["courses"],
        "curso": presented_c,
        "leccion": leccion.model_dump(),
        "prev_lesson": prev_lesson.model_dump() if prev_lesson else None,
        "next_lesson": next_lesson.model_dump() if next_lesson else None,
        "seo": seo,
        "footer": presented.get("footer"),
    }
    return templates.TemplateResponse(request=request, name="cursos/lesson.html", context=context)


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
