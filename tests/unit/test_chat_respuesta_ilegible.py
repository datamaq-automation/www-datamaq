"""tests/unit/test_chat_respuesta_ilegible.py — El robot repregunta una sola vez y lee el contacto en una frase (#353)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import pytest

from src.adapters.chat.gateways.responder_por_reglas import ResponderPorReglas
from src.application.chat.mappers.chat_mapper import atributos_desde_estado, estado_desde_atributos
from src.application.chat.use_cases.atender_mensaje import _vio_la_repregunta  # pyright: ignore[reportPrivateUsage]
from src.domain.chat.entities import LINEAS, ContextoChat, EstadoChat, Paso, Respuesta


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
        ('mi mail es "ana@example.com"', "ana@example.com"),
        ("mi mail es *ana@example.com*", "ana@example.com"),
        ("es pat.o'neil@example.com", "pat.o'neil@example.com"),
        ("info@datamaq.com.ar", "info@datamaq.com.ar"),
        ("persona@example.com", "persona@example.com"),
        ("5555-1234", "5555-1234"),
        ("llamame al 11 5555 1234 por favor", "11 5555 1234"),
        ("mi cel es +54 9 11 5555-1234.", "+54 9 11 5555-1234"),
        ("soy la persona de mantenimiento, 11 5555 1234", "11 5555 1234"),
        # Si el número admite otra lectura va la frase entera: recortarla podría cambiarlo.
        ("11 5555-1234 de 9 a 17", "11 5555-1234 de 9 a 17"),
        ("11 5555 1234 o 11 4444 1234", "11 5555 1234 o 11 4444 1234"),
        ("mi CUIT es 20-12345678-3", "mi CUIT es 20-12345678-3"),
        ("mi DNI es 12.345.678", "mi DNI es 12.345.678"),
        ("el NIS es 2345678901", "el NIS es 2345678901"),
        ("11 5555 1234 8 a 17 hs", "11 5555 1234 8 a 17 hs"),
        ("Es por un medidor. 11 5555 1234", "Es por un medidor. 11 5555 1234"),
        ("11 5555 1234 o ana@example.com", "ana@example.com"),
        ("mi mail es ana@example.com, DNI 30.123.456", "ana@example.com"),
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


def test_preguntar_por_la_casilla_de_datamaq_no_es_dejar_un_contacto() -> None:
    respuesta = _responder(EstadoChat(paso=Paso.CONTACTO), "¿les puedo escribir a info@datamaq.com.ar?")
    assert respuesta.lead is None
    assert respuesta.estado.paso is Paso.CONTACTO


def test_si_pide_una_persona_y_deja_el_email_se_pasa_con_lo_que_se_sabe() -> None:
    contexto = ContextoChat(ya_saludo=True, linea_conocida=LINEAS[0].valor, localidad_conocida="Pilar")
    respuesta = ResponderPorReglas().responder(
        EstadoChat(paso=Paso.CONTACTO), "quiero hablar con un asesor, mi mail es ana@example.com", contexto
    )
    assert respuesta.derivar
    assert respuesta.lead is not None
    assert (respuesta.lead.contacto, respuesta.lead.localidad) == ("ana@example.com", "Pilar")
    assert respuesta.estado.linea == LINEAS[0].valor


@pytest.mark.parametrize(
    "texto",
    [
        "11 5555 1234 o ana@example.com",
        "ana@gmial.example.com, perdón, ana@gmail.example.com",
        "¿Cuánto cuesta la visita? mi mail es ana@example.com",
        "se quemó el tablero, llamame al 11 5555 1234",
    ],
)
def test_lo_que_acompaña_al_contacto_llega_al_equipo_y_se_pregunta_igual(texto: str) -> None:
    respuesta = _responder(EstadoChat(paso=Paso.CONTACTO), texto)
    assert respuesta.lead is not None
    assert respuesta.lead.descripcion == texto
    assert _responder(respuesta.estado.con(paso=Paso.EMPRESA), "no").estado.paso is Paso.DESCRIPCION


def test_si_en_vez_de_elegir_el_servicio_cuenta_el_problema_llega_al_equipo() -> None:
    estado = EstadoChat(paso=Paso.LINEA, contacto="ana@example.com")
    estado = _responder(estado, "se paró la impresora, es urgente").estado
    assert _responder(estado.con(paso=Paso.EMPRESA), "no").estado.paso is Paso.DESCRIPCION
    segunda = _responder(estado, "no sé")
    assert segunda.derivar
    assert segunda.lead is not None
    assert segunda.lead.descripcion == "se paró la impresora, es urgente"


@pytest.mark.parametrize("con_adjunto", [False, True])
@pytest.mark.parametrize(
    ("texto", "contacto", "descripcion"),
    [
        ("ana@example.com", "ana@example.com", "Consulta por chat"),
        ("5555-1234", "5555-1234", "Consulta por chat"),
        (
            "se quemó el tablero, llamame al 11 5555 1234",
            "11 5555 1234",
            "se quemó el tablero, llamame al 11 5555 1234",
        ),
    ],
)
def test_el_contacto_que_llega_al_reabrir_se_registra(
    texto: str, contacto: str, descripcion: str, con_adjunto: bool
) -> None:
    contexto = ContextoChat(ya_saludo=True, localidad_conocida="Pilar", con_adjunto=con_adjunto)
    lead = ResponderPorReglas().responder(EstadoChat(paso=Paso.LISTO), texto, contexto).lead
    assert lead is not None
    assert (lead.contacto, lead.descripcion, lead.localidad) == (contacto, descripcion, "Pilar")


def test_al_reabrir_un_numero_de_factura_no_es_un_contacto() -> None:
    assert _responder(EstadoChat(paso=Paso.LISTO), "la factura 1234567890 vino con multa").lead is None


def test_un_archivo_solo_no_cuenta_como_respuesta_fallida() -> None:
    contexto = ContextoChat(ya_saludo=True, con_adjunto=True)
    respuesta = ResponderPorReglas().responder(EstadoChat(paso=Paso.CONTACTO, ilegible="si"), "", contexto)
    assert respuesta.estado.ilegible == ""


@pytest.mark.parametrize(
    ("paso_al_escribir", "ilegible_al_escribir", "cuenta"),
    [("contacto", "", False), ("contacto", "si", True), ("linea", "si", False)],
)
def test_lo_escrito_antes_de_ver_la_repregunta_no_cuenta(
    paso_al_escribir: str, ilegible_al_escribir: str, cuenta: bool
) -> None:
    al_escribir = EstadoChat(paso=Paso(paso_al_escribir), ilegible=ilegible_al_escribir)
    assert _vio_la_repregunta(EstadoChat(paso=Paso.CONTACTO, ilegible="si"), al_escribir) is cuenta
