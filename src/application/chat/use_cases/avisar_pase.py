"""src/application/chat/use_cases/avisar_pase.py — Correo al equipo cuando le toca contestar (#353)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import logging
from collections.abc import Awaitable

from src.domain.chat.ports import AvisosGateway

logger = logging.getLogger(__name__)


class AvisarPase:
    """Nunca lanza: la conversación ya está abierta, y si el correo no sale queda en el registro."""

    def __init__(self, avisos: AvisosGateway) -> None:
        self._avisos = avisos

    async def inactividad(self, conversacion_id: int, minutos: int, datos: str) -> None:
        await self._avisar(conversacion_id, self._avisos.avisar_inactividad(conversacion_id, minutos, datos))

    async def completa(self, conversacion_id: int, datos: str) -> None:
        await self._avisar(conversacion_id, self._avisos.avisar_completa(conversacion_id, datos))

    async def sin_contacto(self, conversacion_id: int, datos: str) -> None:
        await self._avisar(conversacion_id, self._avisos.avisar_sin_contacto(conversacion_id, datos))

    async def reapertura(self, conversacion_id: int) -> None:
        await self._avisar(conversacion_id, self._avisos.avisar_reapertura(conversacion_id))

    async def _avisar(self, conversacion_id: int, envio: Awaitable[None]) -> None:
        try:
            await envio
        except Exception as exc:  # noqa: BLE001
            logger.error("[Chat] NADIE FUE AVISADO de la conversación %s: %s", conversacion_id, type(exc).__name__)  # noqa: TRY400
