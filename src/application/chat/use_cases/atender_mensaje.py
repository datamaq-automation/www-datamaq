"""src/application/chat/use_cases/atender_mensaje.py — Atiende un mensaje del visitante en el chat."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import logging
import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta

from src.application.chat.dtos.chatwoot_dto import EntradaChat
from src.application.chat.mappers.chat_mapper import (
    atributos_de_registro,
    atributos_desde_estado,
    datos_dichos,
    estado_desde_atributos,
    etiquetas_de,
)
from src.application.chat.use_cases.esperar_respuesta import EsperarRespuesta
from src.application.leads.use_cases.submit_lead import SubmitLeadInput, SubmitLeadUseCase
from src.domain.chat.entities import (
    ATRIBUTO_SALUDADO,
    MARCA_CONSULTA_REGISTRADA,
    ContextoChat,
    EstadoChat,
    Paso,
    Respuesta,
    SolicitudLead,
)
from src.domain.chat.ports import ConversacionesGateway, ResponderGateway

logger = logging.getLogger(__name__)

ORIGEN_LEAD = "chat"
NOMBRE_PENDIENTE = "Visitante del chat"
VIGENCIA_RECIENTE = timedelta(minutes=2)
ATRIBUTO_CLAVE = "bot_clave"
"""Atributo de la conversación: con qué clave se registró la consulta."""
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _o_none(valor: object) -> str | None:
    return str(valor or "") or None


def _clave_de_envio(cuenta: str, entrada: EntradaChat, atributos: dict[str, object], *, ya_registrada: bool) -> str:
    """El número de conversación se repite en otra cuenta, o si se reinstala Chatwoot: ahí la distingue la fecha."""
    guardada = atributos.get(ATRIBUTO_CLAVE)
    if guardada:
        return str(guardada)
    if ya_registrada:
        # Se registró antes de que la clave llevara la cuenta: con la nueva se registraría otra vez.
        return f"chatwoot-{entrada.conversacion_id}"
    creada = f"-{int(entrada.creada.timestamp())}" if entrada.creada else ""
    return f"chatwoot-{cuenta}-{entrada.conversacion_id}{creada}"


def _lead_de(solicitud: SolicitudLead, entrada: EntradaChat, clave: str) -> SubmitLeadInput:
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
        submission_key=clave,
    )


def _es_eco(entrada: EntradaChat, estado: EstadoChat) -> bool:
    """El widget puede repetir como texto la opción que el visitante ya eligió."""
    return not entrada.desde_seleccion and bool(estado.eco) and entrada.texto.strip().lower() == estado.eco.lower()


def _vio_la_repregunta(estado: EstadoChat, al_escribir: EstadoChat) -> bool:
    """El aviso trae el estado de cuando la persona escribió. «dale», «te paso el celu» y el número, seguidos, no son
    respuestas fallidas a una pregunta que todavía no le había llegado."""
    return bool(al_escribir.ilegible) and al_escribir.paso is estado.paso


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


@dataclass
class _Reciente:
    """Lo último que guardó el bot en una conversación, y los mensajes que ya atendió."""

    cuando: datetime
    atributos: dict[str, object] = field(default_factory=dict[str, object])
    atendidos: set[str] = field(default_factory=set[str])


class AtenderMensaje:
    """Orquesta una vuelta del bot: decide, registra el lead, responde y, al terminar, pasa a una persona."""

    def __init__(
        self,
        responder: ResponderGateway,
        conversaciones: ConversacionesGateway,
        submit_lead: SubmitLeadUseCase,
        ahora: Callable[[], datetime],
        esperar: EsperarRespuesta | None = None,
        avisar_sin_contacto: Callable[[int, str], None] | None = None,
        avisar_reapertura: Callable[[int], None] | None = None,
        avisar_completa: Callable[[int, str], None] | None = None,
        *,
        cuenta: str,
    ) -> None:
        """`cuenta`: la de Chatwoot, para que la clave de cada consulta no choque con la de otra."""
        self._cuenta = cuenta
        self._responder = responder
        self._conversaciones = conversaciones
        self._submit_lead = submit_lead
        self._ahora = ahora
        self._esperar = esperar
        self._avisar_sin_contacto = avisar_sin_contacto
        self._avisar_reapertura = avisar_reapertura
        self._avisar_completa = avisar_completa
        self._recientes: dict[int, _Reciente] = {}

    async def ejecutar(self, entrada: EntradaChat) -> str:
        """Devuelve qué pasó (`duplicado`, `eco`, `saludado`, `respondido`, `derivado`) para el registro y las pruebas."""
        reciente = self._reciente(entrada.conversacion_id)
        atributos = {**entrada.atributos, **reciente.atributos}
        estado = estado_desde_atributos(atributos)
        al_escribir = estado_desde_atributos(entrada.atributos)
        if not _vio_la_repregunta(estado, al_escribir):
            estado = estado.con(ilegible="")
        if entrada.mensaje_id in {estado.ultimo_mensaje, *reciente.atendidos}:
            return "duplicado"
        if _es_eco(entrada, estado):
            await self._guardar(entrada, {"bot_eco": "", "bot_ultimo_mensaje": entrada.mensaje_id})
            return "eco"

        contexto = ContextoChat(
            localidad_conocida=str(entrada.atributos.get("localidad") or ""),
            linea_conocida=str(entrada.atributos.get("linea") or ""),
            con_adjunto=entrada.con_adjunto,
            ya_saludo=bool(entrada.atributos.get(ATRIBUTO_SALUDADO)),
            vio_la_pregunta=al_escribir.paso is estado.paso,
        )
        respuesta = self._responder.responder(estado, entrada.texto, contexto)
        nuevo = respuesta.estado.con(
            ultimo_mensaje=entrada.mensaje_id,
            eco=entrada.texto if entrada.desde_seleccion else "",
        )
        clave = _clave_de_envio(self._cuenta, entrada, atributos, ya_registrada=bool(estado.contacto))
        registrada = await self._publicar(entrada, respuesta, nuevo, clave)
        if respuesta.derivar:
            self._avisar_derivacion(entrada.conversacion_id, estado, nuevo, registrada=registrada)
        _anotar_vuelta(entrada, derivada=respuesta.derivar, faqs=nuevo.faqs)
        if respuesta.derivar:
            return "derivado"
        return "saludado" if _acaba_de_saludar(nuevo) else "respondido"

    def _reciente(self, conversacion_id: int) -> _Reciente:
        """El webhook trae los atributos de cuando se envió el mensaje. Si la persona manda dos seguidos, el segundo
        llega sin lo que el bot guardó al atender el primero: manda lo recordado."""
        ahora = self._ahora()
        self._recientes = {c: r for c, r in self._recientes.items() if ahora - r.cuando < VIGENCIA_RECIENTE}
        return self._recientes.get(conversacion_id) or _Reciente(ahora)

    async def _guardar(self, entrada: EntradaChat, atributos: dict[str, object]) -> None:
        await self._conversaciones.guardar_atributos(entrada.conversacion_id, atributos)
        reciente = self._reciente(entrada.conversacion_id)
        reciente.cuando = self._ahora()
        reciente.atributos.update(atributos)
        reciente.atendidos.add(entrada.mensaje_id)
        self._recientes[entrada.conversacion_id] = reciente

    async def _publicar(self, entrada: EntradaChat, respuesta: Respuesta, nuevo: EstadoChat, clave: str) -> bool:
        """True si en esta vuelta se registró una consulta nueva."""
        atributos = atributos_desde_estado(nuevo)
        if respuesta.lead is not None:
            atributos[ATRIBUTO_CLAVE] = clave
        if respuesta.derivar:
            atributos.update(atributos_de_registro(nuevo))
        # Primero se marca el mensaje como atendido: un reintento de Chatwoot no duplica respuestas.
        try:
            await self._guardar(entrada, atributos)
        except Exception:
            # Con el CRM caído nadie más va a guardar el contacto: Chatwoot no reintenta el aviso.
            if respuesta.lead is not None:
                await self._registrar(respuesta.lead, entrada, clave)
            raise
        await self._anotar_espera(entrada, respuesta)
        mensajes = list(respuesta.mensajes)
        registrada = respuesta.lead is not None and await self._registrar(respuesta.lead, entrada, clave)
        if registrada and mensajes:
            mensajes[0] = replace(mensajes[0], marca=MARCA_CONSULTA_REGISTRADA)
        for mensaje in mensajes:
            await self._conversaciones.enviar(entrada.conversacion_id, mensaje)
        if respuesta.derivar:
            await self._conversaciones.derivar(entrada.conversacion_id, etiquetas_de(nuevo), respuesta.prioridad)
        return registrada

    async def _anotar_espera(self, entrada: EntradaChat, respuesta: Respuesta) -> None:
        """Antes de preguntar: si el proceso se corta después de enviar, la espera ya está anotada."""
        if self._esperar is not None and not respuesta.derivar:
            await self._esperar.ejecutar(entrada.conversacion_id)

    def _avisar_derivacion(
        self, conversacion_id: int, antes: EstadoChat, nuevo: EstadoChat, *, registrada: bool
    ) -> None:
        """Un solo correo por pase. El recorrido termina una vez por conversación, y queda guardado antes de avisar."""
        if antes.paso is Paso.LISTO:
            if self._avisar_reapertura is not None:
                self._avisar_reapertura(conversacion_id)
            return
        if registrada:
            return  # Dejó el contacto en este mismo mensaje: el aviso de consulta nueva sale ahora, con todo.
        avisar = self._avisar_completa if nuevo.contacto else self._avisar_sin_contacto
        if avisar is not None:
            avisar(conversacion_id, datos_dichos(nuevo))

    async def _registrar(self, solicitud: SolicitudLead, entrada: EntradaChat, clave: str) -> bool:
        """Registra el lead, o completa el ya registrado. True solo si es un registro nuevo y quedó guardado."""
        datos = _lead_de(solicitud, entrada, clave)
        resultado = await self._submit_lead.execute(datos)
        logger.info("[Chat] Lead de chat: conversacion=%s estado=%s", entrada.conversacion_id, resultado.status)
        if resultado.status == "duplicate":
            await self._submit_lead.completar(datos)
        return resultado.status in {"success", "partial_success"}
