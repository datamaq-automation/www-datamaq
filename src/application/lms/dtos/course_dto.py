"""src/application/lms/dtos/course_dto.py — DTOs de Pydantic para el subdominio de cursos (LMS), lecciones e instructores."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from typing import Literal

from pydantic import BaseModel, Field, computed_field, model_validator


class InstructorSocialLinksModel(BaseModel):
    linkedin: str | None = None
    github: str | None = None
    twitter: str | None = None
    website: str | None = None


class InstructorModel(BaseModel):
    id: str
    name: str
    role: str
    photo: str
    photo_width: int | None = None
    photo_height: int | None = None
    bio: str
    social_links: InstructorSocialLinksModel | None = None


class InstructoresContainerModel(BaseModel):
    instructores: list[InstructorModel]


class LessonModel(BaseModel):
    type: Literal["lesson"] = "lesson"
    id: str
    slug: str
    title: str = Field(..., min_length=1)
    duration: str
    content_type: str = "markdown"
    video_url: str | None = None
    content: str | None = None
    content_file: str | None = None

    @computed_field
    @property
    def disponible(self) -> bool:
        """Falso si todavía no se escribió: se anuncia en el temario, sin enlace ni página."""
        return bool(self.content or self.video_url)


class QuestionModel(BaseModel):
    id: str
    question: str
    type: str  # "single_choice" | "true_false"
    options: list[str]
    correct_option: int  # Índice de la opción correcta (0-indexed)
    explanation: str | None = None


class QuizModel(BaseModel):
    type: Literal["quiz"] = "quiz"
    id: str
    slug: str
    title: str = Field(..., min_length=1)
    duration: str
    questions: list[QuestionModel]
    disponible: bool = True


class CourseChapterModel(BaseModel):
    id: str
    title: str
    description: str | None = None
    items: list[LessonModel | QuizModel]


class CourseSectionModel(BaseModel):
    id: str
    title: str
    description: str | None = None
    chapters: list[CourseChapterModel]


class CourseModel(BaseModel):
    id: str
    slug: str
    title: str = Field(..., min_length=1)
    description_short: str = Field(..., min_length=1)
    description_long: str = Field(..., min_length=1)
    duration: str
    level: str
    language: str = "Español"
    price: float = 0.0
    og_image: str | None = None
    og_image_width: int | None = None
    og_image_height: int | None = None
    featured: bool = False
    academic_only: bool = False
    anio_escolar: int | None = None
    instructor: InstructorModel
    sections: list[CourseSectionModel]
    seo_title: str | None = None
    """Title SEO completo (se usa tal cual). Si falta, se arma con el título + marca."""
    meta_description: str | None = None
    """Meta description SEO. Si falta, se usa el subtítulo o la descripción visible."""

    @model_validator(mode="after")
    def validar_anio_escolar(self) -> "CourseModel":
        """Los cursos de alumnos deben indicar 4to, 5to o 6to año; los de clientes no tienen año."""
        if self.academic_only:
            if self.anio_escolar not in (4, 5, 6):
                raise ValueError(
                    f"curso académico '{self.slug}' requiere anio_escolar 4, 5 o 6 (recibido: {self.anio_escolar})"
                )
        elif self.anio_escolar is not None:
            raise ValueError(f"curso de clientes '{self.slug}' no debe declarar anio_escolar")
        return self


class CursosContainerModel(BaseModel):
    cursos: list[CourseModel]


class CoursesHeroModel(BaseModel):
    badge: str
    title: str
    subtitle: str
    assistance_cta_label: str
    assistance_cta_href: str
    seo_title: str | None = None
    """Title SEO completo (se usa tal cual). Si falta, se arma con el título + marca."""
    meta_description: str | None = None
    """Meta description SEO. Si falta, se usa el subtítulo o la descripción visible."""
