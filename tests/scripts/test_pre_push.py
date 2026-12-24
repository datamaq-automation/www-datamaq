"""tests/scripts/test_pre_push.py — El hook corre los tests que cambiaron y bloquea el push a main."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import os
import shutil
import subprocess
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[2] / ".githooks" / "pre-push"


def _escribir(ruta: Path, texto: str = "x\n") -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8")


@pytest.fixture
def worktree(tmp_path: Path) -> Path:
    """Repo con develop publicado y un worktree, con el gate y Python simulados."""
    repo, copia = tmp_path / "repo", tmp_path / "copia"

    def git(*args: str, cwd: Path = repo) -> None:
        identidad = ["-c", "user.name=Prueba", "-c", "user.email=prueba@example.test"]
        subprocess.run(["git", *identidad, *args], cwd=cwd, check=True, capture_output=True)

    _escribir(repo / "scripts/quality_gate.sh", '#!/bin/bash\necho "gate $*"\n')
    (repo / "scripts/quality_gate.sh").chmod(0o755)
    _escribir(repo / "tests/unit/test_igual.py")
    _escribir(repo / "tests/unit/test_borrado.py")
    git("init", "-q")
    git("add", ".")
    git("commit", "-qm", "base")
    git("update-ref", "refs/remotes/origin/develop", "HEAD")
    git("worktree", "add", "-q", "-b", "rama", str(copia))
    for nombre in ("unit/test_nuevo.py", "e2e/navegador/test_pantalla.py", "unit/conftest.py"):
        _escribir(copia / "tests" / nombre)
    (copia / "tests/unit/test_borrado.py").unlink()
    git("add", "-A", cwd=copia)
    git("commit", "-qm", "cambio", cwd=copia)
    _escribir(tmp_path / "bin/python3", '#!/bin/bash\necho "python3 $* GIT_DIR=${GIT_DIR:-sin}"\n')
    (tmp_path / "bin/python3").chmod(0o755)
    return copia


def _pre_push(carpeta: Path, destino: str) -> subprocess.CompletedProcess[str]:
    entorno = {**os.environ, "PATH": f"{carpeta.parent / 'bin'}:{os.environ['PATH']}"}
    entorno["GIT_DIR"] = subprocess.run(
        ["git", "rev-parse", "--absolute-git-dir"], cwd=carpeta, capture_output=True, text=True, check=True
    ).stdout.strip()
    entorno.pop("SKIP_PRE_PUSH", None)
    linea = f"refs/heads/rama 1 {destino} 0\n"
    return subprocess.run(
        ["bash", str(HOOK)], cwd=carpeta, env=entorno, input=linea, capture_output=True, text=True, check=False
    )


@pytest.mark.skipif(shutil.which("git") is None, reason="usa git")
def test_corre_solo_los_tests_que_cambiaron_tambien_en_un_worktree(worktree: Path) -> None:
    proceso = _pre_push(worktree, "refs/heads/rama")
    assert proceso.returncode == 0, proceso.stderr
    assert proceso.stdout.splitlines() == [
        "gate --fast",
        "python3 -m pytest -q -n 2 tests/unit/test_nuevo.py GIT_DIR=sin",
    ]


def test_el_push_directo_a_main_se_bloquea(worktree: Path) -> None:
    proceso = _pre_push(worktree, "refs/heads/main")
    assert proceso.returncode == 1
    assert "bloqueado" in proceso.stderr
    assert proceso.stdout == ""
