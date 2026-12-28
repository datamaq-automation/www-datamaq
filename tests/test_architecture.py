"""tests/test_architecture.py — El Guantelete de Restricciones Extremas (Clean Architecture & DDD).

Inspirado en la filosofía de Robert C. Martin ("Uncle Bob") sobre el desarrollo asistido por agentes IA:
"Rodear a los agentes de restricciones extremas para tener máxima confianza en el código producido."

Este archivo ejecuta un análisis estático exhaustivo mediante el Árbol de Sintaxis Abstracta (AST)
de Python y la librería estándar, sin dependencias externas obligatorias.

Las pruebas están descritas una por una en la sección 5.2 de srs-spec-backend-fastapi.md.

Uso:
  - Con Pytest:  pytest tests/test_architecture.py -v
  - Como Script: python3 tests/test_architecture.py
"""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

import ast
import importlib.util
import os
import re
import subprocess
import sys
from pathlib import Path


def find_project_root(start_path: Path | None = None) -> Path:
    """Encuentra la raíz del proyecto buscando el directorio 'src' hacia arriba."""
    if start_path is not None:
        current = start_path.resolve()
        for parent in [current, *current.parents]:
            if (parent / "src").is_dir():
                return parent
        return current

    # Priorizar ancestros del directorio donde reside este script
    script_dir = Path(__file__).resolve().parent
    for candidate in [script_dir, *script_dir.parents]:
        if (candidate / "src").is_dir():
            return candidate

    current = Path.cwd().resolve()
    for parent in [current, *current.parents]:
        if (parent / "src").is_dir():
            return parent
    return Path.cwd().resolve()


def parse_ast_safely(file_path: Path) -> ast.AST | None:
    """Parsea un archivo Python a AST de forma segura."""
    try:
        content = file_path.read_text(encoding="utf-8")
        return ast.parse(content, filename=str(file_path))
    except Exception as e:
        print(f"[ERROR] No se pudo parsear {file_path}: {e}", file=sys.stderr)
        return None


def extract_imports(tree: ast.AST) -> list[tuple[str, int, bool]]:
    """Extrae todos los módulos importados en un árbol AST.

    Retorna lista de tuplas: (nombre_modulo, linea, es_relativo)
    """
    imports: list[tuple[str, int, bool]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name:
                    imports.append((alias.name, node.lineno, False))
        elif isinstance(node, ast.ImportFrom):
            is_relative = node.level is not None and node.level > 0
            module_name = node.module or ""
            imports.append((module_name, node.lineno, is_relative))
    return imports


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


_METODOS_DE_ARCHIVO = frozenset({"read_text", "write_text", "read_bytes", "write_bytes"})


def _accesos_a_archivos(tree: ast.AST) -> list[tuple[str, int]]:
    """Llamadas que leen o escriben archivos: open() y los métodos de Path."""
    accesos: list[tuple[str, int]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        if isinstance(node.func, ast.Name) and node.func.id == "open":
            accesos.append(("open()", node.lineno))
        elif isinstance(node.func, ast.Attribute) and node.func.attr in _METODOS_DE_ARCHIVO:
            accesos.append((f"{node.func.attr}()", node.lineno))
    return accesos


def _is_domain_import_allowed(module_name: str, level: int, pkg_parts: tuple[str, ...]) -> bool:
    """Valida si un import en src/domain pertenece a stdlib o a src.domain."""
    if level > 0:
        if level > len(pkg_parts):
            return False
        base_parts = pkg_parts[: len(pkg_parts) - level + 1]
        resolved = ".".join((*base_parts, module_name)) if module_name else ".".join(base_parts)
        return resolved == "src.domain" or resolved.startswith("src.domain.")

    if not module_name:
        return False
    top_pkg = module_name.split(".")[0]
    if top_pkg in sys.stdlib_module_names:
        return True
    return module_name == "src.domain" or module_name.startswith("src.domain.")


def verify_domain_isolation(root_dir: Path | None = None) -> list[str]:
    """Verifica que el Core de Dominio (src/domain) solo importe stdlib o src.domain."""
    root = root_dir or find_project_root()
    src_dir = root / "src"
    domain_dir = src_dir / "domain"
    if not domain_dir.exists():
        return []

    exceptions, errors = _load_exceptions(root, "test_domain_isolation")
    used: set[tuple[str, str]] = set()

    for current_root, _, files in os.walk(domain_dir):
        for file in files:
            if not file.endswith(".py") or file == "__init__.py":
                continue

            full_path = Path(current_root) / file
            rel_path = full_path.relative_to(root).as_posix()
            pkg_parts = full_path.relative_to(root).parent.parts
            tree = parse_ast_safely(full_path)
            if not tree:
                continue

            previos = len(errors)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name and not _is_domain_import_allowed(alias.name, 0, pkg_parts):
                            errors.append(
                                f"[DOMINIO VIOLADO] {rel_path}:{node.lineno} importa módulo prohibido '{alias.name}'."
                            )
                elif isinstance(node, ast.ImportFrom):
                    level = node.level or 0
                    module_name = node.module or ""
                    if not _is_domain_import_allowed(module_name, level, pkg_parts):
                        display_mod = ("." * level) + module_name
                        errors.append(
                            f"[DOMINIO VIOLADO] {rel_path}:{node.lineno} importa módulo prohibido '{display_mod}'."
                        )

            for acceso, lineno in _accesos_a_archivos(tree):
                errors.append(
                    f"[DOMINIO VIOLADO] {rel_path}:{lineno} usa {acceso}: los datos llegan ya cargados por un puerto."
                )
            _descartar_exentos(errors, previos, rel_path, exceptions, used)

    errors.extend(_expired_exception_errors(exceptions, used))
    return errors


# ==============================================================================
# 3. Verificación de Flujo de Capas e Infraestructura (Clean Arch & Thin Controllers)
# ==============================================================================


_ADAPTERS_PROHIBIDOS = (
    "fastapi",
    "starlette",
    "sqlalchemy",
    "sqlmodel",
    "tortoise",
    "pymysql",
    "psycopg",
    "psycopg2",
    "asyncpg",
    "src.infrastructure",
    "src.main",
)


def _pertenece(module_name: str, paquetes: tuple[str, ...]) -> bool:
    """True si el módulo es uno de los paquetes o está dentro de alguno."""
    return any(module_name == pkg or module_name.startswith(f"{pkg}.") for pkg in paquetes)


def _is_application_import_allowed(module_name: str) -> bool:
    """application solo usa stdlib, pydantic, src.domain y src.application."""
    return module_name.split(".")[0] in sys.stdlib_module_names or _pertenece(
        module_name, ("pydantic", "src.domain", "src.application")
    )


def _imports_absolutos(tree: ast.AST) -> list[tuple[str, int]]:
    """Módulos importados. `from src.x import y` cuenta como `src.x.y`: `y` puede ser un módulo.

    Los imports relativos los rechaza test_no_relative_imports.
    """
    imports: list[tuple[str, int]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.extend((alias.name, node.lineno) for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            if node.module.split(".")[0] == "src":
                imports.extend((f"{node.module}.{alias.name}", node.lineno) for alias in node.names)
            else:
                imports.append((node.module, node.lineno))
    return imports


def _errores_de_capa(rel_path: str, tree: ast.AST) -> list[str]:
    """Violaciones de la regla de dependencia en un archivo de application, adapters o las entradas."""
    errors: list[str] = []
    imports = _imports_absolutos(tree)

    if rel_path.startswith("src/application/"):
        for module_name, lineno in imports:
            if not _is_application_import_allowed(module_name):
                errors.append(
                    f"[APLICACIÓN VIOLADA] {rel_path}:{lineno} importa módulo prohibido '{module_name}' (solo stdlib, pydantic y src.domain)."
                )
        for acceso, lineno in _accesos_a_archivos(tree):
            errors.append(
                f"[APLICACIÓN VIOLADA] {rel_path}:{lineno} usa {acceso}: los archivos los lee un gateway de adapters/ a través de un puerto."
            )
    elif rel_path.startswith("src/adapters/"):
        for module_name, lineno in imports:
            if _pertenece(module_name, _ADAPTERS_PROHIBIDOS):
                errors.append(f"[ADAPTADORES VIOLADO] {rel_path}:{lineno} importa módulo prohibido '{module_name}'.")
    elif rel_path.startswith(("src/infrastructure/fastapi/rout", "src/infrastructure/cli/")):
        is_router = rel_path.startswith("src/infrastructure/fastapi/")
        for module_name, lineno in imports:
            if is_router and _pertenece(module_name, ("sqlalchemy", "sqlmodel")):
                errors.append(
                    f"[THIN CONTROLLER VIOLADO] {rel_path}:{lineno} importa '{module_name}' directamente (debe delegar en use cases)."
                )
            if re.match(r"^src\.domain\.[^.]+\.services(\.|$)", module_name):
                errors.append(
                    f"[SALTO DE CAPA VIOLADO] {rel_path}:{lineno} importa '{module_name}' directamente (debe delegar en application/use_cases o adapters/controllers)."
                )
    return errors


def verify_application_and_adapters_layers(root_dir: Path | None = None) -> list[str]:
    """Verifica dependencias en application, adapters y que controllers no importen ORM directo."""
    root = root_dir or find_project_root()
    src_dir = root / "src"
    if not src_dir.exists():
        return []

    exceptions, errors = _load_exceptions(root, "test_application_and_adapters_layers")
    used: set[tuple[str, str]] = set()

    for full_path in sorted(src_dir.rglob("*.py")):
        tree = parse_ast_safely(full_path)
        if not tree:
            continue
        rel_path = full_path.relative_to(root).as_posix()
        previos = len(errors)
        errors.extend(_errores_de_capa(rel_path, tree))
        _descartar_exentos(errors, previos, rel_path, exceptions, used)

    errors.extend(_expired_exception_errors(exceptions, used))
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
                        # Ignorar métodos mágicos especiales excepto __init__ y __post_init__
                        if (
                            func_name.startswith("__")
                            and func_name.endswith("__")
                            and func_name not in ("__init__", "__post_init__")
                        ):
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

                        opcionales = (node.args.vararg, node.args.kwarg)
                        for arg in (
                            *node.args.posonlyargs,
                            *node.args.args,
                            *node.args.kwonlyargs,
                            *(arg for arg in opcionales if arg is not None),
                        ):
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


def _nombres_de_text(tree: ast.AST) -> set[str]:
    """Formas de llamar a text() de SQLAlchemy en un archivo: 'text', un alias o 'sa.text'."""
    nombres = {"text"}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] == "sqlalchemy":
            nombres.update(alias.asname or alias.name for alias in node.names if alias.name == "text")
        elif isinstance(node, ast.Import):
            nombres.update(
                f"{alias.asname or alias.name}.text" for alias in node.names if alias.name.split(".")[0] == "sqlalchemy"
            )
    return nombres


def _forma_de_armado(expr: ast.expr) -> str | None:
    """Cómo se arma un texto con valores variables, o None si es un literal."""
    if isinstance(expr, ast.JoinedStr):
        return "f-string"
    if isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Mod):
        return "operador '%'"
    if isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Add):
        partes = [n for n in ast.walk(expr) if isinstance(n, ast.expr) and n is not expr]
        if any(not isinstance(p, (ast.Constant, ast.BinOp)) for p in partes):
            return "concatenación"
    if isinstance(expr, ast.Call) and isinstance(expr.func, ast.Attribute) and expr.func.attr == "format":
        return ".format()"
    return None


def verify_no_raw_sql_formatting(root_dir: Path | None = None) -> list[str]:
    """Detecta SQL armado con f-string, '%', '+' o .format() dentro de text()."""
    root = root_dir or find_project_root()
    errors: list[str] = []

    for full_path in sorted((root / "src").rglob("*.py")):
        tree = parse_ast_safely(full_path)
        if not tree:
            continue
        rel_path = full_path.relative_to(root).as_posix()
        nombres = _nombres_de_text(tree)
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and node.args):
                continue
            if not isinstance(node.func, (ast.Name, ast.Attribute)):
                continue
            forma = _forma_de_armado(node.args[0])
            if forma and ast.unparse(node.func) in nombres:
                errors.append(
                    f"[SEGURIDAD SQL] {rel_path}:{node.lineno}: Uso de {forma} dentro de text(...). Riesgo de inyección SQL (OWASP). Utilice bind parameters estructurados (:param)."
                )

    return errors


# ==============================================================================
# 3. Verificación de Gobernanza de Entorno: Cero os.environ / os.getenv en src/
# ==============================================================================


_LECTORES_DE_ENTORNO = frozenset({"environ", "environb", "getenv", "getenvb"})


def _accesos_al_entorno(tree: ast.AST) -> list[tuple[str, int]]:
    """Lecturas del entorno por os.*, con alias o con `from os import ...`."""
    alias_de_os = {
        alias.asname or alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
        if alias.name == "os"
    }
    accesos: list[tuple[str, int]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "os" and not node.level:
            accesos.extend((alias.name, node.lineno) for alias in node.names if alias.name in _LECTORES_DE_ENTORNO)
        elif (
            isinstance(node, ast.Attribute)
            and node.attr in _LECTORES_DE_ENTORNO
            and isinstance(node.value, ast.Name)
            and node.value.id in alias_de_os
        ):
            accesos.append((node.attr, node.lineno))
    return accesos


def verify_no_os_environ_direct_access(root_dir: Path | None = None) -> list[str]:
    """Exige que las variables de entorno entren solo por Settings(BaseSettings), que las valida."""
    root = root_dir or find_project_root()
    src_dir = root / "src"
    if not src_dir.exists():
        return []

    exceptions, errors = _load_exceptions(root, "test_no_os_environ_direct_access")
    used: set[tuple[str, str]] = set()

    for full_path in sorted(src_dir.rglob("*.py")):
        tree = parse_ast_safely(full_path)
        if not tree:
            continue
        rel_path = full_path.relative_to(root).as_posix()
        previos = len(errors)
        for nombre, lineno in _accesos_al_entorno(tree):
            errors.append(
                f"[GOBERNANZA ENTORNO] {rel_path}:{lineno}: Acceso directo a 'os.{nombre}'. Declare un campo en Settings(BaseSettings), en src/infrastructure/settings/config.py."
            )
        _descartar_exentos(errors, previos, rel_path, exceptions, used)

    errors.extend(_expired_exception_errors(exceptions, used))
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
                    docstring = ast.get_docstring(tree) if isinstance(tree, ast.Module) else None
                    with open(full_path, encoding="utf-8", errors="ignore") as f:
                        non_empty_lines = [line.strip() for line in f if line.strip()]
                    first_line = non_empty_lines[0] if non_empty_lines else ""
                    header_line = (
                        non_empty_lines[1] if first_line.startswith("#!") and len(non_empty_lines) > 1 else first_line
                    )

                    has_header = False
                    if (
                        docstring
                        and rel_path in docstring.strip().splitlines()[0]
                        or header_line.startswith("#")
                        and rel_path in header_line
                        or header_line.startswith(('"""', "'''"))
                        and rel_path in header_line
                    ):
                        has_header = True

                    if not has_header:
                        errors.append(
                            f'[CABECERA FALTANTE] {rel_path} debe comenzar con docstring o comentario con su ruta relativa exacta: """{rel_path}"""'
                        )
                except (OSError, UnicodeDecodeError) as e:
                    errors.append(f"[ERROR LECTURA] {rel_path}: {e}")

    return errors


# ==============================================================================
# Suite de Pruebas Pytest ("The Constraint Gauntlet")
# ==============================================================================


def test_no_hardcoded_secrets():
    """Restricción 1: Prohibido hardcodear contraseñas, tokens y connection strings en código."""
    errors = verify_no_hardcoded_secrets()
    assert not errors, f"\n❌ Se detectaron {len(errors)} secretos hardcodeados:\n\n" + "\n".join(
        f"  • {err}" for err in errors
    )


def test_no_raw_sql_formatting():
    """Restricción 2: Prohibida concatenación o f-strings en SQL crudo (text()). Riesgo de SQLi."""
    errors = verify_no_raw_sql_formatting()
    assert not errors, f"\n❌ Se detectaron {len(errors)} usos inseguros de SQL crudo:\n\n" + "\n".join(
        f"  • {err}" for err in errors
    )


def test_no_os_environ_direct_access():
    """Restricción 3: Prohibido acceder a os.environ u os.getenv en src/: el entorno entra por BaseSettings."""
    errors = verify_no_os_environ_direct_access()
    assert not errors, f"\n❌ Se detectaron {len(errors)} accesos no centralizados al entorno:\n\n" + "\n".join(
        f"  • {err}" for err in errors
    )


def test_domain_isolation():
    """Restricción 2: El Core de Dominio no debe depender de frameworks ni I/O."""
    errors = verify_domain_isolation()
    assert not errors, f"\n❌ Se detectaron {len(errors)} violaciones de aislamiento de dominio:\n\n" + "\n".join(
        f"  • {err}" for err in errors
    )


def test_application_and_adapters_layers():
    """Restricción 3: Las capas de Application, Adapters y Thin Controllers deben respetar Clean Architecture."""
    errors = verify_application_and_adapters_layers()
    assert not errors, (
        f"\n❌ Se detectaron {len(errors)} violaciones de capas en application/adapters:\n\n"
        + "\n".join(f"  • {err}" for err in errors)
    )


def test_function_return_types():
    """Restricción 4: 100% de funciones en domain y application deben especificar tipo de retorno explícito."""
    errors = verify_function_return_types()
    assert not errors, f"\n❌ Se detectaron {len(errors)} funciones sin tipo de retorno:\n\n" + "\n".join(
        f"  • {err}" for err in errors
    )


def test_function_arg_types():
    """Restricción 5: 100% de parámetros en funciones de domain y application deben tener Type Annotations."""
    errors = verify_function_arg_types()
    assert not errors, f"\n❌ Se detectaron {len(errors)} parámetros sin tipado:\n\n" + "\n".join(
        f"  • {err}" for err in errors
    )


def test_init_files_must_be_empty():
    """Restricción 6: El 100% de los archivos __init__.py deben tener exactamente 0 bytes."""
    errors = verify_init_files_empty()
    assert not errors, f"\n❌ Se detectaron {len(errors)} archivos __init__.py no vacíos:\n\n" + "\n".join(
        f"  • {err}" for err in errors
    )


def test_no_relative_imports():
    """Restricción 7: Todos los imports en src/ deben ser absolutos ('from src...')."""
    errors = verify_no_relative_imports()
    assert not errors, f"\n❌ Se detectaron {len(errors)} imports relativos prohibidos:\n\n" + "\n".join(
        f"  • {err}" for err in errors
    )


def test_no_unstructured_prints():
    """Restricción 8: Cero uso de print() no estructurado en producción (src/)."""
    errors = verify_no_unstructured_prints()
    assert not errors, f"\n❌ Se detectaron {len(errors)} prints no estructurados:\n\n" + "\n".join(
        f"  • {err}" for err in errors
    )


def test_relative_path_headers():
    """Restricción 9: Todo archivo .py (excepto __init__.py) debe comenzar con su ruta relativa."""
    errors = verify_relative_path_headers()
    assert not errors, f"\n❌ Se detectaron {len(errors)} archivos sin cabecera de path relativo:\n\n" + "\n".join(
        f"  • {err}" for err in errors
    )


# ==============================================================================
# 10. Higiene de Puertos, Jinja2 y Regla 9 (Árbol, Excepciones, Carpetas Vacías)
# ==============================================================================

_ARBOL_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(p)
    for p in (
        r"^src/__init__\.py$",
        r"^src/main\.py$",
        r"^src/domain/__init__\.py$",
        r"^src/domain/[^/]+/__init__\.py$",
        r"^src/domain/[^/]+/(entities|value_objects|services|ports|events|exceptions)\.py$",
        r"^src/domain/[^/]+/(entities|value_objects|services|ports|events|exceptions)/(__init__|[^/]+)\.py$",
        r"^src/application/__init__\.py$",
        r"^src/application/[^/]+/__init__\.py$",
        r"^src/application/[^/]+/(dtos|mappers)\.py$",
        r"^src/application/[^/]+/(dtos|mappers)/(__init__|[^/]+)\.py$",
        r"^src/application/[^/]+/use_cases/(.+/)?[^/]+\.py$",
        r"^src/adapters/__init__\.py$",
        r"^src/adapters/[^/]+/__init__\.py$",
        r"^src/adapters/[^/]+/(controllers|presenters|gateways)/(.+/)?[^/]+\.py$",
        r"^src/adapters/[^/]+/migraciones_sql/.+\.sql$",
        r"^src/infrastructure/__init__\.py$",
        r"^src/infrastructure/fastapi/__init__\.py$",
        r"^src/infrastructure/fastapi/app\.py$",
        r"^src/infrastructure/fastapi/dependencies\.py$",
        r"^src/infrastructure/fastapi/dependencies/(__init__|[^/]+)\.py$",
        r"^src/infrastructure/fastapi/routers/(.+/)?[^/]+\.py$",
        r"^src/infrastructure/composicion/(__init__|[^/]+)\.py$",
        r"^src/infrastructure/cli/(.+/)?[^/]+\.py$",
        r"^src/infrastructure/plantillas/(__init__|[^/]+)\.py$",
        r"^src/infrastructure/settings/(__init__|config|logger)\.py$",
        r"^src/infrastructure/[^/]+/__init__\.py$",
        r"^src/infrastructure/[^/]+/(.+/)?[^/]+\.py$",
        r"^tests/__init__\.py$",
        r"^tests/conftest\.py$",
        r"^tests/excepciones\.py$",
        r"^tests/test_[^/]+\.py$",
        r"^tests/(unit|integration|e2e|frontend)/(.+/)?[^/]+\.py$",
        r"^tests/(docs|scripts|deploy)/(__init__|[^/]+)\.py$",
        r"^tests/frontend/js/[^/]+\.test\.mjs$",
    )
)


def _load_exceptions(root: Path, regla: str | None = None) -> tuple[list[dict[str, str]], list[str]]:
    """Carga EXCEPCIONES desde tests/excepciones.py si existe."""
    exc_file = root / "tests" / "excepciones.py"
    if not exc_file.exists():
        return [], []

    spec = importlib.util.spec_from_file_location("_project_excepciones", exc_file)
    if spec is None or spec.loader is None:
        return [], [f"[EXCEPCIONES] No se pudo cargar {exc_file.relative_to(root).as_posix()}."]

    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except Exception as exc:
        return [], [f"[EXCEPCIONES] Error al importar tests/excepciones.py: {exc}"]

    raw = getattr(module, "EXCEPCIONES", ())
    items: list[dict[str, str]] = []
    for entry in raw:
        item = {
            "regla": str(getattr(entry, "regla", "")),
            "ruta": str(getattr(entry, "ruta", "")),
            "motivo": str(getattr(entry, "motivo", "")),
            "issue": str(getattr(entry, "issue", "")),
        }
        if regla is None or item["regla"] == regla:
            items.append(item)
    return items, []


def _match_exception(
    rel_path: str,
    exceptions: list[dict[str, str]],
    used: set[tuple[str, str]],
) -> bool:
    """Devuelve True si rel_path coincide con alguna excepción y la marca como usada."""
    normalized = rel_path.rstrip("/")
    for exc in exceptions:
        ruta = exc["ruta"]
        if ruta.endswith("/"):
            prefix = ruta.rstrip("/")
            if normalized == prefix or normalized.startswith(prefix + "/"):
                used.add((exc["regla"], ruta))
                return True
        elif normalized == ruta:
            used.add((exc["regla"], ruta))
            return True
    return False


def _descartar_exentos(
    errors: list[str],
    desde: int,
    rel_path: str,
    exceptions: list[dict[str, str]],
    used: set[tuple[str, str]],
) -> None:
    """Quita los errores de un archivo exento, agregados a partir de `desde`.

    La excepción cuenta como usada solo si había algo que eximir: así caduca cuando la ruta ya cumple.
    """
    if len(errors) > desde and _match_exception(rel_path, exceptions, used):
        del errors[desde:]


def _expired_exception_errors(
    exceptions: list[dict[str, str]],
    used: set[tuple[str, str]],
) -> list[str]:
    """Reporta excepciones declaradas que no se usaron (caducadas)."""
    errors: list[str] = []
    for exc in exceptions:
        key = (exc["regla"], exc["ruta"])
        if key not in used:
            errors.append(
                f"[EXCEPCIÓN CADUCADA] '{exc['ruta']}' en tests/excepciones.py para '{exc['regla']}' "
                "ya cumple o no existe; borrala de tests/excepciones.py."
            )
    return errors


def _base_name(base: ast.expr) -> str:
    if isinstance(base, ast.Name):
        return base.id
    if isinstance(base, ast.Attribute):
        return base.attr
    if isinstance(base, ast.Subscript):
        return _base_name(base.value)
    return ""


def verify_ports_hygiene(root_dir: Path | None = None) -> list[str]:
    """Verifica que domain/*/ports.py solo declare Protocol/ABC con sufijo Port, Repository o Gateway."""
    root = root_dir or find_project_root()
    domain_dir = root / "src" / "domain"
    if not domain_dir.exists():
        return []

    exceptions, errors = _load_exceptions(root, "test_ports_hygiene")
    used: set[tuple[str, str]] = set()

    for current_root, _, files in os.walk(domain_dir):
        for file in files:
            if not file.endswith(".py") or file == "__init__.py":
                continue
            full_path = Path(current_root) / file
            rel_path = full_path.relative_to(root).as_posix()
            if not (rel_path.endswith("/ports.py") or "/ports/" in rel_path):
                continue
            previos = len(errors)

            tree = parse_ast_safely(full_path)
            if not tree:
                continue

            for node in tree.body if isinstance(tree, ast.Module) else ():
                if not isinstance(node, ast.ClassDef):
                    continue
                bases = {_base_name(b) for b in node.bases}
                if not (bases & {"Protocol", "ABC"}):
                    errors.append(
                        f"[PORTS VIOLADO] {rel_path}:{node.lineno} clase '{node.name}' no hereda de Protocol/ABC "
                        "(los VOs/dataclasses van en value_objects.py)."
                    )
                if not node.name.endswith(("Port", "Repository", "Gateway")):
                    errors.append(
                        f"[PORTS VIOLADO] {rel_path}:{node.lineno} puerto '{node.name}' debe terminar en 'Port', 'Repository' o 'Gateway'."
                    )

            _descartar_exentos(errors, previos, rel_path, exceptions, used)

    errors.extend(_expired_exception_errors(exceptions, used))
    return errors


_CREADORES_JINJA2 = frozenset(
    {
        "Environment",
        "NativeEnvironment",
        "SandboxedEnvironment",
        "ImmutableSandboxedEnvironment",
        "Template",
        "NativeTemplate",
    }
)


def _jinja2_sin_strict_undefined(tree: ast.AST) -> list[tuple[str, int]]:
    """Entornos o plantillas de Jinja2 creados sin `undefined=StrictUndefined`."""
    modulos: set[str] = set()
    nombres: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] == "jinja2":
                    modulos.add(alias.asname or "jinja2")
        elif isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] == "jinja2":
            for alias in node.names:
                if alias.name in _CREADORES_JINJA2:
                    nombres[alias.asname or alias.name] = alias.name

    hallazgos: list[tuple[str, int]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        creador = nombres.get(node.func.id, "") if isinstance(node.func, ast.Name) else ""
        if isinstance(node.func, ast.Attribute) and node.func.attr in _CREADORES_JINJA2:
            if ast.unparse(node.func.value).split(".")[0] in modulos:
                creador = node.func.attr
        if creador and not any(
            kw.arg == "undefined" and _base_name(kw.value) == "StrictUndefined" for kw in node.keywords
        ):
            hallazgos.append((creador, node.lineno))
    return hallazgos


def verify_jinja2_isolation(root_dir: Path | None = None) -> list[str]:
    """Regla 10: Jinja2 solo en infrastructure/plantillas/, sin TemplateResponse ni HTML completo en strings."""
    root = root_dir or find_project_root()
    src_dir = root / "src"
    if not src_dir.exists():
        return []

    exceptions, errors = _load_exceptions(root, "test_jinja2_isolation")
    used: set[tuple[str, str]] = set()
    html_pattern = re.compile(r"<!doctype|<html\b", re.IGNORECASE)
    trees: list[tuple[str, ast.AST]] = []

    for current_root, _, files in os.walk(src_dir):
        for file in files:
            if not file.endswith(".py") or file == "__init__.py":
                continue
            full_path = Path(current_root) / file
            tree = parse_ast_safely(full_path)
            if tree:
                trees.append((full_path.relative_to(root).as_posix(), tree))

    uses_jinja_or_templating = any(
        module_name.split(".")[0] == "jinja2" or module_name.startswith("fastapi.templating")
        for _, tree in trees
        for module_name, _, _ in extract_imports(tree)
    )

    for rel_path, tree in trees if uses_jinja_or_templating else ():
        previos = len(errors)
        in_plantillas = rel_path.startswith("src/infrastructure/plantillas/")
        for module_name, lineno, _ in extract_imports(tree):
            if module_name.split(".")[0] == "jinja2" and not in_plantillas:
                errors.append(
                    f"[JINJA2 VIOLADO] {rel_path}:{lineno} importa '{module_name}' fuera de src/infrastructure/plantillas/."
                )
            if module_name.startswith("fastapi.templating"):
                errors.append(f"[JINJA2 VIOLADO] {rel_path}:{lineno} importa '{module_name}' (prohibido por regla 10).")

        for creador, lineno in _jinja2_sin_strict_undefined(tree):
            errors.append(
                f"[JINJA2 VIOLADO] {rel_path}:{lineno} crea '{creador}' sin undefined=StrictUndefined: una variable faltante dejaría un hueco."
            )

        for node in ast.walk(tree):
            if isinstance(node, (ast.Name, ast.Attribute)) and _base_name(node) in (
                "Jinja2Templates",
                "TemplateResponse",
            ):
                errors.append(
                    f"[JINJA2 VIOLADO] {rel_path}:{node.lineno} usa '{_base_name(node)}' (prohibido por regla 10)."
                )
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                if html_pattern.search(node.value):
                    errors.append(
                        f"[HTML LITERAL VIOLADO] {rel_path}:{node.lineno} contiene '<!DOCTYPE' o '<html' en string literal."
                    )

        _descartar_exentos(errors, previos, rel_path, exceptions, used)

    errors.extend(_expired_exception_errors(exceptions, used))
    return errors


def verify_arbol_canonico(root_dir: Path | None = None) -> list[str]:
    """Regla 9: Cada archivo de src/ y tests/ coincide con el árbol de 4.2 o tiene excepción."""
    root = root_dir or find_project_root()
    exceptions, errors = _load_exceptions(root, "test_arbol_canonico")
    used: set[tuple[str, str]] = set()

    for base_name in ("src", "tests"):
        base_dir = root / base_name
        if not base_dir.exists():
            continue
        for current_root, dirs, files in os.walk(base_dir):
            dirs[:] = [d for d in dirs if d not in ("__pycache__", ".pytest_cache", ".ruff_cache")]
            for file in files:
                if file.endswith(".pyc"):
                    continue
                rel_path = (Path(current_root) / file).relative_to(root).as_posix()
                if any(pat.match(rel_path) for pat in _ARBOL_PATTERNS):
                    continue
                if _match_exception(rel_path, exceptions, used):
                    continue
                errors.append(
                    f"[ÁRBOL VIOLADO] '{rel_path}' no coincide con el árbol canónico de 4.2 ni está en tests/excepciones.py."
                )

    errors.extend(_expired_exception_errors(exceptions, used))
    return errors


def _collect_test_names(tests_dir: Path) -> set[str]:
    names: set[str] = set()
    if not tests_dir.exists():
        return names
    for current_root, dirs, files in os.walk(tests_dir):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".pytest_cache")]
        for file in files:
            if not (file.startswith("test_") and file.endswith(".py")):
                continue
            tree = parse_ast_safely(Path(current_root) / file)
            if not tree:
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
                    names.add(node.name)
    return names


def verify_excepciones_validas(root_dir: Path | None = None) -> list[str]:
    """Regla 9: Valida que toda excepción en tests/excepciones.py tenga regla, ruta e issue válidos sin duplicados."""
    root = root_dir or find_project_root()
    exceptions, errors = _load_exceptions(root)
    if not exceptions:
        return errors

    valid_tests = _collect_test_names(root / "tests")
    seen: set[tuple[str, str]] = set()
    issue_re = re.compile(r"^https?://\S+/issues/\d+/?$")

    for exc in exceptions:
        regla = exc["regla"]
        ruta = exc["ruta"]
        issue = exc["issue"]

        if regla not in valid_tests:
            errors.append(f"[EXCEPCIÓN INVÁLIDA] Regla '{regla}' no corresponde a ningún test existente en tests/.")

        target = root / ruta.rstrip("/")
        if ruta.endswith("/"):
            if not target.is_dir():
                errors.append(f"[EXCEPCIÓN INVÁLIDA] La carpeta '{ruta}' no existe.")
        elif not target.exists():
            errors.append(f"[EXCEPCIÓN INVÁLIDA] El archivo '{ruta}' no existe.")

        if not issue_re.match(issue):
            errors.append(f"[EXCEPCIÓN INVÁLIDA] Issue '{issue}' para '{ruta}' no es una URL de issue válida.")

        key = (regla, ruta)
        if key in seen:
            errors.append(f"[EXCEPCIÓN DUPLICADA] ({regla}, {ruta}) está repetida en tests/excepciones.py.")
        seen.add(key)

    return errors


def verify_sin_carpetas_vacias(root_dir: Path | None = None) -> list[str]:
    """Regla 9: Prohíbe .gitkeep/.keep y paquetes con solo __init__.py salvo excepciones declaradas."""
    root = root_dir or find_project_root()
    exceptions, errors = _load_exceptions(root, "test_sin_carpetas_vacias")
    used: set[tuple[str, str]] = set()

    # 1. Detectar .gitkeep / .keep en git ls-files (si es repo git) o en src/ y tests/
    git_files: list[str] = []
    if (root / ".git").exists():
        res = subprocess.run(
            ["git", "-C", str(root), "ls-files"],
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode == 0:
            git_files = res.stdout.splitlines()

    if git_files:
        for rel_path in git_files:
            if Path(rel_path).name in (".gitkeep", ".keep"):
                if not _match_exception(rel_path, exceptions, used):
                    errors.append(f"[CARPETA VACÍA] Archivo '{rel_path}' prohibido (sin .gitkeep/.keep).")

    # 2. Revisar .gitkeep/.keep y paquetes con solo __init__.py en src/ y tests/
    for base_name in ("src", "tests"):
        base_dir = root / base_name
        if not base_dir.exists():
            continue
        for current_root, dirs, files in os.walk(base_dir):
            dirs[:] = [d for d in dirs if d not in ("__pycache__", ".pytest_cache", ".ruff_cache")]
            current_path = Path(current_root)
            if not git_files:
                for file in files:
                    if file in (".gitkeep", ".keep"):
                        rel_file = (current_path / file).relative_to(root).as_posix()
                        if not _match_exception(rel_file, exceptions, used):
                            errors.append(f"[CARPETA VACÍA] Archivo '{rel_file}' prohibido (sin .gitkeep/.keep).")

            if files == ["__init__.py"] and not dirs:
                rel_dir = current_path.relative_to(root).as_posix() + "/"
                if not _match_exception(rel_dir, exceptions, used):
                    errors.append(
                        f"[CARPETA VACÍA] Paquete '{rel_dir}' solo contiene __init__.py (borralo o agregá su primer módulo)."
                    )

    errors.extend(_expired_exception_errors(exceptions, used))
    return errors


_BARE_COLLECTIONS = frozenset(
    {"list", "dict", "set", "tuple", "frozenset", "List", "Dict", "Set", "Tuple", "FrozenSet"}
)
_EXTERNAL_ABS_PATH_RE = re.compile(r"(/home/|/Users/|(?<!\w)[A-Za-z]:\\)")


def _check_annotation_node(
    ann: ast.expr,
    rel_path: str,
    lines: list[str],
    in_adapters: bool,
    errors: list[str],
) -> None:
    if isinstance(ann, ast.Subscript):
        _check_annotation_node(ann.slice, rel_path, lines, in_adapters, errors)
        return
    if isinstance(ann, ast.Tuple):
        for elt in ann.elts:
            _check_annotation_node(elt, rel_path, lines, in_adapters, errors)
        return
    if isinstance(ann, ast.BinOp):
        _check_annotation_node(ann.left, rel_path, lines, in_adapters, errors)
        _check_annotation_node(ann.right, rel_path, lines, in_adapters, errors)
        return
    if isinstance(ann, (ast.Name, ast.Attribute)):
        symbol = ann.id if isinstance(ann, ast.Name) else ann.attr
        if symbol == "Any":
            line_text = lines[ann.lineno - 1] if 0 < ann.lineno <= len(lines) else ""
            if in_adapters and "# any-justified:" in line_text:
                return
            errors.append(
                f"[ANY PROHIBIDO] {rel_path}:{ann.lineno} usa 'Any' "
                "(solo permitido en src/adapters/ con '# any-justified:')."
            )
        elif symbol in _BARE_COLLECTIONS:
            errors.append(f"[COLECCIÓN SIN PARÁMETROS] {rel_path}:{ann.lineno} usa '{symbol}' sin tipo genérico.")


def verify_no_any_and_no_bare_collections(root_dir: Path | None = None) -> list[str]:
    """Prohíbe Any (salvo # any-justified: en src/adapters/) y colecciones sin tipo genérico en src/."""
    root = root_dir or find_project_root()
    src_dir = root / "src"
    if not src_dir.exists():
        return []

    exceptions, errors = _load_exceptions(root, "test_no_any_and_no_bare_collections")
    used: set[tuple[str, str]] = set()

    for current_root, _, files in os.walk(src_dir):
        for file in files:
            if not file.endswith(".py") or file == "__init__.py":
                continue
            full_path = Path(current_root) / file
            rel_path = full_path.relative_to(root).as_posix()
            previos = len(errors)

            tree = parse_ast_safely(full_path)
            if not tree:
                continue

            lines = full_path.read_text(encoding="utf-8", errors="ignore").splitlines()
            in_adapters = rel_path.startswith("src/adapters/")

            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    args = [
                        *node.args.posonlyargs,
                        *node.args.args,
                        *node.args.kwonlyargs,
                    ]
                    if node.args.vararg:
                        args.append(node.args.vararg)
                    if node.args.kwarg:
                        args.append(node.args.kwarg)
                    for arg in args:
                        if arg.annotation is not None:
                            _check_annotation_node(arg.annotation, rel_path, lines, in_adapters, errors)
                    if node.returns is not None:
                        _check_annotation_node(node.returns, rel_path, lines, in_adapters, errors)
                elif isinstance(node, ast.AnnAssign):
                    _check_annotation_node(node.annotation, rel_path, lines, in_adapters, errors)

            _descartar_exentos(errors, previos, rel_path, exceptions, used)

    errors.extend(_expired_exception_errors(exceptions, used))
    return errors


def verify_no_absolute_external_paths_in_tests(root_dir: Path | None = None) -> list[str]:
    """Prohíbe literales con rutas absolutas externas (/home/, /Users/, C:\\) en tests/."""
    root = root_dir or find_project_root()
    tests_dir = root / "tests"
    if not tests_dir.exists():
        return []

    exceptions, errors = _load_exceptions(root, "test_no_absolute_external_paths_in_tests")
    used: set[tuple[str, str]] = set()
    self_exempt = {"tests/test_architecture.py", "tests/unit/test_template_conventions.py"}

    for current_root, dirs, files in os.walk(tests_dir):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".pytest_cache")]
        for file in files:
            if not file.endswith(".py") or file == "__init__.py":
                continue
            full_path = Path(current_root) / file
            rel_path = full_path.relative_to(root).as_posix()
            if rel_path in self_exempt:
                continue
            previos = len(errors)

            tree = parse_ast_safely(full_path)
            if not tree:
                continue

            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    if _EXTERNAL_ABS_PATH_RE.search(node.value):
                        errors.append(
                            f"[RUTA ABSOLUTA EXTERNA] {rel_path}:{node.lineno} contiene literal '{node.value}'."
                        )

            _descartar_exentos(errors, previos, rel_path, exceptions, used)

    errors.extend(_expired_exception_errors(exceptions, used))
    return errors


def verify_no_unparseable_files(root_dir: Path | None = None) -> list[str]:
    """Las demás reglas omiten lo que no se puede analizar: acá, un archivo así es un error."""
    root = root_dir or find_project_root()
    errors: list[str] = []
    for base_name in ("src", "tests"):
        for path in sorted((root / base_name).rglob("*.py")):
            if parse_ast_safely(path) is None:
                errors.append(
                    f"[ARCHIVO ILEGIBLE] '{path.relative_to(root).as_posix()}' no es Python válido: ninguna regla lo revisó."
                )
    return errors


def test_ports_hygiene():
    """Higiene de puertos: solo Protocol/ABC y sufijos Repository/Gateway."""
    errors = verify_ports_hygiene()
    assert not errors, f"\n❌ Se detectaron {len(errors)} violaciones en ports.py:\n\n" + "\n".join(
        f"  • {err}" for err in errors
    )


def test_jinja2_isolation():
    """Regla 10: Jinja2 solo en infrastructure/plantillas/ y sin HTML completo en strings."""
    errors = verify_jinja2_isolation()
    assert not errors, f"\n❌ Se detectaron {len(errors)} violaciones de aislamiento Jinja2:\n\n" + "\n".join(
        f"  • {err}" for err in errors
    )


def test_arbol_canonico():
    """Regla 9: Todo archivo en src/ y tests/ coincide con el árbol canónico o está en excepciones."""
    errors = verify_arbol_canonico()
    assert not errors, f"\n❌ Se detectaron {len(errors)} archivos fuera del árbol canónico:\n\n" + "\n".join(
        f"  • {err}" for err in errors
    )


def test_excepciones_validas():
    """Regla 9: Toda excepción en tests/excepciones.py es válida y sin duplicados."""
    errors = verify_excepciones_validas()
    assert not errors, f"\n❌ Se detectaron {len(errors)} excepciones inválidas:\n\n" + "\n".join(
        f"  • {err}" for err in errors
    )


def test_sin_carpetas_vacias():
    """Regla 9: Sin .gitkeep/.keep ni paquetes con solo __init__.py salvo excepciones."""
    errors = verify_sin_carpetas_vacias()
    assert not errors, f"\n❌ Se detectaron {len(errors)} carpetas vacías o .gitkeep:\n\n" + "\n".join(
        f"  • {err}" for err in errors
    )


def test_no_any_and_no_bare_collections():
    """Tipado estricto: prohíbe Any (salvo # any-justified: en src/adapters/) y colecciones sin tipo."""
    errors = verify_no_any_and_no_bare_collections()
    assert not errors, f"\n❌ Se detectaron {len(errors)} usos de Any o colecciones sin tipo:\n\n" + "\n".join(
        f"  • {err}" for err in errors
    )


def test_no_unparseable_files():
    """Todo .py de src/ y tests/ se puede analizar."""
    errors = verify_no_unparseable_files()
    assert not errors, f"\n❌ Se detectaron {len(errors)} archivos ilegibles:\n\n" + "\n".join(
        f"  • {err}" for err in errors
    )


def test_no_absolute_external_paths_in_tests():
    """Portabilidad: prohíbe literales con rutas absolutas externas en tests/."""
    errors = verify_no_absolute_external_paths_in_tests()
    assert not errors, f"\n❌ Se detectaron {len(errors)} rutas absolutas externas en tests/:\n\n" + "\n".join(
        f"  • {err}" for err in errors
    )


# ==============================================================================
# CLI Runner Independiente
# ==============================================================================


def main() -> None:
    """Ejecuta el Guantelete Completo de Restricciones desde línea de comandos."""
    print("=" * 70)
    print("🛡️  EJECUTANDO EL GUANTELETE DE RESTRICCIONES (Uncle Bob Paradigm)")
    print("=" * 70)

    suites = [
        ("1. Seguridad & Secretos (Cero hardcoded)", verify_no_hardcoded_secrets()),
        (
            "2. Seguridad OWASP: Cero Inyección SQL en text()",
            verify_no_raw_sql_formatting(),
        ),
        (
            "3. Gobernanza de Entorno: Cero os.environ/getenv en src/",
            verify_no_os_environ_direct_access(),
        ),
        ("4. Aislamiento de Dominio Puro (Core Agnóstico)", verify_domain_isolation()),
        (
            "5. Flujo de Capas e Infraestructura (Clean Arch & Thin Controllers)",
            verify_application_and_adapters_layers(),
        ),
        (
            "6. Tipado Estricto: Retorno de Funciones (-> Type)",
            verify_function_return_types(),
        ),
        ("7. Tipado Estricto: Parámetros de Funciones", verify_function_arg_types()),
        ("8. Archivos __init__.py (0 bytes)", verify_init_files_empty()),
        ("9. Imports Absolutos (Prohibidos relativos)", verify_no_relative_imports()),
        (
            "10. Observabilidad: Cero print() No Estructurado",
            verify_no_unstructured_prints(),
        ),
        (
            "11. Cabecera de Path Relativo (Trazabilidad)",
            verify_relative_path_headers(),
        ),
        ("12. Higiene de Puertos (Protocol/ABC y sufijos)", verify_ports_hygiene()),
        ("13. Aislamiento Jinja2 y HTML literal (Regla 10)", verify_jinja2_isolation()),
        ("14. Árbol Canónico (Regla 9)", verify_arbol_canonico()),
        ("15. Excepciones Válidas (Regla 9)", verify_excepciones_validas()),
        ("16. Sin Carpetas Vacías ni .gitkeep (Regla 9)", verify_sin_carpetas_vacias()),
        (
            "17. Tipado Estricto: Sin Any ni colecciones sin tipo",
            verify_no_any_and_no_bare_collections(),
        ),
        (
            "18. Portabilidad: Sin rutas absolutas externas en tests/",
            verify_no_absolute_external_paths_in_tests(),
        ),
        ("19. Sin archivos que no se puedan analizar", verify_no_unparseable_files()),
    ]

    total_errors: list[str] = []

    for name, errors in suites:
        if errors:
            print(f"\n❌ [FALLÓ] {name}: {len(errors)} violaciones")
            for err in errors:
                print(f"   • {err}")
            total_errors.extend(errors)
        else:
            print(f"✅ [APROBADO] {name}")

    print("\n" + "=" * 70)
    if total_errors:
        print(f"💥 RESULTADO FINAL: {len(total_errors)} violaciones detectadas.")
        print("Los agentes o desarrolladores deben corregir el código para superar el guantelete.")
        print("=" * 70)
        sys.exit(1)
    else:
        print("🎉 RESULTADO FINAL: 100% de las restricciones arquitectónicas fueron superadas con éxito.")
        print("=" * 70)
        sys.exit(0)


if __name__ == "__main__":
    main()
