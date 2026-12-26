"""tests/e2e/test_chat_crm_caido.py — El CRM no responde: cuánto se espera y qué queda registrado (issue #340)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import time
from collections.abc import Callable, Generator
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from src.adapters.chat.gateways.responder_por_reglas import contacto_sin_robot
from src.infrastructure.composicion.chat import crear_chat_web
from src.infrastructure.fastapi import middleware
from src.infrastructure.fastapi.app import app
from src.infrastructure.fastapi.routers.chat_routes import CONVERSACIONES_POR_HORA, REGISTROS_SIN_CRM_POR_HORA
from tests.e2e.chatwoot_falso import ChatwootFalso

MENSAJES = "/api/chat/mensajes"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 50


def _sin_conexion(crm: ChatwootFalso) -> None:
    crm.caido = True


def _con_502(crm: ChatwootFalso) -> None:
    crm.falla = httpx.Response(502, text="<html>Bad gateway</html>")


def _en_mantenimiento(crm: ChatwootFalso) -> None:
    crm.falla = httpx.Response(200, text="<html>Volvemos en un rato</html>")


def _lento(crm: ChatwootFalso) -> None:
    """Cada pedido entra en el plazo, pero el primer mensaje hace tres."""
    crm.demora, crm.plazo = 0.2, 0.3


FALLAS = [_sin_conexion, _con_502, _en_mantenimiento, _lento]
Falla = Callable[[ChatwootFalso], None]


@pytest.fixture
def crm() -> Generator[ChatwootFalso, None, None]:
    falso = ChatwootFalso()
    app.dependency_overrides[crear_chat_web] = falso.controlador
    middleware._rate_store.clear()  # pyright: ignore[reportPrivateUsage]
    yield falso
    app.dependency_overrides.pop(crear_chat_web)
    middleware._rate_store.clear()  # pyright: ignore[reportPrivateUsage]


@pytest.fixture
def cliente() -> TestClient:
    return TestClient(app, base_url="https://datamaq.com.ar")


def _mandar(cliente: TestClient, texto: str, **extra: Any) -> httpx.Response:
    return cliente.post(MENSAJES, json={"texto": texto, "origen": {"pagina_origen": "/contact"}, **extra})


@pytest.mark.parametrize("falla", FALLAS)
def test_sin_contacto_avisa_que_no_llego_y_no_registra_nada(
    crm: ChatwootFalso, cliente: TestClient, falla: Falla
) -> None:
    falla(crm)
    comienzo = time.monotonic()
    assert _mandar(cliente, "No enfría el aire").status_code == 502
    assert time.monotonic() - comienzo < 2
    assert not crm.consultas.recibidas


@pytest.mark.parametrize("falla", FALLAS)
def test_con_contacto_la_consulta_queda_registrada(crm: ChatwootFalso, cliente: TestClient, falla: Falla) -> None:
    falla(crm)
    respuesta = _mandar(cliente, "Mi número es 11 5555-1234", pendientes=["No enfría el aire"])
    assert respuesta.json() == {"conversacion": None, "mensaje": None, "registrada": True}
    assert "set-cookie" not in respuesta.headers
    [consulta] = crm.consultas.recibidas
    assert (consulta.phone, consulta.email, consulta.lead_source) == ("11 5555-1234", None, "chat")
    assert consulta.comment.startswith("No enfría el aire\nMi número es 11 5555-1234\n")
    assert consulta.page_location == "/contact"


@pytest.mark.parametrize("falla", FALLAS)
def test_a_mitad_de_una_conversacion(crm: ChatwootFalso, cliente: TestClient, falla: Falla) -> None:
    assert _mandar(cliente, "Hola").status_code == 200
    falla(crm)
    crm.demora *= 2
    assert cliente.get(MENSAJES).status_code == 502
    assert _mandar(cliente, "ana@example.com").json()["registrada"] is True
    assert crm.consultas.recibidas[0].email == "ana@example.com"


@pytest.mark.parametrize("falla", FALLAS)
def test_un_archivo_no_se_da_por_recibido(crm: ChatwootFalso, cliente: TestClient, falla: Falla) -> None:
    falla(crm)
    respuesta = cliente.post("/api/chat/archivos", content=PNG, headers={"Content-Type": "image/png"})
    assert respuesta.status_code == 502


def test_si_la_base_tampoco_responde_no_dice_que_quedo_registrada(crm: ChatwootFalso, cliente: TestClient) -> None:
    crm.caido = True
    crm.consultas.estado = "retry_required"
    assert _mandar(cliente, "ana@example.com").status_code == 502


def test_reintentar_con_el_crm_caido_no_gasta_el_cupo_de_conversaciones(
    crm: ChatwootFalso, cliente: TestClient
) -> None:
    crm.caido = True
    for _ in range(CONVERSACIONES_POR_HORA + 1):
        assert _mandar(cliente, "Hola").status_code == 502
    crm.caido = False
    assert _mandar(cliente, "Hola").status_code == 200


def test_los_registros_sin_crm_tienen_tope(crm: ChatwootFalso, cliente: TestClient) -> None:
    crm.caido = True
    estados = [_mandar(cliente, "ana@example.com").status_code for _ in range(REGISTROS_SIN_CRM_POR_HORA + 1)]
    assert estados == [200] * REGISTROS_SIN_CRM_POR_HORA + [502]


def test_con_el_crm_andando_los_pendientes_no_se_registran(crm: ChatwootFalso, cliente: TestClient) -> None:
    assert _mandar(cliente, "ana@example.com", pendientes=["Hola"]).status_code == 200
    assert not crm.consultas.recibidas


@pytest.mark.parametrize(
    ("texto", "contacto"),
    [
        ("4255-1234", "4255-1234"),
        ("42551234", "42551234"),
        ("llamame al 11 5555-1234", "11 5555-1234"),
        ("20-12345678-3", ""),
        ("tengo 3 equipos de 45 kW", ""),
        ("2026", ""),
    ],
)
def test_que_se_toma_como_contacto(texto: str, contacto: str) -> None:
    assert contacto_sin_robot(texto) == contacto
