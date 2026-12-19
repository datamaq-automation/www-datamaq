"""tests/frontend/js/test_modulos_node.py — Corre con node --test los tests de los módulos del sitio (datamaq#268)."""

import subprocess
from pathlib import Path

ARCHIVOS = sorted(Path(__file__).parent.glob("*.test.mjs"))


def test_node_test_pasa_para_todos_los_modulos() -> None:
    assert ARCHIVOS

    resultado = subprocess.run(["node", "--test", *map(str, ARCHIVOS)], capture_output=True, text=True, check=False)

    assert resultado.returncode == 0, resultado.stdout + resultado.stderr
