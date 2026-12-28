"""tests/unit/test_chat_no_deja_datos.py — Quien no quiere dejar un dato pasa a una persona, sin que se lo repregunten."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import pytest

from src.adapters.chat.gateways.responder_por_reglas import ResponderPorReglas
from src.domain.chat.entities import ContextoChat, EstadoChat, Paso, Respuesta

CORREO = "correo@example.test"


def _responder(texto: str) -> Respuesta:
    estado = EstadoChat(paso=Paso.CONTACTO)
    return ResponderPorReglas(CORREO).responder(estado, texto, ContextoChat(ya_saludo=True))


@pytest.mark.parametrize(
    "escrito",
    [
        "Prefiero no dejar datos, gracias, eso es todo",
        "prefiero no",
        "Prefiero no darlos",
        "no quiero",
        "No quiero dejar mi teléfono",
        "no quiero dejar",
        "Mejor no.",
        "No",
        "no te paso mi número",
        "sin datos",
        "Prefiero seguir sin dejar datos",
        "No, gracias",
        "no muchas gracias!",
        "Eso es todo.",
        "nada más, chau",
        "después les escribo",
        "Los llamo más tarde",
        "DESPUÉS   TE ESCRIBO",
    ],
)
def test_una_negativa_o_una_despedida_pasa_a_una_persona(escrito: str) -> None:
    respuesta = _responder(escrito)
    assert respuesta.derivar
    assert respuesta.lead is None
    assert respuesta.estado.paso is Paso.LISTO
    [mensaje] = respuesta.mensajes
    assert mensaje.texto.startswith("Te paso con una persona del equipo.")
    assert CORREO in mensaje.texto


@pytest.mark.parametrize(
    ("escrito", "contacto"),
    [
        ("no tengo mail, mi teléfono es 11 5555-1234", "11 5555-1234"),
        ("Prefiero no dejar el teléfono, mi mail es ana@example.com", "ana@example.com"),
        ("no quiero dar mi correo. 11 5555 1234, gracias, eso es todo", "11 5555 1234"),
        ("ana@example.com, no gracias por el llamado, después les escribo", "ana@example.com"),
    ],
)
def test_si_viene_un_dato_gana_el_dato(escrito: str, contacto: str) -> None:
    respuesta = _responder(escrito)
    assert not respuesta.derivar
    assert respuesta.lead is not None
    assert respuesta.lead.contacto == contacto


@pytest.mark.parametrize(
    "escrito",
    [
        "no quiero dejar mail, mi teléfono es 5555",
        "Prefiero no dejar el correo, te paso el teléfono",
        "no quiero dar el mail pero sí mi celular",
        "no tengo mail",
        "no quiero que me corten la luz",
        "no quiero dejar la planta sin energía",
        "el medidor quedó sin datos",
        "eso es todo lo que necesito medir",
        "no gracias a ellos funciona",
        "después te paso",
        "ana@example",
    ],
)
def test_ante_la_duda_repregunta(escrito: str) -> None:
    respuesta = _responder(escrito)
    assert not respuesta.derivar
    assert respuesta.mensajes[0].texto.startswith("No pude leer ese dato.")
