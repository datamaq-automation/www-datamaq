"""tests/unit/test_chat_flujo.py — Flujo guiado del bot con Chatwoot simulado (issue #261)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import logging
from datetime import datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock
from zoneinfo import ZoneInfo

import httpx
import pytest

from src.adapters.chat.gateways.responder_por_reglas import ResponderPorReglas
from src.application.chat.dtos.chatwoot_dto import EntradaChat, EventoChatwootDTO, interpretar
from src.application.chat.use_cases.atender_mensaje import AtenderMensaje
from src.application.leads.use_cases.submit_lead import SubmitLeadInput, SubmitLeadUseCase
from src.domain.chat.entities import (
    LINEAS,
    ContextoChat,
    ConversacionLeida,
    EstadoChat,
    MensajeBot,
    Paso,
    Prioridad,
    Respuesta,
)
from src.domain.chat.ports import ConversacionesGateway, ResponderGateway
from src.domain.leads.value_objects import LeadSubmissionResult

BA = ZoneInfo("America/Argentina/Buenos_Aires")


class ChatSimulado(ConversacionesGateway):
    """Guarda en memoria lo que el bot envía y los atributos de la conversación, como haría Chatwoot."""

    def __init__(self) -> None:
        self.mensajes: list[MensajeBot] = []
        self.atributos: dict[str, Any] = {}
        self.derivaciones: list[list[str]] = []
        self.prioridades: list[Prioridad | None] = []

    async def enviar(self, conversacion_id: int, mensaje: MensajeBot) -> None:
        self.mensajes.append(mensaje)

    async def guardar_atributos(self, conversacion_id: int, atributos: dict[str, Any]) -> None:
        self.atributos.update(atributos)

    async def derivar(self, conversacion_id: int, etiquetas: list[str], prioridad: Prioridad | None = None) -> None:
        self.derivaciones.append(etiquetas)
        self.prioridades.append(prioridad)

    async def leer(self, conversacion_id: int) -> ConversacionLeida | None:
        return ConversacionLeida(conversacion_id, 1, "pending", self.atributos)

    async def anotar(self, conversacion_id: int, texto: str) -> None:
        raise AssertionError("atender un mensaje no deja notas")


class LeadsSimulados(SubmitLeadUseCase):
    def __init__(self) -> None:
        super().__init__(MagicMock(), MagicMock())
        self.recibidos: list[SubmitLeadInput] = []
        self.completados: list[SubmitLeadInput] = []

    async def execute(self, input: SubmitLeadInput) -> LeadSubmissionResult:  # noqa: A002
        self.recibidos.append(input)
        estado = "duplicate" if len(self.recibidos) > 1 else "success"
        return LeadSubmissionResult(status=estado, lead_id="lead_1", notifications=[], errors=[])

    async def completar(self, input: SubmitLeadInput) -> None:  # noqa: A002
        self.completados.append(input)


def _armar():
    chat, leads = ChatSimulado(), LeadsSimulados()
    caso = AtenderMensaje(
        ResponderPorReglas(), chat, leads, lambda: datetime(2026, 12, 21, 10, 0, tzinfo=BA), cuenta="1"
    )
    return caso, chat, leads


@pytest.mark.asyncio  # type: ignore
async def _decir(
    caso: AtenderMensaje, chat: ChatSimulado, texto: str, n: int, extra: dict[str, Any] | None = None
) -> str:
    """Un mensaje del visitante: Chatwoot manda los atributos que guardó antes más los del widget."""
    return await caso.ejecutar(EntradaChat(7, str(n), texto, {**(extra or {}), **chat.atributos}, False))


@pytest.mark.asyncio  # type: ignore
async def _conversacion_completa(caso: AtenderMensaje, chat: ChatSimulado, extra: dict[str, Any] | None = None) -> None:
    for n, texto in enumerate(
        ["hola", "11 5555 1234", "3", "Pilar", "Ana Pérez", "Frío Sur SA", "El aire no enfría"], start=1
    ):
        await _decir(caso, chat, texto, n, extra)


@pytest.mark.asyncio  # type: ignore
async def test_flujo_completo_registra_el_lead_y_pasa_a_una_persona() -> None:
    caso, chat, leads = _armar()
    await _conversacion_completa(caso, chat, {"utm_campaign": "aa-norte", "pagina_origen": "/landing/x"})
    # Un registro al dar el contacto y, al terminar, se completa el mismo (no hay un segundo lead).
    assert [e.name for e in leads.recibidos] == ["Visitante del chat", "Ana Pérez"]
    assert len(leads.completados) == 1
    assert [m.marca for m in chat.mensajes if m.marca] == ["consulta_registrada"]
    lead = leads.completados[0]
    assert lead.lead_source == "chat"
    assert (lead.name, lead.company, lead.phone, lead.email) == ("Ana Pérez", "Frío Sur SA", "11 5555 1234", None)
    assert lead.geographic_location == "Pilar"
    assert lead.servicio_interes == "Limpieza de condensadores de A/A"
    assert lead.utm_campaign == "aa-norte"
    assert {e.submission_key for e in leads.recibidos} == {"chatwoot-1-7"}
    assert chat.derivaciones == [["linea-limpieza-condensadores-aa"]]
    assert chat.atributos["estado_consulta"] == "nuevo"
    assert chat.atributos["linea_servicio"] == "Limpieza de condensadores de A/A"
    assert "Un técnico de DataMaq te responde dentro de un día hábil." in chat.mensajes[-1].texto


@pytest.mark.asyncio  # type: ignore
async def test_el_mismo_numero_en_otra_cuenta_o_tras_reinstalar_no_choca() -> None:
    claves: set[str | None] = set()
    for cuenta, creada in (("1", 1), ("2", 1), ("1", 2)):
        leads = LeadsSimulados()
        caso = AtenderMensaje(ResponderPorReglas(), ChatSimulado(), leads, lambda: datetime.now(BA), cuenta=cuenta)
        atributos = {"bot_paso": "contacto"}
        fecha = datetime.fromtimestamp(1_766_900_000 + creada, BA)
        await caso.ejecutar(EntradaChat(7, "1", "11 5555 1234", atributos, False, creada=fecha))
        claves.add(leads.recibidos[0].submission_key)
    assert claves == {"chatwoot-1-7-1766900001", "chatwoot-2-7-1766900001", "chatwoot-1-7-1766900002"}


@pytest.mark.asyncio  # type: ignore
async def test_una_conversacion_empezada_antes_del_cambio_de_clave_no_se_registra_dos_veces() -> None:
    """Dejó el contacto con la versión anterior, que no anotaba la clave."""
    caso, chat, leads = _armar()
    chat.atributos = {"bot_paso": "localidad", "bot_contacto": "11 5555 1234", "bot_linea": "otra"}
    await _decir(caso, chat, "quiero una persona", 9)
    assert [e.submission_key for e in leads.recibidos] == ["chatwoot-7"]


@pytest.mark.asyncio  # type: ignore
async def test_la_clave_no_cambia_a_mitad_de_la_conversacion() -> None:
    caso, chat, leads = _armar()
    await _decir(caso, chat, "hola", 1)
    await _decir(caso, chat, "11 5555 1234", 2)
    despues = AtenderMensaje(ResponderPorReglas(), chat, leads, lambda: datetime.now(BA), cuenta="2")
    await _decir(despues, chat, "quiero una persona", 3)
    assert [e.submission_key for e in leads.recibidos] == ["chatwoot-1-7"] * 2


@pytest.mark.asyncio  # type: ignore
async def test_el_saludo_pide_el_contacto_y_despues_ofrece_las_lineas() -> None:
    caso, chat, _ = _armar()
    await _decir(caso, chat, "hola", 1)
    assert "teléfono o email" in chat.mensajes[0].texto
    await _decir(caso, chat, "11 5555 1234", 2)
    assert [o.valor for o in chat.mensajes[1].opciones][-1] == "otra"
    assert len(chat.mensajes[1].opciones) == len(LINEAS)


@pytest.mark.asyncio  # type: ignore
async def test_con_localidad_de_la_landing_no_se_pregunta_la_zona() -> None:
    caso, chat, _ = _armar()
    await _decir(caso, chat, "hola", 1, {"localidad": "Escobar"})
    await _decir(caso, chat, "ana@example.com", 2, {"localidad": "Escobar"})
    await _decir(caso, chat, "electronica_industrial", 3, {"localidad": "Escobar"})
    assert chat.atributos["bot_paso"] == "nombre"
    assert chat.atributos["bot_localidad"] == "Escobar"


@pytest.mark.asyncio  # type: ignore
async def test_un_reintento_del_mismo_mensaje_no_responde_dos_veces() -> None:
    caso, chat, _ = _armar()
    await _decir(caso, chat, "hola", 1)
    enviados = len(chat.mensajes)
    assert await _decir(caso, chat, "hola", 1) == "duplicado"
    assert len(chat.mensajes) == enviados


@pytest.mark.asyncio  # type: ignore
async def test_un_dato_invalido_repite_la_pregunta_sin_avanzar() -> None:
    caso, chat, _ = _armar()
    for n, texto in enumerate(["hola", "no es un contacto"], start=1):
        await _decir(caso, chat, texto, n)
    assert chat.atributos["bot_paso"] == "contacto"
    assert "teléfono" in chat.mensajes[-1].texto


@pytest.mark.asyncio  # type: ignore
async def test_con_la_linea_elegida_pedir_una_persona_deriva_de_inmediato() -> None:
    caso, chat, leads = _armar()
    await _decir(caso, chat, "hola", 1)
    await _decir(caso, chat, "11 5555 1234", 2)
    await _decir(caso, chat, "2", 3)
    assert await _decir(caso, chat, "quiero hablar con una persona", 4) == "derivado"
    assert len(leads.completados) == 1
    assert chat.derivaciones == [["linea-electronica-industrial"]]


@pytest.mark.asyncio  # type: ignore
async def test_quien_cierra_tras_dejar_el_contacto_ya_quedo_registrado() -> None:
    caso, chat, leads = _armar()
    await _decir(caso, chat, "hola", 1, {"linea": "factor_potencia", "localidad": "Tigre"})
    assert leads.recibidos == []
    assert "teléfono o email" in chat.mensajes[-1].texto
    await _decir(caso, chat, "ana@example.com", 2, {"linea": "factor_potencia", "localidad": "Tigre"})
    (lead,) = leads.recibidos
    assert (lead.email, lead.servicio_interes, lead.geographic_location) == (
        "ana@example.com",
        "Factor de potencia y multas por reactiva",
        "Tigre",
    )
    assert chat.atributos["bot_paso"] == "nombre"  # la página ya dijo línea y localidad


@pytest.mark.asyncio  # type: ignore
async def test_pedir_una_persona_sin_contacto_deriva_sin_lead() -> None:
    caso, chat, leads = _armar()
    await _decir(caso, chat, "hola", 1)
    await _decir(caso, chat, "no es un contacto", 2)
    assert chat.atributos["bot_paso"] == "contacto"
    assert leads.recibidos == []


@pytest.mark.asyncio  # type: ignore
async def test_la_seleccion_del_widget_avanza_y_el_eco_en_texto_se_ignora() -> None:
    caso, chat, _ = _armar()
    await _decir(caso, chat, "hola", 1)
    await _decir(caso, chat, "11 5555 1234", "c")
    seleccion = EntradaChat(7, "u90", "control_demanda", dict(chat.atributos), True)
    assert await caso.ejecutar(seleccion) == "respondido"
    assert chat.atributos["bot_paso"] == "localidad"
    assert await caso.ejecutar(EntradaChat(7, "2", "control_demanda", dict(chat.atributos), False)) == "eco"
    assert chat.atributos["bot_paso"] == "localidad"


def _evento(**cambios: Any) -> EventoChatwootDTO:
    base: dict[str, Any] = {
        "event": "message_created",
        "id": 55,
        "message_type": "incoming",
        "content": "hola",
        "content_type": "text",
        "private": False,
        "sender": {"id": 3, "name": "Visitante", "type": "contact"},
        "conversation": {"id": 12, "status": "pending", "custom_attributes": {}},
        "inbox": {"id": 1, "name": "Web"},
        "account": {"id": 1, "name": "DataMaq"},
    }
    base.update(cambios)
    return EventoChatwootDTO.model_validate(base)


@pytest.mark.parametrize(("creada", "esperada"), [(1_766_900_000, 1_766_900_000), ("ayer", None), (None, None)])
def test_la_fecha_de_la_conversacion_se_lee_o_se_ignora(creada: Any, esperada: int | None) -> None:
    conversacion: dict[str, Any] = {"id": 12, "status": "pending", "custom_attributes": {}, "created_at": creada}
    entrada = interpretar(_evento(conversation=conversacion))
    assert isinstance(entrada, EntradaChat)
    assert (entrada.creada and entrada.creada.timestamp()) == esperada


def test_el_mensaje_de_un_visitante_se_atiende() -> None:
    entrada = interpretar(_evento())
    assert isinstance(entrada, EntradaChat)
    assert (entrada.conversacion_id, entrada.mensaje_id, entrada.texto) == (12, "55", "hola")


@pytest.mark.parametrize(
    ("cambios", "motivo"),
    [
        ({"message_type": "outgoing"}, "no_entrante"),
        ({"sender": {"id": 9, "type": "agent_bot"}}, "remitente_no_visitante"),
        ({"sender": {"id": 9, "type": "user"}}, "remitente_no_visitante"),
        ({"private": True}, "nota_privada"),
        ({"conversation": {"id": 12, "status": "open"}}, "conversacion_no_pendiente"),
        ({"content": "  "}, "sin_texto"),
        ({"event": "conversation_updated"}, "evento_no_atendido"),
        ({"event": "message_updated"}, "actualizacion_irrelevante"),
    ],
)
def test_lo_que_no_es_del_visitante_se_ignora_para_evitar_bucles(cambios: dict[str, Any], motivo: str) -> None:
    assert interpretar(_evento(**cambios)) == motivo


def test_la_respuesta_a_una_seleccion_llega_en_message_updated() -> None:
    evento = _evento(
        event="message_updated",
        message_type="outgoing",
        content_type="input_select",
        sender={"id": 9, "type": "agent_bot"},
        content_attributes={"items": [], "submitted_values": [{"title": "Otra consulta", "value": "otra"}]},
    )
    entrada = interpretar(evento)
    assert isinstance(entrada, EntradaChat)
    assert (entrada.mensaje_id, entrada.texto, entrada.desde_seleccion) == ("u55", "otra", True)


class ResponderFijo(ResponderGateway):
    """Otro respondedor (p. ej. uno con IA): el caso de uso no cambia al enchufarlo."""

    def responder(self, estado: EstadoChat, entrada: str, contexto: ContextoChat) -> Respuesta:
        return Respuesta(estado.con(paso=Paso.LINEA), (MensajeBot(f"eco: {entrada}"),))


@pytest.mark.asyncio  # type: ignore
async def test_el_puerto_permite_cambiar_el_respondedor_sin_tocar_el_resto() -> None:
    chat = ChatSimulado()
    caso = AtenderMensaje(
        ResponderFijo(), chat, LeadsSimulados(), lambda: datetime(2026, 12, 21, 10, 0, tzinfo=BA), cuenta="1"
    )
    await caso.ejecutar(EntradaChat(7, "1", "hola", {}, False))
    assert chat.mensajes[0].texto == "eco: hola"


@pytest.mark.asyncio  # type: ignore
async def test_la_linea_tambien_se_elige_escribiendo_el_titulo() -> None:
    caso, chat, _ = _armar()
    await _decir(caso, chat, "hola", 1)
    await _decir(caso, chat, "11 5555 1234", 2)
    await _decir(caso, chat, "Control de demanda y potencia contratada", 3)
    assert chat.atributos["bot_linea"] == "control_demanda"


@pytest.mark.asyncio  # type: ignore
async def test_si_falta_la_etiqueta_se_deriva_igual_y_se_registra(caplog: Any) -> None:
    import httpx

    from src.adapters.chat.gateways.chatwoot_gateway import ChatwootGateway

    llamadas: list[str] = []

    def responder(pedido: httpx.Request) -> httpx.Response:
        llamadas.append(pedido.url.path.rsplit("/", 1)[-1])
        return httpx.Response(404 if pedido.url.path.endswith("labels") else 200, json={})

    pasarela = ChatwootGateway(
        "https://chat.test",
        "1",
        "token-de-prueba",
        logging.getLogger("test"),
        transporte=httpx.MockTransport(responder),
    )
    await pasarela.derivar(7, ["linea-inexistente"])
    assert llamadas == ["labels", "toggle_status"]
    assert "token-de-prueba" not in caplog.text


ACUSE = "Recibí el archivo, lo ve el técnico junto con tu consulta."


async def _adjuntar(caso: AtenderMensaje, chat: ChatSimulado, n: int, texto: str = "") -> list[str]:
    """Un mensaje con archivo; devuelve lo que contestó el bot."""
    antes = len(chat.mensajes)
    await caso.ejecutar(EntradaChat(7, str(n), texto, dict(chat.atributos), False, True))
    return [m.texto for m in chat.mensajes[antes:]]


@pytest.mark.parametrize(
    ("previos", "pregunta"),
    [
        (["hola"], "teléfono o email"),
        (["hola", "11 5555 1234"], "¿Sobre qué servicio"),
        (["hola", "11 5555 1234", "3"], "localidad"),
        (["hola", "11 5555 1234", "3", "Pilar"], "¿Cómo te llamás?"),
        (["hola", "11 5555 1234", "3", "Pilar", "Ana"], "empresa o planta"),
    ],
)
@pytest.mark.asyncio  # type: ignore
async def test_un_archivo_solo_se_acusa_y_repite_lo_que_falta(previos: list[str], pregunta: str) -> None:
    caso, chat, _ = _armar()
    for n, texto in enumerate(previos, start=1):
        await _decir(caso, chat, texto, n)
    paso = chat.atributos["bot_paso"]
    contestado = await _adjuntar(caso, chat, 50)
    assert contestado[0] == ACUSE
    assert pregunta in contestado[1]
    assert chat.atributos["bot_paso"] == paso
    assert chat.derivaciones == []


@pytest.mark.asyncio  # type: ignore
async def test_si_el_primer_mensaje_es_un_archivo_saluda_acusa_y_pide_el_contacto() -> None:
    caso, chat, _ = _armar()
    contestado = await _adjuntar(caso, chat, 1)
    assert "teléfono o email" in contestado[0]
    assert contestado[1] == ACUSE
    assert chat.atributos["bot_paso"] == "contacto"


@pytest.mark.parametrize("texto", ["", "ok"])
@pytest.mark.asyncio  # type: ignore
async def test_en_la_descripcion_el_archivo_alcanza_para_derivar(texto: str) -> None:
    caso, chat, leads = _armar()
    for n, previo in enumerate(["hola", "11 5555 1234", "3", "Pilar", "Ana", "Frío Sur"], start=1):
        await _decir(caso, chat, previo, n)
    contestado = await _adjuntar(caso, chat, 50, texto)
    assert contestado[0] == ACUSE
    assert "Un técnico de DataMaq te responde" in contestado[1]
    assert len(chat.derivaciones) == 1
    assert leads.completados[-1].comment == "Envió un archivo"


@pytest.mark.asyncio  # type: ignore
async def test_texto_con_archivo_sigue_el_flujo_y_tambien_se_acusa() -> None:
    caso, chat, leads = _armar()
    await _decir(caso, chat, "hola", 1)
    contestado = await _adjuntar(caso, chat, 2, "11 5555 1234")
    assert contestado[0] == ACUSE
    assert chat.atributos["bot_paso"] == "linea"
    assert [e.phone for e in leads.recibidos] == ["11 5555 1234"]


def test_un_mensaje_que_es_solo_un_archivo_se_atiende() -> None:
    entrada = interpretar(_evento(content=None, attachments=[{"id": 1, "file_type": "file"}]))
    assert isinstance(entrada, EntradaChat)
    assert (entrada.texto, entrada.con_adjunto) == ("", True)


@pytest.mark.asyncio  # type: ignore
async def test_dos_mensajes_seguidos_no_se_pisan_ni_repiten_la_pregunta() -> None:
    """Los dos webhooks salen con los atributos de antes de que el bot atienda el primero."""
    caso, chat, _ = _armar()
    for n, texto in enumerate(["hola", "11 5555 1234", "3"], start=1):
        await _decir(caso, chat, texto, n)
    viejos = dict(chat.atributos)
    await caso.ejecutar(EntradaChat(7, "4", "Garín", viejos, False))
    await caso.ejecutar(EntradaChat(7, "5", "Ana Pérez", viejos, False))
    assert (chat.atributos["bot_localidad"], chat.atributos["bot_nombre"]) == ("Garín", "Ana Pérez")
    assert chat.mensajes[-1].texto != chat.mensajes[-2].texto
    # Un reintento del primero, con los datos viejos, no se atiende de nuevo.
    assert await caso.ejecutar(EntradaChat(7, "4", "Garín", viejos, False)) == "duplicado"


@pytest.mark.asyncio  # type: ignore
async def test_si_el_crm_se_cae_al_atender_el_contacto_la_consulta_igual_se_registra() -> None:
    caso, chat, leads = _armar()
    await _decir(caso, chat, "hola", 1)
    chat.guardar_atributos = AsyncMock(side_effect=httpx.ConnectError("caído"))  # type: ignore[method-assign]
    with pytest.raises(httpx.ConnectError):
        await _decir(caso, chat, "11 5555 1234", 2)
    assert [lead.phone for lead in leads.recibidos] == ["11 5555 1234"]
