"""tests/arquitectura/codigo.py — Tipos, prints, secretos, SQL, entorno y cabeceras de ruta."""

from __future__ import annotations

import ast
import os
import re
from pathlib import Path

from tests.arquitectura.comun import find_project_root, parse_ast_safely

# ==============================================================================
# 4. Verificación de Tipado Estricto: Retorno de Funciones (Domain & Application)
# ==============================================================================


def verify_function_return_types(root_dir: Path | None = None) -> list[str]:
    """Verifica que todas las funciones en domain y application especifiquen tipo de retorno explícito."""
    root = root_dir or find_project_root()
    src_dir = root / "src"
    errors: list[str] = []

    if not src_dir.exists():
        return []

    target_layers = [src_dir / "domain", src_dir / "application"]

    for layer_dir in target_layers:
        if not layer_dir.exists():
            continue

        for current_root, _, files in os.walk(layer_dir):
            for file in files:
                if not file.endswith(".py") or file == "__init__.py":
                    continue

                full_path = Path(current_root) / file
                rel_path = full_path.relative_to(root).as_posix()
                tree = parse_ast_safely(full_path)
                if not tree:
                    continue

                for node in ast.walk(tree):
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        func_name = node.name
                        # Ignorar métodos mágicos especiales excepto __init__
                        if func_name.startswith("__") and func_name.endswith("__") and func_name != "__init__":
                            continue

                        if func_name != "__init__" and node.returns is None:
                            errors.append(
                                f"[FALTA TYPE HINT RETORNO] {rel_path}:{node.lineno} la función '{func_name}' no especifica tipo de retorno ('-> Type')."
                            )

    return errors


# ==============================================================================
# 5. Verificación de Tipado Estricto: Parámetros de Funciones (Domain & Application)
# ==============================================================================


def verify_function_arg_types(root_dir: Path | None = None) -> list[str]:
    """Verifica que todos los argumentos de funciones en domain y application tengan Type Annotation."""
    root = root_dir or find_project_root()
    src_dir = root / "src"
    errors: list[str] = []

    if not src_dir.exists():
        return []

    target_layers = [src_dir / "domain", src_dir / "application"]

    for layer_dir in target_layers:
        if not layer_dir.exists():
            continue

        for current_root, _, files in os.walk(layer_dir):
            for file in files:
                if not file.endswith(".py") or file == "__init__.py":
                    continue

                full_path = Path(current_root) / file
                rel_path = full_path.relative_to(root).as_posix()
                tree = parse_ast_safely(full_path)
                if not tree:
                    continue

                for node in ast.walk(tree):
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        func_name = node.name
                        if func_name.startswith("__") and func_name.endswith("__") and func_name != "__init__":
                            continue

                        for arg in node.args.args:
                            if arg.arg in ("self", "cls"):
                                continue
                            if arg.annotation is None:
                                errors.append(
                                    f"[FALTA TYPE HINT PARÁMETRO] {rel_path}:{node.lineno} el parámetro '{arg.arg}' en '{func_name}' no tiene type annotation."
                                )

    return errors


# ==============================================================================
# 8. Verificación de Observabilidad: Cero print() No Estructurado en Producción
# ==============================================================================


def verify_no_unstructured_prints(root_dir: Path | None = None) -> list[str]:
    """Detecta llamadas a print() directo en el código de producción (src/)."""
    root = root_dir or find_project_root()
    src_dir = root / "src"
    errors: list[str] = []

    if not src_dir.exists():
        return []

    for current_root, _, files in os.walk(src_dir):
        for file in files:
            if not file.endswith(".py"):
                continue

            full_path = Path(current_root) / file
            rel_path = full_path.relative_to(root).as_posix()
            tree = parse_ast_safely(full_path)
            if not tree:
                continue

            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "print":
                    errors.append(
                        f"[OBSERVABILIDAD] {rel_path}:{node.lineno} uso de 'print()' en producción. Utilice logging o structlog."
                    )

    return errors


# ==============================================================================
# 5. Verificación de Secretos y Parámetros Críticos Hardcodeados
# ==============================================================================


def verify_no_hardcoded_secrets(root_dir: Path | None = None) -> list[str]:
    """Detecta contraseñas, connection strings o tokens secretos quemados en el código."""
    root = root_dir or find_project_root()
    src_dir = root / "src"
    errors: list[str] = []

    if not src_dir.exists():
        return []

    suspicious_patterns = [
        (
            re.compile(
                r"""(?:password|secret_key|api_key|token)\s*=\s*['"][a-zA-Z0-9_\-]{8,}['"]""",
                re.IGNORECASE,
            ),
            "Posible credencial/token quemado en código",
        ),
        (
            re.compile(
                r"""(?:postgres|mysql|mariadb|mongodb):\/\/[^:]+:[^@]+@""",
                re.IGNORECASE,
            ),
            "Connection string con contraseña en código fuente",
        ),
        (
            re.compile(r"""['"]eyJ[a-zA-Z0-9_-]{10,}\.[a-zA-Z0-9_-]{10,}""", re.IGNORECASE),
            "Token JWT quemado en código fuente",
        ),
    ]

    for current_root, _, files in os.walk(src_dir):
        for file in files:
            if not file.endswith(".py"):
                continue

            full_path = Path(current_root) / file
            rel_path = full_path.relative_to(root).as_posix()

            # Excluir archivos de configuración donde se definan defaults de desarrollo seguros
            if "src/infrastructure/settings/config.py" in rel_path:
                continue

            try:
                lines = full_path.read_text(encoding="utf-8").splitlines()
                for lineno, line in enumerate(lines, start=1):
                    # Ignorar comentarios
                    stripped = line.strip()
                    if stripped.startswith("#"):
                        continue
                    for pattern, desc in suspicious_patterns:
                        if pattern.search(line):
                            errors.append(f"[SECRETO HARDCODEADO] {rel_path}:{lineno} {desc}. Centralice en Settings.")
            except Exception:
                pass

    return errors


# ==============================================================================
# 2. Verificación de Seguridad OWASP: Cero Concatenación / f-strings en SQL Crudo
# ==============================================================================


def verify_no_raw_sql_formatting(root_dir: Path | None = None) -> list[str]:
    """Detecta concatenación o formateo de strings en sentencias SQL crudas (text() o .execute())."""
    root = root_dir or find_project_root()
    src_dir = root / "src"
    errors: list[str] = []

    if not src_dir.exists():
        return []

    for current_root, _, files in os.walk(src_dir):
        for file in files:
            if not file.endswith(".py"):
                continue

            full_path = Path(current_root) / file
            rel_path = full_path.relative_to(root).as_posix()
            tree = parse_ast_safely(full_path)
            if not tree:
                continue

            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    # Detectar text(f"...") o text("..." % var) o text("...".format(...))
                    is_text_call = isinstance(node.func, ast.Name) and node.func.id == "text"
                    if is_text_call and node.args:
                        first_arg = node.args[0]
                        if isinstance(first_arg, ast.JoinedStr):
                            errors.append(
                                f"[SEGURIDAD SQL] {rel_path}:{node.lineno}: Uso de f-string dentro de text(...). Riesgo de inyección SQL (OWASP). Utilice bind parameters estructurados (:param)."
                            )
                        elif isinstance(first_arg, ast.BinOp) and isinstance(first_arg.op, ast.Mod):
                            errors.append(
                                f"[SEGURIDAD SQL] {rel_path}:{node.lineno}: Uso de operador '%' dentro de text(...). Riesgo de inyección SQL (OWASP). Utilice bind parameters estructurados (:param)."
                            )
                        elif (
                            isinstance(first_arg, ast.Call)
                            and isinstance(first_arg.func, ast.Attribute)
                            and first_arg.func.attr == "format"
                        ):
                            errors.append(
                                f"[SEGURIDAD SQL] {rel_path}:{node.lineno}: Uso de .format() dentro de text(...). Riesgo de inyección SQL (OWASP). Utilice bind parameters estructurados (:param)."
                            )

    return errors


# ==============================================================================
# 3. Verificación de Gobernanza de Entorno: Cero os.environ / os.getenv fuera de Settings
# ==============================================================================


def verify_no_os_environ_direct_access(root_dir: Path | None = None) -> list[str]:
    """Exige que las variables de entorno se consuman exclusivamente a través de Settings."""
    root = root_dir or find_project_root()
    src_dir = root / "src"
    errors: list[str] = []

    if not src_dir.exists():
        return []

    for current_root, _, files in os.walk(src_dir):
        for file in files:
            if not file.endswith(".py"):
                continue

            full_path = Path(current_root) / file
            rel_path = full_path.relative_to(root).as_posix()

            # Permitir lectura directa de entorno únicamente en el módulo central de Settings
            if "src/infrastructure/settings/" in rel_path:
                continue

            tree = parse_ast_safely(full_path)
            if not tree:
                continue

            for node in ast.walk(tree):
                # Detectar os.getenv(...)
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                    if (
                        isinstance(node.func.value, ast.Name)
                        and node.func.value.id == "os"
                        and node.func.attr == "getenv"
                    ):
                        errors.append(
                            f"[GOBERNANZA ENTORNO] {rel_path}:{node.lineno}: Acceso directo a 'os.getenv()'. Centralice la configuración en Settings (src/infrastructure/settings/config.py)."
                        )
                # Detectar os.environ[...]
                elif isinstance(node, ast.Subscript) and isinstance(node.value, ast.Attribute):
                    if (
                        isinstance(node.value.value, ast.Name)
                        and node.value.value.id == "os"
                        and node.value.attr == "environ"
                    ):
                        errors.append(
                            f"[GOBERNANZA ENTORNO] {rel_path}:{node.lineno}: Acceso directo a 'os.environ'. Centralice la configuración en Settings (src/infrastructure/settings/config.py)."
                        )

    return errors


# ==============================================================================
# 6. Verificación de Cabecera con Path Relativo (Trazabilidad Canónica)
# ==============================================================================


def verify_relative_path_headers(root_dir: Path | None = None) -> list[str]:
    """Verifica que todo archivo .py (excepto __init__.py) comience con su ruta relativa."""
    root = root_dir or find_project_root()
    errors: list[str] = []

    scan_dirs = [root / "src", root / "tests"]

    for base_dir in scan_dirs:
        if not base_dir.exists():
            continue

        for current_root, _, files in os.walk(base_dir):
            for file in files:
                if not file.endswith(".py") or file == "__init__.py":
                    continue

                full_path = Path(current_root) / file
                rel_path = full_path.relative_to(root).as_posix()

                try:
                    tree = parse_ast_safely(full_path)
                    docstring = ast.get_docstring(tree) if tree else None
                    first_line = ""
                    with open(full_path, encoding="utf-8", errors="ignore") as f:
                        for line in f:
                            stripped = line.strip()
                            if stripped:
                                first_line = stripped
                                break

                    has_header = False
                    if (
                        docstring
                        and rel_path in docstring.strip().splitlines()[0]
                        or first_line.startswith("#")
                        and rel_path in first_line
                        or first_line.startswith(('"""', "'''"))
                        and rel_path in first_line
                    ):
                        has_header = True

                    if not has_header:
                        errors.append(
                            f'[CABECERA FALTANTE] {rel_path} debe comenzar con docstring o comentario con su ruta relativa exacta: """{rel_path}"""'
                        )
                except (OSError, UnicodeDecodeError) as e:
                    errors.append(f"[ERROR LECTURA] {rel_path}: {e}")

    return errors
