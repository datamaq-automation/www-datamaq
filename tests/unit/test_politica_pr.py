"""tests/unit/test_politica_pr.py — Pruebas unitarias de CI-8 (datamaq#213 / D78)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from scripts.hook_aviso_pr import extraer_args_gh_pr, procesar_evento_hook
from scripts.verificar_politica_pr import (
    CambioArchivo,
    es_archivo_excluido_tamanio,
    es_conventional_commit,
    evaluar_politica_pr,
    parsear_numstat,
)
from scripts.verificar_politica_pr import main as main_politica

HOOK_SCRIPT = Path(__file__).resolve().parent.parent.parent / "scripts/hook_aviso_pr.py"


def test_conventional_commits_y_exclusiones() -> None:
    assert es_conventional_commit("feat(pricing): cliente resiliente hacia telemetría")
    assert es_conventional_commit("fix!: corregir regresión crítica")
    assert not es_conventional_commit("Actualizo cosas varias")
    assert not es_conventional_commit("FEAT: mayúsculas inválidas")

    for excluido in (
        "package-lock.json",
        "static/css/index.css",
        "templates/sitio/partials/critical_css.html",
        "a.webp",
    ):
        assert es_archivo_excluido_tamanio(excluido)
    assert not es_archivo_excluido_tamanio("src/application/content/use_cases/pricing_service.py")
    assert parsear_numstat("12\t4\tsrc/app.py\n-\t-\timg.png\n") == [
        CambioArchivo("src/app.py", 16, False),
        CambioArchivo("img.png", 0, True),
    ]


def test_pr_valido_y_violaciones_con_overrides() -> None:
    ok = evaluar_politica_pr(
        titulo="fix(privacidad): atribución solo en sessionStorage sin consentimiento",
        cuerpo="Cambio acotado.",
        commits=["fix(privacidad): restringir localStorage al consentimiento"],
        archivos=["static/js/modules/AttributionTracker.js", "tests/test_atribucion_privacidad.py"],
        cambios_por_archivo=[
            CambioArchivo("static/js/modules/AttributionTracker.js", 50),
            CambioArchivo("tests/test_atribucion_privacidad.py", 120),
            CambioArchivo("static/css/index.css", 2000),
        ],
    )
    assert ok.ok and ok.total_lineas == 170

    bad = evaluar_politica_pr(
        titulo="Cambios varios",
        commits=["WIP arreglo"],
        archivos=["scripts/verificar_politica_pr.py", "src/application/content/use_cases/pricing_service.py"],
        cambios_por_archivo=[
            CambioArchivo("scripts/verificar_politica_pr.py", 300),
            CambioArchivo("src/application/content/use_cases/pricing_service.py", 260),
        ],
    )
    assert not bad.ok and len(bad.errores) == 4

    ovr = evaluar_politica_pr(
        titulo="chore(ci): migración excepcional",
        cuerpo="Tamaño justificado: migración.\nCapas justificadas: script acoplado.",
        commits=["chore(ci): migración excepcional"],
        archivos=["scripts/verificar_politica_pr.py", "src/application/content/use_cases/pricing_service.py"],
        cambios_por_archivo=[CambioArchivo("scripts/verificar_politica_pr.py", 620)],
    )
    assert ovr.ok and len(ovr.advertencias) == 2


def test_cli_payload_valido_e_invalido(tmp_path: Path) -> None:
    p_ok = tmp_path / "ok.json"
    p_ok.write_text(
        json.dumps(
            {
                "titulo": "chore(ci): política de PR",
                "commits": ["chore(ci): validador"],
                "archivos": ["scripts/verificar_politica_pr.py"],
                "cambios_por_archivo": [{"ruta": "scripts/verificar_politica_pr.py", "lineas": 120}],
            }
        ),
        encoding="utf-8",
    )
    assert main_politica(["--payload", str(p_ok)]) == 0

    p_bad = tmp_path / "bad.json"
    p_bad.write_text(json.dumps({"titulo": "Sin formato"}), encoding="utf-8")
    assert main_politica(["--payload", str(p_bad)]) == 1


def test_hook_aviso_pr_valido_violacion_y_cli() -> None:
    assert extraer_args_gh_pr("git status") is None
    assert extraer_args_gh_pr('gh pr create --base develop --title "chore(ci): CI-8" --body "ok"') == {
        "accion": "create",
        "titulo": "chore(ci): CI-8",
        "cuerpo": "ok",
        "base": "develop",
    }

    def _ok(_b: str, _h: str, _c: Path | None) -> dict[str, Any]:
        return {
            "archivos": ["scripts/verificar_politica_pr.py"],
            "cambios_por_archivo": [CambioArchivo("scripts/verificar_politica_pr.py", 100)],
            "commits": ["chore(ci): CI-8"],
        }

    def _bad(_b: str, _h: str, _c: Path | None) -> dict[str, Any]:
        return {
            "archivos": ["scripts/verificar_politica_pr.py", "src/application/content/use_cases/pricing_service.py"],
            "cambios_por_archivo": [CambioArchivo("src/application/content/use_cases/pricing_service.py", 600)],
            "commits": ["sin prefijo"],
        }

    res_ok = procesar_evento_hook(
        {"tool_input": {"command": 'gh pr create --base develop --title "chore(ci): CI-8"'}},
        recolector=_ok,
    )
    assert res_ok["relevado"] and res_ok["ok"] and res_ok["avisos"] == []

    res_bad = procesar_evento_hook(
        {"tool_input": {"command": 'gh pr edit 10 --title "Invalido"'}},
        recolector=_bad,
    )
    assert res_bad["relevado"] and not res_bad["ok"] and len(res_bad["avisos"]) >= 3

    proc = subprocess.run(
        [sys.executable, str(HOOK_SCRIPT)],
        input=json.dumps({"tool_input": {"command": 'gh pr create --title "Sin prefijo"'}}),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0 and "[CI-8 aviso]" in proc.stderr


def test_advertencia_dco_sin_bloquear_pr() -> None:
    res = evaluar_politica_pr(
        titulo="chore(ci): verificar dco",
        commits=["chore(ci): verificar dco"],
        commits_sin_dco=["chore(ci): verificar dco"],
        archivos=["scripts/verificar_politica_pr.py"],
        cambios_por_archivo=[CambioArchivo("scripts/verificar_politica_pr.py", 10)],
    )
    assert res.ok
    assert any("Signed-off-by" in adv for adv in res.advertencias)
