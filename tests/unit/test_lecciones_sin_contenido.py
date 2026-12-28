"""tests/unit/test_lecciones_sin_contenido.py — Una lección sin archivo se anuncia, pero no se enlaza ni se publica."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import re
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.infrastructure.composicion.content import crear_data_service
from src.infrastructure.fastapi.app import app
from src.infrastructure.fastapi.dependencies import get_cursos_service
from src.infrastructure.plantillas.generador import generar_sitio_publico

DATOS = Path(__file__).resolve().parents[2] / "data"
CURSO = "entende-tu-factura-energia"
ENLACE = re.compile(r'href="(/cursos/[^"/]+/[^"/#?]+)"')


@pytest.fixture(scope="module")
def datos_incompletos(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Los datos reales, sin el archivo de la primera lección del curso."""
    datos = tmp_path_factory.mktemp("datos") / "data"
    shutil.copytree(DATOS, datos, ignore=shutil.ignore_patterns("*.db*", "leads", "ads"))
    primera = _lecciones(datos)[0]
    (datos / "core/cursos" / CURSO / "lecciones" / str(primera[1])).unlink()
    return datos


@pytest.fixture(scope="module")
def sitio(datos_incompletos: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    destino = tmp_path_factory.mktemp("sitio")
    generar_sitio_publico(public_dir=destino, data_dir=datos_incompletos)
    return destino


def _lecciones(datos: Path) -> list[tuple[str, str | None]]:
    curso = crear_data_service(data_dir=str(datos)).get_curso_por_slug(CURSO)
    assert curso
    return [
        (item.slug, item.content_file)
        for seccion in curso.sections
        for capitulo in seccion.chapters
        for item in capitulo.items
        if item.type == "lesson"
    ]


def test_ninguna_pagina_enlaza_una_leccion_sin_publicar(sitio: Path) -> None:
    """También vale para los datos de hoy: hay lecciones anunciadas que todavía no se escribieron."""
    rotos = {
        f"{pagina.relative_to(sitio)} → {ruta}"
        for pagina in (sitio / "cursos").rglob("*.html")
        for ruta in ENLACE.findall(pagina.read_text(encoding="utf-8"))
        if not (sitio / ruta.lstrip("/") / "index.html").is_file()
    }
    assert rotos == set()


def test_la_leccion_sin_archivo_se_anuncia_como_proxima(sitio: Path, datos_incompletos: Path) -> None:
    primera, segunda = (slug for slug, _ in _lecciones(datos_incompletos)[:2])
    ficha = (sitio / "cursos" / CURSO / "index.html").read_text(encoding="utf-8")
    assert ficha.count("Próximamente") == 1
    assert f'href="/cursos/{CURSO}/{primera}"' not in ficha
    assert re.search(rf'href="/cursos/{CURSO}/{segunda}"[^>]*>Comenzar Curso', ficha)
    assert not (sitio / "cursos" / CURSO / primera).exists()


def test_la_leccion_siguiente_no_cuenta_la_que_falta(sitio: Path, datos_incompletos: Path) -> None:
    """El progreso se calcula sobre los elementos del temario: la que falta no puede impedir llegar al 100 %."""
    lecciones = _lecciones(datos_incompletos)
    pagina = (sitio / "cursos" / CURSO / lecciones[1][0] / "index.html").read_text(encoding="utf-8")
    assert "Próximamente" in pagina
    assert "c-lesson-nav-link--prev" not in pagina
    curso = crear_data_service(data_dir=str(datos_incompletos)).get_curso_por_slug(CURSO)
    assert curso
    total = sum(len(capitulo.items) for seccion in curso.sections for capitulo in seccion.chapters)
    assert pagina.count('<li class="c-lesson-sidebar-lesson-item') == total - 1


def test_ninguna_pagina_muestra_el_error_de_archivo(sitio: Path) -> None:
    for pagina in (sitio / "cursos").rglob("*.html"):
        assert "No se encontró el archivo de contenido" not in pagina.read_text(encoding="utf-8"), pagina


def test_su_direccion_responde_404(datos_incompletos: Path) -> None:
    """404 y no 301: la lección va a existir, y un 301 queda guardado en el navegador."""
    primera, segunda = (slug for slug, _ in _lecciones(datos_incompletos)[:2])
    app.dependency_overrides[get_cursos_service] = lambda: crear_data_service(data_dir=str(datos_incompletos))
    try:
        cliente = TestClient(app, base_url="https://datamaq.com.ar", follow_redirects=False)
        assert cliente.get(f"/cursos/{CURSO}/{primera}").status_code == 404
        assert cliente.get(f"/cursos/{CURSO}/{segunda}").status_code == 200
    finally:
        app.dependency_overrides.pop(get_cursos_service)
