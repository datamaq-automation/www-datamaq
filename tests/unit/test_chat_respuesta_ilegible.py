"""tests/unit/test_chat_respuesta_ilegible.py — El robot repregunta una sola vez y lee el contacto en una frase (#353)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import pytest

from src.adapters.chat.gateways.responder_por_reglas import ResponderPorReglas
from src.application.chat.mappers.chat_mapper import atributos_desde_estado, estado_desde_atributos
from src.domain.chat.entities import ContextoChat, EstadoChat, Paso, Respuesta


def _responder(estado: EstadoChat, texto: str) -> Respuesta:
    """Con el estado de ida y vuelta por Chatwoot, como en una conversación real."""
    guardado = estado_desde_atributos(atributos_desde_estado(estado))
    return ResponderPorReglas().responder(guardado, texto, ContextoChat(ya_saludo=True))


@pytest.mark.parametrize(
    ("escrito", "contacto"),
    [
        ("ana@example.com", "ana@example.com"),
        ("mi mail es ana@example.com", "ana@example.com"),
        ("Escribime a ana.perez@example.com.ar, gracias.", "ana.perez@example.com.ar"),
        ("mi número es 11 5555 1234", "11 5555 1234"),
        ("llamame al +54 9 11 5555-1234 después de las 9", "+54 9 11 5555-1234"),
        ("5555-1234", "5555-1234"),
        ("11 5555 1234 o ana@example.com", "ana@example.com"),
        ("ana@example.com o eva@example.com", "ana@example.com"),
        ('mi mail es "ana@example.com"', "ana@example.com"),
        ("mi mail es *ana@example.com*", "ana@example.com"),
        ("es pat.o'neil@example.com", "pat.o'neil@example.com"),
        ("info@datamaq.com.ar", "info@datamaq.com.ar"),
        ("11 5555 1234 8 a 17 hs", "11 5555 1234"),
        ("11 5555 1234 8-17 hs", "11 5555 1234"),
        ("11 5555 1234 9hs", "11 5555 1234"),
        ("+54 9 11 55 55 12 34", "+54 9 11 55 55 12 34"),
        ("el medidor es 1234567890 y mi tel 11 5555 1234", "11 5555 1234"),
    ],
)
def test_lee_el_contacto_dentro_de_una_frase(escrito: str, contacto: str) -> None:
    respuesta = _responder(EstadoChat(paso=Paso.CONTACTO, ilegible="si"), escrito)
    assert respuesta.lead is not None
    assert respuesta.lead.contacto == contacto
    assert respuesta.estado.paso is Paso.LINEA
    assert respuesta.estado.ilegible == "", "con un dato válido se empieza de nuevo"


@pytest.mark.parametrize(
    ("paso", "escrito"),
    [
        (Paso.CONTACTO, "después te paso"),
        (Paso.CONTACTO, "ana@example"),
        (Paso.LINEA, "no sé"),
        (Paso.LOCALIDAD, "a"),
        (Paso.NOMBRE, "a"),
        (Paso.DESCRIPCION, "ok"),
    ],
)
def test_a_la_segunda_que_no_entiende_pasa_a_una_persona(paso: Paso, escrito: str) -> None:
    primera = _responder(EstadoChat(paso=paso), escrito)
    assert (primera.derivar, primera.estado.paso) == (False, paso)
    segunda = _responder(primera.estado, escrito)
    assert segunda.derivar
    assert segunda.mensajes[0].texto.startswith("Te paso con una persona del equipo.")


def test_cada_dato_tiene_su_propio_intento() -> None:
    estado = _responder(EstadoChat(paso=Paso.LOCALIDAD), "a").estado
    estado = _responder(estado, "Pilar").estado
    assert not _responder(estado, "b").derivar


@pytest.mark.parametrize(
    "escrito",
    ["¿les puedo escribir a info@datamaq.com.ar?", "el medidor es 1234567890", "mi DNI es 12.345.678"],
)
def test_no_toma_como_contacto_lo_que_no_es_del_visitante(escrito: str) -> None:
    respuesta = _responder(EstadoChat(paso=Paso.CONTACTO), escrito)
    assert respuesta.lead is None
    assert respuesta.estado.paso is Paso.CONTACTO


def test_si_pide_una_persona_y_deja_el_contacto_se_pasa_con_el_dato() -> None:
    respuesta = _responder(EstadoChat(paso=Paso.CONTACTO), "prefiero hablar con un asesor, mi mail es ana@example.com")
    assert respuesta.derivar
    assert respuesta.lead is not None
    assert respuesta.lead.contacto == "ana@example.com"


def test_un_email_que_dice_persona_no_es_un_pedido() -> None:
    assert not _responder(EstadoChat(paso=Paso.CONTACTO), "persona@example.com").derivar


@pytest.mark.parametrize(
    ("escrito", "descripcion", "pregunta"),
    [
        ("mi mail es ana@example.com", "", True),
        ("11 5555 1234 después de las 18", "11 5555 1234 después de las 18", True),
        ("ana@example.com o eva@example.com", "ana@example.com o eva@example.com", True),
        ("11 5555 1234, se paró la impresora", "11 5555 1234, se paró la impresora", False),
    ],
)
def test_lo_que_acompaña_al_contacto_llega_al_equipo(escrito: str, descripcion: str, pregunta: bool) -> None:
    """Un horario no reemplaza a la consulta: se pregunta igual qué necesita."""
    estado = _responder(EstadoChat(paso=Paso.CONTACTO), escrito).estado
    assert estado.descripcion == descripcion
    despues = _responder(estado.con(paso=Paso.EMPRESA), "no")
    assert (despues.estado.paso is Paso.DESCRIPCION) == pregunta


def test_el_contacto_que_llega_al_reabrir_se_registra() -> None:
    respuesta = _responder(EstadoChat(paso=Paso.LISTO), "ana@example.com")
    assert respuesta.lead is not None
    assert respuesta.lead.contacto == "ana@example.com"
