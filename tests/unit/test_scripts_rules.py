"""tests/unit/test_scripts_rules.py — Pruebas unitarias para test_convenciones.py."""

from __future__ import annotations

from pathlib import Path

from tests.scripts.test_convenciones import verify_convenciones_scripts_shell


def _write(base: Path, rel: str, content: str) -> None:
    target = base / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def test_scripts_validos_pasan(tmp_path: Path) -> None:
    """Scripts ejecutables y librerías que cumplen el spec pasan sin errores."""
    _write(
        tmp_path,
        "scripts/ci.sh",
        "#!/usr/bin/env bash\n# scripts/ci.sh — Corre CI local.\nset -euo pipefail\necho ok\n",
    )
    _write(
        tmp_path,
        "scripts/lib/estricto.sh",
        "# shellcheck shell=bash\n# scripts/lib/estricto.sh — Helpers.\nfn() {\n  return 0\n}\n",
    )

    assert verify_convenciones_scripts_shell(tmp_path) == []


def test_detecta_python_inline_ubicacion_y_lib_invalida(tmp_path: Path) -> None:
    """Detecta python -c, ubicación prohibida, falta de set -euo pipefail y exit en lib."""
    _write(
        tmp_path,
        "scripts/malo.sh",
        "#!/usr/bin/env bash\n# scripts/malo.sh\npython3 -c 'print(1)'\n",
    )
    _write(
        tmp_path,
        "scripts/lib/bad.sh",
        "#!/usr/bin/env bash\n# scripts/lib/bad.sh\nset -e\nexit 1\n",
    )
    _write(tmp_path, "data/script.sh", "#!/usr/bin/env bash\n")

    errors = verify_convenciones_scripts_shell(tmp_path)
    assert any("PYTHON INLINE" in e and "scripts/malo.sh" in e for e in errors)
    assert any("ESTRICTO" in e and "scripts/malo.sh" in e for e in errors)
    assert any("SCRIPT LIB" in e and "scripts/lib/bad.sh" in e for e in errors)
    assert any("UBICACIÓN" in e and "data/script.sh" in e for e in errors)


def test_excepcion_en_scripts_caduca_si_desaparece(tmp_path: Path) -> None:
    """Las excepciones declaradas en tests/excepciones.py caducan si el script ya no existe."""
    _write(tmp_path, "scripts/legacy.sh", "echo legacy\n")
    _write(
        tmp_path,
        "tests/excepciones.py",
        "from dataclasses import dataclass\n"
        "@dataclass(frozen=True)\n"
        "class Excepcion:\n"
        "    regla: str\n"
        "    ruta: str\n"
        "    motivo: str\n"
        "    issue: str\n"
        "EXCEPCIONES = (\n"
        "    Excepcion('test_convenciones_scripts_shell', 'scripts/legacy.sh', 'migrar', 'https://github.com/org/repo/issues/1'),\n"
        ")\n",
    )

    assert verify_convenciones_scripts_shell(tmp_path) == []
    (tmp_path / "scripts/legacy.sh").unlink()
    errors = verify_convenciones_scripts_shell(tmp_path)
    assert any("CADUCADA" in e for e in errors)
