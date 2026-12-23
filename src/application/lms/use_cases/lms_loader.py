"""src/application/lms/use_cases/lms_loader.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

import os
from typing import Any

import yaml

from src.application.content.use_cases.markdown_parser import MarkdownParser
from src.application.lms.dtos.course_dto import (
    CourseModel,
    CursosContainerModel,
    InstructoresContainerModel,
    InstructorModel,
    LessonModel,
    QuizModel,
)
from src.application.lms.mappers.course_mapper import to_course_model

ANIOS_ESCOLARES_ALUMNOS: tuple[int, ...] = (4, 5, 6)


def agrupar_cursos_academicos_por_anio(cursos: list[CourseModel]) -> dict[int, list[CourseModel]]:
    """Agrupa los cursos de alumnos por año escolar (4, 5 y 6). Los de clientes se ignoran."""
    grupos: dict[int, list[CourseModel]] = {anio: [] for anio in ANIOS_ESCOLARES_ALUMNOS}
    for curso in cursos:
        if curso.academic_only and curso.anio_escolar in grupos:
            grupos[curso.anio_escolar].append(curso)
    return grupos


class LmsLoader:
    """Lee cursos, lecciones e instructores."""

    def __init__(self, data_dir: str | None = None) -> None:
        self.data_dir: str = data_dir if data_dir is not None else "data"
        self.instructors_path = os.path.join(self.data_dir, "core", "instructores.yaml")
        self.courses_dir = os.path.join(self.data_dir, "core", "cursos")
        self.markdown_parser = MarkdownParser()
        self._cached_cursos: CursosContainerModel | None = None
        self._cached_instructores: dict[str, InstructorModel] | None = None

    def get_cursos_container(self) -> CursosContainerModel:
        if self._cached_cursos is None:
            cursos_list: list[CourseModel] = []
            instructores = self.get_instructores_dict()

            if os.path.exists(self.courses_dir):
                for folder_name in sorted(os.listdir(self.courses_dir)):
                    curso_folder_path = os.path.join(self.courses_dir, folder_name)
                    if os.path.isdir(curso_folder_path):
                        curso_yaml_path = os.path.join(curso_folder_path, "curso.yaml")
                        if os.path.exists(curso_yaml_path):
                            with open(curso_yaml_path, encoding="utf-8") as f:
                                curso_data: dict[str, Any] = yaml.safe_load(f) or {}

                                # Cargar lecciones markdown locales al curso
                                if "sections" in curso_data:
                                    for seccion in curso_data["sections"]:
                                        if "chapters" in seccion:
                                            for chapter in seccion["chapters"]:
                                                if "items" in chapter:
                                                    for item in chapter["items"]:
                                                        if item.get("type") == "lesson" and item.get("content_file"):
                                                            file_path = os.path.join(
                                                                curso_folder_path, "lecciones", item["content_file"]
                                                            )
                                                            if os.path.exists(file_path):
                                                                with open(file_path, encoding="utf-8") as cf:
                                                                    raw_markdown = cf.read()
                                                                    item["content"] = self.markdown_parser.to_html(
                                                                        raw_markdown, titulos_desde=2
                                                                    )
                                                            else:
                                                                item["content"] = (
                                                                    f"<p class='error'>Error: No se encontró el archivo de contenido en {file_path}</p>"
                                                                )

                                # Delegar la hidratación/resolución del instructor al mapper
                                course_model = to_course_model(curso_data, instructores)
                                cursos_list.append(course_model)

            self._cached_cursos = CursosContainerModel(cursos=cursos_list)
        return self._cached_cursos

    def get_instructores_dict(self) -> dict[str, InstructorModel]:
        if self._cached_instructores is None:
            with open(self.instructors_path, encoding="utf-8") as f:
                raw_data: dict[str, Any] = yaml.safe_load(f) or {"instructores": []}

            container = InstructoresContainerModel(**raw_data)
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
