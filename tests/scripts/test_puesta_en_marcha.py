"""tests/scripts/test_puesta_en_marcha.py — README, run.sh y CI dicen lo mismo (#281)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import re
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
README = (RAIZ / "README.md").read_text(encoding="utf-8")
RUN = (RAIZ / "run.sh").read_text(encoding="utf-8")
CI = (RAIZ / ".github/workflows/ci-pr.yml").read_text(encoding="utf-8")
PREPARAR = (RAIZ / ".github/actions/preparar/action.yml").read_text(encoding="utf-8")


def test_el_puerto_y_el_entorno_virtual_coinciden() -> None:
    puerto = re.search(r"PORT:-(\d+)", RUN)
    entorno = re.search(r'VENV_DIR="([^"]+)"', RUN)
    assert puerto
    assert entorno
    assert set(re.findall(r"localhost:(\d+)", README)) == {puerto.group(1)}
    assert f"`{entorno.group(1)}/`" in README
    assert ".venv" not in README


def test_el_ci_prueba_las_versiones_que_promete_el_readme() -> None:
    prometidas = re.search(r"Python (3\.\d+) a (3\.\d+)", README)
    matriz = re.search(r'python: \["(3\.\d+)", "(3\.\d+)"\]', CI)
    node = re.search(r"Node\.js (\d+)", README)
    assert prometidas
    assert matriz
    assert node
    assert prometidas.groups() == matriz.groups()
    assert f'node-version: "{node.group(1)}"' in PREPARAR
    assert "uses: ./.github/actions/preparar" in CI


@pytest.mark.skipif(shutil.which("lsof") is None, reason="run.sh usa lsof")
def test_run_no_detiene_un_programa_ajeno_que_ocupa_el_puerto() -> None:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        puerto = str(s.getsockname()[1])
    ajeno = subprocess.Popen(
        [sys.executable, "-m", "http.server", puerto, "--bind", "127.0.0.1"], stderr=subprocess.DEVNULL
    )
    try:
        for _ in range(50):
            with socket.socket() as s:
                if s.connect_ex(("127.0.0.1", int(puerto))) == 0:
                    break
            time.sleep(0.1)
        proceso = subprocess.run(["bash", "run.sh", puerto], cwd=RAIZ, capture_output=True, text=True, check=False)
        assert proceso.returncode == 1
        assert f"pid {ajeno.pid}" in proceso.stderr
        assert "http.server" in proceso.stderr
        assert ajeno.poll() is None
    finally:
        ajeno.terminate()
        ajeno.wait()
