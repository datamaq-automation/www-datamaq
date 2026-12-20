"""tests/test_architecture.py — El Guantelete de Restricciones Extremas (Clean Architecture & DDD).

Inspirado en la filosofía de Robert C. Martin ("Uncle Bob") sobre el desarrollo asistido por agentes IA:
"Rodear a los agentes de restricciones extremas para tener máxima confianza en el código producido."

Este archivo ejecuta un análisis estático exhaustivo mediante el Árbol de Sintaxis Abstracta (AST)
de Python y la librería estándar, sin dependencias externas obligatorias.

Batería de Pruebas ("The Constraint Gauntlet"):
  1. test_init_files_must_be_empty:
     - El 100% de los archivos __init__.py en src/ y tests/ deben tener exactamente 0 bytes.
  2. test_clean_architecture_compliance:
     - Domain: No importa application, adapters, infrastructure, fastapi ni ORMs/drivers de persistencia.
     - Application: No importa adapters, infrastructure, fastapi ni ORMs.
     - Adapters: No importa infrastructure ni fastapi/starlette.
     - Infrastructure (Routers): No importan ORMs directamente (controladores delgados).
  3. test_no_relative_imports:
     - Prohíbe terminantemente imports relativos ('from . import' / 'from .. import'). Solo 'from src...'.
  4. test_all_functions_have_type_annotations:
     - Exige que todas las funciones y métodos en domain y application especifiquen Type Hints en parámetros y retorno.
  5. test_no_hardcoded_secrets:
     - Detecta credenciales, passwords, tokens JWT o connection strings quemadas en código fuente.

Uso:
  - Con Pytest:  pytest tests/test_architecture.py -v
  - Como Script: python3 tests/test_architecture.py
"""

from __future__ import annotations

import sys
from pathlib import Path

# Permite ejecutarlo como script: python3 tests/test_architecture.py
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.arquitectura.capas import (
    verify_application_and_adapters_layers,
    verify_domain_isolation,
    verify_init_files_empty,
    verify_no_relative_imports,
)
from tests.arquitectura.codigo import (
    verify_function_arg_types,
    verify_function_return_types,
    verify_no_hardcoded_secrets,
    verify_no_os_environ_direct_access,
    verify_no_raw_sql_formatting,
    verify_no_unstructured_prints,
    verify_relative_path_headers,
)
from tests.arquitectura.estructura import (
    verify_jinja_only_where_loaded,
    verify_no_composition_in_routers,
    verify_no_empty_folders,
)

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
    """Restricción 3: Prohibido acceder a os.environ u os.getenv fuera de Settings."""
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


def test_no_empty_folders() -> None:
    errors = verify_no_empty_folders()
    assert not errors, "\n".join(errors)


def test_no_composition_in_routers() -> None:
    errors = verify_no_composition_in_routers()
    assert not errors, "\n".join(errors)


def test_jinja_only_where_loaded() -> None:
    errors = verify_jinja_only_where_loaded()
    assert not errors, "\n".join(errors)


# ==============================================================================
# CLI Runner Independiente
# ==============================================================================


def main() -> None:
    """Ejecuta el Guantelete Completo de Restricciones desde línea de comandos."""
    print("=" * 70)
    print("🛡️  EJECUTANDO EL GUANTELETE DE RESTRICCIONES (Uncle Bob Paradigm)")
    print("=" * 70)

    suites = [
        ("Estructura: sin carpetas vacías", verify_no_empty_folders()),
        ("Composición fuera de los routers", verify_no_composition_in_routers()),
        ("Jinja2 solo donde se carga (excepción SSR)", verify_jinja_only_where_loaded()),
        ("1. Seguridad & Secretos (Cero hardcoded)", verify_no_hardcoded_secrets()),
        (
            "2. Seguridad OWASP: Cero Inyección SQL en text()",
            verify_no_raw_sql_formatting(),
        ),
        (
            "3. Gobernanza de Entorno: Cero os.environ/getenv fuera de Settings",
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
