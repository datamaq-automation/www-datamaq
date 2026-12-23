"""src/application/chat/use_cases/atender_mensaje.py — Atiende un mensaje del visitante en el chat."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import logging
import re
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime

from src.application.chat.dtos.chatwoot_dto import EntradaChat
from src.application.chat.mappers.chat_mapper import (
    atributos_de_registro,
    atributos_desde_estado,
    estado_desde_atributos,
    etiquetas_de,
)
from src.application.leads.use_cases.submit_lead import SubmitLeadInput, SubmitLeadUseCase
from src.domain.chat.entities import (
    MARCA_CONSULTA_REGISTRADA,
    ContextoChat,
    EstadoChat,
    Paso,
    Respuesta,
    SolicitudLead,
)
from src.domain.chat.ports import ConversacionesGateway, ResponderGateway
from src.domain.chat.value_objects.horario import A_LA_BREVEDAD, HorarioAtencion

logger = logging.getLogger(__name__)

ORIGEN_LEAD = "chat"
NOMBRE_PENDIENTE = "Visitante del chat"
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _o_none(valor: object) -> str | None:
    return str(valor or "") or None


def _lead_de(solicitud: SolicitudLead, entrada: EntradaChat) -> SubmitLeadInput:
    es_email = bool(_EMAIL.match(solicitud.contacto))
    return SubmitLeadInput(
        name=solicitud.nombre or NOMBRE_PENDIENTE,
        comment=solicitud.descripcion,
        email=solicitud.contacto if es_email else None,
        phone=None if es_email else solicitud.contacto,
        company=_o_none(solicitud.empresa),
        preferred_contact_channel="email" if es_email else "whatsapp",
        page_location=_o_none(entrada.atributos.get("pagina_origen")),
        geographic_location=_o_none(solicitud.localidad),
        servicio_interes=_o_none(solicitud.linea),
        utm_campaign=_o_none(entrada.atributos.get("utm_campaign")),
        lead_source=ORIGEN_LEAD,
        submission_key=f"chatwoot-{entrada.conversacion_id}",
    )


def _es_eco(entrada: EntradaChat, estado: EstadoChat) -> bool:
    """El widget puede repetir como texto la opción que el visitante ya eligió."""
    return not entrada.desde_seleccion and bool(estado.eco) and entrada.texto.strip().lower() == estado.eco.lower()


def _acaba_de_saludar(estado: EstadoChat) -> bool:
    return estado.paso is Paso.CONTACTO and not estado.contacto


def _anotar_vuelta(entrada: EntradaChat, *, derivada: bool, faqs: str) -> None:
    """Para medir la contención: solo ids y resultado, nunca lo que la persona escribió."""
    logger.info(
        "[Chat] Vuelta: conversacion=%s derivada=%s faqs=%s",
        entrada.conversacion_id,
        "si" if derivada else "no",
        faqs or "-",
    )


class AtenderMensaje:
    """Orquesta una vuelta del bot: decide, registra el lead, responde y, al terminar, pasa a una persona."""

    def __init__(
        self,
        responder: ResponderGateway,
        conversaciones: ConversacionesGateway,
        submit_lead: SubmitLeadUseCase,
        horario: HorarioAtencion | None,
        ahora: Callable[[], datetime],
    ) -> None:
        self._responder = responder
        self._conversaciones = conversaciones
        self._submit_lead = submit_lead
        self._horario = horario
        self._ahora = ahora

    async def ejecutar(self, entrada: EntradaChat) -> str:
        """Devuelve qué pasó (`duplicado`, `eco`, `saludado`, `respondido`, `derivado`) para el registro y las pruebas."""
        estado = estado_desde_atributos(entrada.atributos)
        if estado.ultimo_mensaje == entrada.mensaje_id:
            return "duplicado"
        if _es_eco(entrada, estado):
            await self._conversaciones.guardar_atributos(
                entrada.conversacion_id, {"bot_eco": "", "bot_ultimo_mensaje": entrada.mensaje_id}
            )
            return "eco"

        cuando = self._horario.cuando_responden(self._ahora()) if self._horario else A_LA_BREVEDAD
        contexto = ContextoChat(
            localidad_conocida=str(entrada.atributos.get("localidad") or ""),
            linea_conocida=str(entrada.atributos.get("linea") or ""),
            cuando_responden=cuando,
            con_adjunto=entrada.con_adjunto,
        )
        respuesta = self._responder.responder(estado, entrada.texto, contexto)
        nuevo = respuesta.estado.con(
            ultimo_mensaje=entrada.mensaje_id,
            eco=entrada.texto if entrada.desde_seleccion else "",
        )
        await self._publicar(entrada, respuesta, nuevo)
        _anotar_vuelta(entrada, derivada=respuesta.derivar, faqs=nuevo.faqs)
        if respuesta.derivar:
            return "derivado"
        return "saludado" if _acaba_de_saludar(nuevo) else "respondido"

    async def _publicar(self, entrada: EntradaChat, respuesta: Respuesta, nuevo: EstadoChat) -> None:
        atributos = atributos_desde_estado(nuevo)
        if respuesta.derivar:
            atributos.update(atributos_de_registro(nuevo))
        # Primero se marca el mensaje como atendido: un reintento de Chatwoot no duplica respuestas.
        await self._conversaciones.guardar_atributos(entrada.conversacion_id, atributos)
        mensajes = list(respuesta.mensajes)
        if respuesta.lead is not None and await self._registrar(respuesta.lead, entrada) and mensajes:
            mensajes[0] = replace(mensajes[0], marca=MARCA_CONSULTA_REGISTRADA)
        for mensaje in mensajes:
            await self._conversaciones.enviar(entrada.conversacion_id, mensaje)
        if respuesta.derivar:
            await self._conversaciones.derivar(entrada.conversacion_id, etiquetas_de(nuevo), respuesta.prioridad)

    async def _registrar(self, solicitud: SolicitudLead, entrada: EntradaChat) -> bool:
        """Registra el lead, o completa el ya registrado. True solo si es un registro nuevo y quedó guardado."""
        datos = _lead_de(solicitud, entrada)
        resultado = await self._submit_lead.execute(datos)
        logger.info("[Chat] Lead de chat: conversacion=%s estado=%s", entrada.conversacion_id, resultado.status)
        if resultado.status == "duplicate":
            await self._submit_lead.completar(datos)
        return resultado.status in {"success", "partial_success"}
