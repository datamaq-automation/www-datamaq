"""src/adapters/chat/gateways/bandeja_gateway.py — Bandeja API de Chatwoot (v4.21.0), del lado del visitante."""
# SPDX-License-Identifier: AGPL-3.0-or-later
# Usa la API pública: el identificador de la bandeja y el secreto del contacto alcanzan, sin tokens de la cuenta.

import asyncio
import logging
import uuid
from collections.abc import Generator
from contextlib import contextmanager
from typing import Any, cast

import httpx

from src.domain.chat.entities import ArchivoRecibido, ArchivoVisible, Autor, MensajeVisible, SesionChat

NOMBRE_INICIAL = "Visitante del chat"
POR_PAGINA = 20
"""Mensajes por pedido: lo fija Chatwoot."""
PAGINAS_MAXIMAS = 5
_ENTRANTE = 0
_VISIBLES = {_ENTRANTE: Autor.VISITANTE, 1: Autor.DATAMAQ, 3: Autor.DATAMAQ}
"""Tipos de mensaje que se muestran. El 2 es actividad interna de la bandeja."""

_SIN_RESPUESTA = (httpx.HTTPError, TimeoutError)


class ConversacionInexistenteError(Exception):
    """La conversación se borró en Chatwoot o la cookie no corresponde a ninguna."""


def _nombre_de(url: str) -> str:
    return httpx.URL(url).path.rsplit("/", 1)[-1] or "archivo"


def leer_mensaje(
    datos: dict[str, Any],  # any-justified: JSON de Chatwoot, _formato_esperado() lo comprueba
) -> MensajeVisible | None:
    """Solo los campos que se muestran: el resto (remitente, atributos internos) no sale del servidor."""
    autor = _VISIBLES.get(datos.get("message_type", -1))
    # Chatwoot ya no manda las notas privadas a la bandeja pública: que un cambio suyo no las muestre.
    if autor is None or datos.get("private"):
        return None
    atributos = cast("dict[str, object]", datos.get("content_attributes") or {})
    items = cast("list[dict[str, object]]", atributos.get("items") or [])
    adjuntos = cast("list[dict[str, object]]", datos.get("attachments") or [])
    urls = [str(a["data_url"]) for a in adjuntos if str(a.get("data_url") or "").startswith("http")]
    return MensajeVisible(
        id=int(datos["id"]),
        autor=autor,
        texto=str(datos.get("content") or ""),
        enviado=int(datos.get("created_at") or 0),
        opciones=tuple(str(i["title"]) for i in items if i.get("title")),
        archivos=tuple(ArchivoVisible(_nombre_de(u), u) for u in urls),
        marca=str(atributos.get("datamaq_evento") or ""),
    )


@contextmanager
def _formato_esperado() -> Generator[None]:
    """Un JSON que no es de Chatwoot (el de un proxy en mantenimiento) es una falla del CRM, no un error del sitio."""
    try:
        yield
    except (KeyError, TypeError, AttributeError, ValueError):
        raise httpx.DecodingError("respuesta inesperada") from None


def _confirmado(
    datos: Any,  # any-justified: JSON de Chatwoot, _formato_esperado() lo comprueba
) -> MensajeVisible | None:
    """Sin número de mensaje no hay confirmación: decir «enviado» sería perderlo."""
    with _formato_esperado():
        int(datos["id"])
        return leer_mensaje(datos)


class BandejaGateway:
    """Inicia la conversación, manda lo que escribe el visitante y lee lo que se le contesta."""

    def __init__(
        self,
        api_url: str,
        identificador: str,
        logger: logging.Logger,
        *,
        timeout: float = 10.0,
        transporte: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base = f"{api_url.rstrip('/')}/public/api/v1/inboxes/{identificador}/contacts"
        self._logger = logger
        self._timeout = timeout
        self._transporte = transporte

    async def _pedir(
        self,
        operacion: str,
        metodo: str,
        ruta: str,
        **opciones: Any,  # any-justified: argumentos de httpx.request
    ) -> Any:  # any-justified: JSON de Chatwoot
        try:
            async with httpx.AsyncClient(timeout=self._timeout, transport=self._transporte) as cliente:
                respuesta = await cliente.request(metodo, f"{self._base}{ruta}", **opciones)
                respuesta.raise_for_status()
                return respuesta.json()
        except httpx.HTTPStatusError as exc:
            # Sin la URL: lleva el secreto del contacto.
            self._logger.warning("[ChatWeb] %s falló con HTTP %s", operacion, exc.response.status_code)
            if exc.response.status_code == 404:
                raise ConversacionInexistenteError from None
            raise
        except httpx.HTTPError as exc:
            self._logger.warning("[ChatWeb] %s falló: %s", operacion, type(exc).__name__)
            raise
        except ValueError:
            # Una página de mantenimiento con código 200.
            self._logger.warning("[ChatWeb] %s no devolvió JSON", operacion)
            raise httpx.DecodingError("respuesta ilegible") from None

    def _mensajes(self, sesion: SesionChat) -> str:
        return f"/{sesion.contacto}/conversations/{sesion.conversacion}/messages"

    async def crear_contacto(self) -> str:
        datos = await self._pedir(
            "crear contacto", "POST", "", json={"source_id": str(uuid.uuid4()), "name": NOMBRE_INICIAL}
        )
        with _formato_esperado():
            return str(datos["source_id"])

    async def crear_conversacion(self, contacto: str, atributos: dict[str, str]) -> SesionChat:
        conversacion = await self._pedir(
            "crear conversación", "POST", f"/{contacto}/conversations", json={"custom_attributes": atributos}
        )
        with _formato_esperado():
            return SesionChat(contacto, int(conversacion["id"]))

    async def enviar_texto(self, sesion: SesionChat, texto: str) -> MensajeVisible | None:
        datos = await self._pedir("enviar texto", "POST", self._mensajes(sesion), json={"content": texto})
        return _confirmado(datos)

    async def enviar_archivo(self, sesion: SesionChat, archivo: ArchivoRecibido) -> MensajeVisible | None:
        archivos = {"attachments[]": (archivo.nombre, archivo.contenido, archivo.tipo)}
        datos = await self._pedir("enviar archivo", "POST", self._mensajes(sesion), files=archivos)
        return _confirmado(datos)

    async def mensajes(
        self, sesion: SesionChat, *, completo: bool = False, plazo: float = 10.0
    ) -> list[MensajeVisible]:
        """Del más viejo al más nuevo: la última página o, con `completo`, hasta PAGINAS_MAXIMAS. Si `plazo` vence, lo que se alcanzó a leer."""
        limite = asyncio.get_running_loop().time() + plazo
        crudos: list[dict[str, object]] = []
        for _ in range(PAGINAS_MAXIMAS if completo else 1):
            antes = {"before": crudos[0]["id"]} if crudos else {}
            try:
                async with asyncio.timeout_at(limite):
                    leido = await self._pedir("leer mensajes", "GET", self._mensajes(sesion), params=antes)
            except _SIN_RESPUESTA:
                if not crudos:
                    raise
                break
            if not isinstance(leido, list):
                raise httpx.DecodingError("respuesta inesperada")
            pagina = cast("list[dict[str, object]]", leido)
            crudos = pagina + crudos
            if len(pagina) < POR_PAGINA:
                break
        with _formato_esperado():
            return [m for m in map(leer_mensaje, crudos) if m is not None]
