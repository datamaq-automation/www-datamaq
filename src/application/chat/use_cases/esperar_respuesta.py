"""src/application/chat/use_cases/esperar_respuesta.py — Anota que el robot preguntó algo y espera la respuesta (#353)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import asyncio
import logging
from collections.abc import Callable
from datetime import datetime, timedelta

from src.domain.chat.ports import EsperasRepository

logger = logging.getLogger(__name__)

TOPE_S = 3.0
"""Con la base lenta o caída, el visitante no espera más que esto."""


class EsperarRespuesta:
    """Cada mensaje del visitante renueva la espera. Si la base falla, el robot contesta igual."""

    def __init__(self, esperas: EsperasRepository, ahora: Callable[[], datetime], minutos: int) -> None:
        self._esperas = esperas
        self._ahora = ahora
        self._plazo = timedelta(minutes=minutos)

    async def ejecutar(self, conversacion_id: int) -> None:
        try:
            async with asyncio.timeout(TOPE_S):
                await self._esperas.anotar(conversacion_id, self._ahora() + self._plazo)
        except Exception as exc:  # noqa: BLE001
            logger.error("[Chat] La conversación %s queda sin seguimiento: %s", conversacion_id, type(exc).__name__)  # noqa: TRY400
