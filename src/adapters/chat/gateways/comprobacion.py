"""src/adapters/chat/gateways/comprobacion.py — Comprueba al arrancar que Chatwoot acepta la configuración. Solo lee."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import asyncio
from typing import Any

import httpx

from src.adapters.chat.gateways.reintentos import Esperar, pedir_con_reintentos

_TOKEN_INVALIDO = "Invalid Access Token"  # noqa: S105 — texto de Chatwoot v4.21.0, no una credencial.


class ComprobacionChatwoot:
    """Devuelve los problemas, en palabras. No puede ver el secreto del webhook ni si el robot está asignado al canal."""

    def __init__(
        self,
        api_url: str,
        account_id: str,
        bot_token: str,
        identificador: str,
        *,
        esperar: Esperar = asyncio.sleep,
        transporte: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._conversaciones = f"/api/v1/accounts/{account_id}/conversations"
        self._canal = f"/public/api/v1/inboxes/{identificador}"
        self._base = api_url
        self._cabeceras = {"api_access_token": bot_token}
        self._esperar = esperar
        self._transporte = transporte

    async def problemas(self) -> list[str]:
        async with httpx.AsyncClient(base_url=self._base, timeout=10.0, transport=self._transporte) as cliente:
            try:
                return [*await self._robot(cliente), *await self._bandeja(cliente)]
            except httpx.HTTPError as exc:
                return [f"Chatwoot no responde en CHATWOOT_API_URL ({type(exc).__name__})"]

    async def _pedir(self, cliente: httpx.AsyncClient, metodo: str, ruta: str, **extra: Any) -> httpx.Response:
        return await pedir_con_reintentos(
            lambda: cliente.request(metodo, ruta, **extra), repetible=True, esperar=self._esperar
        )

    async def _robot(self, cliente: httpx.AsyncClient) -> list[str]:
        # La conversación 0 no existe: 404 dice que el token vale. Una cuenta que no existe también da 404.
        respuesta = await self._pedir(cliente, "GET", f"{self._conversaciones}/0", headers=self._cabeceras)
        if respuesta.status_code == 401:
            if _TOKEN_INVALIDO in respuesta.text:
                return ["CHATWOOT_BOT_TOKEN no es válido"]
            return ["CHATWOOT_ACCOUNT_ID no es la cuenta del robot, o la cuenta está suspendida"]
        if respuesta.status_code != 404:
            return [f"no se pudo comprobar el robot (HTTP {respuesta.status_code})"]
        # HEAD: alcanza con saber si está; no trae datos de nadie.
        primera = await self._pedir(cliente, "HEAD", f"{self._conversaciones}/1", headers=self._cabeceras)
        if primera.status_code == 200:
            return []
        return ["no se pudo confirmar CHATWOOT_ACCOUNT_ID: la cuenta no existe o no tiene la conversación 1"]

    async def _bandeja(self, cliente: httpx.AsyncClient) -> list[str]:
        respuesta = await self._pedir(cliente, "GET", self._canal)
        if respuesta.status_code == 404:
            return ["CHATWOOT_INBOX_IDENTIFIER no corresponde a ningún canal de tipo API"]
        if respuesta.status_code != 200:
            return [f"no se pudo comprobar el canal (HTTP {respuesta.status_code})"]
        try:
            exige_identidad = bool(respuesta.json().get("identity_validation_enabled"))
        except (ValueError, AttributeError):
            return ["CHATWOOT_API_URL no contesta como Chatwoot"]
        if exige_identidad:
            return ["el canal exige validar la identidad del usuario: apagalo, el sitio no la manda"]
        return []
