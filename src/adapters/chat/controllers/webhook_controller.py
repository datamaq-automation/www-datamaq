"""src/adapters/chat/controllers/webhook_controller.py — Entrada del webhook del Agent Bot, sin dependencias web."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import asyncio
import hashlib
import hmac
import json
import logging
from typing import Any, cast

import httpx
from pydantic import ValidationError

from src.application.chat.dtos.chatwoot_dto import EntradaChat, EventoChatwootDTO, interpretar
from src.application.chat.use_cases.atender_falla import AtenderFalla
from src.application.chat.use_cases.atender_mensaje import AtenderMensaje

VENTANA_FIRMA_SEGUNDOS = 300


def _tipo_de_error(exc: Exception) -> str:
    """Sin el texto de la excepción: puede llevar datos de la persona."""
    return f"HTTP {exc.response.status_code}" if isinstance(exc, httpx.HTTPStatusError) else type(exc).__name__


def _conversacion_sin_leer(datos: Any) -> int | None:
    """Número de conversación de un mensaje del visitante que no se pudo interpretar y le tocaba al robot."""
    if not isinstance(datos, dict):
        return None
    evento = cast("dict[str, Any]", datos)
    if evento.get("event") != "message_created" or evento.get("message_type") != "incoming":
        return None
    conversacion = evento.get("conversation")
    if evento.get("private") or not isinstance(conversacion, dict):
        return None
    datos_conversacion = cast("dict[str, Any]", conversacion)
    numero = datos_conversacion.get("id")
    # Si no está pendiente ya la lleva una persona: no hay nada que derivar ni avisar.
    return numero if datos_conversacion.get("status") == "pending" and isinstance(numero, int) else None


class _Candado(asyncio.Lock):
    """`derivada`: el robot falló y la conversación pasó a una persona mientras otros mensajes esperaban."""

    derivada = False


class ChatwootWebhookController:
    """Verifica la firma de Chatwoot y atiende el evento; nunca lanza hacia afuera."""

    def __init__(self, secreto: str, atender: AtenderMensaje, falla: AtenderFalla, logger: logging.Logger) -> None:
        self._secreto = secreto.encode()
        self._atender = atender
        self._falla = falla
        self._logger = logger
        self._candados: dict[int, _Candado] = {}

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
        datos: Any = None
        try:
            datos = json.loads(cuerpo)
            evento = EventoChatwootDTO.model_validate(datos)
        except (ValueError, ValidationError):
            self._logger.warning("[Chat] Payload de webhook ilegible")
            numero = _conversacion_sin_leer(datos)
            if numero is not None:
                await self._falla.ejecutar(numero, "mensaje ilegible")
            return "payload_invalido"
        entrada = interpretar(evento)
        if not isinstance(entrada, EntradaChat):
            return f"ignorado:{entrada}"
        # Un candado por conversación: dos mensajes seguidos no pisan el estado del otro.
        candado = self._candados.setdefault(entrada.conversacion_id, _Candado())
        try:
            async with candado:
                if candado.derivada:
                    return "ignorado:conversacion_derivada"
                try:
                    return await self._atender.ejecutar(entrada)
                except Exception as exc:  # noqa: BLE001
                    error = _tipo_de_error(exc)
                    self._logger.error("[Chat] Fallo atendiendo conversación %s: %s", entrada.conversacion_id, error)  # noqa: TRY400
                    # Chatwoot ya recibió el 202 y no va a reintentar: sin esto, nadie se entera.
                    candado.derivada = await self._falla.ejecutar(entrada.conversacion_id, error)
                    return "error"
        finally:
            if not candado.locked():
                self._candados.pop(entrada.conversacion_id, None)
