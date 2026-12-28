"""src/adapters/asistente/controllers/decision_agent_bot.py — Controlador de decisión del Agent Bot."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Protocol, cast

from src.adapters.asistente.controllers.estados_bot import EstadoBotController, EstadosBotMemoriaController
from src.adapters.asistente.controllers.metricas import CONTADORES_AGENT_BOT, ContadoresController
from src.application.asistente.dtos.conversacion import Turno
from src.application.asistente.use_cases.conversar import ConversarUseCase
from src.domain.asistente.ports import CanalChatwootGateway, ResponderAgentBotGateway
from src.domain.asistente.value_objects import Respuesta

_ETIQUETA_DERIVACION: dict[str, str] = {
    "pide_persona": "pide_persona",
    "no_entiende": "no_entiende",
    "max_mensajes": "max_mensajes",
    "calificado": "calificado",
}


class NotificadorLike(Protocol):
    def notificar(self, sesion_id: str, payload: dict[str, str]) -> None: ...


@dataclass(frozen=True)
class PoliticaWhatsApp:
    """Política para anexar enlace de WhatsApp al derivar según motivo."""

    motivos: frozenset[str]
    enlace: Callable[[str, str], str]


def renderizar_respuesta(respuesta: Respuesta, textos: Mapping[str, str]) -> str:
    """Formatea una Respuesta del dominio usando la tabla de textos YAML."""
    plantilla = textos.get(respuesta.clave) or textos.get("no_entendido", "Consulta registrada.")
    if respuesta.parametros:
        try:
            plantilla = plantilla.format(**respuesta.parametros)
        except KeyError:
            pass
    if respuesta.opciones:
        sugerencias = " | ".join(op.etiqueta for op in respuesta.opciones)
        return f"{plantilla}\nOpciones: {sugerencias}"
    return plantilla


def _es_mensaje_visitante(evento: Mapping[str, object]) -> tuple[str, str] | None:
    if evento.get("event") != "message_created":
        return None
    if evento.get("message_type") != "incoming":
        return None
    if evento.get("private"):
        return None
    conv = evento.get("conversation")
    if not isinstance(conv, Mapping):
        return None
    conv_map = cast(Mapping[str, object], conv)
    remota_id = str(conv_map.get("id", "")).strip()
    contenido = str(evento.get("content", "")).strip()
    if not remota_id or not contenido:
        return None
    return (remota_id, contenido)


def _es_saliente_humano(evento: Mapping[str, object], estado: EstadoBotController | None) -> bool:
    if evento.get("event") != "message_created":
        return False
    if evento.get("message_type") != "outgoing" or evento.get("private"):
        return False
    msg_id = str(evento.get("id", ""))
    if estado is not None and msg_id in estado.ids_propios:
        return False
    sender = evento.get("sender")
    if isinstance(sender, Mapping) and sender.get("type") == "agent_bot":
        return False
    return True


def _silenciar_si_humano(
    evento: Mapping[str, object],
    remota_id: str,
    almacen: EstadosBotMemoriaController,
    chatwoot: CanalChatwootGateway | None,
    contadores: ContadoresController,
) -> bool:
    est_actual = almacen.obtener(remota_id)
    if not _es_saliente_humano(evento, est_actual):
        return False
    if est_actual is None:
        sesion = chatwoot.estado.sesion_de(remota_id) if chatwoot else None
        est_actual = EstadoBotController(sesion_id=sesion or remota_id, silenciado=True)
    else:
        est_actual.silenciado = True
    almacen.guardar(remota_id, est_actual)
    contadores.inc("silenciados_humano")
    return True


def _obtener_o_crear_estado(
    remota_id: str,
    almacen: EstadosBotMemoriaController,
    conversar: ConversarUseCase,
    chatwoot: CanalChatwootGateway | None,
) -> EstadoBotController:
    est = almacen.obtener(remota_id)
    if est is not None:
        return est
    sesion = chatwoot.estado.sesion_de(remota_id) if chatwoot else None
    if not sesion:
        sesion = conversar.iniciar().id
        if chatwoot is not None:
            chatwoot.estado.vincular(sesion, remota_id, remota_id)
    est = EstadoBotController(sesion_id=sesion)
    almacen.guardar(remota_id, est)
    return est


def _publicar_respuesta(
    remota_id: str,
    est: EstadoBotController,
    turno: Turno,
    responder: ResponderAgentBotGateway,
    textos: Mapping[str, str],
    politica: PoliticaWhatsApp | None,
    notificador: NotificadorLike | None,
) -> None:
    texto_salida = renderizar_respuesta(turno.respuesta, textos)
    if politica is not None and turno.motivo_derivacion and turno.motivo_derivacion in politica.motivos:
        enlace = politica.enlace(est.sesion_id, turno.motivo_derivacion)
        if enlace:
            texto_salida = f"{texto_salida}\nWhatsApp directo: {enlace}"
    msg_id = responder.responder(remota_id, texto_salida)
    if msg_id:
        est.ids_propios.add(msg_id)
    if turno.motivo_derivacion:
        responder.etiquetar(remota_id, _ETIQUETA_DERIVACION.get(turno.motivo_derivacion, turno.motivo_derivacion))
    if notificador is not None:
        notificador.notificar(est.sesion_id, {"tipo": "bot", "contenido": texto_salida})


def procesar_evento(
    evento: Mapping[str, object],
    conversar: ConversarUseCase,
    chatwoot: CanalChatwootGateway | None,
    responder: ResponderAgentBotGateway,
    textos: Mapping[str, str],
    notificador: NotificadorLike | None = None,
    politica: PoliticaWhatsApp | None = None,
    estados: EstadosBotMemoriaController | None = None,
    *,
    contadores: ContadoresController = CONTADORES_AGENT_BOT,
) -> bool:
    """Procesa un webhook de Chatwoot Agent Bot y devuelve True si respondió."""
    almacen = estados or EstadosBotMemoriaController()
    conv = evento.get("conversation")
    remota_id_raw = str(cast(Mapping[str, object], conv).get("id", "")).strip() if isinstance(conv, Mapping) else ""
    if remota_id_raw and _silenciar_si_humano(evento, remota_id_raw, almacen, chatwoot, contadores):
        return False

    datos = _es_mensaje_visitante(evento)
    if datos is None:
        return False
    remota_id, contenido = datos
    est = _obtener_o_crear_estado(remota_id, almacen, conversar, chatwoot)
    if est.silenciado:
        contadores.inc("omitidos_silencio")
        return False

    turno = conversar.mensaje(est.sesion_id, contenido)
    if turno is None:
        est.sesion_id = conversar.iniciar().id
        turno = conversar.mensaje(est.sesion_id, contenido)
    if turno is None:
        return False

    _publicar_respuesta(remota_id, est, turno, responder, textos, politica, notificador)
    contadores.inc("respondidos_agent_bot")
    return True
