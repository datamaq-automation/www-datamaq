"""src/adapters/chat/gateways/chatwoot_gateway.py — Cliente de la API de Chatwoot (v4.21.0) con el token del Agent Bot."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import asyncio
import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any, cast

import httpx

from src.adapters.chat.gateways.reintentos import Esperar, pedir_con_reintentos
from src.domain.chat.entities import ConversacionLeida, MensajeBot, Prioridad
from src.domain.chat.ports import ConversacionesGateway

_DEL_VISITANTE = 0
"""`message_type` de un mensaje entrante."""


def _leer(datos: Any) -> ConversacionLeida:  # any-justified: JSON de Chatwoot, este bloque lo comprueba
    """`last_non_activity_message` es el último mensaje, notas privadas incluidas."""
    try:
        ultimo = cast("dict[str, object]", datos["last_non_activity_message"] or {})
        cuando = ultimo.get("created_at")
        # 0 si nadie del equipo contestó; lo que manda el robot no cuenta.
        primera_respuesta = datos.get("first_reply_created_at")
        return ConversacionLeida(
            id=int(datos["id"]),
            bandeja_id=int(datos["inbox_id"]),
            estado=str(datos["status"]),
            atributos=dict(datos["custom_attributes"] or {}),
            ultimo_mensaje=None if cuando is None else datetime.fromtimestamp(int(cast(int, cuando)), UTC),
            habla_el_visitante=ultimo.get("message_type") == _DEL_VISITANTE,
            contesto_una_persona=primera_respuesta > 0 if isinstance(primera_respuesta, int) else None,
        )
    except (KeyError, TypeError, ValueError, AttributeError):
        # Sin el detalle: puede llevar datos de la persona.
        raise httpx.DecodingError("respuesta inesperada") from None


def _leer_etiquetas(respuesta: httpx.Response) -> list[str]:
    try:
        return [str(etiqueta) for etiqueta in cast("list[object]", respuesta.json()["payload"])]
    except (KeyError, TypeError, ValueError):
        raise httpx.DecodingError("respuesta inesperada") from None


class ChatwootGateway(ConversacionesGateway):
    """Un bot puede enviar mensajes, cambiar el estado, guardar atributos y etiquetar; no puede editar contactos."""

    def __init__(
        self,
        api_url: str,
        account_id: str,
        bot_token: str,
        logger: logging.Logger,
        timeout: float = 10.0,
        *,
        esperar: Esperar = asyncio.sleep,
        transporte: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base = f"{api_url.rstrip('/')}/api/v1/accounts/{account_id}/conversations"
        self._token = bot_token
        self._logger = logger
        self._timeout = timeout
        self._esperar = esperar
        self._transporte = transporte

    async def _pedir(
        self,
        conversacion_id: int,
        ruta: str,
        pedir: Callable[[httpx.AsyncClient], Awaitable[httpx.Response]],
    ) -> httpx.Response:
        try:
            async with httpx.AsyncClient(
                timeout=self._timeout, transport=self._transporte, headers={"api_access_token": self._token}
            ) as cliente:
                respuesta = await pedir_con_reintentos(
                    lambda: pedir(cliente), repetible=ruta != "messages", esperar=self._esperar
                )
                respuesta.raise_for_status()
                return respuesta
        except httpx.HTTPStatusError as exc:
            # Sin la URL ni el cuerpo: pueden llevar datos de la persona.
            self._logger.error(  # noqa: TRY400
                "[Chatwoot] %s falló con HTTP %s (conversación %s)", ruta, exc.response.status_code, conversacion_id
            )
            raise
        except httpx.HTTPError as exc:
            self._logger.error("[Chatwoot] %s falló: %s (conversación %s)", ruta, type(exc).__name__, conversacion_id)  # noqa: TRY400
            raise

    async def _post(self, conversacion_id: int, ruta: str, cuerpo: dict[str, object]) -> None:
        url = f"{self._base}/{conversacion_id}/{ruta}"
        await self._pedir(conversacion_id, ruta, lambda cliente: cliente.post(url, json=cuerpo))

    async def leer(self, conversacion_id: int) -> ConversacionLeida | None:
        url = f"{self._base}/{conversacion_id}"
        try:
            respuesta = await self._pedir(conversacion_id, "leer", lambda cliente: cliente.get(url))
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == httpx.codes.NOT_FOUND:
                return None
            raise
        try:
            return _leer(respuesta.json())
        except ValueError:
            raise httpx.DecodingError("respuesta ilegible") from None

    async def anotar(self, conversacion_id: int, texto: str) -> None:
        await self._post(conversacion_id, "messages", {"content": texto, "message_type": "outgoing", "private": True})

    async def enviar(self, conversacion_id: int, mensaje: MensajeBot) -> None:
        cuerpo: dict[str, object] = {"content": mensaje.texto, "message_type": "outgoing", "private": False}
        atributos: dict[str, object] = {}
        if mensaje.opciones:
            cuerpo["content_type"] = "input_select"
            atributos["items"] = [{"title": o.titulo, "value": o.valor} for o in mensaje.opciones]
        if mensaje.marca:
            # El widget entrega content_attributes al sitio en `chatwoot:on-message`.
            atributos["datamaq_evento"] = mensaje.marca
        if atributos:
            cuerpo["content_attributes"] = atributos
        await self._post(conversacion_id, "messages", cuerpo)

    async def guardar_atributos(self, conversacion_id: int, atributos: dict[str, object]) -> None:
        # `merge` conserva los atributos que puso el widget (pagina_origen, utm_campaign, localidad).
        await self._post(conversacion_id, "custom_attributes", {"custom_attributes": atributos, "merge": True})

    async def _sumar_etiquetas(self, conversacion_id: int, nuevas: list[str]) -> None:
        """Chatwoot reemplaza la lista entera. Si no se pudo leer no se guarda: borraría las que puso una persona."""
        url = f"{self._base}/{conversacion_id}/labels"
        respuesta = await self._pedir(conversacion_id, "labels", lambda cliente: cliente.get(url))
        puestas = _leer_etiquetas(respuesta)
        todas = list(dict.fromkeys([*puestas, *nuevas]))
        if todas != puestas:
            await self._post(conversacion_id, "labels", {"labels": todas})

    async def derivar(self, conversacion_id: int, etiquetas: list[str], prioridad: Prioridad | None = None) -> None:
        if etiquetas:
            try:
                await self._sumar_etiquetas(conversacion_id, etiquetas)
            except httpx.HTTPError:
                # La etiqueta la crea DevOps: si falta, igual se pasa a una persona (ya quedó registrado arriba).
                self._logger.warning(
                    "[Chatwoot] No se pudo etiquetar la conversación %s; se deriva igual", conversacion_id
                )
        if prioridad is not None:
            try:
                await self._post(conversacion_id, "toggle_priority", {"priority": prioridad.value})
            except httpx.HTTPError:
                # La prioridad ordena la bandeja; que falle no puede dejar a la persona sin atención.
                self._logger.warning("[Chatwoot] Sin prioridad en la conversación %s; se deriva igual", conversacion_id)
        await self._post(conversacion_id, "toggle_status", {"status": "open"})
