"""tests/unit/test_documentacion_rules.py — Pruebas unitarias para test_documentacion.py."""

from __future__ import annotations

import subprocess
from pathlib import Path

from tests.docs.test_documentacion import (
    verify_docs_ubicacion_y_nombres,
    verify_documentos_citados,
    verify_indice_de_documentos,
    verify_limite_400_lineas,
    verify_links_y_anclas,
    verify_rutas_en_backticks,
    verify_sin_textos_de_data_en_docs,
)


def _write(base: Path, rel: str, content: str = "") -> None:
    target = base / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def test_rutas_en_backticks_detecta_faltantes_y_respeta_excepciones(tmp_path: Path) -> None:
    """Detecta rutas inexistentes entre backticks y caduca excepciones cuando ya existen."""
    _write(tmp_path, "src/main.py", "")
    _write(tmp_path, "docs/guias/uso.md", "Ver `src/main.py` y `src/no_existe.py`.\n")

    errors = verify_rutas_en_backticks(tmp_path)
    assert len(errors) == 1
    assert "src/no_existe.py" in errors[0]

    _write(
        tmp_path,
        "tests/excepciones.py",
        "from dataclasses import dataclass\n"
        "@dataclass(frozen=True)\n"
        "class Excepcion:\n"
        "    regla: str\n"
        "    ruta: str\n"
        "    motivo: str\n"
        "    issue: str\n"
        "EXCEPCIONES = (\n"
        "    Excepcion('test_rutas_en_backticks_existen', 'src/no_existe.py', 'pendiente', 'https://github.com/org/repo/issues/1'),\n"
        ")\n",
    )
    assert verify_rutas_en_backticks(tmp_path) == []


def test_links_y_anclas_detecta_ancla_rota(tmp_path: Path) -> None:
    """Valida que el encabezado destino de #ancla exista en el documento enlazado."""
    _write(tmp_path, "docs/referencia/dest.md", "# Título Principal\n\n## Sección Válida\n")
    _write(
        tmp_path,
        "docs/guias/origen.md",
        "Ver [ok](../referencia/dest.md#seccion-valida) y [roto](../referencia/dest.md#inexistente).\n",
    )

    errors = verify_links_y_anclas(tmp_path)
    assert len(errors) == 1
    assert "#inexistente" in errors[0]


def test_limite_400_lineas_cubre_deploy_y_respeta_generado(tmp_path: Path) -> None:
    """Controla límite de 400 líneas no vacías en docs/ y deploy/, eximiendo generados."""
    cuerpo_largo = "\n".join(f"Línea {i}" for i in range(405))
    _write(tmp_path, "deploy/LEEME.md", cuerpo_largo)
    _write(tmp_path, "docs/referencia/api.md", "<!-- GENERADO por script -->\n" + cuerpo_largo)

    errors = verify_limite_400_lineas(tmp_path)
    assert len(errors) == 1
    assert "deploy/LEEME.md" in errors[0]


def test_sin_textos_de_data_en_docs_detecta_copia(tmp_path: Path) -> None:
    """Detecta textos largos de catálogos YAML/JSON en data/ copiados en docs/."""
    _write(
        tmp_path,
        "data/catalogo.yaml",
        'descripcion: "Caja de cartón corrugado doble onda reforzada para exportación"\n',
    )
    _write(
        tmp_path,
        "docs/referencia/producto.md",
        "Ofrecemos Caja de cartón corrugado doble onda reforzada para exportación.\n",
    )

    errors = verify_sin_textos_de_data_en_docs(tmp_path)
    assert len(errors) == 1
    assert "data/catalogo.yaml" in errors[0]


def test_un_archivo_que_git_ignora_cuenta_como_roto(tmp_path: Path) -> None:
    """El enlace anda en la PC de quien lo escribió y está roto para los demás."""
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    _write(tmp_path, ".gitignore", "docs/privado.md\n")
    _write(tmp_path, "docs/privado.md", "# Interno\n")
    _write(tmp_path, "docs/referencia/publico.md", "# Público\n")
    _write(
        tmp_path,
        "CONTRIBUTING.md",
        "[a](docs/privado.md) [b](docs/referencia/publico.md) [c](docs) `docs/privado.md` `docs/referencia/`\n",
    )
    subprocess.run(["git", "-C", str(tmp_path), "add", "."], check=True)

    assert verify_links_y_anclas(tmp_path) == [
        "[DOCS LINK] Enlace relativo roto en 'CONTRIBUTING.md': 'docs/privado.md'."
    ]
    [error] = verify_rutas_en_backticks(tmp_path)
    assert "`docs/privado.md`" in error


def test_un_comentario_no_puede_citar_un_documento_que_no_esta(tmp_path: Path) -> None:
    _write(tmp_path, "docs/referencia/chat.md", "# Chat\n")
    _write(tmp_path, "src/a.py", "# Ver docs/referencia/chat.md y specs/vieja.md.\n")
    [error] = verify_documentos_citados(tmp_path)
    assert "'src/a.py' nombra 'specs/vieja.md'" in error


def test_el_indice_tiene_que_nombrar_cada_documento(tmp_path: Path) -> None:
    _write(tmp_path, "docs/referencia/chat.md", "# Chat\n")
    _write(tmp_path, "docs/guias/publicar.md", "# Publicar\n")
    _write(tmp_path, "README.md", "[Chat](docs/referencia/chat.md#chat)\n")
    [error] = verify_indice_de_documentos(tmp_path)
    assert "docs/guias/publicar.md" in error


def test_links_distingue_rutas_web_de_rutas_de_una_maquina(tmp_path: Path) -> None:
    """`/contact` es una página del sitio; `/etc/hosts` es una ruta de una máquina, exista o no."""
    _write(tmp_path, "docs/README.md", "[contacto](/contact) y [ancla](/precios#planes)\n")
    assert verify_links_y_anclas(tmp_path) == []

    _write(tmp_path, "docs/README.md", "[local](/opt/app/docs) y [otra](/etc/hosts)\n")
    assert len(verify_links_y_anclas(tmp_path)) == 2


def test_documentos_de_la_plantilla_estan_exentos(tmp_path: Path) -> None:
    """El spec y la guía que copia init.sh traen ejemplos; un documento del proyecto no se exime."""
    malo = "[roto](no-existe.md) y `src/no_existe.py`\n" + "línea\n" * 401
    for nombre in ("srs-spec-backend-fastapi.md", "guia-andamiaje-proyectos.md"):
        _write(tmp_path, f"docs/{nombre}", malo)

    reglas = (
        verify_docs_ubicacion_y_nombres,
        verify_links_y_anclas,
        verify_rutas_en_backticks,
        verify_limite_400_lineas,
    )
    assert [regla(tmp_path) for regla in reglas] == [[], [], [], []]

    _write(tmp_path, "docs/propio.md", malo)
    assert [len(regla(tmp_path)) for regla in reglas] == [1, 1, 1, 1]
