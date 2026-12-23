"""tests/scripts/test_scripts_minimos.py — Convenciones de scripts/: cabecera SPDX, sintaxis válida y shebang (datamaq#268)."""

import ast
import subprocess
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
PYTHON = sorted(SCRIPTS.glob("*.py"))
SHELL = sorted(SCRIPTS.glob("*.sh"))


def test_hay_scripts_para_revisar() -> None:
    assert PYTHON and SHELL


@pytest.mark.parametrize("ruta", PYTHON, ids=lambda p: p.name)
def test_script_python_tiene_spdx_y_parsea(ruta: Path) -> None:
    texto = ruta.read_text(encoding="utf-8")

    assert "SPDX-License-Identifier: AGPL-3.0-or-later" in "\n".join(texto.splitlines()[:2])
    ast.parse(texto, filename=str(ruta))


@pytest.mark.parametrize("ruta", SHELL, ids=lambda p: p.name)
def test_script_shell_tiene_shebang_y_sintaxis_valida(ruta: Path) -> None:
    assert ruta.read_text(encoding="utf-8").startswith("#!")

    resultado = subprocess.run(["bash", "-n", str(ruta)], capture_output=True, text=True, check=False)

    assert resultado.returncode == 0, resultado.stderr
