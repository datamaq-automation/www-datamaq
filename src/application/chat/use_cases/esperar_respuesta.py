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
TOPE_PENDIENTES = 100
"""Con la base caída, la memoria no crece sin fin. Son conversaciones, no mensajes."""


class EsperarRespuesta:
    """Cada mensaje del visitante renueva la espera. Si la base falla, el robot contesta igual y la espera queda en
    memoria para reintentarla. Un reinicio en el medio la pierde."""

    def __init__(self, esperas: EsperasRepository, ahora: Callable[[], datetime], minutos: int) -> None:
        self._esperas = esperas
        self._ahora = ahora
        self._plazo = timedelta(minutes=minutos)
        self._pendientes: dict[int, datetime] = {}

    @property
    def pendientes(self) -> tuple[int, ...]:
        """Conversaciones con la espera sin anotar."""
        return tuple(self._pendientes)

    async def ejecutar(self, conversacion_id: int) -> None:
        vence = self._ahora() + self._plazo
        error = await self._anotar(conversacion_id, vence)
        if not error:
            return
        if conversacion_id not in self._pendientes and len(self._pendientes) >= TOPE_PENDIENTES:
            logger.error("[Chat] La conversación %s queda sin seguimiento: %s", conversacion_id, error)
            return
        self._pendientes[conversacion_id] = vence
        logger.warning("[Chat] La espera de la conversación %s no se anotó, se reintenta: %s", conversacion_id, error)

    async def reintentar(self, conversacion_id: int) -> bool:
        """Con el vencimiento original. False si la base sigue sin responder."""
        vence = self._pendientes.get(conversacion_id)
        if vence is None:
            return True
        if await self._anotar(conversacion_id, vence):
            return False
        logger.info("[Chat] Espera recuperada: conversacion=%s", conversacion_id)
        return True

    async def _anotar(self, conversacion_id: int, vence: datetime) -> str:
        """Devuelve el tipo de error, o vacío si quedó anotada."""
        try:
            async with asyncio.timeout(TOPE_S):
                await self._esperas.anotar(conversacion_id, vence)
        except Exception as exc:  # noqa: BLE001
            return type(exc).__name__
        self._pendientes.pop(conversacion_id, None)
        return ""
