"""tests/unit/test_csp_chatwoot.py — CSP y configuración del widget de Chatwoot (#261)."""

import pytest

from src.infrastructure.fastapi.csp import build_csp
from src.infrastructure.settings.config import chatwoot_habilitado

BASE = "https://chat.example.test"


def _directivas(csp: str) -> dict[str, list[str]]:
    partes = [p.split() for p in csp.split("; ")]
    return {p[0]: p[1:] for p in partes}


@pytest.mark.parametrize("entorno", ["production", "staging", "development"])
@pytest.mark.parametrize("vacia", [None, "", "chat.example.test", "ftp://chat.example.test"])
def test_sin_url_valida_la_csp_no_cambia(entorno: str, vacia: str | None) -> None:
    assert build_csp(environment=entorno, chatwoot_base_url=vacia) == build_csp(environment=entorno)


def test_agrega_solo_el_origen_en_las_cuatro_directivas() -> None:
    antes = _directivas(build_csp(environment="production"))
    despues = _directivas(build_csp(environment="production", chatwoot_base_url=f"{BASE}/ruta/"))

    assert despues["script-src"] == [*antes["script-src"], BASE]
    assert despues["frame-src"] == [*antes["frame-src"], BASE]
    assert despues["img-src"] == [*antes["img-src"], BASE]
    assert despues["connect-src"] == [*antes["connect-src"], BASE, "wss://chat.example.test"]
    resto = set(antes) - {"script-src", "frame-src", "img-src", "connect-src"}
    assert all(despues[d] == antes[d] for d in resto)
    assert "https:" not in despues["connect-src"]
    assert "wss:" not in despues["connect-src"]


def test_origen_local_usa_ws() -> None:
    csp = _directivas(build_csp(environment="development", chatwoot_base_url="http://localhost:3000"))
    assert "ws://localhost:3000" in csp["connect-src"]


@pytest.mark.parametrize(
    ("base", "token", "esperado"),
    [
        (BASE, "tok", True),
        ("http://localhost:3000", "tok", True),
        (BASE, "", False),
        ("", "tok", False),
        ("chat.example.test", "tok", False),
    ],
)
def test_habilitado_solo_con_las_dos_variables(base: str, token: str, esperado: bool) -> None:
    assert chatwoot_habilitado(base, token) is esperado
