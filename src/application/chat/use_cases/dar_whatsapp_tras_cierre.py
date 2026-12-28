"""src/application/chat/use_cases/dar_whatsapp_tras_cierre.py — Piden el WhatsApp cuando el robot ya terminó."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import logging
from collections.abc import Callable

from src.application.chat.dtos.chatwoot_dto import EntradaChat
from src.domain.chat.entities import MensajeBot
from src.domain.chat.ports import ConversacionesGateway

logger = logging.getLogger(__name__)

MARCA_WHATSAPP_DADO = "bot_whatsapp_tras_cierre"
"""Atributo de la conversación: ya se dio después del cierre. Es una sola vez."""


class DarWhatsappTrasCierre:
    """Manda solo el número: no toca el estado, las etiquetas ni la consulta, y no avisa a nadie."""

    def __init__(self, conversaciones: ConversacionesGateway, pide: Callable[[str], bool], mensaje: MensajeBot) -> None:
        self._conversaciones = conversaciones
        self._pide = pide
        self._mensaje = mensaje

    async def ejecutar(self, entrada: EntradaChat) -> bool:
        """True si lo mandó. Se calla si ya escribió una persona o si no se puede saber."""
        if not self._pide(entrada.texto):
            return False
        leida = await self._conversaciones.leer(entrada.conversacion_id)
        if leida is None or leida.estado != "open" or leida.contesto_una_persona is not False:
            return False
        if leida.atributos.get(MARCA_WHATSAPP_DADO):
            return False
        # Primero la marca: si falla el envío no se repite, y la persona del equipo ve el pedido.
        await self._conversaciones.guardar_atributos(entrada.conversacion_id, {MARCA_WHATSAPP_DADO: "si"})
        await self._conversaciones.enviar(entrada.conversacion_id, self._mensaje)
        logger.info("[Chat] WhatsApp después del cierre: conversacion=%s", entrada.conversacion_id)
        return True
