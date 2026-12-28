"""tests/unit/test_memoria_arranque.py — Lo cargado al arrancar queda fuera de la limpieza de memoria."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

import gc
import logging
import re
import weakref
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from src.infrastructure.fastapi import memoria_arranque
from src.infrastructure.fastapi.app import app
from src.infrastructure.fastapi.memoria_arranque import apartar_lo_cargado

logger = logging.getLogger("prueba.memoria")
MARGEN = 500  # Lo apartado también se va liberando: se cargan 1000 y se piden 500.


class _Nodo:
    yo: _Nodo


def _ciclo() -> weakref.ref[_Nodo]:
    nodo = _Nodo()
    nodo.yo = nodo
    return weakref.ref(nodo)


@pytest.fixture(autouse=True)
def proceso_recien_abierto(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> Iterator[None]:
    """Como en el servidor: Python ya trae objetos apartados antes de cargar la aplicación."""
    monkeypatch.setattr(memoria_arranque, "_hecho", False)
    caplog.set_level(logging.INFO)
    gc.unfreeze()
    gc.freeze()
    yield
    gc.unfreeze()


def _lineas(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.getMessage().startswith("[Memoria]")]


def test_aparta_lo_cargado_y_registra_cantidad_y_tiempo(caplog: pytest.LogCaptureFixture) -> None:
    antes = gc.get_freeze_count()
    cargado: list[list[int]] = [[] for _ in range(1000)]
    apartar_lo_cargado(logger)
    assert len(cargado) == 1000
    assert gc.get_freeze_count() >= antes + MARGEN
    (linea,) = _lineas(caplog)
    datos = re.fullmatch(r"\[Memoria\] Objetos apartados: (\d+) en \d+\.\d ms", linea)
    assert datos is not None, linea
    assert int(datos[1]) >= MARGEN


def test_se_hace_una_sola_vez_y_lo_nuevo_se_sigue_limpiando(caplog: pytest.LogCaptureFixture) -> None:
    basura = _ciclo()
    apartar_lo_cargado(logger)
    apartar_lo_cargado(logger)
    nuevo = _ciclo()
    gc.collect()
    assert len(_lineas(caplog)) == 1
    assert basura() is None, "la basura del arranque no se aparta"
    assert nuevo() is None, "la limpieza sigue activa"
    assert gc.isenabled()


def test_el_sitio_lo_hace_al_arrancar(caplog: pytest.LogCaptureFixture) -> None:
    antes = gc.get_freeze_count()
    cargado: list[list[int]] = [[] for _ in range(1000)]
    with TestClient(app):
        assert len(cargado) == 1000
        assert gc.get_freeze_count() >= antes + MARGEN
        assert len(_lineas(caplog)) == 1


def test_si_falla_el_sitio_arranca_igual(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    def _fallar() -> None:
        raise RuntimeError("sin memoria")

    monkeypatch.setattr(memoria_arranque.gc, "freeze", _fallar)
    with TestClient(app, base_url="https://testserver") as cliente:
        assert cliente.get("/ready").status_code == 200
    assert _lineas(caplog) == ["[Memoria] No se pudo apartar lo cargado al arrancar: RuntimeError"]
