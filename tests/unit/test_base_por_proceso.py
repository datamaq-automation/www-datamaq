"""tests/unit/test_base_por_proceso.py — Cada proceso de pytest usa su propia base de pruebas."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import os
import subprocess
import sys

import pytest

_VER_LA_BASE = "import os, tests.conftest; print(os.environ['DATABASE_URL'])"


def _base_de_un_proceso(entorno: dict[str, str]) -> str:
    proceso = subprocess.run(  # noqa: S603  # argumentos fijos
        [sys.executable, "-c", _VER_LA_BASE], env=entorno, capture_output=True, text=True, check=True, timeout=60
    )
    return proceso.stdout.splitlines()[-1]


@pytest.mark.parametrize("explicita", [False, True])
def test_no_hereda_la_base_de_otro_proceso_pero_respeta_una_explicita(*, explicita: bool) -> None:
    heredada = "sqlite+aiosqlite:////tmp/heredada.db"
    entorno = {**os.environ, "DATABASE_URL": heredada, "DATABASE_URL_DE_PRUEBA": "" if explicita else heredada}
    assert (_base_de_un_proceso(entorno) == heredada) is explicita
