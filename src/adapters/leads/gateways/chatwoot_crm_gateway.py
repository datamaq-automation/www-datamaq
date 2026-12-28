"""src/adapters/leads/gateways/chatwoot_crm_gateway.py — Abre en Chatwoot (v4.21.0) la conversación de una consulta."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import asyncio
import hmac
from dataclasses import replace
from hashlib import sha256

import httpx

from src.adapters.leads.gateways.nota_crm import nota_de_consulta, sin_nulos
from src.domain.leads.entities import ConsultaParaCrm, VinculoCrm
from src.domain.leads.exceptions import CrmInciertoError, CrmNoDisponibleError, CrmRechazoError
from src.domain.leads.ports import CrmGateway

ASUNTO = "Tu consulta a DataMaq"
"""El del correo con el que se le contesta. Lo ve la persona."""
ATRIBUTO_CONSULTA = "consulta_id"
"""Atributo de la conversación con el id de la consulta en la base de la web, para poder borrarlas juntas."""
_SIN_CONEXION = (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout)
_NO_PROCESADO = frozenset({401, 403, 404, 429, 503})
"""Clave, cuenta o bandeja mal configuradas, o Chatwoot sin capacidad: no creó nada."""


def _entero(respuesta: httpx.Response, campo: str) -> int:
    """Lanza ValueError si no es la respuesta de Chatwoot (la página de un proxy, por ejemplo)."""
    datos: object = respuesta.json()
    valor: object = datos.get(campo) if isinstance(datos, dict) else None  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]
    if not isinstance(valor, int):
        raise ValueError(campo)  # noqa: TRY004
    return valor


class ChatwootCrmGateway(CrmGateway):
    """El robot puede crear conversaciones pero no contactos: esos van por la API pública de la bandeja del chat."""

    def __init__(
        self,
        api_url: str,
        cuenta: str,
        bot_token: str,
        bandeja_del_chat: str,
        bandeja_de_correo: int,
        *,
        plazo: float = 12.0,
        transporte: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        """`plazo`: segundos por pedido, y son dos por consulta. Juntos entran en lo que espera un apagado del sitio;
        por eso acá no se reintenta: lo hace la pasada siguiente."""
        base = api_url.rstrip("/")
        self._url_contactos = f"{base}/public/api/v1/inboxes/{bandeja_del_chat}/contacts"
        self._url_conversaciones = f"{base}/api/v1/accounts/{cuenta}/conversations"
        self._cuenta = cuenta
        self._token = bot_token
        self._bandeja_de_correo = bandeja_de_correo
        self._plazo = plazo
        self._transporte = transporte

    async def crear_contacto(self, consulta: ConsultaParaCrm) -> VinculoCrm:
        # Sin el teléfono: Chatwoot también busca por él y podría devolver un contacto con otro correo.
        cuerpo: dict[str, object] = {"source_id": self._origen(consulta), "name": sin_nulos(consulta.nombre)}
        if consulta.email:
            cuerpo["email"] = consulta.email
        try:
            respuesta = await self._post(self._url_contactos, cuerpo)
        except (httpx.HTTPError, TimeoutError) as exc:
            raise CrmNoDisponibleError(f"contacto: {type(exc).__name__}") from None
        if respuesta.status_code in {400, 422}:
            raise CrmRechazoError(f"contacto: HTTP {respuesta.status_code}")
        if not respuesta.is_success:
            raise CrmNoDisponibleError(f"contacto: HTTP {respuesta.status_code}")
        try:
            contacto = _entero(respuesta, "id")
        except ValueError:
            raise CrmNoDisponibleError("contacto: respuesta inesperada") from None
        if consulta.email and str(respuesta.json().get("email") or "").lower() != consulta.email.lower():
            raise CrmRechazoError("contacto: Chatwoot devolvió otro correo")
        return VinculoCrm(self._cuenta, contacto)

    async def crear_conversacion(self, vinculo: VinculoCrm, consulta: ConsultaParaCrm) -> VinculoCrm:
        cuerpo: dict[str, object] = {
            "inbox_id": self._bandeja_de_correo,
            "contact_id": vinculo.contacto,
            "status": "open",
            "additional_attributes": {"mail_subject": ASUNTO},
            "custom_attributes": {ATRIBUTO_CONSULTA: consulta.lead_id},
            # Van juntas en una transacción de Chatwoot. Privada: no se le manda a la persona.
            "message": {"content": nota_de_consulta(consulta), "message_type": "outgoing", "private": True},
        }
        if not consulta.email:
            # Con correo, Chatwoot usa el del contacto. Sin él, exige este dato.
            cuerpo["source_id"] = self._origen(consulta)
        try:
            respuesta = await self._post(self._url_conversaciones, cuerpo)
        except _SIN_CONEXION as exc:
            raise CrmNoDisponibleError(f"conversación: {type(exc).__name__}") from None
        except (httpx.HTTPError, TimeoutError) as exc:
            raise CrmInciertoError(f"conversación: {type(exc).__name__}") from None
        codigo = respuesta.status_code
        if codigo in _NO_PROCESADO or respuesta.is_redirect:
            raise CrmNoDisponibleError(f"conversación: HTTP {codigo}")
        if respuesta.is_client_error and codigo != httpx.codes.REQUEST_TIMEOUT:
            raise CrmRechazoError(f"conversación: HTTP {codigo}")
        if not respuesta.is_success:
            raise CrmInciertoError(f"conversación: HTTP {codigo}")
        try:
            return replace(vinculo, conversacion=_entero(respuesta, "id"))
        except ValueError:
            raise CrmInciertoError("conversación: respuesta inesperada") from None

    def _origen(self, consulta: ConsultaParaCrm) -> str:
        """El mismo en cada intento, y secreto: en la API pública alcanza para leer y cambiar el contacto, y el
        visitante conoce el número de su consulta."""
        return hmac.new(self._token.encode(), f"lead-{consulta.lead_id}".encode(), sha256).hexdigest()

    async def _post(self, url: str, cuerpo: dict[str, object]) -> httpx.Response:
        # El token va solo a la API de la cuenta: la pública no lo necesita.
        cabeceras = {"api_access_token": self._token} if url == self._url_conversaciones else {}
        async with (
            asyncio.timeout(self._plazo),
            httpx.AsyncClient(timeout=self._plazo / 2, transport=self._transporte, headers=cabeceras) as cliente,
        ):
            return await cliente.post(url, json=cuerpo)
