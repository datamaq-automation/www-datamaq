"""tests/scripts/test_ci_en_partes.py — El CI reparte el quality gate sin perder controles (datamaq#274)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import itertools
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

RAIZ = Path(__file__).resolve().parents[2]
GATE = RAIZ / "scripts" / "quality_gate.sh"
JOBS: dict[str, Any] = yaml.safe_load((RAIZ / ".github/workflows/ci-pr.yml").read_text(encoding="utf-8"))["jobs"]
CHAT = ["tests/e2e/navegador/test_flotantes.py", "tests/e2e/navegador/test_chat_propio.py"]
VARIANTES = [
    "tests/e2e/test_chatwoot_widget.py",
    "tests/e2e/test_staging_noindex.py",
    "tests/e2e/test_es_whatsapp.py",
    "tests/e2e/test_asistente_interruptor.py",
    "tests/e2e/test_chatbot_calificacion.py",
]
GRUPOS = {
    "navegador-chat": CHAT,
    "navegador-paginas": ["tests/e2e/navegador", *(f"--ignore={ruta}" for ruta in CHAT)],
    "e2e-variantes": VARIANTES,
    "e2e": ["tests/e2e", "--ignore=tests/e2e/navegador", *(f"--ignore={ruta}" for ruta in VARIANTES)],
    "resto": ["tests", "--ignore=tests/e2e"],
}


def _gate(tmp_path: Path, *opciones: str) -> subprocess.CompletedProcess[str]:
    """Corre el gate con un Python falso que muestra con qué lo llamaron."""
    simulado = tmp_path / "bin" / "python3"
    simulado.parent.mkdir(exist_ok=True)
    simulado.write_text('#!/bin/sh\necho "python3 $* [$COVERAGE_FILE]"\n', encoding="utf-8")
    simulado.chmod(0o755)
    entorno = {"PATH": f"{simulado.parent}:/usr/bin:/bin"}
    return subprocess.run(
        ["bash", str(GATE), *opciones], cwd=tmp_path, env=entorno, capture_output=True, text=True, check=False
    )


def test_el_check_obligatorio_resume_todas_las_partes() -> None:
    resumen = JOBS["quality-gate"]
    assert resumen["name"] == "Quality gate (contenido, CSS, ruff, pyright, cobertura >= 85%)"
    assert resumen["needs"] == ["controles", "tests"]
    assert resumen["if"] == "always()"
    assert set(resumen["steps"][0]["env"].values()) == {"${{ needs.controles.result }}", "${{ needs.tests.result }}"}


@pytest.mark.parametrize(
    ("controles", "tests"), list(itertools.product(["success", "failure", "cancelled", "skipped", ""], repeat=2))
)
def test_solo_aprueba_si_las_dos_partes_pasaron(controles: str, tests: str) -> None:
    paso = JOBS["quality-gate"]["steps"][0]["run"]
    entorno = {**os.environ, "CONTROLES": controles, "TESTS": tests}
    proceso = subprocess.run(["bash", "-e", "-c", paso], env=entorno, capture_output=True, check=False)
    assert (proceso.returncode == 0) == (controles == tests == "success")


def test_el_ci_corre_todos_los_grupos() -> None:
    assert set(JOBS["tests"]["strategy"]["matrix"]["grupo"]) == set(GRUPOS)


@pytest.mark.parametrize("grupo", GRUPOS)
def test_cada_grupo_corre_lo_suyo_y_entre_todos_cubren_todo(tmp_path: Path, grupo: str) -> None:
    proceso = _gate(tmp_path, "--grupo", grupo)
    assert proceso.returncode == 0, proceso.stderr
    assert all((RAIZ / ruta).exists() for ruta in GRUPOS[grupo] if not ruta.startswith("--"))
    generar, tests = proceso.stdout.index("cli.generar_sitio"), proceso.stdout.index("-m pytest")
    assert generar < tests, "hay tests que se arman con el sitemap de public/"
    assert f"-m pytest {' '.join(GRUPOS[grupo])} -n" in proceso.stdout
    assert f"[tmp/partes/cobertura-{grupo}]" in proceso.stdout


@pytest.mark.parametrize("opciones", [("--grupo",), ("--grupo", "otro")])
def test_un_grupo_que_no_existe_corta(tmp_path: Path, opciones: tuple[str, ...]) -> None:
    assert _gate(tmp_path, *opciones).returncode == 2


def test_la_cobertura_exige_todas_las_partes_y_el_minimo(tmp_path: Path) -> None:
    partes = tmp_path / "tmp" / "partes"
    partes.mkdir(parents=True)
    for grupo in GRUPOS.keys() - {"resto"}:
        (partes / f"cobertura-{grupo}").write_text("x", encoding="utf-8")
    incompleta = _gate(tmp_path, "--cobertura")
    assert incompleta.returncode == 1
    assert "falta la cobertura del grupo resto" in incompleta.stderr

    (partes / "cobertura-resto").write_text("x", encoding="utf-8")
    completa = _gate(tmp_path, "--cobertura")
    assert completa.returncode == 0
    assert "-m coverage report --fail-under=85" in completa.stdout
