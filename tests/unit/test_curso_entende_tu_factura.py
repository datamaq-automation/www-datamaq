"""tests/unit/test_curso_entende_tu_factura.py — Curso público "Entendé tu factura de energía".

Validan el contenido de datos (data/core/cursos/entende-tu-factura-energia/) contra el
modelo de dominio (CourseModel) y el loader DataService, y las reglas de redacción de la
spec cursos-economicos-clientes (D5 y "sin precios inventados", AGENTS §7.4).
Siguen el patrón de tests/e2e/test_curso_electronica_industrial.py.
"""

import os
import re
from typing import cast

from src.application.content.use_cases.data_service import DataService
from src.application.lms.dtos.course_dto import CourseModel, LessonModel
from src.infrastructure.composicion.content import crear_data_service

CURSO_SLUG = "entende-tu-factura-energia"
CURSO_TITLE = "Entendé tu factura de energía"

TITULOS_LECCIONES_ESPERADOS = [
    "1.1 Qué se paga en tu factura: energía, potencia y franjas horarias",
    "2.1 Potencia contratada y demanda de 15 minutos: cuándo pagás de más",
]

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CURSO_DIR = os.path.join(BASE, "data", "core", "cursos", CURSO_SLUG)
GUIAS_DIR = os.path.join(BASE, "data", "core", "guias")

# AGENTS §7.4: no publicar cifras monetarias inventadas.
MONTO = re.compile(r"\$\s?\d|\d[\d.]*\s?(ARS|USD|pesos)", re.IGNORECASE)


def _data_service() -> DataService:
    return crear_data_service(data_dir="data")


def _curso() -> CourseModel | None:
    return _data_service().get_curso_por_slug(CURSO_SLUG)


def _lessons(curso: CourseModel) -> list[LessonModel]:
    lecciones: list[LessonModel] = []
    for seccion in curso.sections:
        for chapter in seccion.chapters:
            for item in chapter.items:
                if item.type == "lesson":
                    lecciones.append(cast(LessonModel, item))
    return lecciones


def _leer(content_file: str) -> str:
    with open(os.path.join(CURSO_DIR, "lecciones", content_file), encoding="utf-8") as f:
        return f.read()


def test_curso_existe_en_catalogo():
    assert _curso() is not None, f"No se encontró el curso con slug '{CURSO_SLUG}'"


def test_curso_es_publico_y_gratuito():
    curso = _curso()
    assert curso is not None
    assert curso.title == CURSO_TITLE
    assert curso.academic_only is False
    assert curso.price == 0.0
    assert curso.instructor.id == "agustin-bustos"


def test_curso_tiene_dos_lecciones_en_orden():
    curso = _curso()
    assert curso is not None
    lecciones = _lessons(curso)
    assert [item.title for item in lecciones] == TITULOS_LECCIONES_ESPERADOS


def test_lecciones_content_file_existen_y_no_vacias():
    curso = _curso()
    assert curso is not None
    for item in _lessons(curso):
        assert item.content_file is not None
        contenido = _leer(item.content_file)
        assert len(contenido.strip()) > 0, f"{item.content_file} está vacío"


def test_lecciones_tienen_ejemplo_rotulado_y_que_hacer():
    curso = _curso()
    assert curso is not None
    for item in _lessons(curso):
        assert item.content_file is not None
        contenido = _leer(item.content_file)
        assert "### Ejemplo ilustrativo" in contenido, item.content_file
        assert "### Qué hacer" in contenido, item.content_file


def test_lecciones_sin_montos_inventados():
    curso = _curso()
    assert curso is not None
    for item in _lessons(curso):
        assert item.content_file is not None
        assert not MONTO.search(_leer(item.content_file)), item.content_file


def test_enre_solo_asociado_a_edenor_o_edesur():
    """D5: cada línea que cita ENRE debe nombrar Edenor o Edesur; EDELAP usa OCEBA."""
    curso = _curso()
    assert curso is not None
    for item in _lessons(curso):
        assert item.content_file is not None
        for linea in _leer(item.content_file).splitlines():
            if "ENRE" in linea:
                assert re.search(r"Edenor|Edesur", linea), (item.content_file, linea)


def test_edelap_no_tiene_porcentajes_de_recargo():
    """D5: para EDELAP no se citan porcentajes; se remite al cuadro tarifario del OCEBA."""
    curso = _curso()
    assert curso is not None
    for item in _lessons(curso):
        assert item.content_file is not None
        for linea in _leer(item.content_file).splitlines():
            if "EDELAP" in linea:
                assert "%" not in linea, (item.content_file, linea)


def test_enlaces_a_guias_existen():
    curso = _curso()
    assert curso is not None
    for item in _lessons(curso):
        assert item.content_file is not None
        for slug in re.findall(r"\]\(/guias/([a-z0-9-]+)\)", _leer(item.content_file)):
            assert os.path.isfile(os.path.join(GUIAS_DIR, slug, "guia.yaml")), slug


def test_cta_final_apunta_a_contacto():
    curso = _curso()
    assert curso is not None
    ultima = _lessons(curso)[-1]
    assert ultima.content_file is not None
    assert "](/contact)" in _leer(ultima.content_file)


def test_leccion_1_energia_en_tres_franjas_y_potencia_segun_distribuidora():
    """Energía (T3/T5): punta, resto y valle. Potencia: sin franjas en Edenor y Edesur; en EDELAP, punta y fuera."""
    curso = _curso()
    assert curso is not None
    contenido = _leer(_lessons(curso)[0].content_file or "")
    assert "tres franjas" in contenido
    assert "punta, resto y valle" in contenido
    assert "en Edenor y Edesur no se divide por franjas" in contenido
    assert "En EDELAP" in contenido
    assert "dos franjas" not in contenido
    assert "Energía en punta / resto / valle" in contenido
