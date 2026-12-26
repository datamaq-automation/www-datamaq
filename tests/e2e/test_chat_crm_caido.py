"""tests/e2e/test_chat_crm_caido.py — El CRM no responde: cuánto se espera y qué queda registrado (issue #340)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import time
from collections.abc import Callable, Generator
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import String

from src.adapters.chat.gateways.responder_por_reglas import contacto_sin_robot
from src.application.chat.use_cases.registrar_sin_chat import AVISO, RegistrarSinChat
from src.infrastructure.composicion.chat import crear_chat_web
from src.infrastructure.fastapi import middleware
from src.infrastructure.fastapi.app import app
from src.infrastructure.fastapi.routers.chat_routes import CONVERSACIONES_POR_HORA, REGISTROS_SIN_CRM_POR_HORA
from src.infrastructure.persistence.models.leads import Base
from tests.e2e.chatwoot_falso import ChatwootFalso, ConsultasFalsas

MENSAJES = "/api/chat/mensajes"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 50


def _sin_conexion(crm: ChatwootFalso) -> None:
    crm.caido = True


def _con_502(crm: ChatwootFalso) -> None:
    crm.falla = httpx.Response(502, text="<html>Bad gateway</html>")


def _en_mantenimiento(crm: ChatwootFalso) -> None:
    crm.falla = httpx.Response(200, text="<html>Volvemos en un rato</html>")


def _con_otro_json(crm: ChatwootFalso) -> None:
    crm.falla = httpx.Response(200, json={"status": "maintenance"})


def _lento(crm: ChatwootFalso) -> None:
    """Cada pedido entra en el plazo, pero el primer mensaje hace tres."""
    crm.demora, crm.plazo = 0.2, 0.3


FALLAS = [_sin_conexion, _con_502, _en_mantenimiento, _con_otro_json, _lento]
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
    assert respuesta.json() == {"conversacion": None, "mensaje": None, "registrada": True, "contacto": "11 5555-1234"}
    assert "set-cookie" not in respuesta.headers
    [consulta] = crm.consultas.recibidas
    assert (consulta.phone, consulta.email, consulta.lead_source) == ("11 5555-1234", None, "chat")
    assert consulta.comment == f"{AVISO}\nNo enfría el aire\nMi número es 11 5555-1234"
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


@pytest.mark.parametrize("falla", [f for f in FALLAS if f is not _lento])
def test_reintentar_con_el_crm_caido_no_gasta_el_cupo_de_conversaciones(
    crm: ChatwootFalso, cliente: TestClient, falla: Falla
) -> None:
    falla(crm)
    for _ in range(CONVERSACIONES_POR_HORA + 1):
        assert _mandar(cliente, "Hola").status_code == 502
    crm.caido, crm.falla = False, None
    assert _mandar(cliente, "Hola").status_code == 200


def test_los_registros_sin_crm_tienen_tope(crm: ChatwootFalso, cliente: TestClient) -> None:
    crm.caido = True
    estados = [_mandar(cliente, "ana@example.com").status_code for _ in range(REGISTROS_SIN_CRM_POR_HORA + 1)]
    assert estados == [200] * REGISTROS_SIN_CRM_POR_HORA + [502]


def test_un_registro_que_no_se_guardo_no_gasta_el_tope(crm: ChatwootFalso, cliente: TestClient) -> None:
    crm.caido = True
    crm.consultas.estado = "retry_required"
    for _ in range(REGISTROS_SIN_CRM_POR_HORA + 1):
        assert _mandar(cliente, "ana@example.com").status_code == 502
    crm.consultas.estado = "success"
    assert _mandar(cliente, "ana@example.com").status_code == 200


def test_si_la_base_falla_pero_salio_el_aviso_cuenta_como_recibida(crm: ChatwootFalso, cliente: TestClient) -> None:
    crm.caido = True
    crm.consultas.estado, crm.consultas.avisos = "retry_required", ["telegram"]
    assert _mandar(cliente, "ana@example.com").json()["registrada"] is True


def test_un_numero_posterior_no_reemplaza_al_contacto(crm: ChatwootFalso, cliente: TestClient) -> None:
    crm.caido = True
    respuesta = _mandar(cliente, "El medidor es 1234567890", contacto="11 5555-1234")
    assert respuesta.json()["contacto"] == "11 5555-1234"
    assert crm.consultas.recibidas[0].phone == "11 5555-1234"


def test_con_el_crm_colgado_el_tope_sigue_y_un_contacto_no_se_pierde(crm: ChatwootFalso, cliente: TestClient) -> None:
    """Si venció el plazo, el CRM pudo crear la conversación: devolver el cupo dejaría crear sin límite."""
    _lento(crm)
    estados = [_mandar(cliente, "Hola").status_code for _ in range(CONVERSACIONES_POR_HORA + 1)]
    assert estados == [502] * CONVERSACIONES_POR_HORA + [429]
    assert _mandar(cliente, "ana@example.com").json()["registrada"] is True


def test_un_504_no_devuelve_el_cupo(crm: ChatwootFalso, cliente: TestClient) -> None:
    """El proxy se cansó de esperar, pero el CRM pudo crear la conversación."""
    crm.falla_al_crear = httpx.Response(504)
    estados = [_mandar(cliente, "Hola").status_code for _ in range(CONVERSACIONES_POR_HORA + 1)]
    assert estados == [502] * CONVERSACIONES_POR_HORA + [429]


def test_si_la_conversacion_llego_a_crearse_el_reintento_la_usa(crm: ChatwootFalso, cliente: TestClient) -> None:
    crm.falla_al_enviar = True
    for _ in range(3):
        respuesta = _mandar(cliente, "Hola")
        assert respuesta.status_code == 502
    crm.falla_al_enviar = False
    assert _mandar(cliente, "Hola").status_code == 200
    assert len(crm.conversaciones) == 1


def test_un_historial_largo_y_lento_muestra_lo_que_alcanzo_a_leer(crm: ChatwootFalso, cliente: TestClient) -> None:
    assert _mandar(cliente, "Hola").status_code == 200
    for n in range(60):
        crm.contestar(f"Mensaje {n}")
    crm.demora, crm.plazo = 0.2, 0.5
    respuesta = cliente.get(MENSAJES, params={"completo": "true"})
    assert respuesta.status_code == 200
    assert respuesta.json()["mensajes"][-1]["texto"] == "Mensaje 59"


@pytest.mark.asyncio  # type: ignore
async def test_la_consulta_entra_en_las_columnas_de_la_base() -> None:
    """SQLite no controla el largo; MySQL recorta la clave o rechaza el registro, según su modo."""
    consultas = ConsultasFalsas()
    assert await RegistrarSinChat(contacto_sin_robot, consultas).ejecutar(["ana@example.com"], {}, lambda: True)
    clave = consultas.recibidas[0].submission_key
    columna = Base.metadata.tables["lead_submissions"].c.submission_key.type
    assert isinstance(columna, String)
    assert clave is not None
    assert columna.length is not None
    assert len(clave) <= columna.length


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
        ("Mi teléfono es 4255-1234", "4255-1234"),
        ("tel 42551234", "42551234"),
        ("4255-1234, Juan", "4255-1234"),
        ("llamame al 4255 1234 a la tarde", "4255 1234"),
        ("Llámenme al 42551234", "42551234"),
        ("mi celular: 4255 1234", "4255 1234"),
        ("Llamen al 42551234", "42551234"),
        ("nuestros celulares: 4255 1234", "4255 1234"),
        ("whats 42551234", "42551234"),
        ("telef. 42551234", "42551234"),
        ("Llamame el 12-05-2026 al 42551234", "42551234"),
        ("Tel: 42.551.234", "42.551.234"),
        ("tel 4255 12 34", "4255 12 34"),
        ("llamame el 12-05-2026", ""),
        ("la celda 12345678", ""),
        ("Me llamo Juan Pérez, el medidor es 12345678", ""),
        ("Me llamo Juan, consumo 12345678", ""),
        ("Llamame por favor, mi DNI es 12.345.678", ""),
        ("Llamanos: 42551234", "42551234"),
        ("Llámeme al 42551234", "42551234"),
        ("Espero su llamado: 42551234", "42551234"),
        ("Teléfono del cliente: 42551234", "42551234"),
        ("Llamame por la factura al 42551234", "42551234"),
        ("Llamame, mi número de cliente es 12345678", ""),
        ("Llamame, el medidor nº 12345678 no anda", ""),
        ("La empresa se llama Prueba 12345678", ""),
        ("telemedición del medidor 12345678", ""),
        ("llamen, el CUIT es 20-12345678-3", ""),
        ("consumos 2024-2025", ""),
        ("el medidor es 12345678", ""),
        ("12-05-2026", ""),
        ("2026-12-05", ""),
        ("12.345.678", ""),
        ("11.5555.1234", "11.5555.1234"),
    ],
)
def test_que_se_toma_como_contacto(texto: str, contacto: str) -> None:
    assert contacto_sin_robot(texto) == contacto
