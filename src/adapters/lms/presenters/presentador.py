"""src/adapters/lms/presenters/presentador.py"""

# SPDX-License-Identifier: AGPL-3.0-or-later
from pathlib import Path
from typing import Any

from src.application.content.dtos.content_dto import CasoModel, GuiaModel
from src.application.lms.dtos.course_dto import CourseModel


def present_course(course: CourseModel) -> dict[str, Any]:  # any-justified: contexto de Jinja, sale de model_dump()
    """Prepara un curso para su presentación, inyectando og_image y dimensiones por defecto si faltan."""
    data = course.model_dump()
    if not data.get("og_image"):
        slug = data.get("slug")
        candidatas = (f"/static/og/og-{slug}.jpg", f"/static/media/cursos/og-{slug}.webp") if slug else ()
        data["og_image"] = next(
            (ruta for ruta in candidatas if Path(ruta.lstrip("/")).is_file()),
            "/static/og/og-default.jpg",
        )
    # Definir dimensiones OG estándar si no están presentes
    if not data.get("og_image_width"):
        data["og_image_width"] = 1200
    if not data.get("og_image_height"):
        data["og_image_height"] = 630
    return data


def present_caso(caso: CasoModel) -> dict[str, Any]:  # any-justified: contexto de Jinja, sale de model_dump()
    """Prepara un caso para su presentación, inyectando og_image por defecto si falta."""
    data = caso.model_dump()
    if not data.get("og_image"):
        data["og_image"] = "/static/og-default.webp"
    return data


def present_guia(guia: GuiaModel) -> dict[str, Any]:  # any-justified: contexto de Jinja, sale de model_dump()
    """Prepara una guía técnica para su presentación, inyectando og_image por defecto si falta."""
    data = guia.model_dump()
    if not data.get("og_image"):
        data["og_image"] = "/static/og-default.webp"
    return data
