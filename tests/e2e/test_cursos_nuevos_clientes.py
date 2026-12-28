"""tests/e2e/test_cursos_nuevos_clientes.py — Cursos nuevos para clientes/leads.

Valida el contenido de datos y rutas de:
1. Uso de Gemini, Claude y ChatGPT con MCP y Skills Locales (ia-mcp-skills-productividad)
2. Profundización en OpenCode (opencode-profundizacion)
"""

import os
import re
from typing import cast

import pytest
from httpx import ASGITransport, AsyncClient

from src.application.content.use_cases.data_service import DataService
from src.application.lms.dtos.course_dto import CourseModel, LessonModel
from src.infrastructure.composicion.content import crear_data_service
from src.infrastructure.fastapi.app import app

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MONTO = re.compile(r"\$\s?\d|\d[\d.]*\s?(ARS|USD|pesos)", re.IGNORECASE)

CURSOS_NUEVOS: list[dict[str, str | list[str]]] = [
    {
        "slug": "ia-mcp-skills-productividad",
        "title": "Uso de Gemini, Claude y ChatGPT con MCP y Skills Locales",
        "lecciones": [
            "1.1 Model Context Protocol (MCP): Conectando LLMs con el mundo real",
            "2.1 Skills locales: ejecución determinística y optimización de contexto",
            "3.1 Puesta en marcha práctica con Gemini, Claude y ChatGPT",
        ],
    },
    {
        "slug": "opencode-profundizacion",
        "title": "Profundización en OpenCode: Agentes de IA y Automatización Técnica",
        "lecciones": [
            "1.1 Arquitectura de OpenCode: Modos Plan y Build en la terminal",
            "2.1 Directivas de proyecto y AGENTS.md: gobernanza sin alucinaciones",
            "3.1 Modo Headless, scripts y automatización de CI/CD",
        ],
    },
]


def _data_service() -> DataService:
    return crear_data_service(data_dir="data")


def _lessons(curso: CourseModel) -> list[LessonModel]:
    lecciones: list[LessonModel] = []
    for seccion in curso.sections:
        for chapter in seccion.chapters:
            for item in chapter.items:
                if item.type == "lesson":
                    lecciones.append(cast(LessonModel, item))
    return lecciones


@pytest.mark.parametrize("curso_info", CURSOS_NUEVOS)
def test_cursos_nuevos_existen_y_son_publicos(curso_info: dict[str, str | list[str]]) -> None:
    slug = cast(str, curso_info["slug"])
    title = cast(str, curso_info["title"])
    service = _data_service()
    curso = service.get_curso_por_slug(slug)

    assert curso is not None, f"No se encontró el curso '{slug}'"
    assert curso.title == title
    assert curso.academic_only is False
    assert curso.price == 0.0
    assert curso.instructor.id == "agustin-bustos"


@pytest.mark.parametrize("curso_info", CURSOS_NUEVOS)
def test_cursos_nuevos_lecciones_correctas_y_con_contenido(
    curso_info: dict[str, str | list[str]],
) -> None:
    slug = cast(str, curso_info["slug"])
    lecciones_esperadas = cast(list[str], curso_info["lecciones"])
    service = _data_service()
    curso = service.get_curso_por_slug(slug)
    assert curso is not None

    lecciones = _lessons(curso)
    assert [item.title for item in lecciones] == lecciones_esperadas

    curso_dir = os.path.join(BASE, "data", "core", "cursos", slug, "lecciones")
    for item in lecciones:
        assert item.content_file is not None
        file_path = os.path.join(curso_dir, item.content_file)
        assert os.path.isfile(file_path), f"Archivo {file_path} no existe"
        with open(file_path, encoding="utf-8") as f:
            contenido = f.read()
        assert len(contenido.strip()) > 0
        assert not MONTO.search(contenido), f"Monto inventado en {item.content_file}"

    # Última lección incluye CTA a contacto
    ultima = lecciones[-1]
    with open(os.path.join(curso_dir, ultima.content_file or ""), encoding="utf-8") as f:
        assert "](/contact)" in f.read()


@pytest.mark.parametrize("curso_info", CURSOS_NUEVOS)
@pytest.mark.asyncio
async def test_cursos_nuevos_rutas_http_y_sitemap(
    curso_info: dict[str, str | list[str]],
) -> None:
    slug = cast(str, curso_info["slug"])
    title = cast(str, curso_info["title"])
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # Aparece en catálogo público
        catalog_res = await ac.get("/cursos")
        assert catalog_res.status_code == 200
        assert title in catalog_res.text

        # Detalle del curso
        detail_res = await ac.get(f"/cursos/{slug}")
        assert detail_res.status_code == 200
        assert title in detail_res.text
        assert "noindex, nofollow" not in detail_res.text

        # Sitemap
        sitemap_res = await ac.get("/sitemap.xml")
        assert sitemap_res.status_code == 200
        assert f"https://datamaq.com.ar/cursos/{slug}" in sitemap_res.text
