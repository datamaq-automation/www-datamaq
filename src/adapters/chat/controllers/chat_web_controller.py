"""src/adapters/chat/controllers/chat_web_controller.py — Panel de chat del sitio, sin dependencias web."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import asyncio
import logging
import re
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import asdict, dataclass
from typing import Any

import httpx

from src.adapters.chat.gateways.bandeja_gateway import BandejaGateway, ConversacionInexistenteError
from src.application.chat.use_cases.registrar_sin_chat import RegistrarSinChat
from src.domain.chat.entities import ATRIBUTO_SALUDADO, ArchivoRecibido, MensajeVisible, SesionChat

logger = logging.getLogger(__name__)

# Un 404 al iniciar es que CHATWOOT_INBOX_IDENTIFIER no corresponde a ningún canal.
FALLAS_DEL_CRM = (httpx.HTTPError, ConversacionInexistenteError, TimeoutError)

TAMANO_MAXIMO = 10 * 1024 * 1024
PLAZO_S = 6.0
"""Tope de toda la operación: el primer mensaje hace tres pedidos al CRM y cada uno tiene su propia espera."""
PLAZO_ARCHIVO_S = 12.0
_FIRMAS = {
    "image/jpeg": b"\xff\xd8\xff",
    "image/png": b"\x89PNG\r\n\x1a\n",
    "image/webp": b"RIFF",
    "application/pdf": b"%PDF-",
}
_COOKIE = re.compile(r"^([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})\.([1-9][0-9]{0,9})$")

Enviar = Callable[[SesionChat], Awaitable[MensajeVisible | None]]


class DemasiadasConversacionesError(Exception):
    """El visitante abrió más conversaciones de las permitidas."""


class EnvioFallidoError(Exception):
    """El CRM no confirmó el envío. `sesion`: la conversación que sí llegó a crear, para que el reintento la use.
    `sin_crear`: es seguro que no quedó ninguna nueva. Si se cortó a mitad de camino, el CRM pudo crearla igual."""

    def __init__(self, sesion: SesionChat | None, *, sin_crear: bool) -> None:
        super().__init__()
        self.sesion = sesion
        self.sin_crear = sin_crear


@dataclass(frozen=True)
class Envio:
    """Resultado de un envío: la sesión puede ser nueva y hay que recordarla."""

    sesion: SesionChat
    mensaje: dict[str, Any] | None


def _no_lo_proceso(exc: Exception) -> bool:
    """Un 504 o un corte después de conectar no dicen si el CRM llegó a procesar el pedido."""
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code != httpx.codes.GATEWAY_TIMEOUT
    return isinstance(exc, (httpx.ConnectError, httpx.ConnectTimeout, ConversacionInexistenteError))


def leer_sesion(cookie: str | None) -> SesionChat | None:
    """None si no hay cookie o no es nuestra (el widget de Chatwoot usaba el mismo nombre con otro formato)."""
    partes = _COOKIE.match(cookie or "")
    return SesionChat(partes[1], int(partes[2])) if partes else None


def escribir_sesion(sesion: SesionChat) -> str:
    return f"{sesion.contacto}.{sesion.conversacion}"


def archivo_admitido(tipo: str, contenido: bytes) -> bool:
    """El tipo declarado tiene que coincidir con el comienzo del archivo."""
    firma = _FIRMAS.get(tipo)
    return firma is not None and contenido.startswith(firma) and len(contenido) <= TAMANO_MAXIMO


def nombre_limpio(nombre: str) -> str:
    return re.sub(r"[^\w.\- ]", "_", nombre.replace("\\", "/").rsplit("/", 1)[-1]).strip(". ")[-120:] or "archivo"


class ChatWebController:
    """La conversación se crea con el primer mensaje: abrir el panel no deja nada en la bandeja."""

    def __init__(
        self,
        bandeja: BandejaGateway,
        respaldo: RegistrarSinChat | None = None,
        *,
        plazo: float = PLAZO_S,
        plazo_archivo: float = PLAZO_ARCHIVO_S,
    ) -> None:
        self._bandeja = bandeja
        self._respaldo = respaldo
        self._plazo = plazo
        self._plazo_archivo = plazo_archivo

    async def registrar_sin_crm(
        self, textos: Sequence[str], origen: dict[str, str], permitido: Callable[[], bool], contacto_previo: str
    ) -> str:
        """El CRM falló: si la persona dejó un contacto, la consulta queda en la base. Devuelve ese contacto."""
        if self._respaldo is None:
            return ""
        return await self._respaldo.ejecutar(textos, origen, permitido, contacto_previo)

    async def _enviar(
        self,
        sesion: SesionChat | None,
        origen: dict[str, str],
        puede_iniciar: Callable[[], bool],
        enviar: Enviar,
        plazo: float,
    ) -> Envio:
        nueva: SesionChat | None = None
        contacto = ""
        try:
            async with asyncio.timeout(plazo):
                if sesion is not None:
                    try:
                        mensaje = await enviar(sesion)
                    except ConversacionInexistenteError:
                        pass  # La borraron en Chatwoot: se empieza otra y el mensaje no se pierde.
                    else:
                        return Envio(sesion, asdict(mensaje) if mensaje else None)
                if not puede_iniciar():
                    raise DemasiadasConversacionesError
                contacto = await self._bandeja.crear_contacto()
                nueva = await self._bandeja.crear_conversacion(contacto, {**origen, ATRIBUTO_SALUDADO: "si"})
                mensaje = await enviar(nueva)
        except FALLAS_DEL_CRM as exc:
            logger.warning("[ChatWeb] Envío fallido: %s", type(exc).__name__)
            sin_crear = nueva is None and (not contacto or _no_lo_proceso(exc))
            raise EnvioFallidoError(nueva, sin_crear=sin_crear) from None
        return Envio(nueva, asdict(mensaje) if mensaje else None)

    async def enviar_texto(
        self, sesion: SesionChat | None, texto: str, origen: dict[str, str], puede_iniciar: Callable[[], bool]
    ) -> Envio:
        return await self._enviar(
            sesion, origen, puede_iniciar, lambda s: self._bandeja.enviar_texto(s, texto), self._plazo
        )

    async def enviar_archivo(
        self,
        sesion: SesionChat | None,
        archivo: ArchivoRecibido,
        origen: dict[str, str],
        puede_iniciar: Callable[[], bool],
    ) -> Envio:
        return await self._enviar(
            sesion, origen, puede_iniciar, lambda s: self._bandeja.enviar_archivo(s, archivo), self._plazo_archivo
        )

    async def mensajes(self, sesion: SesionChat | None, *, completo: bool = False) -> list[dict[str, Any]]:
        if sesion is None:
            return []
        try:
            return [asdict(m) for m in await self._bandeja.mensajes(sesion, completo=completo, plazo=self._plazo)]
        except ConversacionInexistenteError:
            return []
