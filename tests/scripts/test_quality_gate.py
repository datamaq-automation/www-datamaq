"""tests/scripts/test_quality_gate.py — Opciones y pasos de scripts/quality_gate.sh (#282)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
GATE = RAIZ / "scripts" / "quality_gate.sh"


@pytest.mark.parametrize("opcion", ["--fats", "fast", "--fast=1"])
def test_una_opcion_desconocida_corta_y_muestra_las_validas(opcion: str) -> None:
    proceso = subprocess.run(["bash", str(GATE), opcion], cwd=RAIZ, capture_output=True, text=True, check=False)
    assert proceso.returncode == 2
    assert "opción desconocida" in proceso.stderr
    for valida in ("--fast", "--tests-rapidos"):
        assert valida in proceso.stderr
    assert proceso.stdout == ""  # no llegó a correr ningún paso


def test_los_tipos_de_javascript_se_controlan_en_todos_los_modos(tmp_path: Path) -> None:
    """Con cada herramienta simulada, un error de tipos en JS hace fallar el gate también con --fast."""
    simulados = tmp_path / "bin"
    simulados.mkdir()
    for nombre in ("python3", "ruff"):
        (simulados / nombre).write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    (simulados / "npm").write_text(
        '#!/bin/sh\ncase "$*" in *typecheck:js*) echo "error TS2322"; exit 1;; esac\n', encoding="utf-8"
    )
    for archivo in simulados.iterdir():
        archivo.chmod(0o755)
    proceso = subprocess.run(
        ["bash", str(GATE), "--fast"],
        cwd=tmp_path,
        env={"PATH": f"{simulados}:/usr/bin:/bin"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert proceso.returncode != 0
    assert "error TS2322" in proceso.stdout
    assert "completado" not in proceso.stdout


@pytest.mark.parametrize("bateria", ["test_architecture.py", "test_clean_design.py", "test_god_components.py"])
def test_una_bateria_de_la_plantilla_que_falla_corta_el_gate(tmp_path: Path, bateria: str) -> None:
    simulados = tmp_path / "bin"
    simulados.mkdir()
    for nombre in ("ruff", "npm"):
        (simulados / nombre).write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    (simulados / "python3").write_text(f'#!/bin/sh\ncase "$1" in tests/{bateria}) exit 1;; esac\n', encoding="utf-8")
    for archivo in simulados.iterdir():
        archivo.chmod(0o755)
    proceso = subprocess.run(
        ["bash", str(GATE), "--fast"],
        cwd=tmp_path,
        env={"PATH": f"{simulados}:/usr/bin:/bin"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert proceso.returncode == 1
    assert "completado" not in proceso.stdout
