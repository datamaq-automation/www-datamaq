"""src/infrastructure/composicion/segundo_plano.py — Trabajos que no demoran una respuesta."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import asyncio
import logging
from collections.abc import Coroutine
from typing import Any

logger = logging.getLogger(__name__)

PLAZO_AL_APAGAR_S = 45.0
"""Más que la suma de los tiempos de espera de los canales de aviso (unos 35 s) y menos que los 90 s que systemd da
por defecto. Si se corta antes, el aviso puede haber salido sin quedar marcado, y el reintento lo repetiría."""


class SegundoPlano:
    """Guarda las tareas en curso: sin una referencia, Python puede descartarlas antes de que terminen."""

    def __init__(self) -> None:
        self._tareas: set[asyncio.Task[None]] = set()

    def lanzar(self, trabajo: Coroutine[Any, Any, object]) -> None:
        tarea = asyncio.create_task(self._correr(trabajo))
        self._tareas.add(tarea)
        tarea.add_done_callback(self._tareas.discard)

    async def _correr(self, trabajo: Coroutine[Any, Any, object]) -> None:
        try:
            await trabajo
        except Exception as exc:  # noqa: BLE001
            # Sin traceback: el mensaje puede traer datos personales.
            logger.error("[SegundoPlano] Trabajo fallido: %s", type(exc).__name__)  # noqa: TRY400

    async def esperar(self, plazo_s: float = PLAZO_AL_APAGAR_S) -> None:
        """Al apagar: deja terminar lo que está en curso, para que un aviso ya enviado quede marcado."""
        if self._tareas:
            await asyncio.wait(self._tareas, timeout=plazo_s)


segundo_plano = SegundoPlano()
