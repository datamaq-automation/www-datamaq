"""src/application/lms/mappers/course_mapper.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

from src.application.lms.dtos.course_dto import (
    CourseModel,
    InstructorModel,
)


def to_course_model(curso_data: dict[str, object], instructores: dict[str, InstructorModel]) -> CourseModel:
    """
    Mapea un diccionario crudo de datos de curso a un modelo de dominio CourseModel,
    resolviendo la relación con el instructor correspondiente.
    """
    data = dict(curso_data)
    instructor_id = data.get("instructor_id")

    if isinstance(instructor_id, str) and instructor_id in instructores:
        data["instructor"] = instructores[instructor_id].model_dump()
    else:
        # Fallback seguro
        data["instructor"] = {
            "id": "unknown",
            "name": "Desconocido",
            "role": "Instructor",
            "photo": "/static/media/tecnico-a-cargo.webp",
            "bio": "Instructor de Datamaq",
        }

    return CourseModel.model_validate(data)
