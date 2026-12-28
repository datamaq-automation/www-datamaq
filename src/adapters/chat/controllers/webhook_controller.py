"""src/adapters/chat/controllers/webhook_controller.py — Entrada del webhook del Agent Bot, sin dependencias web."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import asyncio
import hashlib
import hmac
import json
import logging
from collections.abc import AsyncGenerator, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import cast

import httpx
from pydantic import ValidationError

from src.application.chat.dtos.chatwoot_dto import EntradaChat, EventoChatwootDTO, interpretar, interpretar_abierta
from src.application.chat.use_cases.atender_falla import AtenderFalla
from src.application.chat.use_cases.atender_mensaje import AtenderMensaje
from src.application.chat.use_cases.dar_whatsapp_tras_cierre import DarWhatsappTrasCierre
from src.application.chat.use_cases.esperar_respuesta import EsperarRespuesta
from src.application.chat.use_cases.pasar_por_inactividad import PasarPorInactividad

VENTANA_FIRMA_SEGUNDOS = 300
MEMORIA_DE_DERIVADAS = timedelta(seconds=VENTANA_FIRMA_SEGUNDOS)
"""Pasado ese tiempo, un aviso atrasado ya no tiene firma válida."""


def _tipo_de_error(exc: Exception) -> str:
    """Sin el texto de la excepción: puede llevar datos de la persona."""
    return f"HTTP {exc.response.status_code}" if isinstance(exc, httpx.HTTPStatusError) else type(exc).__name__


def _conversacion_sin_leer(datos: object) -> int | None:
    """Número de conversación de un mensaje del visitante que no se pudo interpretar y le tocaba al robot."""
    if not isinstance(datos, dict):
        return None
    evento = cast("dict[str, object]", datos)
    if evento.get("event") != "message_created" or evento.get("message_type") != "incoming":
        return None
    conversacion = evento.get("conversation")
    if evento.get("private") or not isinstance(conversacion, dict):
        return None
    datos_conversacion = cast("dict[str, object]", conversacion)
    numero = datos_conversacion.get("id")
    # Si no está pendiente ya la lleva una persona: no hay nada que derivar ni avisar.
    return numero if datos_conversacion.get("status") == "pending" and isinstance(numero, int) else None


class _Turno:
    """`derivada`: la conversación pasó a una persona mientras otros mensajes esperaban."""

    def __init__(self) -> None:
        self.candado = asyncio.Lock()
        self.usos = 0
        self.derivada = False


class ChatwootWebhookController:
    """Verifica la firma de Chatwoot y atiende el evento; nunca lanza hacia afuera."""

    def __init__(
        self,
        secreto: str,
        atender: AtenderMensaje,
        falla: AtenderFalla,
        logger: logging.Logger,
        ahora: Callable[[], datetime] = lambda: datetime.now(UTC),
        esperar: EsperarRespuesta | None = None,
        tras_cierre: DarWhatsappTrasCierre | None = None,
    ) -> None:
        self._secreto = secreto.encode()
        self._atender = atender
        self._falla = falla
        self._logger = logger
        self._turnos: dict[int, _Turno] = {}
        self._ahora = ahora
        self._esperar = esperar
        self._tras_cierre = tras_cierre
        self._derivadas: dict[int, datetime] = {}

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

    @asynccontextmanager
    async def _turno(self, conversacion_id: int) -> AsyncGenerator[_Turno]:
        """De a un mensaje por conversación: dos seguidos no pisan el estado del otro. Dura mientras alguien lo use."""
        turno = self._turnos.setdefault(conversacion_id, _Turno())
        turno.usos += 1
        try:
            async with turno.candado:
                yield turno
        finally:
            turno.usos -= 1
            if not turno.usos:
                self._turnos.pop(conversacion_id, None)

    def _recordar_derivada(self, turno: _Turno, conversacion_id: int, cuando: datetime) -> None:
        turno.derivada = True
        self._derivadas[conversacion_id] = cuando

    async def _derivar_por_falla(self, turno: _Turno, conversacion_id: int, error: str) -> None:
        derivada = await self._falla.ejecutar(conversacion_id, error)
        if derivada is not None:
            self._recordar_derivada(turno, conversacion_id, derivada)

    def _es_anterior_a_la_derivacion(self, turno: _Turno, entrada: EntradaChat) -> bool:
        """Un aviso atrasado trae el estado viejo (`pending`). Si la conversación cambió después de derivarla y está
        pendiente, es porque una persona se la devolvió al robot."""
        ahora = self._ahora()
        self._derivadas = {c: d for c, d in self._derivadas.items() if ahora - d < MEMORIA_DE_DERIVADAS}
        derivada = self._derivadas.get(entrada.conversacion_id)
        if derivada is None or entrada.modificada is None:
            return turno.derivada
        return entrada.modificada <= derivada

    async def _ya_la_lleva_una_persona(self, entrada: EntradaChat, motivo: str) -> str:
        """Lo único que contesta el robot es el WhatsApp. Si no puede, se calla: la persona ya ve el mensaje."""
        try:
            if self._tras_cierre is not None and await self._tras_cierre.ejecutar(entrada):
                return "whatsapp_tras_cierre"
        except Exception as exc:  # noqa: BLE001
            self._logger.warning(
                "[Chat] Sin WhatsApp después del cierre, conversación %s: %s",
                entrada.conversacion_id,
                _tipo_de_error(exc),
            )
        return f"ignorado:{motivo}"

    async def procesar(self, cuerpo: bytes) -> str:
        datos: object = None
        try:
            datos = json.loads(cuerpo)
            evento = EventoChatwootDTO.model_validate(datos)
        except (ValueError, ValidationError):
            self._logger.warning("[Chat] Payload de webhook ilegible")
            numero = _conversacion_sin_leer(datos)
            if numero is not None:
                async with self._turno(numero) as turno:
                    if not turno.derivada:
                        await self._derivar_por_falla(turno, numero, "mensaje ilegible")
            return "payload_invalido"
        entrada = interpretar(evento)
        if not isinstance(entrada, EntradaChat):
            abierta = interpretar_abierta(evento)
            if abierta is None:
                return f"ignorado:{entrada}"
            async with self._turno(abierta.conversacion_id):
                return await self._ya_la_lleva_una_persona(abierta, entrada)
        return await self._atender_en_su_turno(entrada)

    async def _atender_en_su_turno(self, entrada: EntradaChat) -> str:
        async with self._turno(entrada.conversacion_id) as turno:
            if self._es_anterior_a_la_derivacion(turno, entrada):
                return await self._ya_la_lleva_una_persona(entrada, "conversacion_derivada")
            try:
                resultado = await self._atender.ejecutar(entrada)
                if resultado == "derivado":
                    self._recordar_derivada(turno, entrada.conversacion_id, self._ahora())
                return resultado
            except Exception as exc:  # noqa: BLE001
                error = _tipo_de_error(exc)
                self._logger.error("[Chat] Fallo atendiendo conversación %s: %s", entrada.conversacion_id, error)  # noqa: TRY400
                # Chatwoot ya recibió el 202 y no va a reintentar: sin esto, nadie se entera.
                await self._derivar_por_falla(turno, entrada.conversacion_id, error)
                return "error"

    async def _anotar_atrasadas(self) -> None:
        """Las esperas que no se pudieron guardar. En su turno: un mensaje que entra puede haberlas renovado."""
        if self._esperar is None:
            return
        for numero in self._esperar.pendientes:
            async with self._turno(numero):
                if not await self._esperar.reintentar(numero):
                    return

    async def pasar_inactivas(self, pase: PasarPorInactividad) -> None:
        """Las que esperan una respuesta hace demasiado, de a una y en su turno: no se cruza con un mensaje que entra."""
        await self._anotar_atrasadas()
        await pase.descartar_viejas()
        while (espera := await pase.tomar()) is not None:
            numero = espera.conversacion_id
            async with self._turno(numero) as turno:
                try:
                    abierta = await pase.ejecutar(espera, lambda: turno.usos > 1)
                except Exception as exc:  # noqa: BLE001
                    # Queda tomada: se reintenta sola más tarde.
                    self._logger.error("[Chat] No se pudo pasar la conversación %s: %s", numero, _tipo_de_error(exc))  # noqa: TRY400
                    continue
                if abierta is not None:
                    self._recordar_derivada(turno, numero, abierta)
