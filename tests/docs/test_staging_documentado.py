"""tests/docs/test_staging_documentado.py — La documentación dice lo mismo que el workflow de staging (#284)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

RAIZ = Path(__file__).resolve().parents[2]
A_MANO = re.compile(r"staging[^\n]*\ba mano:\*\*|ya no se dispara con push a `develop`", re.IGNORECASE)


def _staging_es_automatico() -> bool:
    texto = (RAIZ / ".github/workflows/deploy-staging.yml").read_text(encoding="utf-8")
    datos: dict[Any, Any] = yaml.safe_load(texto)
    # YAML 1.1 lee la clave `on` como el booleano True.
    disparadores: dict[str, Any] = datos.get("on") or datos[True]
    return "develop" in ((disparadores.get("push") or {}).get("branches") or [])


@pytest.mark.parametrize("nombre", ["CONTRIBUTING.md", "AGENTS.md"])
def test_la_documentacion_dice_como_se_despliega_staging(nombre: str) -> None:
    documento = RAIZ / nombre
    if not documento.exists():
        pytest.skip(f"{nombre} es un archivo local: no está en este clon")
    texto = documento.read_text(encoding="utf-8")
    assert _staging_es_automatico()
    assert "deploy-staging.yml" in texto
    assert A_MANO.search(texto) is None
    assert re.search(r"cada push a `develop`", texto)
