"""src/adapters/chat/controllers/webhook_controller.py — Entrada del webhook del Agent Bot, sin dependencias web."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import asyncio
import hashlib
import hmac
import json
import logging
from typing import Any

from pydantic import ValidationError

from src.application.chat.dtos.chatwoot_dto import EntradaChat, EventoChatwootDTO, interpretar
from src.application.chat.use_cases.atender_mensaje import AtenderMensaje

VENTANA_FIRMA_SEGUNDOS = 300


class ChatwootWebhookController:
    """Verifica la firma de Chatwoot y atiende el evento; nunca lanza hacia afuera."""

    def __init__(self, secreto: str, atender: AtenderMensaje, logger: logging.Logger) -> None:
        self._secreto = secreto.encode()
        self._atender = atender
        self._logger = logger
        self._candados: dict[int, asyncio.Lock] = {}

    def firma_valida(self, cuerpo: bytes, marca_de_tiempo: str | None, firma: str | None, ahora: float) -> bool:
        """Chatwoot firma `"<timestamp>.<cuerpo>"` con HMAC-SHA256 y manda `sha256=<hex>`; no impone ventana de tiempo."""
        if not marca_de_tiempo or not firma or not marca_de_tiempo.isdigit():
            return False
        if abs(ahora - int(marca_de_tiempo)) > VENTANA_FIRMA_SEGUNDOS:
            return False
        esperado = (
            "sha256=" + hmac.new(self._secreto, marca_de_tiempo.encode() + b"." + cuerpo, hashlib.sha256).hexdigest()
        )
        return hmac.compare_digest(esperado, firma)

    async def procesar(self, cuerpo: bytes) -> str:
        try:
            datos: Any = json.loads(cuerpo)
            evento = EventoChatwootDTO.model_validate(datos)
        except (ValueError, ValidationError):
            self._logger.warning("[Chat] Payload de webhook ilegible")
            return "payload_invalido"
        entrada = interpretar(evento)
        if not isinstance(entrada, EntradaChat):
            return f"ignorado:{entrada}"
        # Un candado por conversación: dos mensajes seguidos no pisan el estado del otro.
        candado = self._candados.setdefault(entrada.conversacion_id, asyncio.Lock())
        try:
            async with candado:
                resultado = await self._atender.ejecutar(entrada)
        except Exception as exc:  # noqa: BLE001
            self._logger.error(  # noqa: TRY400
                "[Chat] Fallo atendiendo conversación %s: %s", entrada.conversacion_id, type(exc).__name__
            )
            return "error"
        finally:
            if not candado.locked():
                self._candados.pop(entrada.conversacion_id, None)
        return resultado
