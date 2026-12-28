"""src/infrastructure/fastapi/memoria_arranque.py — Aparta de la limpieza de memoria lo cargado al arrancar.

Una limpieza completa recorre todos los objetos vivos, y casi todos son módulos, rutas y modelos que duran lo mismo que
el proceso. Si parte de ellos está en swap, el recorrido los trae del disco con el sitio detenido.
"""
# SPDX-License-Identifier: AGPL-3.0-or-later

import gc
import logging
import time

# Marca propia: Python puede traer objetos ya apartados al abrirse, así que `get_freeze_count()` no dice si esto corrió.
_hecho = False


def apartar_lo_cargado(logger: logging.Logger) -> None:
    """Una vez por proceso. La limpieza sigue activa para lo nuevo. Si falla, el sitio arranca igual."""
    global _hecho
    if _hecho:
        return
    _hecho = True
    try:
        antes = gc.get_freeze_count()
        inicio = time.perf_counter()
        gc.collect()  # Antes, para no apartar basura.
        gc.freeze()
        duracion_ms = (time.perf_counter() - inicio) * 1000
        logger.info("[Memoria] Objetos apartados: %d en %.1f ms", gc.get_freeze_count() - antes, duracion_ms)
    except Exception as exc:  # noqa: BLE001
        logger.warning("[Memoria] No se pudo apartar lo cargado al arrancar: %s", type(exc).__name__)
