"""tests/e2e/test_chat_propio_api.py — API del panel de chat: sesión, archivos, límites y privacidad."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import logging
from collections.abc import Generator

import httpx
import pytest
from fastapi.testclient import TestClient

from src.adapters.chat.controllers.chat_web_controller import ChatWebController
from src.adapters.chat.gateways.bandeja_gateway import BandejaGateway
from src.infrastructure.composicion.chat import crear_chat_web
from src.infrastructure.fastapi import middleware
from src.infrastructure.fastapi.app import app
from src.infrastructure.settings.config import config
from tests.e2e.chatwoot_falso import ChatwootFalso

MENSAJES = "/api/chat/mensajes"
ARCHIVOS = "/api/chat/archivos"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 50


@pytest.fixture
def chatwoot() -> Generator[ChatwootFalso, None, None]:
    falso = ChatwootFalso()
    app.dependency_overrides[crear_chat_web] = falso.controlador
    middleware._rate_store.clear()  # pyright: ignore[reportPrivateUsage]
    yield falso
    app.dependency_overrides.pop(crear_chat_web)
    middleware._rate_store.clear()  # pyright: ignore[reportPrivateUsage]


@pytest.fixture
def cliente() -> TestClient:
    return TestClient(app, base_url="https://datamaq.com.ar")


@pytest.mark.parametrize(
    ("es_whatsapp", "bandeja", "habilitado"), [(True, "b", False), (False, "", False), (False, "b", True)]
)
def test_solo_se_enciende_en_modo_chat_y_con_bandeja(
    monkeypatch: pytest.MonkeyPatch, cliente: TestClient, es_whatsapp: bool, bandeja: str, habilitado: bool
) -> None:
    monkeypatch.setattr(config, "ES_WHATSAPP", es_whatsapp)
    monkeypatch.setattr(config, "CHATWOOT_INBOX_IDENTIFIER", bandeja)
    monkeypatch.setattr(config, "CHATWOOT_API_URL", "https://chat.example.test")
    assert (crear_chat_web() is not None) is habilitado
    assert cliente.get(MENSAJES).status_code == (200 if habilitado else 404)


def test_abrir_el_panel_no_crea_nada(chatwoot: ChatwootFalso, cliente: TestClient) -> None:
    respuesta = cliente.get(MENSAJES)
    assert respuesta.json() == {"conversacion": None, "mensajes": []}
    assert "set-cookie" not in respuesta.headers
    assert not chatwoot.contactos


def test_el_primer_mensaje_crea_la_conversacion_y_el_segundo_la_retoma(
    chatwoot: ChatwootFalso, cliente: TestClient
) -> None:
    origen = {"pagina_origen": "/landing/factor-potencia", "linea": "factor_potencia", "admin": "si"}
    primera = cliente.post(MENSAJES, json={"texto": " Hola ", "origen": origen})
    cliente.post(MENSAJES, json={"texto": "Sigo acá"})
    assert primera.status_code == 200
    assert len(chatwoot.conversaciones) == 1
    assert chatwoot.atributos == [
        {"pagina_origen": "/landing/factor-potencia", "linea": "factor_potencia", "saludado": "si"}
    ]
    assert [m["texto"] for m in cliente.get(MENSAJES).json()["mensajes"]] == ["Hola", "Sigo acá"]
    cookie = primera.headers["set-cookie"].lower()
    assert all(marca in cookie for marca in ("cw_conversation=", "httponly", "samesite=lax", "secure"))


def test_no_sale_el_secreto_ni_quien_atiende(chatwoot: ChatwootFalso, cliente: TestClient) -> None:
    envio = cliente.post(MENSAJES, json={"texto": "Hola"})
    chatwoot.contestar("Buen día", content_attributes={"interno": "x", "items": [{"title": "Sí", "value": "s"}]})
    clave = next(iter(chatwoot.conversaciones))
    chatwoot.agregar(clave, 2, "Interno asignó la conversación")
    lectura = cliente.get(MENSAJES)
    assert clave[0] not in envio.text + lectura.text
    assert "Interno" not in lectura.text
    assert lectura.json()["mensajes"][-1]["opciones"] == ["Sí"]
    assert lectura.headers["cache-control"] == "no-store"


def test_una_conversacion_borrada_no_pierde_el_mensaje(chatwoot: ChatwootFalso, cliente: TestClient) -> None:
    cliente.post(MENSAJES, json={"texto": "Hola"})
    chatwoot.conversaciones.clear()
    assert cliente.get(MENSAJES).json()["mensajes"] == []
    assert cliente.post(MENSAJES, json={"texto": "Sigo"}).status_code == 200
    assert len(chatwoot.conversaciones) == 1


@pytest.mark.parametrize("cookie", ["eyJhbGciOiJIUzI1NiJ9.eyJhIjoxfQ.x", "../../x.1", "", "a.0"])
def test_una_cookie_ajena_se_ignora(chatwoot: ChatwootFalso, cliente: TestClient, cookie: str) -> None:
    """El widget de Chatwoot usaba el mismo nombre de cookie con otro formato."""
    respuesta = cliente.get(MENSAJES, headers={"cookie": f"cw_conversation={cookie}"})
    assert respuesta.json()["mensajes"] == []


def test_archivo_admitido_y_nombre_limpio(chatwoot: ChatwootFalso, cliente: TestClient) -> None:
    cabeceras = {"content-type": "image/png", "X-Nombre-Archivo": "..%2F..%2Ffactura%20abril.png"}
    respuesta = cliente.post(ARCHIVOS, content=PNG, headers=cabeceras)
    assert respuesta.status_code == 200
    assert respuesta.json()["mensaje"]["archivos"][0]["nombre"] == "factura abril.png"


@pytest.mark.parametrize(
    ("tipo", "contenido", "estado"),
    [
        ("text/html", b"<script>", 415),
        ("image/png", b"<script>", 415),
        ("application/pdf", b"%PDF-" + b"0" * (10 * 1024 * 1024), 413),
    ],
)
def test_archivo_rechazado_no_llega_a_chatwoot(
    chatwoot: ChatwootFalso, cliente: TestClient, tipo: str, contenido: bytes, estado: int
) -> None:
    assert cliente.post(ARCHIVOS, content=contenido, headers={"content-type": tipo}).status_code == estado
    assert not chatwoot.contactos


@pytest.mark.parametrize("texto", ["", "   ", "a" * 2001])
def test_texto_vacio_o_larguisimo_se_rechaza(chatwoot: ChatwootFalso, cliente: TestClient, texto: str) -> None:
    assert cliente.post(MENSAJES, json={"texto": texto}).status_code == 422
    assert not chatwoot.contactos


def test_limites_de_abuso(chatwoot: ChatwootFalso, cliente: TestClient) -> None:
    for _ in range(5):
        cliente.cookies.clear()
        assert cliente.post(MENSAJES, json={"texto": "Hola"}).status_code == 200
    cliente.cookies.clear()
    assert cliente.post(MENSAJES, json={"texto": "Hola"}).status_code == 429
    assert len(chatwoot.conversaciones) == 5


def test_limite_de_envios_por_minuto(chatwoot: ChatwootFalso, cliente: TestClient) -> None:
    estados = [cliente.post(MENSAJES, json={"texto": "Hola"}).status_code for _ in range(21)]
    assert estados == [200] * 20 + [429]


def test_chatwoot_caido_da_502_y_no_registra_el_secreto(
    chatwoot: ChatwootFalso, cliente: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    cliente.post(MENSAJES, json={"texto": "Hola"})
    secreto = next(iter(chatwoot.contactos))
    chatwoot.caido = True
    with caplog.at_level(logging.DEBUG, logger="prueba.chat"):
        assert cliente.get(MENSAJES).status_code == 502
        assert cliente.post(MENSAJES, json={"texto": "Hola"}).status_code == 502
        imagen = cliente.post(ARCHIVOS, content=PNG, headers={"content-type": "image/png"})
        assert imagen.status_code == 502
    assert "ConnectError" in caplog.text
    assert secreto not in caplog.text


def test_al_abrir_se_recupera_la_conversacion_larga(chatwoot: ChatwootFalso, cliente: TestClient) -> None:
    """Chatwoot entrega de a 20: sin pedir lo anterior, quien vuelve pierde el comienzo."""
    cliente.post(MENSAJES, json={"texto": "Mensaje 0"})
    for n in range(1, 45):
        chatwoot.contestar(f"Mensaje {n}")
    textos = [m["texto"] for m in cliente.get(MENSAJES, params={"completo": "true"}).json()["mensajes"]]
    assert textos == [f"Mensaje {n}" for n in range(45)]
    assert len(cliente.get(MENSAJES).json()["mensajes"]) == 20


def test_un_identificador_de_canal_equivocado_da_502(cliente: TestClient) -> None:
    transporte = httpx.MockTransport(lambda _: httpx.Response(404, json={"error": "no"}))
    pasarela = BandejaGateway("https://chat.example.test", "equivocado", logging.getLogger("x"), transporte=transporte)
    app.dependency_overrides[crear_chat_web] = lambda: ChatWebController(pasarela)
    middleware._rate_store.clear()  # pyright: ignore[reportPrivateUsage]
    try:
        respuesta = cliente.post(MENSAJES, json={"texto": "Hola"})
        archivo = cliente.post(ARCHIVOS, content=PNG, headers={"content-type": "image/png"})
    finally:
        app.dependency_overrides.pop(crear_chat_web)
        middleware._rate_store.clear()  # pyright: ignore[reportPrivateUsage]
    assert (respuesta.status_code, archivo.status_code) == (502, 502)
    assert respuesta.json()
