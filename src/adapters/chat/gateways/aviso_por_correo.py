"""src/adapters/chat/gateways/aviso_por_correo.py — Avisa por correo que una conversación del chat espera a una persona."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import asyncio

from src.adapters.chat.gateways.reintentos import PAUSAS_S, Esperar
from src.adapters.leads.gateways.email_notification_gateway import EmailNotificationGateway
from src.domain.chat.ports import AvisosGateway

_QUE_REVISAR = {
    "HTTP 401": "Revisá CHATWOOT_BOT_TOKEN y CHATWOOT_ACCOUNT_ID: Chatwoot no acepta al robot.",
    "HTTP 404": "Revisá CHATWOOT_ACCOUNT_ID: Chatwoot no encuentra la conversación en esa cuenta.",
}


class CorreoNoConfiguradoError(RuntimeError):
    """Faltan las variables de SMTP."""


def _cuerpo(conversacion_id: int, error: str, *, abierta: bool) -> str:
    estado = (
        "Quedó abierta en la bandeja, para que la tome una persona."
        if abierta
        else "Sigue como pendiente: no aparece entre las abiertas. Buscala por su número o con el filtro «Pendientes»."
    )
    lineas = [
        f"El robot no pudo seguir la conversación {conversacion_id} del chat. El visitante puede estar sin respuesta.",
        "",
        estado,
        f"Error: {error}",
    ]
    if error in _QUE_REVISAR:
        lineas.append(_QUE_REVISAR[error])
    return "\n".join(lineas)


def _con_datos(texto: str, datos: str) -> str:
    return f"{texto}\n\nLo que dejó el visitante:\n{datos}" if datos else texto


class AvisoPorCorreo(AvisosGateway):
    def __init__(self, correo: EmailNotificationGateway | None, *, esperar: Esperar = asyncio.sleep) -> None:
        self._correo = correo
        self._esperar = esperar

    async def avisar_falla(self, conversacion_id: int, error: str, *, abierta: bool) -> None:
        asunto = f"[Chat] Conversación {conversacion_id}: falló el robot, contestá vos"
        await self._enviar(asunto, _cuerpo(conversacion_id, error, abierta=abierta))

    async def avisar_inactividad(self, conversacion_id: int, minutos: int, datos: str) -> None:
        await self._enviar(
            f"[Chat] Conversación {conversacion_id}: quedó a medias, contestá vos",
            _con_datos(
                f"El visitante no contestó en {minutos} minutos. "
                f"La conversación {conversacion_id} quedó abierta en la bandeja.",
                datos,
            ),
        )

    async def avisar_completa(self, conversacion_id: int, datos: str) -> None:
        await self._enviar(
            f"[Chat] Conversación {conversacion_id}: consulta completa, contestá vos",
            _con_datos(f"El robot terminó. La conversación {conversacion_id} quedó abierta en la bandeja.", datos),
        )

    async def avisar_sin_contacto(self, conversacion_id: int, datos: str) -> None:
        await self._enviar(
            f"[Chat] Conversación {conversacion_id}: sin contacto, contestá vos",
            _con_datos(
                f"El visitante no dejó contacto. La conversación {conversacion_id} quedó abierta en la bandeja.", datos
            ),
        )

    async def avisar_reapertura(self, conversacion_id: int) -> None:
        await self._enviar(
            f"[Chat] Conversación {conversacion_id}: volvió a escribir, contestá vos",
            "El visitante volvió a escribir en una conversación terminada. "
            f"La conversación {conversacion_id} quedó abierta en la bandeja.",
        )

    async def _enviar(self, asunto: str, cuerpo: str) -> None:
        if self._correo is None:
            raise CorreoNoConfiguradoError
        for pausa in PAUSAS_S:
            try:
                return await self._correo.enviar_texto(asunto, cuerpo)
            except OSError:  # smtplib.SMTPException también lo es.
                await self._esperar(pausa)
        await self._correo.enviar_texto(asunto, cuerpo)
