"""src/infrastructure/plantillas/ctx_cursos.py — Contextos de cursos, instructores y lecciones."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

from typing import Any

from src.adapters.content.presenters.presentador import present_contenido
from src.adapters.lms.presenters.presentador import present_course
from src.adapters.seo.presenters.presentador import resolver_titulo_y_descripcion
from src.application.content.dtos.content_dto import ContenidoModel
from src.application.content.use_cases.data_service import DataService
from src.application.lms.dtos.course_dto import CourseModel, LessonModel, QuizModel
from src.infrastructure.plantillas.ctx_sitio import canonica_ruta


def contexto_listado_cursos(
    contenido: ContenidoModel, service: DataService, *, mostrar_todos: bool = False
) -> tuple[str, dict[str, Any]]:
    """Contexto de `/cursos` (y su variante `?view=all`)."""
    presented = present_contenido(contenido)
    brand_data = presented["brand"]
    content_data = presented["content"]
    courses_data = content_data["courses"]
    cursos_fuente = service.get_cursos() if mostrar_todos else service.get_cursos_publicos()
    cursos = [present_course(c) for c in cursos_fuente if not c.academic_only]
    alumnos_por_anio: list[dict[str, Any]] = (
        [
            {"anio": anio, "cursos": [present_course(c) for c in grupo]}
            for anio, grupo in service.get_cursos_academicos_por_anio().items()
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
        "canonical_url": canonica_ruta("/cursos"),
        "site_name": brand_data["brandName"],
        "og_image": presented["seo"]["og_image"],
        "og_image_width": 1200,
        "og_image_height": 630,
    }
    return "cursos/list.html", {
        "brand": brand_data,
        "content": content_data,
        "courses": courses_data,
        "cursos": cursos,
        "alumnos_por_anio": alumnos_por_anio,
        "mostrando_todos": mostrar_todos,
        "page_robots": "noindex, nofollow" if mostrar_todos else "index,follow",
        "seo": seo,
        "footer": presented.get("footer"),
    }


def contexto_instructor(
    contenido: ContenidoModel, service: DataService, instructor_id: str
) -> tuple[str, dict[str, Any]]:
    """Contexto de `/cursos/instructor/{instructor_id}`."""
    instructor = service.get_instructor_por_id(instructor_id)
    if not instructor:
        raise ValueError(f"Instructor no encontrado: {instructor_id}")
    presented = present_contenido(contenido)
    brand_data = presented["brand"]
    content_data = presented["content"]
    cursos = [present_course(c) for c in service.get_cursos_publicos() if c.instructor.id == instructor_id]
    return "cursos/instructor.html", {
        "brand": brand_data,
        "content": content_data,
        "courses": content_data["courses"],
        "instructor": instructor.model_dump(),
        "cursos": cursos,
        "seo": {
            "title": f"Instructor: {instructor.name} | DataMaq",
            "description": instructor.bio[:150],
            "canonical_url": canonica_ruta(f"/cursos/instructor/{instructor_id}"),
            "site_name": brand_data["brandName"],
            "og_image": presented["seo"]["og_image"],
            "og_image_width": 1200,
            "og_image_height": 630,
        },
        "footer": presented.get("footer"),
    }


def _lecciones_publicadas(curso: CourseModel) -> list[LessonModel | QuizModel]:
    """En orden y sin las que se anuncian pero todavía no se escribieron."""
    return [
        item for section in curso.sections for chapter in section.chapters for item in chapter.items if item.disponible
    ]


def contexto_detalle_curso(
    contenido: ContenidoModel, service: DataService, curso_slug: str
) -> tuple[str, dict[str, Any]]:
    """Contexto de `/cursos/{curso_slug}`."""
    curso = service.get_curso_por_slug(curso_slug)
    if not curso:
        raise ValueError(f"Curso no encontrado: {curso_slug}")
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
        "canonical_url": canonica_ruta(f"/cursos/{curso_slug}"),
        "site_name": brand_data["brandName"],
        "og_image": presented_c["og_image"] or presented["seo"]["og_image"],
        "og_image_width": 1200,
        "og_image_height": 630,
    }
    return "cursos/detail.html", {
        "brand": brand_data,
        "content": content_data,
        "courses": content_data["courses"],
        "curso": presented_c,
        "page_robots": "noindex, nofollow" if curso.academic_only else "index,follow",
        "primera_leccion": next((item.slug for item in _lecciones_publicadas(curso)), None),
        "seo": seo,
        "footer": presented.get("footer"),
    }


def contexto_leccion(
    contenido: ContenidoModel, service: DataService, curso_slug: str, leccion_slug: str
) -> tuple[str, dict[str, Any]]:
    """Contexto de `/cursos/{curso_slug}/{leccion_slug}`."""
    resultado = service.get_leccion(curso_slug, leccion_slug)
    if not resultado:
        raise ValueError(f"Lección no encontrada: {curso_slug}/{leccion_slug}")
    curso, leccion = resultado
    presented = present_contenido(contenido)
    brand_data = presented["brand"]
    content_data = presented["content"]
    presented_c = present_course(curso)
    page_robots = "noindex, nofollow" if curso.academic_only else "noindex, follow"
    all_lessons = _lecciones_publicadas(curso)
    prev_lesson: LessonModel | QuizModel | None = None
    next_lesson: LessonModel | QuizModel | None = None
    for i, item in enumerate(all_lessons):
        if item.id == leccion.id:
            if i > 0:
                prev_lesson = all_lessons[i - 1]
            if i < len(all_lessons) - 1:
                next_lesson = all_lessons[i + 1]
            break
    return "cursos/lesson.html", {
        "brand": brand_data,
        "content": content_data,
        "courses": content_data["courses"],
        "curso": presented_c,
        "leccion": leccion.model_dump(),
        "prev_lesson": prev_lesson.model_dump() if prev_lesson else None,
        "next_lesson": next_lesson.model_dump() if next_lesson else None,
        "seo": {
            "title": f"{leccion.title} - Curso: {presented_c['title']} | DataMaq",
            "description": (
                f"Lección sobre {leccion.title} en el curso {presented_c['title']}. Cursado gratuito en DataMaq."
            ),
            "canonical_url": canonica_ruta(f"/cursos/{curso_slug}/{leccion_slug}"),
            "site_name": brand_data["brandName"],
            "og_image": presented_c["og_image"] or presented["seo"]["og_image"],
            "og_image_width": 1200,
            "og_image_height": 630,
        },
        "page_robots": page_robots,
        "footer": presented.get("footer"),
    }
