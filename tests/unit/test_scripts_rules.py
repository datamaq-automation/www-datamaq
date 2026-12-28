"""tests/unit/test_scripts_rules.py — Pruebas unitarias para test_convenciones.py."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

from pathlib import Path

import pytest

from tests.scripts import test_convenciones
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


_ENCABEZADO = "#!/usr/bin/env bash\n# scripts/a.sh — Ejemplo.\nset -euo pipefail\n"


def test_sin_shellcheck_falla_solo_si_hay_scripts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Sin shellcheck instalado la revisión falla: no se saltea."""
    monkeypatch.setattr(test_convenciones.shutil, "which", lambda _: None)
    assert verify_convenciones_scripts_shell(tmp_path) == []

    _write(tmp_path, "scripts/a.sh", _ENCABEZADO + "echo a\n")
    errors = verify_convenciones_scripts_shell(tmp_path)
    assert len(errors) == 1
    assert "no está instalado" in errors[0]


def test_shellcheck_usa_las_opciones_del_spec(tmp_path: Path) -> None:
    """Igual que en 5.5: `-x -S warning` sigue los source y no falla por sugerencias de estilo."""
    _write(
        tmp_path,
        "scripts/lib/b.sh",
        "# shellcheck shell=bash\n# scripts/lib/b.sh — Ejemplo.\nsaludo=hola\ndespedida() {\n  echo chau\n}\n",
    )
    _write(tmp_path, "scripts/a.sh", _ENCABEZADO + 'source scripts/lib/b.sh\necho $saludo "$1"\n')
    errors = verify_convenciones_scripts_shell(tmp_path)
    assert not any("scripts/a.sh" in e for e in errors), errors

    _write(tmp_path, "scripts/a.sh", _ENCABEZADO + 'local_sin_uso="$(date)"\n')
    assert any("SC2034" in e for e in verify_convenciones_scripts_shell(tmp_path))
