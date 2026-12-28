"""tests/e2e/test_cursos_anio_escolar.py — Año escolar de los cursos de alumnos (4to, 5to y 6to).

Cubre:
- Validación de `anio_escolar` en CourseModel (obligatorio para alumnos, nulo para clientes).
- Agrupación por año con datos de prueba.
- Agrupación sobre los cursos reales de data/.
"""

from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

from src.application.lms.dtos.course_dto import CourseModel
from src.application.lms.use_cases.lms_loader import agrupar_cursos_academicos_por_anio
from src.infrastructure.composicion.content import crear_data_service
from src.infrastructure.fastapi.app import app


def _curso_dict(slug: str, academic_only: bool, anio_escolar: int | None) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": slug,
        "slug": slug,
        "title": f"Curso {slug}",
        "description_short": "Resumen",
        "description_long": "Descripción larga",
        "duration": "1 hora",
        "level": "Inicial",
        "academic_only": academic_only,
        "instructor": {
            "id": "inst",
            "name": "Instructor",
            "role": "Docente",
            "photo": "/static/x.webp",
            "bio": "Bio",
        },
        "sections": [],
    }
    if anio_escolar is not None:
        data["anio_escolar"] = anio_escolar
    return data


def _curso(slug: str, academic_only: bool, anio_escolar: int | None) -> CourseModel:
    return CourseModel.model_validate(_curso_dict(slug, academic_only, anio_escolar))


@pytest.mark.parametrize("anio", [4, 5, 6])
def test_curso_academico_acepta_4_5_o_6(anio: int) -> None:
    curso = _curso("alumno", academic_only=True, anio_escolar=anio)
    assert curso.anio_escolar == anio


def test_curso_academico_sin_anio_falla() -> None:
    with pytest.raises(ValidationError, match="requiere anio_escolar 4, 5 o 6"):
        _curso("alumno-sin-anio", academic_only=True, anio_escolar=None)


@pytest.mark.parametrize("anio", [3, 7, 0])
def test_curso_academico_con_anio_fuera_de_rango_falla(anio: int) -> None:
    with pytest.raises(ValidationError, match="requiere anio_escolar 4, 5 o 6"):
        _curso("alumno-fuera-rango", academic_only=True, anio_escolar=anio)


def test_curso_de_clientes_sin_anio_es_valido() -> None:
    curso = _curso("cliente", academic_only=False, anio_escolar=None)
    assert curso.anio_escolar is None


def test_curso_de_clientes_con_anio_falla() -> None:
    with pytest.raises(ValidationError, match="no debe declarar anio_escolar"):
        _curso("cliente-con-anio", academic_only=False, anio_escolar=4)


def test_agrupacion_por_anio_con_datos_de_prueba() -> None:
    cursos = [
        _curso("so-inicial", academic_only=True, anio_escolar=4),
        _curso("so-intermedio", academic_only=True, anio_escolar=4),
        _curso("le-basico", academic_only=True, anio_escolar=5),
        _curso("me-inicial", academic_only=True, anio_escolar=6),
        _curso("cliente-factura", academic_only=False, anio_escolar=None),
    ]

    grupos = agrupar_cursos_academicos_por_anio(cursos)

    assert list(grupos.keys()) == [4, 5, 6]
    assert [c.slug for c in grupos[4]] == ["so-inicial", "so-intermedio"]
    assert [c.slug for c in grupos[5]] == ["le-basico"]
    assert [c.slug for c in grupos[6]] == ["me-inicial"]


def test_agrupacion_mantiene_años_vacios_y_excluye_clientes() -> None:
    cursos = [
        _curso("cliente-a", academic_only=False, anio_escolar=None),
        _curso("le-basico", academic_only=True, anio_escolar=5),
    ]

    grupos = agrupar_cursos_academicos_por_anio(cursos)

    assert grupos[4] == []
    assert [c.slug for c in grupos[5]] == ["le-basico"]
    assert grupos[6] == []


def test_agrupacion_sobre_cursos_reales() -> None:
    grupos = crear_data_service(data_dir="data").get_cursos_academicos_por_anio()

    assert sorted(c.slug for c in grupos[4]) == [
        "laboratorio-sistemas-operativos-avanzado",
        "laboratorio-sistemas-operativos-inicial",
        "laboratorio-sistemas-operativos-intermedio",
    ]
    assert sorted(c.slug for c in grupos[5]) == [
        "lenguajes-electronicos-avanzado",
        "lenguajes-electronicos-basico",
        "lenguajes-electronicos-intermedio",
    ]
    assert sorted(c.slug for c in grupos[6]) == [
        "electronica-industrial-inicial",
        "maquinas-electricas-automatismos-avanzado",
        "maquinas-electricas-automatismos-inicial",
        "maquinas-electricas-automatismos-intermedio",
    ]


@pytest.mark.asyncio
async def test_listado_todos_agrupa_alumnos_por_anio() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/cursos?view=all")

    assert response.status_code == 200
    html = response.text
    h4 = html.index("Cátedras técnicas: 4to año")
    h5 = html.index("Cátedras técnicas: 5to año")
    h6 = html.index("Cátedras técnicas: 6to año")
    assert h4 < h5 < h6
    assert h4 < html.index("Laboratorio de Sistemas Operativos: Nivel Inicial") < h5
    assert h5 < html.index("Lenguajes Electrónicos: Nivel Básico") < h6
    assert h6 < html.index("Electrónica Industrial: Nivel Inicial")


@pytest.mark.asyncio
async def test_listado_publico_no_muestra_secciones_de_alumnos() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/cursos")

    assert response.status_code == 200
    assert "Cátedras técnicas" not in response.text
    assert "Entendé tu factura de energía" in response.text
