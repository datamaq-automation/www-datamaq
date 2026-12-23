"""tests/unit/arquitectura/estructura.py — Carpetas vacías, composición en routers y uso de Jinja2."""

from __future__ import annotations

import ast
import os
from pathlib import Path

from tests.unit.arquitectura.comun import extract_imports, find_project_root, parse_ast_safely

# Excepciones declaradas a la §4.2 de la plantilla de estructura. Motivo y alcance en
# `decisions/2026-12-20_www-estructura-srs-excepciones.md` (repo orquestador).
EXCEPCIONES_DECLARADAS: dict[str, str] = {
    "tailwind": "El CSS se compila con Tailwind v4; no es CSS plano sin build.",
}

# Regla 10: único paquete/módulo autorizado a importar jinja2.
MODULOS_CON_JINJA: frozenset[str] = frozenset({"src/infrastructure/plantillas/motor.py"})

# Armados existentes que todavía no migraron a infrastructure/composicion/: (archivo, clase).
ARMADOS_PENDIENTES: frozenset[tuple[str, str]] = frozenset()

_SUFIJOS_ARMADO: tuple[str, ...] = ("UseCase", "Gateway", "Repository", "RepositorySQL")
_IMPORTS_DE_PLANTILLAS: tuple[str, ...] = ("jinja2", "fastapi.templating", "starlette.templating")
_DIRECTORIOS_SIN_KEEP: tuple[str, ...] = ("src", "tests", "data", "static", "templates", "scripts", "deploy")


def verify_no_empty_folders(root_dir: Path | None = None) -> list[str]:
    """Prohíbe `.gitkeep`/`.keep` y paquetes cuyo único contenido es `__init__.py`."""
    root = root_dir or find_project_root()
    errors: list[str] = []
    for nombre in _DIRECTORIOS_SIN_KEEP:
        for current_root, _, files in os.walk(root / nombre):
            for file in files:
                if file in (".gitkeep", ".keep"):
                    rel = (Path(current_root) / file).relative_to(root).as_posix()
                    errors.append(f"[CARPETA VACÍA] '{rel}' solo conserva una carpeta vacía.")
    for nombre in ("src", "tests"):
        for current_root, dirs, files in os.walk(root / nombre):
            modulos = [f for f in files if f.endswith(".py")]
            subcarpetas = [d for d in dirs if d != "__pycache__"]
            if modulos == ["__init__.py"] and not subcarpetas:
                rel = Path(current_root).relative_to(root).as_posix()
                errors.append(f"[PAQUETE VACÍO] '{rel}' solo tiene __init__.py.")
    return errors


def verify_no_composition_in_routers(
    root_dir: Path | None = None,
    pendientes: frozenset[tuple[str, str]] = ARMADOS_PENDIENTES,
) -> list[str]:
    """Los routers no arman casos de uso, gateways ni repositorios: los reciben ya armados."""
    root = root_dir or find_project_root()
    routers = root / "src" / "infrastructure" / "fastapi" / "routers"
    errors: list[str] = []
    encontrados: set[tuple[str, str]] = set()
    for path in sorted(routers.rglob("*.py")):
        tree = parse_ast_safely(path)
        if tree is None:
            continue
        rel = path.relative_to(root).as_posix()
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            nombre = func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else ""
            if not nombre.endswith(_SUFIJOS_ARMADO) or nombre.startswith("get_"):
                continue
            encontrados.add((rel, nombre))
            if (rel, nombre) not in pendientes:
                errors.append(f"[ARMADO EN ROUTER] {rel}:{node.lineno} arma '{nombre}' (va en composicion/).")
    for rel, nombre in sorted(pendientes - encontrados):
        errors.append(f"[EXCEPCIÓN VENCIDA] '{rel}' ya no arma '{nombre}': quitarla de ARMADOS_PENDIENTES.")
    return errors


def verify_jinja_only_where_loaded(root_dir: Path | None = None) -> list[str]:
    """Regla 10: Jinja2 solo en plantillas/, sin TemplateResponse ni HTML literal en src/."""
    root = root_dir or find_project_root()
    errors: list[str] = []
    for path in sorted((root / "src").rglob("*.py")):
        rel = path.relative_to(root).as_posix()
        tree = parse_ast_safely(path)
        if tree is None:
            continue
        for module_name, lineno, _ in extract_imports(tree):
            if module_name.startswith(("fastapi.templating", "starlette.templating")):
                errors.append(f"[PLANTILLAS] {rel}:{lineno} importa '{module_name}' (prohibido por Regla 10).")
            elif module_name.startswith("jinja2") and rel not in MODULOS_CON_JINJA:
                errors.append(f"[PLANTILLAS] {rel}:{lineno} importa '{module_name}'.")
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                lower = node.value.lower()
                if "<!doctype" in lower or "<html" in lower:
                    errors.append(f"[PLANTILLAS] {rel}:{node.lineno} contiene literal HTML/DOCTYPE prohibido.")
            elif isinstance(node, ast.Attribute) and node.attr in ("TemplateResponse", "Jinja2Templates"):
                errors.append(f"[PLANTILLAS] {rel}:{node.lineno} usa '{node.attr}' (prohibido por Regla 10).")
            elif isinstance(node, ast.Name) and node.id in ("TemplateResponse", "Jinja2Templates"):
                errors.append(f"[PLANTILLAS] {rel}:{node.lineno} usa '{node.id}' (prohibido por Regla 10).")
    return errors
