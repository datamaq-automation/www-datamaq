"""src/application/chat/use_cases/atender_falla.py — El bot falló: que una persona se entere."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import logging
from collections.abc import Callable
from datetime import datetime, timedelta

from src.domain.chat.ports import AvisosGateway, ConversacionesGateway

logger = logging.getLogger(__name__)

ENTRE_AVISOS = timedelta(hours=1)
"""Con el token vencido falla cada mensaje: se avisa una vez por conversación, no una por mensaje.
Se avisa de nuevo si antes quedó abierta y ahora no: nadie la vería en la bandeja."""


class AtenderFalla:
    """Pasa la conversación a una persona, si el chat responde, y avisa al equipo por fuera del chat."""

    def __init__(
        self, conversaciones: ConversacionesGateway, avisos: AvisosGateway, ahora: Callable[[], datetime]
    ) -> None:
        self._conversaciones = conversaciones
        self._avisos = avisos
        self._ahora = ahora
        self._avisadas: dict[int, tuple[datetime, bool]] = {}

    async def ejecutar(self, conversacion_id: int, error: str) -> datetime | None:
        """Devuelve cuándo quedó abierta para una persona, o None. Es la hora de antes del aviso, que puede demorar:
        en el medio, la persona ya pudo devolvérsela al robot."""
        abierta = await self._abrir(conversacion_id)
        ahora = self._ahora()
        derivada = ahora if abierta else None
        self._avisadas = {c: aviso for c, aviso in self._avisadas.items() if ahora - aviso[0] < ENTRE_AVISOS}
        previo = self._avisadas.get(conversacion_id)
        if previo is not None and (abierta or not previo[1]):
            self._avisadas[conversacion_id] = (previo[0], abierta)
            return derivada
        self._avisadas[conversacion_id] = (ahora, abierta)
        try:
            await self._avisos.avisar_falla(conversacion_id, error, abierta=abierta)
        except Exception as exc:  # noqa: BLE001
            # Sin aviso entregado no cuenta como avisada: el próximo mensaje lo vuelve a intentar.
            self._avisadas.pop(conversacion_id, None)
            logger.error("[Chat] NADIE FUE AVISADO de la conversación %s: %s", conversacion_id, type(exc).__name__)  # noqa: TRY400
        return derivada

    async def _abrir(self, conversacion_id: int) -> bool:
        try:
            await self._conversaciones.derivar(conversacion_id, [])
        except Exception as exc:  # noqa: BLE001
            logger.error("[Chat] La conversación %s quedó pendiente: %s", conversacion_id, type(exc).__name__)  # noqa: TRY400
            return False
        # La misma línea que escribe AtenderMensaje: sin ella, medir_contencion la contaría como resuelta por el robot.
        logger.info("[Chat] Vuelta: conversacion=%s derivada=si faqs=-", conversacion_id)
        return True
