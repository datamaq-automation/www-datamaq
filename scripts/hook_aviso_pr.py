#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Filtro reutilizable para hook PreToolUse (`gh pr create|gh pr edit`, CI-8 / D78).

Opera en modo aviso (siempre sale con código 0): reutiliza `verificar_politica_pr.py`
para advertir por stderr incumplimientos de CI-8 antes de crear o editar un PR.
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from verificar_politica_pr import LIMITE_LINEAS_DEFECTO, evaluar_politica_pr, recolectar_desde_git  # noqa: E402

_RE_GH_PR = re.compile(r"\bgh\s+pr\s+(create|edit)\b")


def _leer_flag(comando: str, banderas: tuple[str, ...]) -> str:
    grupo = "|".join(re.escape(b) for b in banderas)
    for patron in (
        rf'(?:^|\s)(?:{grupo})(?:=|\s+)"((?:\\.|[^"\\])*)"',
        rf"(?:^|\s)(?:{grupo})(?:=|\s+)'([^']*)'",
        rf"(?:^|\s)(?:{grupo})(?:=|\s+)([^\s\"']+)",
    ):
        match = re.search(patron, comando)
        if match is not None:
            return match.group(1).replace('\\"', '"')
    return ""


def extraer_args_gh_pr(comando: str) -> dict[str, str] | None:
    match = _RE_GH_PR.search(comando)
    if match is None:
        return None
    return {
        "accion": match.group(1),
        "titulo": _leer_flag(comando, ("--title", "-t")),
        "cuerpo": _leer_flag(comando, ("--body", "-b")),
        "base": _leer_flag(comando, ("--base", "-B")) or "origin/develop",
    }


def procesar_evento_hook(
    evento: dict[str, Any],
    *,
    recolector: Callable[[str, str, Path | None], dict[str, Any]] | None = None,
    cwd: Path | None = None,
    limite_lineas: int = LIMITE_LINEAS_DEFECTO,
) -> dict[str, Any]:
    tool_input = evento.get("tool_input")
    comando = (
        str(cast(dict[str, Any], tool_input).get("command", ""))
        if isinstance(tool_input, dict)
        else str(evento.get("command", ""))
    )
    args = extraer_args_gh_pr(comando)
    if args is None:
        return {"relevado": False, "ok": True, "avisos": []}

    fn = recolector or recolectar_desde_git
    git_datos: dict[str, Any] = {"archivos": [], "cambios_por_archivo": [], "commits": []}
    base_arg = args["base"]
    for ref in [base_arg] if base_arg.startswith("origin/") else [base_arg, f"origin/{base_arg}"]:
        try:
            git_datos = fn(ref, "HEAD", cwd)
            break
        except Exception:
            continue

    commits: list[str] = list(git_datos.get("commits", []))
    res = evaluar_politica_pr(
        titulo=args["titulo"] or (commits[0] if commits else ""),
        cuerpo=args["cuerpo"],
        commits=commits,
        archivos=list(git_datos.get("archivos", [])),
        cambios_por_archivo=list(git_datos.get("cambios_por_archivo", [])),
        limite_lineas=limite_lineas,
    )
    return {
        "relevado": True,
        "ok": res.ok,
        "avisos": [*res.errores, *res.advertencias],
        "total_lineas": res.total_lineas,
    }


def main() -> int:
    try:
        texto = sys.stdin.read()
    except Exception:
        return 0
    if not texto.strip():
        return 0
    try:
        evento_raw: Any = json.loads(texto)
    except json.JSONDecodeError:
        return 0
    if not isinstance(evento_raw, dict):
        return 0

    salida = procesar_evento_hook(cast(dict[str, Any], evento_raw))
    if salida["relevado"] and salida["avisos"]:
        print("[CI-8 aviso] Revisar antes de crear/editar el PR:", file=sys.stderr)
        for aviso in salida["avisos"]:
            print(f"  - {aviso}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
