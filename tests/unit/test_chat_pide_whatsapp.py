"""tests/unit/test_chat_pide_whatsapp.py — El robot da el WhatsApp solo a quien lo pide, y la conversación sigue."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import time

import pytest

from src.adapters.chat.gateways.responder_con_whatsapp import pide_whatsapp
from src.domain.chat.entities import LINEAS, ContextoChat, EstadoChat, Paso, Respuesta
from src.infrastructure.composicion.chat import crear_responder

BOT = crear_responder()
SALUDADO = ContextoChat(ya_saludo=True)
DATOS = EstadoChat(contacto="11 5555-0000", linea="factor_potencia", localidad="Pilar", nombre="Ana", empresa="Planta")
NUMERO = "https://wa.me/"


def _decir(estado: EstadoChat, texto: str, contexto: ContextoChat = SALUDADO) -> Respuesta:
    return BOT.responder(estado, texto, contexto)


@pytest.mark.parametrize(
    "texto",
    [
        "pasame tu WhatsApp",
        "Me pasás el whatsapp?",
        "¿Me podés pasar un número de WhatsApp?",
        "¿Tienen whatsapp?",
        "¿no tienen wsp?",
        "whatsapp",
        "Whats App por favor",
        "por wpp?",
        "¿cuál es el wasap de ustedes?",
        "¿Qué número de WhatsApp tienen?",
        "prefiero hablar por whatsapp con alguien",
        "¿podemos seguir por WhatsApp?",
        "escribime por whatsapp",
        "¿WhatsApp tienen?",
        "Hola, quiero el WhatsApp",
        "¿Me pasarías tu whatsapp?",
        "¿cuál sería el whatsapp?",
        "me darías un wsp",
        "¿les puedo mandar un wathsapp?",
        "pasame tu whatsapp, 2 máquinas paradas",
    ],
)
def test_reconoce_el_pedido(texto: str) -> None:
    assert pide_whatsapp(texto)


@pytest.mark.parametrize(
    "texto",
    [
        "mi WhatsApp es 11 5555-1234",
        "te paso mi whatsapp: 1155551234",
        "11 5555 1234 (whatsapp)",
        "WhatsApp 11 5555 1234",
        "escribime al whatsapp 11 5555-1234",
        "contactame por WhatsApp al número 1155551234",
        "ya les escribí por whatsapp y no contestan",
        "Necesito un sistema que mande alertas por WhatsApp si para la máquina",
        "¿Tienen avisos por WhatsApp cuando se corta la luz?",
        "Quiero que me lleguen los consumos por whatsapp",
        "no quiero whatsapp",
        "Pilar",
        "¿Qué servicios tienen?",
    ],
)
def test_no_confunde_un_contacto_ni_un_servicio_con_el_pedido(texto: str) -> None:
    assert not pide_whatsapp(texto)


@pytest.mark.parametrize("texto", ["pasame " * 3000, "hola " * 5000 + "x", "quiero un una el la " * 2000])
def test_un_texto_largo_no_demora_al_robot(texto: str) -> None:
    antes = time.process_time()
    assert not pide_whatsapp(texto)
    assert time.process_time() - antes < 1


@pytest.mark.parametrize(
    "paso", [Paso.CONTACTO, Paso.LINEA, Paso.LOCALIDAD, Paso.NOMBRE, Paso.EMPRESA, Paso.DESCRIPCION]
)
def test_lo_da_en_cualquier_paso_y_sigue_donde_estaba(paso: Paso) -> None:
    estado = DATOS.con(paso=paso)
    respuesta = _decir(estado, "¿Me pasás tu WhatsApp?")
    assert respuesta.estado == estado
    assert not respuesta.derivar
    assert respuesta.lead is None
    dicho, pregunta = respuesta.mensajes
    assert NUMERO in dicho.texto
    assert pregunta.texto


def test_pedirlo_no_cuenta_como_respuesta_ilegible() -> None:
    respuesta = _decir(EstadoChat(paso=Paso.CONTACTO, ilegible="si"), "mejor pasame el whatsapp")
    assert not respuesta.derivar
    assert respuesta.estado.ilegible == ""


def test_pedirlo_al_empezar_no_es_la_consulta() -> None:
    respuesta = _decir(EstadoChat(), "pasame tu WhatsApp por favor")
    assert respuesta.estado == EstadoChat()
    assert NUMERO in respuesta.mensajes[0].texto
    assert len(respuesta.mensajes[1].opciones) == len(LINEAS)


def test_sin_saludo_previo_lo_da_y_saluda() -> None:
    respuesta = _decir(EstadoChat(), "¿tienen whatsapp?", ContextoChat())
    assert NUMERO in respuesta.mensajes[0].texto
    assert "Soy el asistente de DataMaq" in respuesta.mensajes[1].texto
    assert respuesta.estado == EstadoChat(paso=Paso.CONTACTO)


def test_si_ademas_cuenta_el_problema_no_se_pierde() -> None:
    consulta = "No arranca la guillotina de la planta, ¿me pasan un WhatsApp?"
    al_empezar = _decir(EstadoChat(), consulta)
    assert NUMERO in al_empezar.mensajes[0].texto
    assert al_empezar.estado == EstadoChat(paso=Paso.CONTACTO, descripcion=consulta)

    en_otro_paso = _decir(DATOS.con(paso=Paso.LOCALIDAD, localidad=""), consulta)
    assert en_otro_paso.estado.paso is Paso.LOCALIDAD
    assert en_otro_paso.estado.localidad == ""
    assert en_otro_paso.estado.aclaracion == consulta

    al_describir = _decir(DATOS.con(paso=Paso.DESCRIPCION), consulta)
    assert al_describir.derivar
    assert al_describir.lead is not None
    assert al_describir.lead.descripcion == consulta


@pytest.mark.parametrize("paso", [Paso.INICIO, Paso.LOCALIDAD, Paso.NOMBRE, Paso.EMPRESA])
def test_una_respuesta_corta_junto_con_el_pedido_llega_al_equipo(paso: Paso) -> None:
    respuesta = _decir(EstadoChat(paso=paso), "Pilar, pasame el whatsapp")
    assert respuesta.estado == EstadoChat(paso=paso, aclaracion="Pilar, pasame el whatsapp")
    assert not respuesta.derivar


def test_una_descripcion_corta_junto_con_el_pedido_cierra() -> None:
    respuesta = _decir(DATOS.con(paso=Paso.DESCRIPCION), "no arranca, pasame el whatsapp")
    assert respuesta.derivar
    assert NUMERO in respuesta.mensajes[0].texto


def test_si_ademas_deja_el_suyo_se_guarda() -> None:
    respuesta = _decir(EstadoChat(paso=Paso.CONTACTO), "pasame tu whatsapp, el mío es 11 5555-1234")
    assert NUMERO in respuesta.mensajes[0].texto
    assert respuesta.estado.contacto == "11 5555-1234"
    assert respuesta.lead is not None


def test_dejar_el_suyo_no_muestra_el_nuestro() -> None:
    respuesta = _decir(EstadoChat(paso=Paso.CONTACTO), "mi WhatsApp es 11 5555-1234")
    assert respuesta.estado.contacto == "11 5555-1234"
    assert not [m for m in respuesta.mensajes if NUMERO in m.texto]


def test_pedir_una_persona_por_whatsapp_da_el_numero_y_deriva() -> None:
    respuesta = _decir(DATOS.con(paso=Paso.NOMBRE), "quiero hablar por whatsapp con una persona")
    assert respuesta.derivar
    assert NUMERO in respuesta.mensajes[0].texto


def test_devuelta_al_robot_despues_del_cierre_tambien_lo_da() -> None:
    respuesta = _decir(DATOS.con(paso=Paso.LISTO), "pasame el whatsapp")
    assert respuesta.derivar
    assert NUMERO in respuesta.mensajes[0].texto
