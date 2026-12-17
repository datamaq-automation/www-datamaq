#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Valida la política de PR de www-datamaq (CI-8 / D78, datamaq#213).

Verifica: (1) Conventional Commits en título y commits, (2) separación de capas
tooling (`scripts/`, `.github/`, `.husky/`) vs producto (`src/`, `templates/`,
`static/`, `data/`), y (3) tope de 500 líneas relevantes (con overrides
`Capas justificadas:` y `Tamaño justificado:` en el cuerpo del PR).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, cast

TIPOS_CONVENTIONAL: tuple[str, ...] = (
    "feat",
    "fix",
    "chore",
    "docs",
    "refactor",
    "test",
    "ci",
    "perf",
    "build",
    "style",
)
LIMITE_LINEAS_DEFECTO: int = 500

_RE_CONV = re.compile(rf"^({'|'.join(TIPOS_CONVENTIONAL)})(\([a-z0-9._/-]+\))?!?: \S")
_RE_TOOLING = re.compile(r"^(scripts|\.github|\.husky)/")
_RE_PRODUCTO = re.compile(r"^(src|templates|static|data)/")
_RE_BINARIO = re.compile(r"\.(png|jpe?g|gif|webp|ico|svg|woff2?|ttf|eot|pdf|zip|tar|gz|mp4|mp3)$", re.I)
_EXCLUIDOS: frozenset[str] = frozenset(
    {"package-lock.json", "static/css/index.css", "templates/sitio/partials/critical_css.html"}
)
_RE_OVR_TAM = re.compile(r"^tama[nñ]o justificado:\s*\S+", re.I | re.M)
_RE_OVR_CAP = re.compile(r"^(?:capas justificadas|excepci[oó]n de capas):\s*\S+", re.I | re.M)


def _lista_str() -> list[str]:
    return []


@dataclass(frozen=True)
class CambioArchivo:
    ruta: str
    lineas: int
    binario: bool = False


@dataclass(frozen=True)
class ResultadoPolitica:
    ok: bool
    errores: list[str] = field(default_factory=_lista_str)
    advertencias: list[str] = field(default_factory=_lista_str)
    total_lineas: int = 0
    tiene_tooling: bool = False
    tiene_producto: bool = False


def es_conventional_commit(texto: str) -> bool:
    return bool(_RE_CONV.match(texto.strip()))


def es_archivo_excluido_tamanio(ruta: str) -> bool:
    norm = ruta.strip()
    if not norm or norm in _EXCLUIDOS or norm.endswith("/package-lock.json") or norm.endswith(".lock"):
        return True
    return bool(_RE_BINARIO.search(norm))


def parsear_numstat(salida: str) -> list[CambioArchivo]:
    cambios: list[CambioArchivo] = []
    for linea in salida.splitlines():
        partes = linea.split("\t")
        if len(partes) < 3:
            continue
        agregadas, eliminadas, ruta = partes[0], partes[1], "\t".join(partes[2:]).strip()
        if not ruta:
            continue
        if agregadas == "-" or eliminadas == "-":
            cambios.append(CambioArchivo(ruta=ruta, lineas=0, binario=True))
            continue
        try:
            total = int(agregadas) + int(eliminadas)
        except ValueError:
            total = 0
        cambios.append(CambioArchivo(ruta=ruta, lineas=total, binario=False))
    return cambios


def evaluar_politica_pr(
    *,
    titulo: str = "",
    cuerpo: str = "",
    commits: list[str] | None = None,
    commits_sin_dco: list[str] | None = None,
    archivos: list[str] | None = None,
    cambios_por_archivo: list[CambioArchivo] | None = None,
    limite_lineas: int = LIMITE_LINEAS_DEFECTO,
) -> ResultadoPolitica:
    errores: list[str] = []
    advertencias: list[str] = []
    lista_cambios: list[CambioArchivo] = cambios_por_archivo or []
    rutas: list[str] = archivos if archivos else [c.ruta for c in lista_cambios if c.ruta]

    if not es_conventional_commit(titulo):
        errores.append(f'Título de PR fuera de Conventional Commits ({"|".join(TIPOS_CONVENTIONAL)}): "{titulo}"')

    for msg in commits or []:
        limpio = msg.strip()
        if limpio and not re.match(r"^Merge\b", limpio, re.I) and not es_conventional_commit(limpio):
            errores.append(f'Commit fuera de Conventional Commits: "{limpio}"')

    for msg_dco in commits_sin_dco or []:
        advertencias.append(f'Commit sin firma DCO (Signed-off-by): "{msg_dco}". Usar `git commit -s`.')

    tiene_tooling = any(_RE_TOOLING.match(r) for r in rutas)
    tiene_producto = any(_RE_PRODUCTO.match(r) for r in rutas)
    if tiene_tooling and tiene_producto:
        if _RE_OVR_CAP.search(cuerpo):
            advertencias.append("Mezcla de capas aceptada por excepción explícita en el cuerpo del PR.")
        else:
            errores.append(
                "Mezcla de capas prohibida: no combinar tooling (scripts/, .github/, .husky/) "
                'con producto (src/, templates/, static/, data/). Usá "Capas justificadas: <motivo>" si aplica.'
            )

    total_lineas = sum(c.lineas for c in lista_cambios if not c.binario and not es_archivo_excluido_tamanio(c.ruta))
    if total_lineas > limite_lineas:
        if _RE_OVR_TAM.search(cuerpo):
            advertencias.append(f'Tamaño ({total_lineas} > {limite_lineas}) aceptado por "Tamaño justificado:".')
        else:
            errores.append(
                f"Tamaño de diff excedido: {total_lineas} líneas (máximo {limite_lineas}). "
                'Dividí el PR o justificá con "Tamaño justificado: <motivo>".'
            )

    return ResultadoPolitica(
        ok=not errores,
        errores=errores,
        advertencias=advertencias,
        total_lineas=total_lineas,
        tiene_tooling=tiene_tooling,
        tiene_producto=tiene_producto,
    )


def _ejecutar_git(args: list[str], cwd: Path | None = None) -> str:
    return subprocess.run(
        ["git", *args], cwd=str(cwd) if cwd else None, capture_output=True, text=True, check=True
    ).stdout


def recolectar_desde_git(base_ref: str, head_ref: str = "HEAD", cwd: Path | None = None) -> dict[str, Any]:
    rango = f"{base_ref}...{head_ref}"
    archivos = [l.strip() for l in _ejecutar_git(["diff", "--name-only", rango], cwd).splitlines() if l.strip()]
    cambios = parsear_numstat(_ejecutar_git(["diff", "--numstat", rango], cwd))
    raw_commits = _ejecutar_git(["log", "--no-merges", "--format=%s%x1f%B%x1e", f"{base_ref}..{head_ref}"], cwd)
    commits: list[str] = []
    commits_sin_dco: list[str] = []
    for bloque in raw_commits.split("\x1e"):
        if "\x1f" not in bloque:
            continue
        asunto, cuerpo_commit = bloque.split("\x1f", 1)
        asunto_limpio = asunto.strip()
        if not asunto_limpio:
            continue
        commits.append(asunto_limpio)
        if not re.search(r"^Signed-off-by:\s+\S.+<\S+@\S+>", cuerpo_commit, re.I | re.M):
            commits_sin_dco.append(asunto_limpio)
    return {
        "archivos": archivos,
        "cambios_por_archivo": cambios,
        "commits": commits,
        "commits_sin_dco": commits_sin_dco,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verifica la política de PR CI-8 de www-datamaq.")
    parser.add_argument("--payload")
    parser.add_argument("--base")
    parser.add_argument("--head")
    parser.add_argument("--title")
    parser.add_argument("--body")
    parser.add_argument("--max-lines", type=int)
    args = parser.parse_args(argv)

    ruta_payload = args.payload or os.environ.get("POLITICA_PR_PAYLOAD")
    if ruta_payload:
        datos: dict[str, Any] = json.loads(Path(ruta_payload).read_text(encoding="utf-8"))
        raw_c = datos.get("cambios_por_archivo")
        cambios = (
            [
                CambioArchivo(str(c.get("ruta", "")), int(c.get("lineas", 0)), bool(c.get("binario", False)))
                for c in cast(list[dict[str, Any]], raw_c)
            ]
            if isinstance(raw_c, list)
            else parsear_numstat(str(datos.get("numstat", "")))
        )
        res = evaluar_politica_pr(
            titulo=str(datos.get("titulo", "")),
            cuerpo=str(datos.get("cuerpo", "")),
            commits=[str(c) for c in datos.get("commits", [])],
            archivos=[str(a) for a in datos.get("archivos", [])],
            cambios_por_archivo=cambios,
            limite_lineas=int(datos.get("limite_lineas", args.max_lines or LIMITE_LINEAS_DEFECTO)),
        )
    else:
        git_datos = recolectar_desde_git(
            args.base or os.environ.get("BASE_SHA") or "origin/develop",
            args.head or os.environ.get("HEAD_SHA") or "HEAD",
        )
        res = evaluar_politica_pr(
            titulo=args.title if args.title is not None else os.environ.get("PR_TITLE", ""),
            cuerpo=args.body if args.body is not None else os.environ.get("PR_BODY", ""),
            commits=git_datos["commits"],
            commits_sin_dco=git_datos["commits_sin_dco"],
            archivos=git_datos["archivos"],
            cambios_por_archivo=git_datos["cambios_por_archivo"],
            limite_lineas=args.max_lines or int(os.environ.get("PR_MAX_LINES", str(LIMITE_LINEAS_DEFECTO))),
        )

    for aviso in res.advertencias:
        print(f"[CI-8 aviso] {aviso}", file=sys.stderr)
    if not res.ok:
        print("Política de PR (CI-8) incumplida:", file=sys.stderr)
        for err in res.errores:
            print(f"  - {err}", file=sys.stderr)
        return 1
    print(f"Política de PR (CI-8) OK: {res.total_lineas} líneas relevantes, capas y formato válidos.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
