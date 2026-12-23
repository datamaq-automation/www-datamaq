"""tests/e2e/test_licencia_agpl.py — Licencia AGPL del código y reserva de contenidos y marca (#198, #211)."""

import json
import tomllib
from pathlib import Path
from typing import Any

import pytest
import yaml
from httpx import ASGITransport, AsyncClient
from jinja2 import Environment, FileSystemLoader

from src.infrastructure.fastapi.app import app

REPO_ROOT = Path(__file__).resolve().parents[2]
SPDX_ID = "SPDX-License-Identifier: AGPL-3.0-or-later"


def test_legal_propiedad_intelectual_no_contradice_la_agpl() -> None:
    datos: dict[str, Any] = yaml.safe_load((REPO_ROOT / "data/content/legal.yaml").read_text(encoding="utf-8"))
    seccion = next(s for s in datos["terms"]["sections"] if "Propiedad intelectual" in s["title"])
    codigo, contenidos = seccion["paragraphs"][0], seccion["paragraphs"][1]
    assert "AGPL-3.0-or-later" in codigo
    assert "info@datamaq.com.ar" in codigo
    assert "Queda prohibida" not in codigo
    assert "código" not in contenidos
    assert "todos los derechos reservados" in contenidos


def test_documentos_y_metadatos_agpl_coherentes() -> None:
    licencia = (REPO_ROOT / "LICENSE").read_text(encoding="utf-8")
    assert "GNU AFFERO GENERAL PUBLIC LICENSE" in licencia
    assert "Version 3, 19 November 2007" in licencia

    pyproject: dict[str, Any] = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert pyproject["project"]["license"] == "AGPL-3.0-or-later"
    classifiers: list[str] = pyproject["project"]["classifiers"]
    assert any("GNU Affero General Public License v3 or later" in c for c in classifiers)

    pkg: dict[str, Any] = json.loads((REPO_ROOT / "package.json").read_text(encoding="utf-8"))
    assert pkg["license"] == "AGPL-3.0-or-later"

    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "AGPL-3.0-or-later" in readme
    assert "docs/referencia/trademarks.md" in readme

    assert "AGPL-3.0-or-later" in (REPO_ROOT / "docs" / "referencia" / "trademarks.md").read_text(encoding="utf-8")
    assert "AGPL-3.0-or-later" in (REPO_ROOT / "NOTICE").read_text(encoding="utf-8")
    assert "Signed-off-by" in (REPO_ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")


def test_archivos_propios_tienen_encabezado_spdx() -> None:
    faltantes: list[str] = []
    for base in ("src", "scripts", "static/js"):
        for ruta in sorted((REPO_ROOT / base).rglob("*")):
            if not ruta.is_file() or ruta.suffix not in {".py", ".js"} or ruta.name == "__init__.py":
                continue
            primeras_lineas = "\n".join(ruta.read_text(encoding="utf-8").splitlines()[:3])
            if SPDX_ID not in primeras_lineas:
                faltantes.append(str(ruta.relative_to(REPO_ROOT)))
    assert faltantes == [], f"Archivos sin encabezado SPDX: {faltantes}"


@pytest.mark.asyncio
async def test_enlace_al_codigo_activo_en_pie_de_pagina() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        html = (await ac.get("/")).text
    assert "Código fuente (AGPL-3.0)" in html
    assert "https://github.com/datamaq-automation/www-datamaq" in html


@pytest.mark.parametrize("href", ["", "https://example.org/repo"])
def test_pie_muestra_el_enlace_solo_con_url(href: str) -> None:
    env = Environment(loader=FileSystemLoader(REPO_ROOT / "templates" / "sitio"), autoescape=True)
    modulo: Any = env.get_template("partials/components/footer.html").make_module({"year": 2026, "commit_sha": "dev"})
    pie: dict[str, Any] = {"navigation_groups": [], "source_code_href": href, "source_code_label": "Código fuente"}
    html = str(modulo.footer({}, "", pie))
    assert ("Código fuente" in html) is bool(href)
