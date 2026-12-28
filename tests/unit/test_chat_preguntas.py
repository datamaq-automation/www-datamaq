"""tests/unit/test_chat_preguntas.py — El bot contesta, filtra, prioriza y se puede medir (#285)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import io
import json
import logging
from datetime import datetime
from typing import Any
from unittest.mock import AsyncMock

import httpx
import pytest

from src.adapters.chat.gateways.chatwoot_gateway import ChatwootGateway
from src.adapters.chat.gateways.responder_por_reglas import ResponderPorReglas
from src.application.chat.dtos.chatwoot_dto import EntradaChat
from src.application.chat.use_cases.atender_mensaje import AtenderMensaje
from src.application.chat.use_cases.medir_contencion import medir_contencion
from src.domain.chat.entities import FUERA_DE_ALCANCE, LINEAS, ContextoChat, EstadoChat, Paso, Prioridad, Respuesta
from src.infrastructure.cli import medir_contencion as cli_contencion
from src.infrastructure.composicion.chat import crear_responder
from tests.unit.test_chat_flujo import ChatSimulado, LeadsSimulados

BOT = crear_responder()
DATOS = EstadoChat(contacto="11 5555-0000", linea="factor_potencia", localidad="Pilar", nombre="Ana", empresa="Planta")


def _decir(estado: EstadoChat, texto: str) -> Respuesta:
    return BOT.responder(estado, texto, ContextoChat())


@pytest.mark.parametrize("paso", [Paso.CONTACTO, Paso.LINEA, Paso.LOCALIDAD, Paso.NOMBRE, Paso.EMPRESA])
def test_contesta_en_cualquier_paso_y_retoma_donde_estaba(paso: Paso) -> None:
    estado = DATOS.con(paso=paso)
    respuesta = _decir(estado, "¿En qué zonas trabajan?")
    assert "Zona Norte del GBA" in respuesta.mensajes[0].texto
    assert len(respuesta.mensajes) == 2
    assert "?" in respuesta.mensajes[1].texto
    assert respuesta.estado == estado.con(faqs="cobertura")
    assert not respuesta.derivar


def test_la_primera_consulta_puede_ser_una_pregunta() -> None:
    respuesta = _decir(EstadoChat(), "Hola, ¿se puede financiar en cuotas?")
    assert "Pactar Digital" in respuesta.mensajes[0].texto
    assert respuesta.estado.paso is Paso.CONTACTO


def test_una_pregunta_como_descripcion_se_contesta_y_se_deriva() -> None:
    respuesta = _decir(DATOS.con(paso=Paso.DESCRIPCION), "¿Hacen planos eléctricos y esquemas unifilares?")
    assert "AEA 90364" in respuesta.mensajes[0].texto
    assert respuesta.derivar
    assert respuesta.estado.descripcion.startswith("¿Hacen planos")


@pytest.mark.parametrize(
    ("paso", "texto", "campo"),
    [
        (Paso.LOCALIDAD, "Pilar", "localidad"),
        (Paso.EMPRESA, "Cursos del Norte", "empresa"),
        (Paso.NOMBRE, "Ana", "nombre"),
    ],
)
def test_un_dato_no_se_confunde_con_una_pregunta(paso: Paso, texto: str, campo: str) -> None:
    respuesta = _decir(EstadoChat(paso=paso, contacto="11 5555-0000"), texto)
    assert getattr(respuesta.estado, campo) == texto
    assert respuesta.estado.faqs == ""


# Preguntas escritas para esta prueba, no de clientes. Vacío: no hay respuesta publicada.
PREGUNTAS = {
    "¿Cuánto sale una visita?": "precios",
    "¿Cobran abono?": "precios",
    "¿Atienden en Pilar?": "cobertura",
    "¿Trabajan en Escobar?": "cobertura",
    "¿Instalan bancos de capacitores?": "factor_potencia",
    "¿Se puede pagar en cuotas?": "financiacion",
    "¿Hacen planos unifilares?": "planos",
    "¿Tienen seguro?": "seguridad",
    "¿Dictan cursos?": "cursos",
    "¿Cuánto tardan?": "",
    "¿Trabajan los sábados?": "",
    "¿Trabajan con Edesur?": "",
    "¿Tienen turno para mañana?": "",
    "¿Tienen repuestos de guillotinas?": "",
    "¿Hacen obras de media tensión?": "",
    "¿Cuánto consume un compresor?": "",
}


@pytest.mark.parametrize("pregunta", PREGUNTAS)
def test_contesta_lo_que_sabe_y_calla_lo_que_no(pregunta: str) -> None:
    """Contestar otra cosa es peor que derivar: «¿Cuánto tardan?» recibía la respuesta de precios."""
    assert _decir(DATOS.con(paso=Paso.LINEA), pregunta).estado.faqs == PREGUNTAS[pregunta]


def test_lo_que_no_sabe_sigue_el_flujo_guiado() -> None:
    respuesta = _decir(DATOS.con(paso=Paso.DESCRIPCION), "¿Arreglan una balanza que marca mal?")
    assert respuesta.derivar
    assert respuesta.estado.faqs == ""


def test_una_pregunta_sin_respuesta_no_se_guarda_como_nombre() -> None:
    respuesta = _decir(DATOS.con(paso=Paso.NOMBRE, nombre=""), "¿Arreglan aires acondicionados?")
    assert respuesta.derivar
    assert respuesta.lead is not None
    assert (respuesta.lead.nombre, respuesta.lead.descripcion) == ("", "¿Arreglan aires acondicionados?")


def test_pedir_una_persona_deriva_aunque_venga_con_una_pregunta() -> None:
    respuesta = _decir(DATOS.con(paso=Paso.NOMBRE), "¿Cuánto cuesta? Quiero hablar con una persona")
    assert respuesta.derivar
    assert respuesta.estado.faqs == ""


def test_lo_que_no_se_toma_recibe_aviso_una_vez_y_no_se_descarta() -> None:
    primera = _decir(DATOS.con(paso=Paso.DESCRIPCION), "Es para mi casa, salta la térmica")
    assert "T1" in primera.mensajes[0].texto
    assert primera.derivar
    assert primera.lead is not None
    assert primera.estado.alcance == FUERA_DE_ALCANCE
    assert primera.prioridad is Prioridad.BAJA
    segunda = _decir(primera.estado.con(paso=Paso.DESCRIPCION), "Es para mi casa")
    assert "T1" not in segunda.mensajes[0].texto


def test_la_limpieza_de_condensadores_no_se_filtra() -> None:
    estado = DATOS.con(paso=Paso.DESCRIPCION, linea="limpieza_condensadores_aa")
    assert _decir(estado, "El equipo de mi casa enfría poco").estado.alcance == ""


@pytest.mark.parametrize(
    ("descripcion", "prioridad"),
    [
        ("La línea está parada desde ayer", Prioridad.ALTA),
        ("Nos llegó una multa por reactiva", Prioridad.ALTA),
        ("Quiero revisar la potencia contratada", Prioridad.MEDIA),
    ],
)
def test_la_derivacion_lleva_prioridad(descripcion: str, prioridad: Prioridad) -> None:
    assert _decir(DATOS.con(paso=Paso.DESCRIPCION), descripcion).prioridad is prioridad


async def _conversar(numero: int, mensajes: list[str]) -> ChatSimulado:
    chat = ChatSimulado()
    atender = AtenderMensaje(BOT, chat, LeadsSimulados(), datetime.now, cuenta="1")
    for i, texto in enumerate(mensajes):
        await atender.ejecutar(
            EntradaChat(
                conversacion_id=numero,
                mensaje_id=f"{numero}-{i}",
                texto=texto,
                atributos=dict(chat.atributos),
                desde_seleccion=False,
            )
        )
    return chat


@pytest.mark.asyncio
async def test_la_contencion_se_mide_sin_guardar_lo_que_se_escribio(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    await _conversar(1, ["¿En qué zonas trabajan?"])
    derivada = await _conversar(2, ["Hola", "11 5555-0000", "¿Tienen seguro para ingresar a planta?", "una persona"])
    await _conversar(3, ["Hola"])
    resultado = medir_contencion(caplog.text.splitlines())
    assert (resultado.total, resultado.resueltas, resultado.derivadas, resultado.abandonadas) == (3, 1, 1, 1)
    assert resultado.tasa == pytest.approx(1 / 3)
    assert resultado.preguntas == {"cobertura": 1, "seguridad": 1}
    assert derivada.prioridades == [Prioridad.MEDIA]
    vueltas = [r.getMessage() for r in caplog.records if "Vuelta" in r.getMessage()]
    assert len(vueltas) == 6
    assert "5555" not in "".join(vueltas)
    assert "zonas" not in "".join(vueltas)


def test_el_comando_resume_el_registro(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    registro = "INFO app: [Chat] Vuelta: conversacion=1 derivada=no faqs=precios\notra línea\n"
    monkeypatch.setattr("sys.stdin", io.StringIO(registro))
    assert cli_contencion.main() == 0
    assert "Resueltas por el bot: 1 (contención 100%)" in capsys.readouterr().out


@pytest.mark.asyncio
@pytest.mark.parametrize("estado_prioridad", [200, 500])
async def test_la_prioridad_llega_a_chatwoot_y_su_falla_no_frena(estado_prioridad: int) -> None:
    pedidos: list[tuple[str, Any]] = []

    def _servidor(pedido: httpx.Request) -> httpx.Response:
        ruta = pedido.url.path.rsplit("/", 1)[-1]
        if pedido.method == "GET":
            return httpx.Response(200, json={"payload": []})
        pedidos.append((ruta, json.loads(pedido.content)))
        return httpx.Response(estado_prioridad if ruta == "toggle_priority" else 200, json={})

    chat = ChatwootGateway(
        "http://chat.test",
        "1",
        "token-de-prueba",
        logging.getLogger("prueba"),
        esperar=AsyncMock(),
        transporte=httpx.MockTransport(_servidor),
    )
    await chat.derivar(7, ["fuera-de-alcance"], Prioridad.BAJA)
    assert pedidos == [
        ("labels", {"labels": ["fuera-de-alcance"]}),
        *[("toggle_priority", {"priority": "low"})] * (1 if estado_prioridad == 200 else 3),
        ("toggle_status", {"status": "open"}),
    ]


SALUDADO = ContextoChat(ya_saludo=True)


def test_quien_ya_conto_su_consulta_no_la_repite() -> None:
    """El panel saluda; el primer mensaje es la consulta y no se vuelve a pedir."""
    consulta = "Buenas tardes, tenemos un lavadero de camiones y las máquinas fallan por la tensión"
    estado = EstadoChat()
    dichos: list[str] = []
    for texto in (consulta, "11 5555-0000", "Otra consulta", "Pacheco", "Jorge"):
        respuesta = BOT.responder(estado, texto, SALUDADO)
        estado = respuesta.estado
        dichos += [m.texto for m in respuesta.mensajes]
    final = BOT.responder(estado, "no", SALUDADO)
    assert final.derivar
    assert final.lead is not None
    assert final.lead.descripcion == consulta
    assert not [d for d in dichos if "Hola" in d or "qué necesitás resolver" in d]


@pytest.mark.parametrize("texto", ["hola", "Hola, buenas tardes!", "Buen día, ¿cómo están?"])
def test_un_saludo_no_es_la_consulta(texto: str) -> None:
    respuesta = BOT.responder(EstadoChat(), texto, SALUDADO)
    assert respuesta.estado == EstadoChat()
    assert len(respuesta.mensajes[0].opciones) == len(LINEAS)


def test_empezar_por_una_opcion_o_pidiendo_una_persona() -> None:
    con_linea = BOT.responder(EstadoChat(), "Factor de potencia y multas por reactiva", SALUDADO)
    assert (con_linea.estado.linea, con_linea.estado.paso) == ("factor_potencia", Paso.CONTACTO)
    assert BOT.responder(EstadoChat(), "Quiero hablar con una persona", SALUDADO).derivar


def test_el_cierre_pasa_el_whatsapp() -> None:
    respuesta = ResponderPorReglas("541156297160").responder(
        DATOS.con(paso=Paso.DESCRIPCION), "No arranca la guillotina", ContextoChat()
    )
    assert "+54 11 5629-7160: https://wa.me/541156297160" in respuesta.mensajes[-1].texto


@pytest.mark.parametrize("lugar", ["Tandil", "Es en Tandil, Buenos Aires", "cordoba capital"])
def test_una_localidad_lejana_recibe_el_aviso_y_sigue(lugar: str) -> None:
    respuesta = _decir(EstadoChat(paso=Paso.LOCALIDAD, contacto="11 5555-0000"), lugar)
    assert "Zona Norte del GBA" in respuesta.mensajes[0].texto
    assert respuesta.estado.paso is Paso.NOMBRE
    assert respuesta.estado.localidad == lugar
    assert not respuesta.derivar


@pytest.mark.parametrize("lugar", ["Pilar", "Pacheco", "Salta 1200, Tigre", "Av. Córdoba 3500, CABA", "Quilmes"])
def test_ante_la_duda_no_se_avisa(lugar: str) -> None:
    respuesta = _decir(EstadoChat(paso=Paso.LOCALIDAD, contacto="11 5555-0000"), lugar)
    assert [m.texto for m in respuesta.mensajes] == ["¿Cómo te llamás?"]


def test_un_lugar_lejano_en_el_primer_mensaje_no_se_vuelve_a_preguntar() -> None:
    inicio = BOT.responder(EstadoChat(), "Tengo dos locales en Tandil con el banco sin activar", SALUDADO)
    assert "Zona Norte del GBA" in inicio.mensajes[0].texto
    assert inicio.estado.localidad == "Tandil"
    assert BOT.responder(EstadoChat(), "Mi proveedor de Córdoba no responde más", SALUDADO).estado.localidad == ""


@pytest.mark.parametrize(
    ("texto", "contacto"),
    [
        ("No arranca la guillotina, mi número es 11 5555-0000.", "11 5555-0000"),
        ("Necesito medir armónicos, ana@example.com", "ana@example.com"),
        ("Somos la planta con CUIT 30-71234567-8 y tenemos multas", ""),
        ("Registramos 237 V entre fase y neutro y 410 V entre fases", ""),
    ],
)
def test_el_contacto_del_primer_mensaje_no_se_vuelve_a_pedir(texto: str, contacto: str) -> None:
    respuesta = BOT.responder(EstadoChat(), texto, SALUDADO)
    assert (respuesta.estado.contacto, respuesta.estado.descripcion) == (contacto, texto)
    assert respuesta.estado.paso is (Paso.LINEA if contacto else Paso.CONTACTO)
    assert (respuesta.lead is not None) is bool(contacto)
