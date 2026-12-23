"""tests/unit/test_tokens_css.py — Todo token usado con var() existe (#279).

Una variable inexistente no da error: el navegador descarta la declaración entera. Así perdió su fondo
el botón principal del formulario.
"""
# SPDX-License-Identifier: AGPL-3.0-or-later

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_no_se_usan_tokens_sin_definir() -> None:
    fuentes = [*(ROOT / "static/css").rglob("*.css"), *(ROOT / "templates").rglob("*.html")]
    textos = {f.relative_to(ROOT).as_posix(): f.read_text(encoding="utf-8") for f in fuentes}
    definidos = {token for texto in textos.values() for token in re.findall(r"(--[\w-]+)\s*:", texto)}
    for modulo in (ROOT / "static/js").rglob("*.js"):
        definidos |= set(re.findall(r"setProperty\(['\"](--[\w-]+)", modulo.read_text(encoding="utf-8")))
    # Con valor de respaldo, `var(--x, ...)`, la ausencia está prevista.
    faltan = {(f, token) for f, texto in textos.items() for token in re.findall(r"var\((--[\w-]+)\s*\)", texto)}
    assert sorted((f, token) for f, token in faltan if token not in definidos) == []
