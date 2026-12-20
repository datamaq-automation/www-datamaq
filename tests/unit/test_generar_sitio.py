"""tests/unit/test_generar_sitio.py — Pruebas del motor Jinja2 centralizado y generador estático."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from src.infrastructure.cli import generar_sitio as cli_generar_sitio
from src.infrastructure.plantillas.generador import generar_sitio_publico
from src.infrastructure.plantillas.motor import leer_pagina_publica, ruta_archivo_publico, url_para


def test_ruta_archivo_publico_mapea_rutas(tmp_path: Path) -> None:
    assert ruta_archivo_publico("/", tmp_path) == tmp_path / "index.html"
    assert ruta_archivo_publico("/contact", tmp_path) == tmp_path / "contact" / "index.html"
    assert ruta_archivo_publico("/casos/mi-caso", tmp_path) == tmp_path / "casos" / "mi-caso" / "index.html"
    assert ruta_archivo_publico("/sitemap.xml", tmp_path) == tmp_path / "sitemap.xml"
    assert ruta_archivo_publico("/404.html", tmp_path) == tmp_path / "404.html"


def test_url_para_resuelve_rutas_principales() -> None:
    assert url_para("root") == "/"
    assert url_para("static", path="css/index.css") == "/static/css/index.css"
    assert url_para("detalle_curso", curso_slug="python") == "/cursos/python"
    assert url_para("detalle_caso", caso_slug="caso-1") == "/casos/caso-1"
    assert url_para("detalle_guia", guia_slug="guia-1") == "/guias/guia-1"
    assert url_para("detalle_instructor", instructor_id="agustin") == "/cursos/instructor/agustin"
    assert url_para("vista_leccion", curso_slug="python", leccion_slug="intro") == "/cursos/python/intro"


def test_generar_sitio_publico_crea_paginas_clave(tmp_path: Path) -> None:
    generados = generar_sitio_publico(public_dir=tmp_path)

    assert len(generados) > 10
    assert (tmp_path / "index.html").is_file()
    assert (tmp_path / "contact" / "index.html").is_file()
    assert (tmp_path / "sitemap.xml").is_file()
    assert (tmp_path / "404.html").is_file()
    assert (tmp_path / "500.html").is_file()
    assert leer_pagina_publica("/", public_dir=tmp_path) is not None
    assert leer_pagina_publica("/no-existe", public_dir=tmp_path) is None


def test_cli_generar_sitio_main_retorna_cero(tmp_path: Path) -> None:
    with patch("src.infrastructure.cli.generar_sitio.generar_sitio_publico", return_value=[tmp_path / "index.html"]):
        assert cli_generar_sitio.main() == 0
