"""tests/arquitectura/capas.py — Aislamiento de capas, __init__ vacíos e imports absolutos."""

from __future__ import annotations

import os
from pathlib import Path

from tests.arquitectura.comun import extract_imports, find_project_root, parse_ast_safely

# ==============================================================================
# 1. Verificación de Archivos __init__.py (0 bytes)
# ==============================================================================


def verify_init_files_empty(root_dir: Path | None = None) -> list[str]:
    """Verifica que todos los archivos __init__.py en src/ y tests/ tengan exactamente 0 bytes."""
    root = root_dir or find_project_root()
    errors: list[str] = []

    for target_dir in [root / "src", root / "tests"]:
        if not target_dir.exists() or not target_dir.is_dir():
            continue

        for current_root, _, files in os.walk(target_dir):
            for file in files:
                if file == "__init__.py":
                    full_path = Path(current_root) / file
                    size = full_path.stat().st_size
                    if size != 0:
                        rel_path = full_path.relative_to(root).as_posix()
                        errors.append(
                            f"[INIT NO VACÍO] '{rel_path}' tiene {size} bytes. Debe tener exactamente 0 bytes."
                        )

    return errors


# ==============================================================================
# 2. Verificación de Aislamiento de Dominio Puro (Core Agnóstico)
# ==============================================================================


def verify_domain_isolation(root_dir: Path | None = None) -> list[str]:
    """Verifica que el Core de Dominio (src/domain) no importe frameworks o I/O externos."""
    root = root_dir or find_project_root()
    src_dir = root / "src"
    domain_dir = src_dir / "domain"
    errors: list[str] = []

    if not domain_dir.exists():
        return []

    domain_forbidden = (
        "fastapi",
        "starlette",
        "sqlalchemy",
        "sqlmodel",
        "tortoise",
        "httpx",
        "requests",
        "aiohttp",
        "pymysql",
        "psycopg",
        "psycopg2",
        "asyncpg",
        "paho",
        "aiokafka",
        "kafka",
        "redis",
        "celery",
        "src.application",
        "src.adapters",
        "src.infrastructure",
        "src.main",
    )

    for current_root, _, files in os.walk(domain_dir):
        for file in files:
            if not file.endswith(".py") or file == "__init__.py":
                continue

            full_path = Path(current_root) / file
            rel_path = full_path.relative_to(root).as_posix()
            tree = parse_ast_safely(full_path)
            if not tree:
                continue

            imports = extract_imports(tree)
            for module_name, lineno, _ in imports:
                if any(module_name.startswith(pkg) for pkg in domain_forbidden):
                    errors.append(f"[DOMINIO VIOLADO] {rel_path}:{lineno} importa módulo prohibido '{module_name}'.")

    return errors


# ==============================================================================
# 3. Verificación de Flujo de Capas e Infraestructura (Clean Arch & Thin Controllers)
# ==============================================================================


def verify_application_and_adapters_layers(root_dir: Path | None = None) -> list[str]:
    """Verifica dependencias en application, adapters y que controllers no importen ORM directo."""
    root = root_dir or find_project_root()
    src_dir = root / "src"
    errors: list[str] = []

    if not src_dir.exists():
        return []

    application_forbidden = (
        "fastapi",
        "starlette",
        "sqlalchemy",
        "sqlmodel",
        "tortoise",
        "pymysql",
        "psycopg",
        "psycopg2",
        "asyncpg",
        "paho",
        "aiokafka",
        "kafka",
        "redis",
        "src.adapters",
        "src.infrastructure",
        "src.main",
    )

    adapters_forbidden = (
        "fastapi",
        "starlette",
        "src.infrastructure",
        "src.main",
    )

    for current_root, _, files in os.walk(src_dir):
        for file in files:
            if not file.endswith(".py") or file == "__init__.py":
                continue

            full_path = Path(current_root) / file
            rel_path = full_path.relative_to(root).as_posix()
            tree = parse_ast_safely(full_path)
            if not tree:
                continue

            imports = extract_imports(tree)
            for module_name, lineno, _ in imports:
                if "src/application" in rel_path and any(module_name.startswith(pkg) for pkg in application_forbidden):
                    errors.append(f"[APLICACIÓN VIOLADA] {rel_path}:{lineno} importa módulo prohibido '{module_name}'.")

                elif "src/adapters" in rel_path and any(module_name.startswith(pkg) for pkg in adapters_forbidden):
                    errors.append(
                        f"[ADAPTADORES VIOLADO] {rel_path}:{lineno} importa módulo prohibido '{module_name}'."
                    )

                elif "src/infrastructure/fastapi/routers" in rel_path:
                    if any(module_name.startswith(pkg) for pkg in ("sqlalchemy", "sqlmodel")):
                        errors.append(
                            f"[THIN CONTROLLER VIOLADO] {rel_path}:{lineno} importa '{module_name}' directamente (debe delegar en use cases)."
                        )

    return errors


# ==============================================================================
# 3. Verificación de Imports Absolutos
# ==============================================================================


def verify_no_relative_imports(root_dir: Path | None = None) -> list[str]:
    """Verifica que ningún módulo en src/ contenga imports relativos."""
    root = root_dir or find_project_root()
    src_dir = root / "src"
    errors: list[str] = []

    if not src_dir.exists():
        return []

    for current_root, _, files in os.walk(src_dir):
        for file in files:
            if not file.endswith(".py") or file == "__init__.py":
                continue

            full_path = Path(current_root) / file
            rel_path = full_path.relative_to(root).as_posix()
            tree = parse_ast_safely(full_path)
            if not tree:
                continue

            for module_name, lineno, is_relative in extract_imports(tree):
                if is_relative:
                    errors.append(
                        f"[IMPORT RELATIVO] {rel_path}:{lineno} usa import relativo '{module_name}'. Use 'from src...'."
                    )

    return errors
