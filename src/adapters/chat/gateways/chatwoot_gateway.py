"""src/adapters/chat/gateways/chatwoot_gateway.py — Cliente de la API de Chatwoot (v4.21.0) con el token del Agent Bot."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import asyncio
import logging
from typing import Any

import httpx

from src.adapters.chat.gateways.reintentos import Esperar, pedir_con_reintentos
from src.domain.chat.entities import MensajeBot, Prioridad
from src.domain.chat.ports import ConversacionesGateway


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

    async def _post(self, conversacion_id: int, ruta: str, cuerpo: dict[str, Any]) -> None:
        url = f"{self._base}/{conversacion_id}/{ruta}"
        try:
            async with httpx.AsyncClient(timeout=self._timeout, transport=self._transporte) as cliente:
                respuesta = await pedir_con_reintentos(
                    lambda: cliente.post(url, json=cuerpo, headers={"api_access_token": self._token}),
                    repetible=ruta != "messages",
                    esperar=self._esperar,
                )
                respuesta.raise_for_status()
        except httpx.HTTPStatusError as exc:
            # Sin la URL ni el cuerpo: pueden llevar datos de la persona.
            self._logger.error(  # noqa: TRY400
                "[Chatwoot] %s falló con HTTP %s (conversación %s)", ruta, exc.response.status_code, conversacion_id
            )
            raise
        except httpx.HTTPError as exc:
            self._logger.error("[Chatwoot] %s falló: %s (conversación %s)", ruta, type(exc).__name__, conversacion_id)  # noqa: TRY400
            raise

    async def enviar(self, conversacion_id: int, mensaje: MensajeBot) -> None:
        cuerpo: dict[str, Any] = {"content": mensaje.texto, "message_type": "outgoing", "private": False}
        if mensaje.opciones:
            cuerpo["content_type"] = "input_select"
            cuerpo["content_attributes"] = {"items": [{"title": o.titulo, "value": o.valor} for o in mensaje.opciones]}
        if mensaje.marca:
            # El widget entrega content_attributes al sitio en `chatwoot:on-message`.
            cuerpo.setdefault("content_attributes", {})["datamaq_evento"] = mensaje.marca
        await self._post(conversacion_id, "messages", cuerpo)

    async def guardar_atributos(self, conversacion_id: int, atributos: dict[str, Any]) -> None:
        # `merge` conserva los atributos que puso el widget (pagina_origen, utm_campaign, localidad).
        await self._post(conversacion_id, "custom_attributes", {"custom_attributes": atributos, "merge": True})

    async def derivar(self, conversacion_id: int, etiquetas: list[str], prioridad: Prioridad | None = None) -> None:
        if etiquetas:
            try:
                await self._post(conversacion_id, "labels", {"labels": etiquetas})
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
