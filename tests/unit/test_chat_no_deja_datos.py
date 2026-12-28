"""tests/unit/test_chat_no_deja_datos.py — Quien no quiere dejar un dato pasa a una persona, sin que se lo repregunten."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest

from src.adapters.chat.gateways.responder_por_reglas import ResponderPorReglas
from src.application.chat.dtos.chatwoot_dto import EntradaChat
from src.application.chat.mappers.chat_mapper import atributos_desde_estado
from src.application.chat.use_cases.atender_mensaje import AtenderMensaje
from src.domain.chat.entities import ATRIBUTO_SALUDADO, ContextoChat, EstadoChat, Paso, Respuesta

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
        "No quiero dejar ni mail ni teléfono",
        "no puedo dar mi celular",
        "Prefiero no dejar mis datos, solo quería saber si trabajan en Tigre",
        "después les escribo por mail",
        "ok, gracias, eso es todo",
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
        "El PLC no puedo mandar datos al SCADA",
        "no quiero mandar datos a la nube",
        "No, es para una fábrica en Quilmes",
        "Quiero un presupuesto, nada más",
        "Necesito medir una bomba, eso es todo",
        "sin datos, el medidor no transmite",
        "No quiero dejar el correo, prefiero por teléfono",
        "no quiero dejar el correo prefiero por teléfono",
        "No quiero dar mi mail, ¿puede ser por whatsapp?",
        "No, te paso otro teléfono",
        "gracias",
        "ana@example",
    ],
)
def test_ante_la_duda_repregunta(escrito: str) -> None:
    respuesta = _responder(escrito)
    assert not respuesta.derivar
    assert respuesta.mensajes[0].texto.startswith("No pude leer ese dato.")


def test_una_despedida_escrita_antes_de_ver_la_pregunta_no_la_contesta() -> None:
    contexto = ContextoChat(ya_saludo=True, vio_la_pregunta=False)
    respuesta = ResponderPorReglas(CORREO).responder(EstadoChat(paso=Paso.CONTACTO), "Eso es todo, gracias", contexto)
    assert not respuesta.derivar


@pytest.mark.asyncio
async def test_dos_mensajes_seguidos_no_cierran_la_conversacion() -> None:
    robot = AtenderMensaje(ResponderPorReglas(CORREO), AsyncMock(), AsyncMock(), lambda: datetime.now(UTC), cuenta="1")
    saludado: dict[str, object] = {ATRIBUTO_SALUDADO: "si"}
    primero = EntradaChat(12, "1", "Necesito cotizar un banco de capacitores", saludado, desde_seleccion=False)
    segundo = EntradaChat(12, "2", "Eso es todo, gracias", saludado, desde_seleccion=False)
    assert await robot.ejecutar(primero) != "derivado"
    assert await robot.ejecutar(segundo) != "derivado"


@pytest.mark.asyncio
async def test_si_ya_vio_la_pregunta_la_negativa_deriva() -> None:
    robot = AtenderMensaje(ResponderPorReglas(CORREO), AsyncMock(), AsyncMock(), lambda: datetime.now(UTC), cuenta="1")
    atributos = {**atributos_desde_estado(EstadoChat(paso=Paso.CONTACTO)), ATRIBUTO_SALUDADO: "si"}
    entrada = EntradaChat(12, "1", "Prefiero no dejar datos", atributos, desde_seleccion=False)
    assert await robot.ejecutar(entrada) == "derivado"
