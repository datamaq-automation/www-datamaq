"""src/application/chat/use_cases/atender_falla.py — El bot falló: que una persona se entere."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import logging
from collections.abc import Callable
from datetime import datetime, timedelta

from src.domain.chat.ports import AvisosGateway, ConversacionesGateway

logger = logging.getLogger(__name__)

ENTRE_AVISOS = timedelta(hours=1)
"""Con el token vencido falla cada mensaje: se avisa una vez por conversación, no una por mensaje."""


class AtenderFalla:
    """Pasa la conversación a una persona, si el chat responde, y avisa al equipo por fuera del chat."""

    def __init__(
        self, conversaciones: ConversacionesGateway, avisos: AvisosGateway, ahora: Callable[[], datetime]
    ) -> None:
        self._conversaciones = conversaciones
        self._avisos = avisos
        self._ahora = ahora
        self._avisadas: dict[int, datetime] = {}

    async def ejecutar(self, conversacion_id: int, error: str) -> None:
        abierta = await self._abrir(conversacion_id)
        ahora = self._ahora()
        self._avisadas = {c: cuando for c, cuando in self._avisadas.items() if ahora - cuando < ENTRE_AVISOS}
        if conversacion_id in self._avisadas:
            return
        self._avisadas[conversacion_id] = ahora
        try:
            await self._avisos.avisar_falla(conversacion_id, error, abierta=abierta)
        except Exception as exc:  # noqa: BLE001
            # Sin aviso entregado no cuenta como avisada: el próximo mensaje lo vuelve a intentar.
            del self._avisadas[conversacion_id]
            logger.error("[Chat] NADIE FUE AVISADO de la conversación %s: %s", conversacion_id, type(exc).__name__)  # noqa: TRY400

    async def _abrir(self, conversacion_id: int) -> bool:
        try:
            await self._conversaciones.derivar(conversacion_id, [])
        except Exception as exc:  # noqa: BLE001
            logger.error("[Chat] La conversación %s quedó pendiente: %s", conversacion_id, type(exc).__name__)  # noqa: TRY400
            return False
        return True
