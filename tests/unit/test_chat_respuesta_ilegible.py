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
        # Con dos datos va todo: elegir uno perdería el otro.
        ("11 5555 1234 o ana@example.com", "11 5555 1234 o ana@example.com"),
        ("ana@example.com o eva@example.com", "ana@example.com o eva@example.com"),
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
