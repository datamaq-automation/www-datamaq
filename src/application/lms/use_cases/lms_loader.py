"""src/application/lms/use_cases/lms_loader.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

from typing import cast

from src.application.lms.dtos.course_dto import (
    CourseModel,
    CursosContainerModel,
    InstructoresContainerModel,
    InstructorModel,
    LessonModel,
    QuizModel,
)
from src.application.lms.mappers.course_mapper import to_course_model
from src.domain.content.ports import DatosGateway, HtmlGateway

ANIOS_ESCOLARES_ALUMNOS: tuple[int, ...] = (4, 5, 6)


def agrupar_cursos_academicos_por_anio(cursos: list[CourseModel]) -> dict[int, list[CourseModel]]:
    """Agrupa los cursos de alumnos por año escolar (4, 5 y 6). Los de clientes se ignoran."""
    grupos: dict[int, list[CourseModel]] = {anio: [] for anio in ANIOS_ESCOLARES_ALUMNOS}
    for curso in cursos:
        if curso.academic_only and curso.anio_escolar in grupos:
            grupos[curso.anio_escolar].append(curso)
    return grupos


def _lista(datos: dict[str, object], campo: str) -> list[dict[str, object]]:
    return cast(list[dict[str, object]], datos.get(campo, []))


class LmsLoader:
    """Lee cursos, lecciones e instructores."""

    def __init__(self, datos: DatosGateway, html: HtmlGateway) -> None:
        self.datos = datos
        self.html = html
        self.instructors_path = "core/instructores.yaml"
        self.courses_dir = "core/cursos"
        self._cached_cursos: CursosContainerModel | None = None
        self._cached_instructores: dict[str, InstructorModel] | None = None

    def get_cursos_container(self) -> CursosContainerModel:
        if self._cached_cursos is None:
            rutas = [f"{self.courses_dir}/{carpeta}" for carpeta in self.datos.carpetas(self.courses_dir)]
            cursos = [self._cargar_curso(ruta) for ruta in rutas if self.datos.existe(f"{ruta}/curso.yaml")]
            self._cached_cursos = CursosContainerModel(cursos=cursos)
        return self._cached_cursos

    def _cargar_curso(self, carpeta: str) -> CourseModel:
        curso_data = self.datos.leer(f"{carpeta}/curso.yaml")
        for seccion in _lista(curso_data, "sections"):
            for capitulo in _lista(seccion, "chapters"):
                for item in _lista(capitulo, "items"):
                    if item.get("type") == "lesson" and item.get("content_file"):
                        item["content"] = self._contenido_de_leccion(f"{carpeta}/lecciones/{item['content_file']}")
        return to_course_model(curso_data, self.get_instructores_dict())

    def _contenido_de_leccion(self, ruta: str) -> str | None:
        """None si la lección se anunció en el temario pero todavía no se escribió."""
        if not self.datos.existe(ruta):
            return None
        return self.html.to_html(self.datos.leer_texto(ruta), titulos_desde=2)

    def get_instructores_dict(self) -> dict[str, InstructorModel]:
        if self._cached_instructores is None:
            raw_data = self.datos.leer(self.instructors_path) or {"instructores": []}
            container = InstructoresContainerModel.model_validate(raw_data)
            self._cached_instructores = {inst.id: inst for inst in container.instructores}
        return self._cached_instructores

    def get_cursos(self) -> list[CourseModel]:
        return self.get_cursos_container().cursos

    def get_cursos_publicos(self) -> list[CourseModel]:
        return [c for c in self.get_cursos() if not c.academic_only]

    def get_cursos_academicos_por_anio(self) -> dict[int, list[CourseModel]]:
        return agrupar_cursos_academicos_por_anio(self.get_cursos())

    def get_curso_por_slug(self, slug: str) -> CourseModel | None:
        for curso in self.get_cursos():
            if curso.slug == slug:
                return curso
        return None

    def get_leccion(self, curso_slug: str, leccion_slug: str) -> tuple[CourseModel, LessonModel | QuizModel] | None:
        curso = self.get_curso_por_slug(curso_slug)
        if not curso:
            return None
        for seccion in curso.sections:
            for chapter in seccion.chapters:
                for item in chapter.items:
                    if item.slug == leccion_slug:
                        return curso, item
        return None

    def get_instructor_por_id(self, instructor_id: str) -> InstructorModel | None:
        return self.get_instructores_dict().get(instructor_id)
